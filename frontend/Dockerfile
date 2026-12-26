# Этап 1. Установка зависимостей
FROM python:3.12-slim-bookworm AS builder

WORKDIR /build

# Создание виртуального окружения
RUN python -m venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"

# Установка зависимостей Frontend
COPY frontend/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt


# Этап 2. Создание рабочего образа
FROM python:3.12-slim-bookworm AS runtime

WORKDIR /app

# Настройки Python и Streamlit
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    API_URL=http://backend:8000

# Копирование установленных зависимостей
COPY --from=builder /opt/venv /opt/venv

# Создание непривилегированного пользователя
RUN useradd --create-home --uid 10001 appuser

# Копирование исходного кода
COPY frontend/app /app/frontend/app

# Запуск от непривилегированного пользователя
USER appuser

# Порт веб-интерфейса
EXPOSE 8501

# Проверка работоспособности Frontend
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3)"]

# Запуск Streamlit
CMD ["streamlit", "run", "frontend/app/main.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]