import base64
import http.client
import json
import subprocess
import time

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

REPORT = (
    ROOT / "reports" / "observability"
    / "observability_validation.json"
)

KUBECTL = [
    "kubectl",
    "--context", "colima",
    "-n", "scoring-observability",
]

PORT = 13002

report = {
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "datasources": [],
    "dashboards": [],
    "alert_rules": [],
    "evaluation": [],
}


def kubectl(*args):
    return subprocess.check_output(
        KUBECTL + list(args),
        text=True,
    )


secret = json.loads(
    kubectl("get", "secret", "grafana-admin", "-o", "json")
)

password = base64.b64decode(
    secret["data"]["password"]
).decode()

token = base64.b64encode(
    f"admin:{password}".encode()
).decode()


def get_api(path):

    connection = http.client.HTTPConnection(
        "127.0.0.1",
        PORT,
        timeout=15,
    )

    connection.request(
        "GET",
        path,
        headers={
            "Authorization": "Basic " + token,
        },
    )

    response = connection.getresponse()
    content = response.read()
    connection.close()

    if response.status != 200:
        raise RuntimeError(
            f"{path}: HTTP {response.status}"
        )

    return json.loads(content)


forward = subprocess.Popen(
    KUBECTL + [
        "port-forward",
        "service/grafana",
        f"{PORT}:3000",
    ],
    stdout=subprocess.DEVNULL,
)

try:

    time.sleep(3)

    if forward.poll() is not None:
        raise RuntimeError("Port forwarding failed")

    print("========== GRAFANA ==========")

    health = get_api("/api/health")

    print("Version:", health.get("version"))
    print("Database:", health.get("database"))

    report["grafana_version"] = health.get("version")
    report["database"] = health.get("database")

    print("\n========== DATASOURCES ==========")

    datasources = get_api("/api/datasources")

    for item in datasources:

        uid = item["uid"]

        if uid not in ("scoring-prometheus", "scoring-loki"):
            continue

        try:
            result = get_api(
                f"/api/datasources/uid/{uid}/health"
            )

            status = result.get("status", "UNKNOWN")

        except RuntimeError as error:
            status = str(error)

        print(item["name"], "|", status)

        report["datasources"].append({
            "name": item["name"],
            "type": item["type"],
            "status": status,
        })

    print("\n========== DASHBOARDS ==========")

    dashboards = get_api("/api/search?type=dash-db")

    total_panels = 0

    for item in dashboards:

        uid = item["uid"]

        if uid not in (
            "scoring-api",
            "scoring-infrastructure",
            "scoring-logs",
        ):
            continue

        dashboard = get_api(
            f"/api/dashboards/uid/{uid}"
        )["dashboard"]

        count = len(dashboard.get("panels", []))

        total_panels += count

        print(
            dashboard["title"],
            "| Panels:",
            count,
        )

        report["dashboards"].append({
            "title": dashboard["title"],
            "uid": uid,
            "panels": count,
        })

    report["total_panels"] = total_panels

    print("\n========== ALERT RULES ==========")

    rules = get_api(
        "/api/v1/provisioning/alert-rules"
    )

    for rule in rules:

        if rule.get("labels", {}).get("project") != "credit-scoring":
            continue

        source = rule["data"][0]["datasourceUid"]

        severity = rule.get("labels", {}).get(
            "severity", "unknown"
        )

        print(
            rule["title"],
            "|", source,
            "|", severity,
        )

        report["alert_rules"].append({
            "uid": rule["uid"],
            "title": rule["title"],
            "source": source,
            "severity": severity,
            "paused": rule.get("isPaused", False),
        })

    print("\n========== ALERT EVALUATION ==========")

    try:

        response = get_api(
            "/api/prometheus/grafana/api/v1/rules"
        )

        groups = response.get("data", {}).get(
            "groups", []
        )

        for group in groups:

            if group.get("name") != "credit-scoring-alerts":
                continue

            for rule in group.get("rules", []):

                name = rule.get("name")
                state = rule.get("state")
                health = rule.get("health")
                error = rule.get("lastError", "")

                print(
                    name,
                    "| State:", state,
                    "| Health:", health,
                )

                if error:
                    print("Error:", error[:300])

                report["evaluation"].append({
                    "name": name,
                    "state": state,
                    "health": health,
                    "error": error,
                })

    except RuntimeError as error:
        print("Evaluation API:", error)

    print("\n========== SUMMARY ==========")

    checks = {
        "grafana_database": report["database"] == "ok",

        "datasources": (
            len(report["datasources"]) == 2
            and all(
                str(item["status"]).upper() == "OK"
                for item in report["datasources"]
            )
        ),

        "dashboards": len(report["dashboards"]) == 3,

        "panels": total_panels == 15,

        "alert_rules": (
            len(report["alert_rules"]) == 6
            and not any(
                item["paused"]
                for item in report["alert_rules"]
            )
        ),

        "alert_evaluation": (
            len(report["evaluation"]) == 6
            and all(
                str(item["health"]).lower() == "ok"
                and not item["error"]
                for item in report["evaluation"]
            )
        ),
    }

    for name, result in checks.items():
        print(
            f"[{'OK' if result else 'CHECK'}] {name}"
        )

    report["checks"] = checks

    report["passed_checks"] = sum(checks.values())
    report["total_checks"] = len(checks)

    report["status"] = (
        "SUCCESS" if all(checks.values())
        else "REVIEW_REQUIRED"
    )

    print("Datasources:", len(report["datasources"]))
    print("Dashboards:", len(report["dashboards"]))
    print("Panels:", total_panels)
    print("Alert rules:", len(report["alert_rules"]))
    print("Evaluated rules:", len(report["evaluation"]))
    print("Status:", report["status"])

    REPORT.parent.mkdir(parents=True, exist_ok=True)

    REPORT.write_text(
        json.dumps(
            report,
            indent=4,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )

    print("\nReport:", REPORT)

finally:

    forward.terminate()
    forward.wait()
