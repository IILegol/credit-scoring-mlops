import numpy as np
import torch
import torch.nn as nn
import onnxruntime as ort

from pathlib import Path
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = PROJECT_ROOT / "models/original/credit_scoring_model.pth"
ONNX_PATH = PROJECT_ROOT / "models/onnx/credit_scoring_model.onnx"
INT8_PATH = PROJECT_ROOT / "models/quantized/credit_scoring_model_int8.onnx"
DATA_PATH = PROJECT_ROOT / "data/processed/credit_data.npz"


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
y_test = data["y_test"].astype(int)

print(f"Тестовых объектов: {len(X_test)}")


# PyTorch
model = CreditScoringNN()

model.load_state_dict(
    torch.load(MODEL_PATH, map_location="cpu", weights_only=True)
)

model.eval()

with torch.no_grad():
    pytorch_logits = model(
        torch.from_numpy(X_test)
    ).numpy()

pytorch_probs = 1 / (1 + np.exp(-pytorch_logits))


# ONNX FP32
fp32_session = ort.InferenceSession(
    str(ONNX_PATH),
    providers=["CPUExecutionProvider"]
)

fp32_logits = fp32_session.run(
    ["output"],
    {"input": X_test}
)[0]

fp32_probs = 1 / (1 + np.exp(-fp32_logits))


# ONNX INT8
int8_session = ort.InferenceSession(
    str(INT8_PATH),
    providers=["CPUExecutionProvider"]
)

int8_logits = int8_session.run(
    ["output"],
    {"input": X_test}
)[0]

int8_probs = 1 / (1 + np.exp(-int8_logits))


# Функция расчёта метрик
def calculate_metrics(y_true, probabilities):

    predictions = (probabilities >= 0.5).astype(int)

    return {
        "accuracy": accuracy_score(y_true, predictions),
        "precision": precision_score(
            y_true, predictions, zero_division=0
        ),
        "recall": recall_score(
            y_true, predictions, zero_division=0
        ),
        "f1": f1_score(
            y_true, predictions, zero_division=0
        ),
        "roc_auc": roc_auc_score(y_true, probabilities)
    }


models = {
    "PyTorch": pytorch_probs,
    "ONNX FP32": fp32_probs,
    "ONNX INT8": int8_probs
}


print("\n========== СРАВНЕНИЕ КАЧЕСТВА ==========")

results = {}

for name, probabilities in models.items():

    metrics = calculate_metrics(y_test, probabilities)
    results[name] = metrics

    print(f"\n{name}")

    for metric, value in metrics.items():
        print(f"{metric}: {value:.4f}")


# Сравнение вероятностей INT8 и FP32
probability_diff = np.abs(
    fp32_probs - int8_probs
)

print("\n========== ВЛИЯНИЕ КВАНТОВАНИЯ ==========")

print(
    f"Средняя разница вероятностей: "
    f"{np.mean(probability_diff):.8f}"
)

print(
    f"Максимальная разница вероятностей: "
    f"{np.max(probability_diff):.8f}"
)

fp32_predictions = (fp32_probs >= 0.5).astype(int)
int8_predictions = (int8_probs >= 0.5).astype(int)

agreement = np.mean(
    fp32_predictions == int8_predictions
)

print(
    f"Совпадение классов FP32 и INT8: "
    f"{agreement * 100:.2f}%"
)
