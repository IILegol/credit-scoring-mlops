
import json
import joblib
import numpy as np
import pandas as pd

from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

# Корневая папка проекта
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Пути к данным
DATA_PATH = PROJECT_ROOT / "data" / "raw" / "UCI_Credit_Card.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Загрузка датасета
df = pd.read_csv(DATA_PATH)

# Целевая переменная
target = "default.payment.next.month"

# Исключаем ID и демографические признаки
excluded_columns = [
    "ID",
    "SEX",
    "EDUCATION",
    "MARRIAGE"
]

# Формируем признаки и целевую переменную
X = df.drop(columns=[target] + excluded_columns)
y = df[target]

print("Исходный размер данных:", X.shape)

# Разделяем данные на обучающую и тестовую выборки
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

# Стандартизация признаков
scaler = StandardScaler()

X_train = scaler.fit_transform(X_train)
X_test = scaler.transform(X_test)

# Приводим данные к формату float32 для PyTorch и ONNX
X_train = X_train.astype(np.float32)
X_test = X_test.astype(np.float32)

y_train = y_train.to_numpy(dtype=np.float32)
y_test = y_test.to_numpy(dtype=np.float32)

# Сохраняем подготовленные данные
np.savez_compressed(
    OUTPUT_DIR / "credit_data.npz",
    X_train=X_train,
    X_test=X_test,
    y_train=y_train,
    y_test=y_test
)

# Сохраняем scaler для последующего использования
joblib.dump(scaler, OUTPUT_DIR / "scaler.joblib")

# Сохраняем названия используемых признаков
with open(OUTPUT_DIR / "feature_names.json", "w", encoding="utf-8") as file:
    json.dump(list(X.columns), file, ensure_ascii=False, indent=4)

print("\nПодготовка данных завершена!")
print("Обучающая выборка:", X_train.shape)
print("Тестовая выборка:", X_test.shape)
print("Количество признаков:", X_train.shape[1])

print("\nРаспределение классов в обучающей выборке:")
print(pd.Series(y_train).value_counts())

print("\nРаспределение классов в тестовой выборке:")
print(pd.Series(y_test).value_counts())

print("\nСохранённые файлы:")
print("- data/processed/credit_data.npz")
print("- data/processed/scaler.joblib")
print("- data/processed/feature_names.json")
