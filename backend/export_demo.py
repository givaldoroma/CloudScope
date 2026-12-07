"""Exportação pública: só gera e processa o exemplo fictício interno."""

import json
import tempfile
from pathlib import Path

from cloudscope.analytics import snapshot
from cloudscope.demo import generate
from cloudscope.ingest import import_file

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory(prefix="cloudscope-public-demo-") as directory:
        root = Path(directory)
        sample = generate(root / "input")
        import_file(Path(sample["csv"]), root / "store", source_id="demo-v1", kind="synthetic")
        result = snapshot(root / "store")
        if result["metadata"]["kind"] != "synthetic" or result["summary"]["rows"] != 84:
            raise ValueError("A publicação só permite o exemplo fictício interno de 84 registros.")
        target = ROOT / "frontend/public/demo.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Snapshot público gerado exclusivamente com dados fictícios: 84 registros, USD 1333.50000000.")


if __name__ == "__main__":
    main()
