import json
from pathlib import Path
from collections import Counter


BASE_DIR = Path(__file__).resolve().parents[2]

REPORTS_DIR = BASE_DIR / "reports/security"

IMAGES = ["backend", "frontend", "dvc"]

all_vulnerabilities = set()
summary = {}


for image in IMAGES:

    report_path = REPORTS_DIR / f"{image}_before.json"

    with open(report_path, encoding="utf-8") as file:
        report = json.load(file)

    severity_count = Counter()
    package_count = Counter()
    source_count = Counter()

    unique_vulnerabilities = set()

    fixable = 0
    without_fix = 0

    print(f"\n========== {image.upper()} ==========")

    for result in report.get("Results", []):

        source = result.get("Type", "unknown")

        vulnerabilities = result.get("Vulnerabilities") or []

        for vulnerability in vulnerabilities:

            severity = vulnerability.get(
                "Severity", "UNKNOWN"
            )

            vulnerability_id = vulnerability["VulnerabilityID"]

            package = vulnerability.get(
                "PkgName", "unknown"
            )

            installed = vulnerability.get(
                "InstalledVersion", "unknown"
            )

            fixed = vulnerability.get("FixedVersion", "")

            severity_count[severity] += 1

            unique_vulnerabilities.add(vulnerability_id)
            all_vulnerabilities.add(vulnerability_id)

            if severity in ("CRITICAL", "HIGH"):

                package_count[package] += 1
                source_count[source] += 1

                if fixed:
                    fixable += 1
                else:
                    without_fix += 1

                # Вывод критических уязвимостей
                if severity == "CRITICAL":
                    print(
                        f"{vulnerability_id} | "
                        f"{package} | "
                        f"Версия: {installed} | "
                        f"Исправление: {fixed or 'не указано'}"
                    )

    print("\nРаспределение HIGH и CRITICAL:")

    for source, count in source_count.items():
        print(f"{source}: {count}")

    print("\nTOP-10 пакетов по числу замечаний:")

    for package, count in package_count.most_common(10):
        print(f"{package}: {count}")

    print("\nНаличие исправлений для HIGH и CRITICAL:")

    print(f"Указана исправленная версия: {fixable}")
    print(f"Исправленная версия не указана: {without_fix}")

    summary[image] = {
        "severity": dict(severity_count),
        "total": sum(severity_count.values()),
        "unique": len(unique_vulnerabilities),
        "high_critical_by_source": dict(source_count),
        "fixable_high_critical": fixable,
        "without_fix_high_critical": without_fix,
        "top_packages": dict(package_count.most_common(10))
    }


print("\n========== ОБЩИЙ ИТОГ ==========")

print(
    "Уникальных уязвимостей во всех образах:",
    len(all_vulnerabilities)
)

summary["total_unique_vulnerabilities"] = len(
    all_vulnerabilities
)

output_path = REPORTS_DIR / "trivy_summary_before.json"

with open(output_path, "w", encoding="utf-8") as file:
    json.dump(
        summary,
        file,
        indent=4,
        ensure_ascii=False
    )

print(f"\nОтчёт сохранён: {output_path}")