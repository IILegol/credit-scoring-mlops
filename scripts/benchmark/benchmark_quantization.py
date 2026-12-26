import json
import time
import numpy as np
import onnxruntime as ort

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

FP32_PATH = PROJECT_ROOT / "models/onnx/credit_scoring_model.onnx"
INT8_PATH = PROJECT_ROOT / "models/quantized/credit_scoring_model_int8.onnx"
DATA_PATH = PROJECT_ROOT / "data/processed/credit_data.npz"

REPORTS_DIR = PROJECT_ROOT / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

RESULT_PATH = REPORTS_DIR / "quantization_benchmark.json"


# Загружаем данные
data = np.load(DATA_PATH)
X_test = data["X_test"].astype(np.float32)

# Загружаем модели
fp32_session = ort.InferenceSession(
    str(FP32_PATH),
    providers=["CPUExecutionProvider"]
)

int8_session = ort.InferenceSession(
    str(INT8_PATH),
    providers=["CPUExecutionProvider"]
)


def fp32_inference(X):
    return fp32_session.run(["output"], {"input": X})[0]


def int8_inference(X):
    return int8_session.run(["output"], {"input": X})[0]


def benchmark(function, X, warmup=20, repeats=100):

    for _ in range(warmup):
        function(X)

    times = []

    for _ in range(repeats):
        start = time.perf_counter()
        function(X)
        end = time.perf_counter()

        times.append((end - start) * 1000)

    times = np.array(times)

    return {
        "mean_ms": float(np.mean(times)),
        "median_ms": float(np.median(times)),
        "p95_ms": float(np.percentile(times, 95)),
        "std_ms": float(np.std(times))
    }


# Размеры пакетов
batch_sizes = [1, 32, 128, 256, 512, 1024]

results = []

print("========== BENCHMARK FP32 vs INT8 ==========")

for batch_size in batch_sizes:

    X_batch = X_test[:batch_size]

    fp32 = benchmark(fp32_inference, X_batch)
    int8 = benchmark(int8_inference, X_batch)

    speedup = fp32["mean_ms"] / int8["mean_ms"]

    result = {
        "batch_size": batch_size,
        "fp32": fp32,
        "int8": int8,
        "int8_speedup": speedup
    }

    results.append(result)

    print(f"\nРазмер пакета: {batch_size}")

    print(
        f"FP32: mean={fp32['mean_ms']:.5f} ms, "
        f"median={fp32['median_ms']:.5f} ms, "
        f"P95={fp32['p95_ms']:.5f} ms"
    )

    print(
        f"INT8: mean={int8['mean_ms']:.5f} ms, "
        f"median={int8['median_ms']:.5f} ms, "
        f"P95={int8['p95_ms']:.5f} ms"
    )

    print(f"Ускорение INT8: {speedup:.2f}x")


# Сохраняем результаты
with open(RESULT_PATH, "w", encoding="utf-8") as file:
    json.dump(results, file, ensure_ascii=False, indent=4)


print("\n========== ИТОГ ==========")
print(f"Результаты сохранены: {RESULT_PATH}")
print("Benchmark завершён.")