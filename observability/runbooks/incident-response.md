# Runbook реагирования на инциденты

## 1. Назначение

Документ описывает порядок диагностики и устранения
неисправностей системы кредитного скоринга.

Среда выполнения — Kubernetes (Colima).

Используемые инструменты:

- Prometheus — сбор метрик.
- Grafana — визуализация и алертинг.
- Loki — хранение журналов.
- Grafana Alloy — сбор журналов.
- Flux CD — автоматическое развертывание.

## 2. Уровни критичности

| Уровень | Описание | Действия |
|---|---|---|
| Critical | Нарушение работы production | Немедленная диагностика и уведомление ответственного |
| Warning | Деградация производительности или сбой staging | Проверка состояния и устранение причины |

## 3. Первичная диагностика

Зафиксировать время начала инцидента, название правила,
окружение, версию приложения и симптомы неисправности.

```bash
kubectl --context colima get nodes
kubectl --context colima top nodes
kubectl --context colima get pods -A
kubectl --context colima get deployments -A
flux get kustomizations --context colima -n flux-system
```

## 4. Недоступность backend

Правила Backend Staging Unavailable и
Backend Production Unavailable.

Условия срабатывания:

- staging — менее одной доступной цели backend.
- production — менее двух доступных целей backend.
- Продолжительность — 1 минута.

Диагностика:

```bash
NS=credit-scoring-production

kubectl --context colima get pods -n "$NS"

kubectl --context colima describe deployment \
  credit-scoring-backend -n "$NS"

kubectl --context colima logs \
  -l app=credit-scoring-backend \
  -n "$NS" --prefix --tail=100

kubectl --context colima get events \
  -n "$NS" --sort-by=.metadata.creationTimestamp
```

Для staging заменить значение NS на credit-scoring-staging.

Проверить:

1. Состояние контейнеров и количество рестартов.
2. Наличие ошибок ImagePullBackOff и CrashLoopBackOff.
3. Корректность загрузки ONNX-модели.
4. Доступность /health и /metrics.
5. Состояние целей Prometheus.
6. Результат последнего развертывания Flux CD.

Недоступность метрик может быть вызвана неисправностью
сбора данных при работающем приложении.

При ошибке новой версии подготовить отмену проблемного
изменения через Git и дождаться повторного прохождения CI/CD.

## 5. Повышенное время ответа API

Правило High API Latency.

Условие — P95 превышает 500 мс в течение двух минут.

Проверить дашборд 01. Credit Scoring API.

```bash
kubectl --context colima top pods \
  -n credit-scoring-production

kubectl --context colima top nodes
```

Проверить количество запросов, загрузку CPU,
использование памяти и время выполнения предсказаний.

При необходимости изменить количество реплик или
ресурсные ограничения в Kustomize через Git.

Проверить результаты повторного развертывания.

## 6. Высокое потребление оперативной памяти

Правило High Memory Usage.

Условие — использование более 85% от 4 GiB в течение
двух минут. При изменении памяти Colima необходимо
обновить знаменатель в правиле.

```bash
kubectl --context colima top nodes

kubectl --context colima top pods \
  -A --sort-by=memory

kubectl --context colima describe node colima
```

Определить наиболее ресурсоемкие контейнеры.

Проверить наличие OOMKilled, рост потребления памяти,
объем поступающих логов и частоту запросов.

Скорректировать ресурсные ограничения или увеличить
доступную память виртуальной машины после оценки нагрузки.

## 7. Ошибки в журналах приложения

Правила Staging Application Errors и
Production Application Errors.

Условие — обнаружение ошибок в логах за последние
пять минут на протяжении одной минуты.

Открыть Grafana → Explore → Loki.

Запрос LogQL:

```logql
{namespace=~"credit-scoring-.+"}
|~ "(?i)error|exception|traceback|HTTP/1[.]1. 5[0-9]{2}"
```

Определить:

- окружение;
- проблемный контейнер;
- время возникновения ошибки;
- тип исключения;
- связь с последним релизом.

Исключить ложные совпадения и тестовые сообщения.

При подтвержденном дефекте исправить код и выполнить
повторное развертывание через CI/CD.

## 8. Неисправность мониторинга

```bash
kubectl --context colima get pods \
  -n scoring-observability

kubectl --context colima get pvc \
  -n scoring-observability

kubectl --context colima logs \
  deployment/prometheus -n scoring-observability --tail=50

kubectl --context colima logs \
  deployment/loki -n scoring-observability --tail=50

kubectl --context colima logs \
  deployment/alloy -n scoring-observability --tail=50

kubectl --context colima logs \
  deployment/grafana -n scoring-observability --tail=50
```

Проверить доступность источников данных, состояние PVC,
права ServiceAccount и конфигурацию компонентов.

Состояния NoData и Error в Grafana требуют отдельной
проверки работоспособности источников.

## 9. Восстановление предыдущей версии

Определить проблемный коммит.

```bash
git log -10 --oneline
```

Подготовить отмену изменения в отдельной ветке.

```bash
git switch -c fix/incident-rollback
git revert <PROBLEM_COMMIT_SHA>
```

После проверки изменений опубликовать ветку,
создать Pull Request и выполнить слияние в main.

Дождаться успешного выполнения GitHub Actions,
публикации образов в GHCR и синхронизации Flux CD.

Проверить состояние окружений.

```bash
flux get kustomizations --context colima -n flux-system
```

## 10. Завершение инцидента

Критерии восстановления:

- Рабочие поды находятся в состоянии Running и Ready.
- Все четыре Kustomization Flux CD имеют статус Ready.
- Все пять штатных целей Prometheus доступны.
- Backend возвращает healthy и loaded.
- Проверки релиза завершены успешно.
- Ошибки в журналах отсутствуют после устранения причины.
- Правила Grafana вернулись в состояние Normal.

Зафиксировать время восстановления, длительность
инцидента, первопричину и выполненные действия.

## 11. Журнал инцидентов

| Дата | Окружение | Инцидент | Причина | Решение | Время восстановления |
|---|---|---|---|---|---|
