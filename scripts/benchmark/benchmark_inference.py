import time
import json
import numpy as np
import torch
import torch.nn as nn
import onnxruntime as ort

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = PROJECT_ROOT / "models/original/credit_scoring_model.pth"
ONNX_PATH = PROJECT_ROOT / "models/onnx/credit_scoring_model.onnx"
DATA_PATH = PROJECT_ROOT / "data/processed/credit_data.npz"

REPORTS_DIR = PROJECT_ROOT / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

RESULT_PATH = REPORTS_DIR / "benchmark_results.json"


# Архитектура PyTorch-модели
class CreditScoringNN(nn.Module):

    def __init__(self, input_size=20):
        super().__init__()

        self.network = nn.Sequential(
            nn.Linear(input_size, 64),
            nn.ReLU(),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, 1)
        )

    def forward(self, x):
        return self.network(x).squeeze(1)


# Загружаем данные
data = np.load(DATA_PATH)
X_test = data["X_test"].astype(np.float32)

print(f"Тестовых объектов: {len(X_test)}")


# Загружаем PyTorch
model = CreditScoringNN()

model.load_state_dict(
    torch.load(MODEL_PATH, map_location="cpu", weights_only=True)
)

model.eval()

print("PyTorch-модель загружена.")


# Загружаем ONNX Runtime на CPU
session = ort.InferenceSession(
    str(ONNX_PATH),
    providers=["CPUExecutionProvider"]
)

print("ONNX-модель загружена.")
print("Устройство: CPU")


# Функция измерения времени
def measure_inference(inference_function, X, warmup=10, repeats=50):

    # Прогрев
    for _ in range(warmup):
        inference_function(X)

    # Измерения
    times = []

    for _ in range(repeats):
        start = time.perf_counter()

        inference_function(X)

        end = time.perf_counter()

        times.append(end - start)

    return np.array(times)


# Функции инференса
def pytorch_inference(X):
    with torch.no_grad():
        return model(torch.from_numpy(X)).numpy()


def onnx_inference(X):
    return session.run(
        ["output"],
        {"input": X}
    )[0]


# Размеры пакетов
batch_sizes = [1, 32, 128, 256, 512, 1024]

results = []

print("\n========== BENCHMARK ==========")

for batch_size in batch_sizes:

    X_batch = X_test[:batch_size]

    print(f"\nРазмер пакета: {batch_size}")

    # PyTorch
    pytorch_times = measure_inference(
        pytorch_inference,
        X_batch
    )

    pytorch_mean = np.mean(pytorch_times)
    pytorch_std = np.std(pytorch_times)

    # ONNX
    onnx_times = measure_inference(
        onnx_inference,
        X_batch
    )

    onnx_mean = np.mean(onnx_times)
    onnx_std = np.std(onnx_times)

    # Пропускная способность
    pytorch_throughput = batch_size / pytorch_mean
    onnx_throughput = batch_size / onnx_mean

    # Ускорение
    speedup = pytorch_mean / onnx_mean

    result = {
        "batch_size": batch_size,
        "pytorch_mean_ms": pytorch_mean * 1000,
        "pytorch_std_ms": pytorch_std * 1000,
        "onnx_mean_ms": onnx_mean * 1000,
        "onnx_std_ms": onnx_std * 1000,
        "pytorch_throughput": pytorch_throughput,
        "onnx_throughput": onnx_throughput,
        "onnx_speedup": speedup
    }

    results.append(result)

    print(
        f"PyTorch: {pytorch_mean * 1000:.4f} ms "
        f"(± {pytorch_std * 1000:.4f})"
    )

    print(
        f"ONNX:    {onnx_mean * 1000:.4f} ms "
        f"(± {onnx_std * 1000:.4f})"
    )

    print(f"PyTorch throughput: {pytorch_throughput:.2f} объектов/сек")
    print(f"ONNX throughput:    {onnx_throughput:.2f} объектов/сек")
    print(f"Ускорение ONNX:     {speedup:.2f}x")


# Сохраняем результаты
with open(RESULT_PATH, "w", encoding="utf-8") as file:
    json.dump(results, file, ensure_ascii=False, indent=4)


print("\n========== ИТОГ ==========")
print(f"Результаты сохранены: {RESULT_PATH}")
print("Benchmark завершён.")