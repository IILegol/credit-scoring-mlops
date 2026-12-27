import time
import json
import psutil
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

RESULT_PATH = REPORTS_DIR / "load_test_results.json"


# Архитектура модели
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


# Загрузка данных
data = np.load(DATA_PATH)
X_test = data["X_test"].astype(np.float32)

print(f"Тестовых объектов: {len(X_test)}")


# Загрузка PyTorch-модели
model = CreditScoringNN()

model.load_state_dict(
    torch.load(MODEL_PATH, map_location="cpu", weights_only=True)
)

model.eval()

print("PyTorch-модель загружена.")


# Загрузка ONNX
session = ort.InferenceSession(
    str(ONNX_PATH),
    providers=["CPUExecutionProvider"]
)

print("ONNX-модель загружена.")


# Проверяем доступность MPS
mps_available = torch.backends.mps.is_available()

if mps_available:
    print("Apple MPS доступен.")
    model_mps = CreditScoringNN()

    model_mps.load_state_dict(
        torch.load(MODEL_PATH, map_location="cpu", weights_only=True)
    )

    model_mps = model_mps.to("mps")
    model_mps.eval()
else:
    print("Apple MPS недоступен.")


# Функции инференса
def pytorch_cpu(X):
    with torch.no_grad():
        return model(torch.from_numpy(X)).numpy()


def onnx_cpu(X):
    return session.run(
        ["output"],
        {"input": X}
    )[0]


def pytorch_mps(X):
    tensor = torch.from_numpy(X).to("mps")

    with torch.no_grad():
        result = model_mps(tensor)

    return result.cpu().numpy()


# Мониторинг ресурсов
process = psutil.Process()


def run_load_test(name, inference_function, X, batch_size):

    print(f"\nТест: {name}, batch size: {batch_size}")

    cpu_before = psutil.cpu_percent(interval=1)
    memory_before = process.memory_info().rss / (1024 ** 2)

    total_time = 0
    processed = 0

    start_test = time.perf_counter()

    while processed < len(X):

        batch = X[processed:processed + batch_size]

        start = time.perf_counter()
        inference_function(batch)
        end = time.perf_counter()

        total_time += end - start
        processed += len(batch)

    elapsed = time.perf_counter() - start_test

    cpu_after = psutil.cpu_percent(interval=1)
    memory_after = process.memory_info().rss / (1024 ** 2)

    throughput = len(X) / total_time

    result = {
        "model": name,
        "batch_size": batch_size,
        "processed_objects": len(X),
        "total_time_seconds": elapsed,
        "inference_time_seconds": total_time,
        "throughput_objects_per_second": throughput,
        "cpu_before_percent": cpu_before,
        "cpu_after_percent": cpu_after,
        "memory_before_mb": memory_before,
        "memory_after_mb": memory_after
    }

    print(f"Обработано объектов: {len(X)}")
    print(f"Общее время: {elapsed:.4f} сек.")
    print(f"Время инференса: {total_time:.4f} сек.")
    print(f"Пропускная способность: {throughput:.2f} объектов/сек.")
    print(f"CPU до: {cpu_before:.2f}%")
    print(f"CPU после: {cpu_after:.2f}%")
    print(f"Память до: {memory_before:.2f} MB")
    print(f"Память после: {memory_after:.2f} MB")

    return result


# Запуск тестов
results = []

batch_sizes = [32, 128, 256, 512]

for batch_size in batch_sizes:

    results.append(
        run_load_test(
            "PyTorch CPU",
            pytorch_cpu,
            X_test,
            batch_size
        )
    )

    results.append(
        run_load_test(
            "ONNX CPU",
            onnx_cpu,
            X_test,
            batch_size
        )
    )

    if mps_available:
        results.append(
            run_load_test(
                "PyTorch MPS",
                pytorch_mps,
                X_test,
                batch_size
            )
        )


# Сохранение результатов
with open(RESULT_PATH, "w", encoding="utf-8") as file:
    json.dump(results, file, ensure_ascii=False, indent=4)


print("\n========== ИТОГ ==========")
print(f"Результаты сохранены: {RESULT_PATH}")
print("Нагрузочное тестирование завершено.")