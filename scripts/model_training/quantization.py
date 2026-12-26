import numpy as np
import onnx
import onnxruntime as ort

from pathlib import Path
from onnxruntime.quantization import (
    quantize_dynamic,
    QuantType
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

ONNX_PATH = (
    PROJECT_ROOT
    / "models"
    / "onnx"
    / "credit_scoring_model.onnx"
)

QUANTIZED_DIR = PROJECT_ROOT / "models" / "quantized"
QUANTIZED_DIR.mkdir(parents=True, exist_ok=True)

QUANTIZED_PATH = (
    QUANTIZED_DIR
    / "credit_scoring_model_int8.onnx"
)


# Размер исходной модели
original_size = ONNX_PATH.stat().st_size / 1024

print(f"Размер исходной модели: {original_size:.2f} KB")


# Динамическое квантование до INT8
quantize_dynamic(
    model_input=str(ONNX_PATH),
    model_output=str(QUANTIZED_PATH),
    weight_type=QuantType.QInt8
)

print("\nКвантование завершено.")


# Проверка структуры модели
quantized_model = onnx.load(str(QUANTIZED_PATH))
onnx.checker.check_model(quantized_model)

print("Проверка структуры квантованной модели пройдена.")


# Размер квантованной модели
quantized_size = QUANTIZED_PATH.stat().st_size / 1024

reduction = (
    (original_size - quantized_size)
    / original_size
) * 100

print(f"\nРазмер исходной модели: {original_size:.2f} KB")
print(f"Размер INT8-модели: {quantized_size:.2f} KB")
print(f"Уменьшение размера: {reduction:.2f}%")

print(f"\nФайл сохранён: {QUANTIZED_PATH}")