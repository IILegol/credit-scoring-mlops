import os
import re
from pathlib import Path

import yaml


ROOT_DIR = Path(__file__).resolve().parents[2]

MONITOR_SCRIPT = ROOT_DIR / "scripts" / "ci_cd" / "monitor.py"

OUTPUT_DIR = ROOT_DIR / "kubernetes" / "monitoring"

ENVIRONMENTS = ["staging", "production"]


def generate_monitoring(environment, sha, script):

    namespace = f"credit-scoring-{environment}"

    version = f"sha-{sha}"

    job_name = f"scoring-monitor-{sha[:12]}"

    config_name = f"monitor-script-{sha[:12]}"

    directory = OUTPUT_DIR / environment

    directory.mkdir(parents=True, exist_ok=True)

    labels = {
        "app": "credit-scoring-monitor",
        "environment": environment,
        "app.kubernetes.io/part-of": "credit-scoring-mlops",
        "app.kubernetes.io/version": version
    }

    configmap = {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {
            "name": config_name,
            "namespace": namespace,
            "labels": labels.copy()
        },
        "data": {
            "monitor.py": script
        }
    }

    job = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {
            "name": job_name,
            "namespace": namespace,
            "labels": labels.copy()
        },
        "spec": {
            "backoffLimit": 2,
            "activeDeadlineSeconds": 180,
            "template": {
                "metadata": {
                    "labels": labels.copy()
                },
                "spec": {
                    "restartPolicy": "Never",
                    "automountServiceAccountToken": False,
                    "containers": [
                        {
                            "name": "monitor",
                            "image": (
                                "ghcr.io/iilegol/"
                                f"credit-scoring-backend:{version}"
                            ),
                            "imagePullPolicy": "IfNotPresent",
                            "command": [
                                "python",
                                "/monitor/monitor.py"
                            ],
                            "env": [
                                {
                                    "name": "ENVIRONMENT",
                                    "value": environment
                                },
                                {
                                    "name": "RELEASE_SHA",
                                    "value": sha
                                },
                                {
                                    "name": "BACKEND_HOST",
                                    "value": "backend-service"
                                },
                                {
                                    "name": "FRONTEND_HOST",
                                    "value": "frontend-service"
                                }
                            ],
                            "volumeMounts": [
                                {
                                    "name": "monitor-script",
                                    "mountPath": "/monitor",
                                    "readOnly": True
                                }
                            ],
                            "resources": {
                                "requests": {
                                    "cpu": "10m",
                                    "memory": "32Mi"
                                },
                                "limits": {
                                    "cpu": "200m",
                                    "memory": "128Mi"
                                }
                            },
                            "securityContext": {
                                "runAsNonRoot": True,
                                "runAsUser": 10001,
                                "allowPrivilegeEscalation": False,
                                "capabilities": {
                                    "drop": ["ALL"]
                                }
                            }
                        }
                    ],
                    "volumes": [
                        {
                            "name": "monitor-script",
                            "configMap": {
                                "name": config_name
                            }
                        }
                    ]
                }
            }
        }
    }

    kustomization = {
        "apiVersion": "kustomize.config.k8s.io/v1beta1",
        "kind": "Kustomization",
        "namespace": namespace,
        "resources": [
            "configmap.yaml",
            "job.yaml"
        ]
    }

    files = {
        "configmap.yaml": configmap,
        "job.yaml": job,
        "kustomization.yaml": kustomization
    }

    for filename, content in files.items():

        path = directory / filename

        with open(path, "w", encoding="utf-8") as file:
            yaml.safe_dump(
                content,
                file,
                sort_keys=False,
                allow_unicode=True
            )

        print(f"[OK] {path.relative_to(ROOT_DIR)}")


def main():

    sha = os.environ.get("GITHUB_SHA", "")

    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Invalid or missing GITHUB_SHA")

    script = MONITOR_SCRIPT.read_text(encoding="utf-8")

    if not script.strip():
        raise ValueError("Monitoring script is empty")

    print("========== MONITORING GENERATION ==========")
    print(f"Release: {sha}")

    for environment in ENVIRONMENTS:
        print(f"\nEnvironment: {environment}")

        generate_monitoring(
            environment,
            sha,
            script
        )

    print("\nMonitoring manifests generated successfully!")


if __name__ == "__main__":
    main()