
import json
import os
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import onnxruntime as ort
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


# Пути к артефактам модели
BASE_DIR = Path(__file__).resolve().parents[2]

MODEL_PATH = Path(
    os.getenv(
        "MODEL_PATH",
        BASE_DIR / "models/onnx/credit_scoring_model.onnx"
    )
)

SCALER_PATH = Path(
    os.getenv(
        "SCALER_PATH",
        BASE_DIR / "data/processed/scaler.joblib"
    )
)

FEATURES_PATH = Path(
    os.getenv(
        "FEATURES_PATH",
        BASE_DIR / "data/processed/feature_names.json"
    )
)

# Загрузка модели и предобработки
if not MODEL_PATH.exists():
    raise FileNotFoundError(f"ONNX model not found: {MODEL_PATH}")

if not SCALER_PATH.exists():
    raise FileNotFoundError(f"Scaler not found: {SCALER_PATH}")

if not FEATURES_PATH.exists():
    raise FileNotFoundError(f"Feature names not found: {FEATURES_PATH}")

session = ort.InferenceSession(
    str(MODEL_PATH),
    providers=["CPUExecutionProvider"]
)

scaler = joblib.load(SCALER_PATH)

with open(FEATURES_PATH, "r", encoding="utf-8") as file:
    feature_names = json.load(file)

input_name = session.get_inputs()[0].name

app = FastAPI(
    title="Credit Scoring API",
    description="Credit default prediction using an ONNX model",
    version="1.0.0"
)

from backend.app.telemetry import install_metrics

install_metrics(app)


class PredictionRequest(BaseModel):
    features: dict[str, float]


class PredictionResponse(BaseModel):
    default_probability: float
    prediction: int
    risk_level: str


@app.get("/")
def root():
    return {
        "service": "Credit Scoring API",
        "status": "running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "model": "loaded"
    }


@app.post("/predict", response_model=PredictionResponse)
def predict(request: PredictionRequest):
    try:
        # Проверяем наличие всех признаков
        missing_features = [
            name for name in feature_names
            if name not in request.features
        ]

        if missing_features:
            raise HTTPException(
                status_code=400,
                detail=f"Missing features: {missing_features}"
            )
            
                # Проверяем наличие лишних признаков
        extra_features = [
            name for name in request.features
            if name not in feature_names
        ]

        if extra_features:
            raise HTTPException(
                status_code=400,
                detail=f"Unexpected features: {extra_features}"
            )

        # Проверяем корректность числовых значений
        if not all(
            np.isfinite(value)
            for value in request.features.values()
        ):
            raise HTTPException(
                status_code=400,
                detail="All feature values must be finite numbers"
            )

        # Проверяем кредитный лимит
        if request.features["LIMIT_BAL"] <= 0:
            raise HTTPException(
                status_code=400,
                detail="LIMIT_BAL must be positive"
            )

        # Проверяем возраст
        if not 18 <= request.features["AGE"] <= 120:
            raise HTTPException(
                status_code=400,
                detail="AGE must be between 18 and 120"
            )

        # Формируем DataFrame в порядке обучения модели
        input_data = pd.DataFrame(
            [request.features],
            columns=feature_names,
            dtype=np.float32
        )

        # Применяем сохранённый scaler
        scaled_data = scaler.transform(input_data).astype(np.float32)

        # Получаем прогноз модели
        logits = session.run(
            None,
            {input_name: scaled_data}
        )[0]

        # Преобразуем результат ONNX в скаляр
        logit = float(np.asarray(logits).reshape(-1)[0])

        # Преобразуем logit в вероятность
        probability = float(
            1.0 / (1.0 + np.exp(-logit))
        )

        prediction = int(probability >= 0.5)

        if probability < 0.3:
            risk_level = "low"
        elif probability < 0.6:
            risk_level = "medium"
        else:
            risk_level = "high"

        return PredictionResponse(
            default_probability=probability,
            prediction=prediction,
            risk_level=risk_level
        )

    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )
