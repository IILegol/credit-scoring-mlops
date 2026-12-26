
import json
import random
import numpy as np
import torch
import torch.nn as nn

from pathlib import Path
from torch.utils.data import DataLoader, TensorDataset
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix
)

# --------------------------------------------------
# 1. Настройки
# --------------------------------------------------

SEED = 42
EPOCHS = 30
BATCH_SIZE = 256
LEARNING_RATE = 0.001

random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

# Для первого обучения используем CPU.
# Позже отдельно сравним CPU и MPS.
device = torch.device("cpu")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data" / "processed"
MODEL_DIR = PROJECT_ROOT / "models" / "original"

MODEL_DIR.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# 2. Загрузка подготовленных данных
# --------------------------------------------------

data = np.load(DATA_DIR / "credit_data.npz")

X_train = torch.tensor(data["X_train"], dtype=torch.float32)
X_test = torch.tensor(data["X_test"], dtype=torch.float32)
y_train = torch.tensor(data["y_train"], dtype=torch.float32)
y_test = torch.tensor(data["y_test"], dtype=torch.float32)

print("Данные загружены")
print("Обучающая выборка:", X_train.shape)
print("Тестовая выборка:", X_test.shape)

# Создание DataLoader
train_dataset = TensorDataset(X_train, y_train)

train_loader = DataLoader(
    train_dataset,
    batch_size=BATCH_SIZE,
    shuffle=True
)

# --------------------------------------------------
# 3. Архитектура нейронной сети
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


model = CreditScoringNN(input_size=X_train.shape[1])
model.to(device)

print("\nАрхитектура модели:")
print(model)

# --------------------------------------------------
# 4. Обучение
# --------------------------------------------------

criterion = nn.BCEWithLogitsLoss()

optimizer = torch.optim.Adam(
    model.parameters(),
    lr=LEARNING_RATE
)

print("\nНачинаем обучение...\n")

for epoch in range(EPOCHS):

    model.train()
    total_loss = 0

    for batch_X, batch_y in train_loader:

        batch_X = batch_X.to(device)
        batch_y = batch_y.to(device)

        optimizer.zero_grad()

        outputs = model(batch_X)

        loss = criterion(outputs, batch_y)

        loss.backward()
        optimizer.step()

        total_loss += loss.item() * batch_X.size(0)

    average_loss = total_loss / len(train_dataset)

    print(
        f"Эпоха [{epoch + 1}/{EPOCHS}], "
        f"Loss: {average_loss:.4f}"
    )

# --------------------------------------------------
# 5. Оценка модели на тестовой выборке
# --------------------------------------------------

model.eval()

with torch.no_grad():

    logits = model(X_test.to(device))
    probabilities = torch.sigmoid(logits).cpu().numpy()

predictions = (probabilities >= 0.5).astype(int)

y_true = y_test.numpy().astype(int)

accuracy = accuracy_score(y_true, predictions)
precision = precision_score(y_true, predictions, zero_division=0)
recall = recall_score(y_true, predictions, zero_division=0)
f1 = f1_score(y_true, predictions, zero_division=0)
roc_auc = roc_auc_score(y_true, probabilities)

print("\n" + "=" * 50)
print("РЕЗУЛЬТАТЫ ОЦЕНКИ МОДЕЛИ")
print("=" * 50)

print(f"Accuracy:  {accuracy:.4f}")
print(f"Precision: {precision:.4f}")
print(f"Recall:    {recall:.4f}")
print(f"F1-score:  {f1:.4f}")
print(f"ROC-AUC:   {roc_auc:.4f}")

print("\nМатрица ошибок:")
print(confusion_matrix(y_true, predictions))

# --------------------------------------------------
# 6. Сохранение модели и результатов
# --------------------------------------------------

model_path = MODEL_DIR / "credit_scoring_model.pth"

torch.save(model.state_dict(), model_path)

metrics = {
    "accuracy": float(accuracy),
    "precision": float(precision),
    "recall": float(recall),
    "f1_score": float(f1),
    "roc_auc": float(roc_auc),
    "epochs": EPOCHS,
    "batch_size": BATCH_SIZE,
    "learning_rate": LEARNING_RATE
}

with open(
    MODEL_DIR / "training_metrics.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(metrics, file, indent=4, ensure_ascii=False)

print("\nМодель сохранена:", model_path)
print("Метрики сохранены:", MODEL_DIR / "training_metrics.json")
print("\nОбучение завершено!")
