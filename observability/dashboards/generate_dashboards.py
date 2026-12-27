import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parent

PROMETHEUS = {
    "type": "prometheus",
    "uid": "scoring-prometheus",
}

LOKI = {
    "type": "loki",
    "uid": "scoring-loki",
}


def create_dashboard(uid, title, description, panels):

    dashboard = {
        "uid": uid,
        "title": title,
        "description": description,
        "tags": ["mlops", "credit-scoring", "kubernetes"],
        "timezone": "browser",
        "schemaVersion": 39,
        "version": 1,
        "refresh": "30s",
        "editable": False,
        "time": {
            "from": "now-30m",
            "to": "now",
        },
        "panels": [],
    }

    for index, item in enumerate(panels):

        name, query, unit, legend, source = item

        is_logs = unit == "logs"

        datasource = LOKI if source == "loki" else PROMETHEUS

        panel = {
            "id": index + 1,
            "title": name,
            "type": "logs" if is_logs else "timeseries",
            "datasource": datasource,
            "gridPos": {
                "x": 0 if is_logs else (index % 2) * 12,
                "y": (index // 2) * 9,
                "w": 24 if is_logs else 12,
                "h": 15 if is_logs else 9,
            },
            "targets": [
                {
                    "refId": "A",
                    "expr": query,
                    "datasource": datasource,
                    "legendFormat": legend,
                    "queryType": "range",
                    "range": True,
                    "instant": False,
                }
            ],
        }

        if is_logs:

            panel["options"] = {
                "showTime": True,
                "showLabels": True,
                "wrapLogMessage": True,
                "enableLogDetails": True,
                "sortOrder": "Descending",
            }

        else:

            panel["fieldConfig"] = {
                "defaults": {
                    "unit": unit,
                    "color": {
                        "mode": "palette-classic",
                    },
                    "custom": {
                        "drawStyle": "line",
                        "lineWidth": 2,
                        "fillOpacity": 12,
                        "showPoints": "never",
                    },
                },
                "overrides": [],
            }

            panel["options"] = {
                "tooltip": {
                    "mode": "multi",
                    "sort": "desc",
                },
                "legend": {
                    "displayMode": "table",
                    "placement": "bottom",
                    "calcs": ["mean", "max", "lastNotNull"],
                },
            }

        dashboard["panels"].append(panel)

    path = ROOT / f"{uid}.json"

    path.write_text(
        json.dumps(dashboard, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"[OK] {path.name}: {len(panels)} panels")


create_dashboard(
    "scoring-api",
    "01. Credit Scoring API",
    "FastAPI availability, traffic, latency and predictions",
    [
        (
            "Backend availability",
            'up{job="credit-scoring-backend"}',
            "short",
            "{{namespace}} / {{pod}}",
            "prometheus",
        ),
        (
            "HTTP requests per second",
            'sum by(namespace) (rate(scoring_requests_total[2m]))',
            "reqps",
            "{{namespace}}",
            "prometheus",
        ),
        (
            "Predictions in 5 minutes",
            'sum by(namespace) (increase(scoring_requests_total{endpoint="/predict"}[5m]))',
            "short",
            "{{namespace}}",
            "prometheus",
        ),
        (
            "Average response time",
            'sum by(namespace,endpoint) (rate(scoring_duration_seconds_sum[2m])) / sum by(namespace,endpoint) (rate(scoring_duration_seconds_count[2m]))',
            "s",
            "{{namespace}} / {{endpoint}}",
            "prometheus",
        ),
        (
            "P95 response time",
            'histogram_quantile(0.95, sum by(le,namespace,endpoint) (rate(scoring_duration_seconds_bucket[5m])))',
            "s",
            "{{namespace}} / {{endpoint}}",
            "prometheus",
        ),
        (
            "HTTP 5xx errors in 5 minutes",
            'sum by(namespace) (increase(scoring_requests_total{code=~"5.."}[5m])) or on(namespace) (0 * sum by(namespace) (up{job="credit-scoring-backend"}))',
            "short",
            "{{namespace}}",
            "prometheus",
        ),
    ],
)


create_dashboard(
    "scoring-infrastructure",
    "02. Kubernetes Infrastructure",
    "Colima Kubernetes infrastructure and resource consumption",
    [
        (
            "Node CPU usage, cores",
            "rate(node_cpu_usage_seconds_total[2m])",
            "short",
            "{{node}}",
            "prometheus",
        ),
        (
            "Node memory usage",
            "node_memory_working_set_bytes",
            "bytes",
            "{{node}}",
            "prometheus",
        ),
        (
            "CPU usage by application pod",
            'rate(pod_cpu_usage_seconds_total{namespace=~"credit-scoring-.+"}[2m])',
            "short",
            "{{pod}}",
            "prometheus",
        ),
        (
            "Memory usage by application pod",
            'pod_memory_working_set_bytes{namespace=~"credit-scoring-.+"}',
            "bytes",
            "{{pod}}",
            "prometheus",
        ),
        (
            "Monitoring stack memory",
            'pod_memory_working_set_bytes{namespace="scoring-observability"}',
            "bytes",
            "{{pod}}",
            "prometheus",
        ),
        (
            "Available Prometheus targets",
            "sum by(job) (up)",
            "short",
            "{{job}}",
            "prometheus",
        ),
    ],
)


create_dashboard(
    "scoring-logs",
    "03. Application Logs",
    "Centralized application logs collected by Grafana Alloy",
    [
        (
            "Log entries per minute",
            'sum by(namespace) (count_over_time({namespace=~"credit-scoring-.+"}[1m]))',
            "short",
            "{{namespace}}",
            "loki",
        ),
        (
            "Errors and exceptions in 5 minutes",
            'sum by(namespace) (count_over_time({namespace=~"credit-scoring-.+"} |~ "(?i)error|exception|traceback|HTTP/1[.]1. 5[0-9]{2}" [5m]))',
            "short",
            "{{namespace}}",
            "loki",
        ),
        (
            "Application log stream",
            '{namespace=~"credit-scoring-.+"}',
            "logs",
            "",
            "loki",
        ),
    ],
)


configmap = {
    "apiVersion": "v1",
    "kind": "ConfigMap",
    "metadata": {
        "name": "grafana-dashboards",
        "namespace": "scoring-observability",
    },
    "data": {},
}

for path in sorted(ROOT.glob("scoring-*.json")):

    content = path.read_text(encoding="utf-8")

    json.loads(content)

    configmap["data"][path.name] = content

assert len(configmap["data"]) == 3

output = ROOT / "configmap.yaml"

output.write_text(
    yaml.safe_dump(
        configmap,
        sort_keys=False,
        allow_unicode=True,
    ),
    encoding="utf-8",
)

print("[OK] Dashboard ConfigMap generated")
print("Total dashboards: 3")
print("Total panels: 15")
