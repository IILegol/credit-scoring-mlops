# Мониторинг и наблюдаемость

## Архитектура

Для мониторинга системы кредитного скоринга используется
отдельное пространство имен Kubernetes scoring-observability.

| Компонент | Назначение |
|---|---|
| Prometheus | Сбор метрик приложения и инфраструктуры |
| Grafana | Визуализация и управление алертами |
| Loki | Централизованное хранение логов |
| Grafana Alloy | Сбор логов Kubernetes |
| Webhook Receiver | Получение уведомлений об инцидентах |

## Метрики приложения

Метрики FastAPI доступны через endpoint /metrics.

- scoring_requests_total — количество HTTP-запросов.
- scoring_duration_seconds_count — количество измерений.
- scoring_duration_seconds_sum — суммарное время обработки.
- scoring_duration_seconds_bucket — распределение задержек.

Интервал сбора метрик составляет 15 секунд.

## Метрики инфраструктуры

- node_cpu_usage_seconds_total
- node_memory_working_set_bytes
- pod_cpu_usage_seconds_total
- pod_memory_working_set_bytes
- up

## Дашборды Grafana

| Дашборд | Количество панелей |
|---|---:|
| Credit Scoring API | 6 |
| Kubernetes Infrastructure | 6 |
| Application Logs | 3 |

Всего реализовано 15 панелей визуализации.

## Централизованное логирование

Grafana Alloy собирает журналы контейнеров из окружений
staging и production через Kubernetes API.

Логи передаются в Loki и доступны для анализа в Grafana.

Период хранения логов — 24 часа.

## Алертинг

| Правило | Источник | Уровень |
|---|---|---|
| Backend Staging Unavailable | Prometheus | Warning |
| Backend Production Unavailable | Prometheus | Critical |
| High API Latency | Prometheus | Warning |
| High Memory Usage | Prometheus | Warning |
| Staging Application Errors | Loki | Warning |
| Production Application Errors | Loki | Critical |

Интервал вычисления правил составляет 30 секунд.

Уведомления о срабатывании и восстановлении отправляются
в локальный Webhook Receiver внутри пода Grafana.

Внешние каналы уведомлений не используются.

## Хранение данных

| Компонент | Размер PVC |
|---|---:|
| Prometheus | 1 GiB |
| Grafana | 1 GiB |
| Loki | 2 GiB |

Используется StorageClass local-path.

## Развертывание

Необходимы работающий Kubernetes-кластер Colima,
kubectl и предварительно развернутые окружения
credit-scoring-staging и credit-scoring-production.

Команды выполняются из корня репозитория.

```bash
kubectl --context colima apply -f observability/namespace.yaml

if [ -z "$(kubectl --context colima get secret grafana-admin \
  -n scoring-observability --ignore-not-found -o name)" ]; then

  python -c 'import secrets; print("password=" + secrets.token_hex(24))' |
    kubectl --context colima create secret generic grafana-admin \
      -n scoring-observability \
      --from-env-file=/dev/stdin
fi

kubectl --context colima apply -f observability/prometheus/
kubectl --context colima apply -f observability/loki/
kubectl --context colima apply -f observability/alloy/

kubectl --context colima apply \
  -f observability/dashboards/configmap.yaml \
  -f observability/alerts/configmap.yaml \
  -f observability/notifications/configmap.yaml \
  -f observability/notifications/notifications.yaml

kubectl --context colima apply -f observability/grafana/
```

## Доступ к Grafana

```bash
kubectl --context colima port-forward \
  -n scoring-observability service/grafana 3000:3000
```

Адрес — http://localhost:3000

Имя пользователя — admin.

Пароль хранится в Kubernetes Secret grafana-admin.

## Проверка работоспособности

```bash
python observability/validate_observability.py
```

Просмотр уведомлений:

```bash
kubectl --context colima logs \
  deployment/grafana \
  -n scoring-observability \
  -c alert-receiver
```

## Результаты проверки

В ходе тестирования системы получены следующие результаты:

- Доступны 5 из 5 целей Prometheus.
- Подключены оба источника данных Grafana.
- Созданы три дашборда.
- Все шесть правил успешно вычисляются.
- Выполнены шесть автоматических проверок.
- Получены уведомления firing и resolved.

Для проверки алертинга в staging был создан временный
под, сформировавший тестовую запись об ошибке.

Система обнаружила ошибку и отправила уведомление.
После выхода записи из пятиминутного окна анализа
алерт вернулся в нормальное состояние.

Продолжительность эксперимента составила 6 минут 11 секунд.

## Отчеты

- [Проверка мониторинга](../reports/observability/observability_validation.json)
- [Эксперимент с алертингом](../reports/observability/alert_test.json)

## Реагирование на инциденты

[Runbook](runbooks/incident-response.md)
