"""Restore pinned Git blobs only if all six match their current DVC pointers."""
import hashlib
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
REVISION = "ff7c6e5770391bc2ab548facfaeca82ec98b4fca"
FILES = (
    "data/raw/UCI_Credit_Card.csv",
    "data/processed/credit_data.npz",
    "data/processed/scaler.joblib",
    "models/onnx/credit_scoring_model.onnx",
    "models/original/credit_scoring_model.pth",
    "models/quantized/credit_scoring_model_int8.onnx",
)


def main():
    pending = {}
    for name in FILES:
        path = ROOT / name
        pointer = ROOT / (name + ".dvc")
        if path.resolve() != path or pointer.resolve() != pointer:
            raise SystemExit(f"Unexpected symlink for {name}")
        out, = yaml.safe_load(pointer.read_text(encoding="utf-8"))["outs"]
        blob = subprocess.check_output(
            ["git", "cat-file", "blob", f"{REVISION}:{name}"], cwd=ROOT
        )
        digest = hashlib.md5(blob, usedforsecurity=False).hexdigest()
        if (out["path"] != path.name or out["size"] != len(blob)
                or out["hash"] != "md5" or out["md5"] != digest):
            raise SystemExit(f"DVC mismatch: {name}. Check the artifact source.")
        if path.exists():
            if path.read_bytes() != blob:
                raise SystemExit(f"Local file differs, refusing to overwrite: {name}")
        else:
            pending[path] = blob
        print(f"[OK] {name}")

    for path, blob in pending.items():
        with path.open("xb") as stream:
            stream.write(blob)
    print(f"Verified: {len(FILES)}, restored: {len(pending)}")


if __name__ == "__main__":
    main()
