from pathlib import Path
import yaml


ROOT = Path(__file__).resolve().parent

rules = []


def add_rule(
    uid,
    title,
    query,
    threshold,
    severity,
    description,
    source="prometheus",
    duration="1m",
):

    datasource = {
        "type": source,
        "uid": f"scoring-{source}",
    }

    rule = {
        "uid": uid,
        "title": title,
        "condition": "B",

        "data": [
            {
                "refId": "A",
                "queryType": (
                    "instant" if source == "loki" else ""
                ),
                "relativeTimeRange": {
                    "from": 600,
                    "to": 0,
                },
                "datasourceUid": datasource["uid"],
                "model": {
                    "datasource": datasource,
                    "expr": query,
                    "instant": True,
                    "range": False,
                    "queryType": "instant",
                    "intervalMs": 15000,
                    "maxDataPoints": 43200,
                    "refId": "A",
                },
            },
            {
                "refId": "B",
                "relativeTimeRange": {
                    "from": 0,
                    "to": 0,
                },
                "datasourceUid": "__expr__",
                "model": {
                    "type": "classic_conditions",
                    "refId": "B",
                    "datasource": {
                        "type": "__expr__",
                        "uid": "__expr__",
                    },
                    "conditions": [
                        {
                            "type": "query",
                            "evaluator": {
                                "type": "gt",
                                "params": [threshold],
                            },
                            "operator": {
                                "type": "and",
                            },
                            "query": {
                                "params": ["A"],
                            },
                            "reducer": {
                                "type": "last",
                                "params": [],
                            },
                        }
                    ],
                    "intervalMs": 1000,
                    "maxDataPoints": 43200,
                },
            },
        ],

        "noDataState": "NoData",
        "execErrState": "Error",
        "for": duration,

        "annotations": {
            "summary": description,
            "description": (
                "See observability/runbooks/incident-response.md"
            ),
        },

        "labels": {
            "severity": severity,
            "project": "credit-scoring",
        },

        "isPaused": False,
    }

    rules.append(rule)

    print(f"[OK] {title}")


add_rule(
    "sc-backend-staging",
    "Backend Staging Unavailable",
    '1 - (sum(up{job="credit-scoring-backend",namespace="credit-scoring-staging"}) or vector(0))',
    0,
    "warning",
    "Staging backend is unavailable",
)


add_rule(
    "sc-backend-production",
    "Backend Production Unavailable",
    '2 - (sum(up{job="credit-scoring-backend",namespace="credit-scoring-production"}) or vector(0))',
    0,
    "critical",
    "Production has fewer than two available backend replicas",
)


add_rule(
    "sc-high-api-latency",
    "High API Latency",
    'max(histogram_quantile(0.95, sum by(le,namespace,endpoint) (rate(scoring_duration_seconds_bucket{endpoint=~"/predict|/health"}[5m]))))',
    0.5,
    "warning",
    "API P95 response time exceeds 500 milliseconds",
    duration="2m",
)


add_rule(
    "sc-high-memory",
    "High Memory Usage",
    "max(node_memory_working_set_bytes) / 4294967296 * 100",
    85,
    "warning",
    "Colima memory usage exceeds 85 percent of 4 GiB",
    duration="2m",
)


for env in ["staging", "production"]:

    query = (
        'sum(count_over_time('
        '{namespace="credit-scoring-' + env + '"}'
        ' |~ "(?i)error|exception|traceback|HTTP/1[.]1. 5[0-9]{2}"'
        ' [5m])) or vector(0)'
    )

    add_rule(
        f"sc-log-errors-{env}",
        f"{env.title()} Application Errors",
        query,
        0,
        "critical" if env == "production" else "warning",
        f"Application errors detected in {env} logs",
        source="loki",
    )


configuration = {
    "apiVersion": 1,
    "groups": [
        {
            "orgId": 1,
            "name": "credit-scoring-alerts",
            "folder": "Credit Scoring",
            "interval": "30s",
            "rules": rules,
        }
    ],
}


configmap = {
    "apiVersion": "v1",
    "kind": "ConfigMap",
    "metadata": {
        "name": "grafana-alert-rules",
        "namespace": "scoring-observability",
    },
    "data": {
        "alerts.yaml": yaml.safe_dump(
            configuration,
            sort_keys=False,
            allow_unicode=True,
        ),
    },
}


output = ROOT / "configmap.yaml"

output.write_text(
    yaml.safe_dump(
        configmap,
        sort_keys=False,
        allow_unicode=True,
    ),
    encoding="utf-8",
)

assert len(rules) == 6
assert len({r["uid"] for r in rules}) == 6

print("\n========== ALERT SUMMARY ==========")
print("Total rules:", len(rules))
print("Prometheus rules: 4")
print("Loki rules: 2")
print("Configuration generated successfully")
