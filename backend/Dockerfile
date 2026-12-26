# Этап 1. Установка зависимостей
FROM python:3.12-slim-bookworm AS builder

WORKDIR /build

# Создание виртуального окружения
RUN python -m venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"

# Установка зависимостей приложения
COPY backend/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt


# Этап 2. Создание рабочего образа
FROM python:3.12-slim-bookworm AS runtime

WORKDIR /app

# Настройки Python
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Системная библиотека для вычислений
RUN apt-get update && \
    apt-get install -y --no-install-recommends libgomp1 && \
    rm -rf /var/lib/apt/lists/*

# Копирование установленных зависимостей
COPY --from=builder /opt/venv /opt/venv

# Создание пользователя без привилегий root
RUN useradd --create-home --uid 10001 appuser

# Копирование исходного кода API
COPY backend/app /app/backend/app

# Копирование ONNX-модели
COPY models/onnx/credit_scoring_model.onnx /app/models/onnx/

# Копирование артефактов предобработки
COPY data/processed/scaler.joblib /app/data/processed/
COPY data/processed/feature_names.json /app/data/processed/

# Запуск от непривилегированного пользователя
USER appuser

# Порт приложения
EXPOSE 8000

# Проверка работоспособности API
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"]

# Запуск сервера
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]