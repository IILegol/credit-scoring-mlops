"""Fail on any CRITICAL or a HIGH with an available fix."""
import json
from pathlib import Path

failed = False
for image in ("backend", "frontend", "dvc"):
    report = json.loads(Path(f"ci-reports/{image}.json").read_text())
    results = report.get("Results") or []
    if not any(r.get("Class") == "os-pkgs" for r in results):
        raise SystemExit(f"{image}: missing OS scan")
    items = [v for r in results for v in (r.get("Vulnerabilities") or [])]
    high = [v for v in items if v["Severity"] == "HIGH"]
    critical = [v for v in items if v["Severity"] == "CRITICAL"]
    fixable = [v for v in high if v.get("FixedVersion")]
    print(f"{image}: CRITICAL={len(critical)}, HIGH={len(high)}, "
          f"HIGH with fix={len(fixable)}")
    if critical or fixable:
        failed = True
        for item in critical + fixable:
            print(item["VulnerabilityID"], item["PkgName"])
if failed:
    raise SystemExit("Trivy policy failed")
