import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
PAY_KEYS = ["PAY_0", "PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"]
DEMO = {"LIMIT_BAL": 200000, "AGE": 35}
for i, key in enumerate(PAY_KEYS, 1):
    DEMO[key] = 0
    DEMO[f"BILL_AMT{i}"] = 55000 - 5000 * i
    DEMO[f"PAY_AMT{i}"] = 5000


def load_demo():
    st.session_state.update(DEMO)


def predict(features):
    response = requests.post(
        f"{API_URL}/predict", json={"features": features}, timeout=10
    )
    response.raise_for_status()
    data = response.json()
    probability = float(data["default_probability"])
    level = data["risk_level"]
    label = data["prediction"]
    if not 0 <= probability <= 1 or label not in (0, 1) or level not in ("low", "medium", "high"):
        raise ValueError("Unexpected response")
    return probability, label, level


st.set_page_config(page_title="Кредитный скоринг", layout="wide")
st.title("Кредитный скоринг")
st.caption("Оценка вероятности дефолта в следующем месяце • Учебная модель UCI")
if "LIMIT_BAL" not in st.session_state:
    load_demo()

st.button("Восстановить демонстрационный пример", on_click=load_demo)
left, right = st.columns(2)
left.number_input("Кредитный лимит", min_value=1, step=1000, key="LIMIT_BAL")
right.number_input("Возраст, лет", min_value=18, max_value=120, step=1, key="AGE")

st.subheader("История за шесть месяцев")
st.caption("Сверху вниз от последнего месяца к самому раннему. Все суммы в тайваньских долларах.")
st.caption("Статус платежа вводится кодом из набора UCI. Для демонстрационного примера оставь 0.")
for i, key in enumerate(PAY_KEYS, 1):
    a, b, c = st.columns(3)
    month = "Последний месяц" if i == 1 else f"Месяц № {i}"
    a.number_input(f"{month} · статус платежа", min_value=-2, max_value=8, step=1, key=key)
    b.number_input(f"Сумма по счёту № {i}", step=1000, key=f"BILL_AMT{i}")
    c.number_input(f"Размер платежа № {i}", min_value=0, step=500, key=f"PAY_AMT{i}")
if st.button("Рассчитать вероятность дефолта", type="primary", use_container_width=True):
    features = {key: st.session_state[key] for key in DEMO}
    try:
        with st.spinner("Получаем прогноз…"):
            probability, label, level = predict(features)
    except requests.Timeout:
        st.error("Сервер не ответил за отведённое время. Повтори запрос.")
    except requests.HTTPError as error:
        st.error(f"Ошибка API (HTTP {error.response.status_code}). Проверь данные и журнал Backend.")
    except requests.ConnectionError:
        st.error("Нет соединения с API. Проверь, запущен ли контейнер Backend и верно ли задан API_URL.")
    except (ValueError, KeyError, TypeError, requests.RequestException):
        st.error("Не удалось прочитать ответ API. Проверь формат ответа /predict.")
    else:
        st.subheader("Результат расчёта")
        a, b = st.columns(2)
        a.metric("Вероятность дефолта", f"{probability:.2%}".replace(".", ","))
        b.metric("Прогноз модели", "1 — дефолт" if label else "0 — без дефолта")
        st.progress(probability)
        if level == "low":
            st.success("Низкий риск")
        elif level == "medium":
            st.warning("Средний риск")
        else:
            st.error("Высокий риск")
        st.caption("Уровни риска заданы в API для демонстрации. Порог классификации — 50%.")
        with st.expander("Ответ API"):
            st.json(dict(default_probability=probability, prediction=label, risk_level=level))