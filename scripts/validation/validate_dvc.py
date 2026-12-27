import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path


# Корневая директория проекта
BASE_DIR = Path(__file__).resolve().parents[2]

# Локальное хранилище DVC
DVC_STORAGE = Path.home() / "dvc-storage" / "credit-scoring-mlops"

# Список проверяемых файлов
FILES = [
    "data/raw/UCI_Credit_Card.csv",
    "data/processed/credit_data.npz",
    "data/processed/scaler.joblib",
    "models/original/credit_scoring_model.pth",
    "models/onnx/credit_scoring_model.onnx",
    "models/quantized/credit_scoring_model_int8.onnx",
]


def calculate_hash(file_path):
    """Вычисление контрольной суммы файла."""
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def run_command(command, directory):
    subprocess.run(
        command,
        cwd=directory,
        check=True
    )


print("========== DVC VALIDATION ==========")

with tempfile.TemporaryDirectory() as temp_dir:
    test_dir = Path(temp_dir)

    # Создание отдельного тестового репозитория
    run_command(["git", "init"], test_dir)
    run_command(["dvc", "init"], test_dir)

    # Подключение существующего хранилища
    run_command(
        [
            "dvc", "remote", "add",
            "--local", "-d",
            "localstorage",
            str(DVC_STORAGE)
        ],
        test_dir
    )

    # Копирование только метаданных DVC
    for filename in FILES:
        source = BASE_DIR / f"{filename}.dvc"
        destination = test_dir / f"{filename}.dvc"

        destination.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        shutil.copy2(source, destination)

    # Восстановление файлов из хранилища
    print("\nВосстановление данных из DVC...")
    run_command(["dvc", "pull"], test_dir)

    # Сравнение контрольных сумм
    successful = 0

    print("\nРезультаты проверки:")

    for filename in FILES:
        original = BASE_DIR / filename
        restored = test_dir / filename

        if not restored.exists():
            print(f"[ERROR] {filename} — файл отсутствует")
            continue

        original_hash = calculate_hash(original)
        restored_hash = calculate_hash(restored)

        if original_hash == restored_hash:
            print(f"[OK] {filename}")
            successful += 1
        else:
            print(f"[ERROR] {filename} — данные различаются")

    print("\n========== RESULTS ==========")
    print(f"Всего файлов: {len(FILES)}")
    print(f"Успешно восстановлено: {successful}")
    print(f"Совпадение: {successful / len(FILES) * 100:.2f}%")

    if successful == len(FILES):
        print("DVC validation successful!")
    else:
        raise RuntimeError("DVC validation failed")
    