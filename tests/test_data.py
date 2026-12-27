import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


# Пути к данным
BASE_DIR = Path(__file__).resolve().parents[1]

RAW_DATA_PATH = BASE_DIR / "data/raw/UCI_Credit_Card.csv"

PROCESSED_DATA_PATH = BASE_DIR / "data/processed/credit_data.npz"

FEATURES_PATH = BASE_DIR / "data/processed/feature_names.json"

TARGET = "default.payment.next.month"


@pytest.fixture(scope="module")
def raw_data():
    """Загрузка исходного датасета."""

    return pd.read_csv(RAW_DATA_PATH)


@pytest.fixture(scope="module")
def processed_data():
    """Загрузка подготовленных данных."""

    with np.load(PROCESSED_DATA_PATH, allow_pickle=False) as data:
        return {
            key.lower(): data[key]
            for key in data.files
        }


@pytest.fixture(scope="module")
def feature_names():
    """Загрузка названий признаков."""

    with open(FEATURES_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


# Проверка наличия исходного датасета
def test_raw_data_exists():
    assert RAW_DATA_PATH.is_file()
    assert RAW_DATA_PATH.stat().st_size > 0


# Проверка наличия подготовленных данных
def test_processed_data_exists():
    assert PROCESSED_DATA_PATH.is_file()
    assert PROCESSED_DATA_PATH.stat().st_size > 0


# Проверка размерности исходного датасета
def test_raw_data_shape(raw_data):
    assert raw_data.shape == (30000, 25)


# Проверка отсутствия пропущенных значений
def test_missing_values(raw_data):
    assert raw_data.isnull().sum().sum() == 0


# Проверка уникальности идентификаторов
def test_unique_ids(raw_data):
    assert raw_data["ID"].is_unique


# Проверка целевой переменной
def test_target_values(raw_data):
    assert TARGET in raw_data.columns
    assert set(raw_data[TARGET].unique()) == {0, 1}


# Проверка распределения целевой переменной
def test_target_distribution(raw_data):
    default_rate = raw_data[TARGET].mean()

    assert default_rate == pytest.approx(
        0.2212,
        abs=0.0001
    )


# Проверка корректности возраста
def test_age_range(raw_data):
    assert raw_data["AGE"].between(18, 120).all()


# Проверка кредитного лимита
def test_credit_limit(raw_data):
    assert (raw_data["LIMIT_BAL"] > 0).all()


# Проверка наличия выбранных признаков
def test_selected_features(raw_data, feature_names):
    assert len(feature_names) == 20
    assert set(feature_names).issubset(raw_data.columns)


# Проверка отсутствия целевой переменной и ID
# среди входных признаков модели
def test_no_target_leakage(feature_names):
    assert TARGET not in feature_names
    assert "ID" not in feature_names


# Проверка структуры подготовленных данных
def test_processed_data_keys(processed_data):
    required_keys = {
        "x_train",
        "x_test",
        "y_train",
        "y_test"
    }

    assert required_keys.issubset(processed_data.keys())


# Проверка размерности обучающей выборки
def test_train_shape(processed_data):
    assert processed_data["x_train"].shape == (24000, 20)
    assert processed_data["y_train"].size == 24000


# Проверка размерности тестовой выборки
def test_test_shape(processed_data):
    assert processed_data["x_test"].shape == (6000, 20)
    assert processed_data["y_test"].size == 6000


# Проверка отсутствия NaN и бесконечных значений
@pytest.mark.parametrize(
    "key",
    ["x_train", "x_test", "y_train", "y_test"]
)
def test_finite_values(processed_data, key):
    assert np.isfinite(processed_data[key]).all()


# Проверка бинарной классификации
@pytest.mark.parametrize("key", ["y_train", "y_test"])
def test_binary_labels(processed_data, key):
    labels = processed_data[key]

    assert set(np.unique(labels)) == {0, 1}


# Проверка сохранения соотношения классов
def test_stratification(processed_data):
    train_rate = processed_data["y_train"].mean()
    test_rate = processed_data["y_test"].mean()

    assert abs(train_rate - test_rate) < 0.001


# Проверка стандартизации обучающих данных
def test_standardization(processed_data):
    x_train = processed_data["x_train"]

    means = np.mean(x_train, axis=0, dtype=np.float64)
    stds = np.std(x_train, axis=0, dtype=np.float64)

    assert np.allclose(means, 0, atol=0.001)
    assert np.allclose(stds, 1, atol=0.001)