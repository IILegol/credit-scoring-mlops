import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


# Тестовый клиент FastAPI
client = TestClient(app)


@pytest.fixture
def valid_data():
    """Корректные данные для кредитного скоринга."""

    return {
        "features": {
            "LIMIT_BAL": 200000,
            "AGE": 35,
            "PAY_0": 0,
            "PAY_2": 0,
            "PAY_3": 0,
            "PAY_4": 0,
            "PAY_5": 0,
            "PAY_6": 0,
            "BILL_AMT1": 50000,
            "BILL_AMT2": 45000,
            "BILL_AMT3": 40000,
            "BILL_AMT4": 35000,
            "BILL_AMT5": 30000,
            "BILL_AMT6": 25000,
            "PAY_AMT1": 5000,
            "PAY_AMT2": 5000,
            "PAY_AMT3": 5000,
            "PAY_AMT4": 5000,
            "PAY_AMT5": 5000,
            "PAY_AMT6": 5000
        }
    }


# Проверка главной страницы API
def test_root():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "running"


# Проверка работоспособности сервиса
def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["model"] == "loaded"


# Проверка получения прогноза
def test_predict_success(valid_data):
    response = client.post("/predict", json=valid_data)

    assert response.status_code == 200

    result = response.json()

    assert "default_probability" in result
    assert "prediction" in result
    assert "risk_level" in result


# Проверка диапазона вероятности
def test_probability_range(valid_data):
    response = client.post("/predict", json=valid_data)

    assert response.status_code == 200

    probability = response.json()["default_probability"]

    assert 0 <= probability <= 1


# Проверка контрольного прогноза модели
def test_reference_prediction(valid_data):
    response = client.post("/predict", json=valid_data)

    assert response.status_code == 200

    result = response.json()

    assert result["default_probability"] == pytest.approx(
        0.0297572096,
        abs=0.00001
    )

    assert result["prediction"] == 0
    assert result["risk_level"] == "low"


# Проверка отсутствующего признака
def test_missing_feature(valid_data):
    del valid_data["features"]["AGE"]

    response = client.post("/predict", json=valid_data)

    assert response.status_code == 400
    assert "Missing features" in response.json()["detail"]


# Проверка лишнего признака
def test_extra_feature(valid_data):
    valid_data["features"]["UNKNOWN_FEATURE"] = 100

    response = client.post("/predict", json=valid_data)

    assert response.status_code == 400
    assert "Unexpected features" in response.json()["detail"]


# Проверка некорректного возраста
@pytest.mark.parametrize("age", [15, 17, 121])
def test_invalid_age(valid_data, age):
    valid_data["features"]["AGE"] = age

    response = client.post("/predict", json=valid_data)

    assert response.status_code == 400
    assert "AGE" in response.json()["detail"]


# Проверка некорректного кредитного лимита
@pytest.mark.parametrize("limit", [0, -10000])
def test_invalid_credit_limit(valid_data, limit):
    valid_data["features"]["LIMIT_BAL"] = limit

    response = client.post("/predict", json=valid_data)

    assert response.status_code == 400
    assert "LIMIT_BAL" in response.json()["detail"]


# Проверка пустого запроса
def test_empty_request():
    response = client.post("/predict", json={})

    assert response.status_code == 422


# Проверка некорректного типа данных
def test_invalid_data_type(valid_data):
    valid_data["features"]["AGE"] = "invalid"

    response = client.post("/predict", json=valid_data)

    assert response.status_code == 422


# Проверка независимости от порядка признаков
def test_feature_order(valid_data):
    original_response = client.post(
        "/predict",
        json=valid_data
    )

    reversed_data = {
        "features": dict(
            reversed(list(valid_data["features"].items()))
        )
    }

    reversed_response = client.post(
        "/predict",
        json=reversed_data
    )

    assert original_response.status_code == 200
    assert reversed_response.status_code == 200

    assert original_response.json() == reversed_response.json()