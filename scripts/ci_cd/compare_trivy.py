import json
from collections import Counter
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]

REPORTS_DIR = ROOT_DIR / "reports" / "security"

OUTPUT_FILE = REPORTS_DIR / "trivy_comparison.json"

IMAGES = ["backend", "frontend", "dvc"]

SEVERITIES = [
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "LOW",
    "UNKNOWN"
]


def analyze_report(path):
    with open(path, encoding="utf-8") as file:
        report = json.load(file)

    if not report.get("Results"):
        raise ValueError(f"Отсутствуют результаты сканирования: {path}")

    severity_counts = Counter()
    unique_ids = set()
    fixable = 0

    for result in report["Results"]:
        vulnerabilities = result.get("Vulnerabilities") or []

        for item in vulnerabilities:
            severity = item.get("Severity", "UNKNOWN")

            severity_counts[severity] += 1
            unique_ids.add(item["VulnerabilityID"])

            if (
                severity in ("HIGH", "CRITICAL")
                and item.get("FixedVersion")
            ):
                fixable += 1

    statistics = {
        level: severity_counts[level]
        for level in SEVERITIES
    }

    statistics["total"] = sum(severity_counts.values())
    statistics["unique"] = len(unique_ids)
    statistics["fixable_high_critical"] = fixable

    return statistics, unique_ids


def calculate_reduction(before, after):
    if before == 0:
        return 0.0 if after == 0 else None

    return round(
        (before - after) / before * 100,
        2
    )


def compare_statistics(before, after):
    return {
        key: {
            "before": before[key],
            "after": after[key],
            "difference": before[key] - after[key],
            "reduction_percent": calculate_reduction(
                before[key],
                after[key]
            )
        }
        for key in before
    }


def print_comparison(name, comparison):
    print(f"\n========== {name.upper()} ==========")

    for key, values in comparison.items():
        reduction = values["reduction_percent"]

        reduction_text = (
            f"{reduction:.2f}%"
            if reduction is not None
            else "N/A"
        )

        print(
            f"{key}: "
            f"{values['before']} -> "
            f"{values['after']} "
            f"(снижение: {reduction_text})"
        )


def main():
    results = {
        "versions": {
            "before": "1.0",
            "after": "1.1"
        },
        "images": {}
    }

    total_before = Counter()
    total_after = Counter()

    unique_before = set()
    unique_after = set()

    for image in IMAGES:
        before_path = REPORTS_DIR / f"{image}_before.json"
        after_path = REPORTS_DIR / f"{image}_after.json"

        before, before_ids = analyze_report(before_path)
        after, after_ids = analyze_report(after_path)

        comparison = compare_statistics(before, after)

        results["images"][image] = comparison

        print_comparison(image, comparison)

        total_before.update(before)
        total_after.update(after)

        unique_before.update(before_ids)
        unique_after.update(after_ids)

    # Исключаем повторный подсчёт одинаковых
    # идентификаторов в разных образах.
    total_before["unique"] = len(unique_before)
    total_after["unique"] = len(unique_after)

    overall = compare_statistics(
        total_before,
        total_after
    )

    results["overall"] = overall

    print_comparison("Общий итог", overall)

    results["vulnerability_changes"] = {
        "no_longer_detected": len(
            unique_before - unique_after
        ),
        "newly_detected": len(
            unique_after - unique_before
        ),
        "remaining": len(
            unique_before & unique_after
        )
    }

    print("\n========== ИЗМЕНЕНИЯ ==========")

    print(
        "Больше не обнаруживаются:",
        len(unique_before - unique_after)
    )

    print(
        "Впервые обнаружены:",
        len(unique_after - unique_before)
    )

    print(
        "Сохранились после обновления:",
        len(unique_before & unique_after)
    )

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            results,
            file,
            indent=4,
            ensure_ascii=False
        )

    print(f"\nОтчёт сохранён: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()