import numpy as np
import torch
import torch.nn as nn
import onnxruntime as ort

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = (
    PROJECT_ROOT
    / "models"
    / "original"
    / "credit_scoring_model.pth"
)

ONNX_PATH = (
    PROJECT_ROOT
    / "models"
    / "onnx"
    / "credit_scoring_model.onnx"
)

DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "credit_data.npz"
)


# Архитектура исходной модели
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


# Загружаем тестовые данные
data = np.load(DATA_PATH)

X_test = data["X_test"].astype(np.float32)

print(f"Количество тестовых примеров: {len(X_test)}")


# Загружаем PyTorch-модель
model = CreditScoringNN(input_size=20)

model.load_state_dict(
    torch.load(MODEL_PATH, map_location="cpu", weights_only=True)
)

model.eval()

print("PyTorch-модель загружена.")


# Получаем предсказания PyTorch
with torch.no_grad():
    pytorch_logits = model(
        torch.from_numpy(X_test)
    ).numpy()

print("Предсказания PyTorch получены.")


# Загружаем ONNX Runtime
session = ort.InferenceSession(
    str(ONNX_PATH),
    providers=["CPUExecutionProvider"]
)

print("ONNX-модель загружена.")


# Получаем предсказания ONNX
onnx_logits = session.run(
    ["output"],
    {"input": X_test}
)[0]

print("Предсказания ONNX получены.")


# Сравниваем выходы моделей
absolute_diff = np.abs(
    pytorch_logits - onnx_logits
)

max_diff = np.max(absolute_diff)
mean_diff = np.mean(absolute_diff)

# Сравниваем вероятности после sigmoid
pytorch_probs = 1 / (1 + np.exp(-pytorch_logits))
onnx_probs = 1 / (1 + np.exp(-onnx_logits))

prob_diff = np.abs(pytorch_probs - onnx_probs)

# Сравниваем итоговые классы
pytorch_predictions = (
    pytorch_probs >= 0.5
).astype(int)

onnx_predictions = (
    onnx_probs >= 0.5
).astype(int)

agreement = np.mean(
    pytorch_predictions == onnx_predictions
)


# Выводим результаты
print("\n========== РЕЗУЛЬТАТЫ ПРОВЕРКИ ==========")

print(f"Максимальная разница logits: {max_diff:.10f}")
print(f"Средняя разница logits: {mean_diff:.10f}")

print(
    f"Максимальная разница вероятностей: "
    f"{np.max(prob_diff):.10f}"
)

print(
    f"Средняя разница вероятностей: "
    f"{np.mean(prob_diff):.10f}"
)

print(
    f"Совпадение классов: {agreement * 100:.2f}%"
)

is_close = np.allclose(
    pytorch_logits,
    onnx_logits,
    rtol=1e-4,
    atol=1e-5
)

print("\n========== ИТОГ ==========")

if is_close:
    print("УСПЕХ: ONNX-модель корректно повторяет PyTorch.")
else:
    print("ВНИМАНИЕ: обнаружены различия между моделями.")