
import pandas as pd

# Путь к исходному датасету
file_path = "data/raw/UCI_Credit_Card.csv"

# Загрузка данных
df = pd.read_csv(file_path)

print("=" * 50)
print("АНАЛИЗ ДАТАСЕТА UCI CREDIT CARD")
print("=" * 50)

# Размер датасета
print("\n1. РАЗМЕР ДАТАСЕТА")
print(f"Количество строк: {df.shape[0]}")
print(f"Количество столбцов: {df.shape[1]}")

# Названия столбцов
print("\n2. НАЗВАНИЯ СТОЛБЦОВ")
print(df.columns.tolist())

# Первые пять строк
print("\n3. ПЕРВЫЕ 5 СТРОК")
print(df.head().to_string())

# Типы данных
print("\n4. ТИПЫ ДАННЫХ")
print(df.dtypes)

# Пропущенные значения
print("\n5. ПРОПУЩЕННЫЕ ЗНАЧЕНИЯ")
print(df.isnull().sum().sum())

# Целевая переменная
target = "default.payment.next.month"

print("\n6. РАСПРЕДЕЛЕНИЕ ЦЕЛЕВОЙ ПЕРЕМЕННОЙ")
print(df[target].value_counts())

print("\n7. ДОЛИ КЛАССОВ, %")
print((df[target].value_counts(normalize=True) * 100).round(2))

print("\nАнализ датасета завершён.")
