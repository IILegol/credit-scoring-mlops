# Этап 1. Установка DVC
FROM python:3.12-slim-bookworm AS builder

WORKDIR /build

RUN python -m venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt


# Этап 2. Создание рабочего образа
FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    DVC_NO_ANALYTICS=1

# Установка Git для работы с DVC
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    git \
    ca-certificates && \
    rm -rf /var/lib/apt/lists/*

# Копирование зависимостей
COPY --from=builder /opt/venv /opt/venv

# Создание непривилегированного пользователя
RUN useradd --create-home --uid 10001 dvcuser && \
    mkdir -p /workspace && \
    chown dvcuser:dvcuser /workspace

WORKDIR /workspace

USER dvcuser

# Проверка версии DVC при запуске
CMD ["dvc", "--version"]