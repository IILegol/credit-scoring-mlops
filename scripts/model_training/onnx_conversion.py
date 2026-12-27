
import numpy as np
import torch
import torch.nn as nn
import onnx

from pathlib import Path

# --------------------------------------------------
# 1. Пути проекта
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = (
    PROJECT_ROOT
    / "models"
    / "original"
    / "credit_scoring_model.pth"
)

ONNX_DIR = PROJECT_ROOT / "models" / "onnx"
ONNX_DIR.mkdir(parents=True, exist_ok=True)

ONNX_PATH = ONNX_DIR / "credit_scoring_model.onnx"

DATA_PATH = PROJECT_ROOT / "data" / "processed" / "credit_data.npz"

# --------------------------------------------------
# 2. Архитектура исходной нейросети
# --------------------------------------------------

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


# --------------------------------------------------
# 3. Загружаем обученную модель
# --------------------------------------------------

model = CreditScoringNN(input_size=20)

model.load_state_dict(
    torch.load(MODEL_PATH, map_location="cpu", weights_only=True)
)

model.eval()

print("Исходная PyTorch-модель загружена.")

# --------------------------------------------------
# 4. Подготавливаем пример входных данных
# --------------------------------------------------

data = np.load(DATA_PATH)

X_test = data["X_test"]

dummy_input = torch.from_numpy(
    X_test[:1]
)

# --------------------------------------------------
# 5. Конвертация в ONNX
# --------------------------------------------------

torch.onnx.export(
    model,
    dummy_input,
    str(ONNX_PATH),
    export_params=True,
    opset_version=17,
    do_constant_folding=True,
    input_names=["input"],
    output_names=["output"],
    dynamic_axes={
        "input": {0: "batch_size"},
        "output": {0: "batch_size"}
    }
)

print("\nМодель успешно экспортирована в ONNX.")
print("Путь:", ONNX_PATH)

# --------------------------------------------------
# 6. Проверка структуры ONNX
# --------------------------------------------------

onnx_model = onnx.load(str(ONNX_PATH))

onnx.checker.check_model(onnx_model)

print("\nПроверка структуры ONNX пройдена.")

print("Размер ONNX-модели:",
      round(ONNX_PATH.stat().st_size / 1024, 2),
      "KB")

print("\nКонвертация завершена!")
