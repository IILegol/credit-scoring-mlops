import json
from pathlib import Path

import joblib
import numpy as np
import onnxruntime as ort
import pytest


# Пути к артефактам
BASE_DIR = Path(__file__).resolve().parents[1]

MODEL_PATH = BASE_DIR / "models/onnx/credit_scoring_model.onnx"

QUANTIZED_MODEL_PATH = (
    BASE_DIR / "models/quantized/credit_scoring_model_int8.onnx"
)

SCALER_PATH = BASE_DIR / "data/processed/scaler.joblib"

FEATURES_PATH = BASE_DIR / "data/processed/feature_names.json"


@pytest.fixture(scope="module")
def session():
    """Загрузка ONNX-модели."""

    return ort.InferenceSession(
        str(MODEL_PATH),
        providers=["CPUExecutionProvider"]
    )


@pytest.fixture(scope="module")
def feature_names():
    """Загрузка списка признаков."""

    with open(FEATURES_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


# Проверка наличия модели
def test_model_exists():
    assert MODEL_PATH.is_file()
    assert MODEL_PATH.stat().st_size > 0


# Проверка наличия квантизованной модели
def test_quantized_model_exists():
    assert QUANTIZED_MODEL_PATH.is_file()
    assert QUANTIZED_MODEL_PATH.stat().st_size > 0


# Проверка загрузки модели
def test_model_loading(session):
    assert isinstance(session, ort.InferenceSession)


# Проверка количества входов и выходов
def test_model_inputs_outputs(session):
    assert len(session.get_inputs()) == 1
    assert len(session.get_outputs()) == 1


# Проверка размерности входных данных
def test_input_shape(session):
    model_input = session.get_inputs()[0]

    assert len(model_input.shape) == 2
    assert model_input.shape[1] == 20


# Проверка типа входных данных
def test_input_type(session):
    model_input = session.get_inputs()[0]

    assert model_input.type == "tensor(float)"


# Проверка списка признаков
def test_feature_names(feature_names):
    assert len(feature_names) == 20
    assert len(set(feature_names)) == 20
    assert "LIMIT_BAL" in feature_names
    assert "AGE" in feature_names


# Проверка соответствия scaler и признаков
def test_scaler_compatibility(feature_names):
    scaler = joblib.load(SCALER_PATH)

    assert scaler.n_features_in_ == len(feature_names)
    assert list(scaler.feature_names_in_) == feature_names


# Проверка обработки разных размеров пакета
@pytest.mark.parametrize("batch_size", [1, 32, 128, 512])
def test_batch_inference(session, batch_size):
    input_name = session.get_inputs()[0].name

    data = np.zeros(
        (batch_size, 20),
        dtype=np.float32
    )

    output = session.run(
        None,
        {input_name: data}
    )[0]

    assert output.shape == (batch_size,)
    assert np.isfinite(output).all()


# Проверка контрольного значения ONNX
def test_reference_logit(session):
    input_name = session.get_inputs()[0].name

    data = np.zeros((1, 20), dtype=np.float32)

    output = session.run(
        None,
        {input_name: data}
    )[0]

    assert float(output[0]) == pytest.approx(
        -3.3627954,
        abs=0.00001
    )


# Проверка воспроизводимости прогнозов
def test_prediction_reproducibility(session):
    input_name = session.get_inputs()[0].name

    rng = np.random.default_rng(42)

    data = rng.normal(
        size=(32, 20)
    ).astype(np.float32)

    first_output = session.run(
        None,
        {input_name: data}
    )[0]

    second_output = session.run(
        None,
        {input_name: data}
    )[0]

    np.testing.assert_allclose(
        first_output,
        second_output,
        rtol=1e-6,
        atol=1e-6
    )


# Проверка уменьшения размера модели после квантизации
def test_quantized_model_size():
    original_size = MODEL_PATH.stat().st_size
    quantized_size = QUANTIZED_MODEL_PATH.stat().st_size

    assert quantized_size < original_size


# Проверка работоспособности INT8-модели
def test_quantized_model_inference():
    quantized_session = ort.InferenceSession(
        str(QUANTIZED_MODEL_PATH),
        providers=["CPUExecutionProvider"]
    )

    input_name = quantized_session.get_inputs()[0].name

    data = np.zeros((32, 20), dtype=np.float32)

    output = quantized_session.run(
        None,
        {input_name: data}
    )[0]

    assert output.shape == (32,)
    assert np.isfinite(output).all()