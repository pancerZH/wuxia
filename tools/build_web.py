"""Export world packs as JSON for the web version (web/), checked by the same loader.

    uv run python tools/build_web.py            # 《断符行》 -> web/duanfu/world.json
    uv run python tools/build_web.py yunxiu     # any world pack by name or folder -> web/<name>/world.json
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

from wuxia.engine import WorldError, load_world

WEB = Path(__file__).resolve().parent.parent / "web"


def numeric_keys(data, where="world") -> list[str]:
    """JS objects list integer-like keys first, so the web engine would see another order."""
    if isinstance(data, dict):
        return [f"{where}.{k}" for k in data if k.isdigit()] + \
            [x for k, v in data.items() for x in numeric_keys(v, f"{where}.{k}")]
    if isinstance(data, list):
        return [x for i, v in enumerate(data) for x in numeric_keys(v, f"{where}[{i}]")]
    return []


def export(name: str, path: Path | None = None) -> Path:
    """Write the world as JSON, by default where its game page reads it: web/<name>/world.json."""
    world = load_world(name)
    if (bad := numeric_keys(asdict(world))):
        raise WorldError([f"{k}: an id made of digits only would change order in the web version" for k in bad])
    path = path or WEB / Path(name).name / "world.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(world), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path


def main(argv: list[str]) -> int:
    for name in argv or ["duanfu"]:
        try:
            path = export(name)
        except WorldError as e:
            print(f"{name}: {len(e.problems)} problems", *e.problems, sep="\n  ", file=sys.stderr)
            return 1
        print(f"{name} -> {path} ({path.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
