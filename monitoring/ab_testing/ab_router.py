from pathlib import Path
from time import perf_counter_ns

import numpy as np
import onnxruntime as ort

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from scipy.special import expit


ROOT = Path(__file__).resolve().parents[2]

MODEL_PATHS = {
    "A": ROOT / "models/onnx/credit_scoring_model.onnx",
    "B": ROOT / "models/quantized/credit_scoring_model_int8.onnx",
}

MODEL_NAMES = {
    "A": "ONNX_FP32",
    "B": "ONNX_INT8",
}

RANDOM_STATE = 42

SAMPLE_SIZE = 6000

rng = np.random.default_rng(RANDOM_STATE)

assignments = np.array(
    ["A"] * (SAMPLE_SIZE // 2)
    + ["B"] * (SAMPLE_SIZE // 2)
)

rng.shuffle(assignments)


def create_session(path):

    options = ort.SessionOptions()

    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1

    return ort.InferenceSession(
        str(path),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )


sessions = {
    group: create_session(path)
    for group, path in MODEL_PATHS.items()
}

input_names = {
    group: session.get_inputs()[0].name
    for group, session in sessions.items()
}


app = FastAPI(
    title="Credit Scoring A/B Testing",
    version="1.0.0",
    description="Local controlled experiment with standardized inputs",
)


class PredictionRequest(BaseModel):
    request_id: int
    features: list[float]


def assign_group(request_id):

    if not 0 <= request_id < SAMPLE_SIZE:
        raise HTTPException(
            status_code=422,
            detail="Invalid experiment request ID",
        )

    return str(assignments[request_id])


def inference(group, features):

    x = np.asarray(
        features,
        dtype=np.float32,
    ).reshape(1, -1)

    if x.shape[1] != 20:
        raise HTTPException(
            status_code=422,
            detail="Expected 20 standardized features",
        )

    if not np.isfinite(x).all():
        raise HTTPException(
            status_code=422,
            detail="Invalid feature values",
        )

    session = sessions[group]

    start = perf_counter_ns()

    output = session.run(
        None,
        {input_names[group]: x},
    )[0]

    latency_ms = (
        perf_counter_ns() - start
    ) / 1_000_000

    logit = float(
        np.asarray(output).reshape(-1)[0]
    )

    probability = float(expit(logit))

    return probability, latency_ms


@app.get("/health")
def health():

    return {
        "status": "healthy",
        "models_loaded": list(sessions.keys()),
        "allocation": {
            "A": 0.5,
            "B": 0.5,
        },
    }


@app.post("/predict")
def predict(request: PredictionRequest):

    group = assign_group(request.request_id)

    probability, latency = inference(
        group,
        request.features,
    )

    return {
        "request_id": request.request_id,
        "group": group,
        "model": MODEL_NAMES[group],
        "default_probability": probability,
        "prediction": int(probability >= 0.5),
        "inference_latency_ms": latency,
    }
