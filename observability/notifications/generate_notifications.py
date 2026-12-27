from pathlib import Path
import yaml


ROOT = Path(__file__).resolve().parent

receiver = (ROOT / "receiver.py").read_text(
    encoding="utf-8"
)

configmap = {
    "apiVersion": "v1",
    "kind": "ConfigMap",
    "metadata": {
        "name": "grafana-webhook-receiver",
        "namespace": "scoring-observability",
    },
    "data": {
        "receiver.py": receiver,
    },
}

(ROOT / "configmap.yaml").write_text(
    yaml.safe_dump(
        configmap,
        sort_keys=False,
        allow_unicode=True,
    ),
    encoding="utf-8",
)

print("[OK] Receiver ConfigMap generated")

notifications = {
    "apiVersion": 1,

    "contactPoints": [
        {
            "orgId": 1,
            "name": "credit-scoring-webhook",
            "receivers": [
                {
                    "uid": "scoring-local-webhook",
                    "type": "webhook",
                    "disableResolveMessage": False,
                    "settings": {
                        "url": "http://127.0.0.1:9099/alerts",
                        "httpMethod": "POST",
                    },
                }
            ],
        }
    ],

    "policies": [
        {
            "orgId": 1,
            "receiver": "credit-scoring-webhook",
            "group_by": [
                "alertname",
                "severity",
            ],
            "group_wait": "10s",
            "group_interval": "30s",
            "repeat_interval": "4h",
        }
    ],
}

notification_config = {
    "apiVersion": "v1",
    "kind": "ConfigMap",
    "metadata": {
        "name": "grafana-notifications",
        "namespace": "scoring-observability",
    },
    "data": {
        "notifications.yaml": yaml.safe_dump(
            notifications,
            sort_keys=False,
        ),
    },
}

(ROOT / "notifications.yaml").write_text(
    yaml.safe_dump(
        notification_config,
        sort_keys=False,
    ),
    encoding="utf-8",
)

print("[OK] Contact point generated")
print("[OK] Notification policy generated")
