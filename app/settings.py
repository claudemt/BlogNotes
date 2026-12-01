from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content" / "xhs"
ZHIHU = ROOT / "content" / "zhihu"
RUNTIME = ROOT / "runtime"
CONFIG = ROOT / "config" / "config.json"
DEFAULTS = json.loads((ROOT / "config" / "config.example.json").read_text(encoding="utf-8"))

def settings() -> dict:
    if CONFIG.is_file():
        try:
            supplied = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
            if isinstance(supplied, dict):
                return {**DEFAULTS, **supplied}
        except (OSError, ValueError):
            pass
    return DEFAULTS.copy()

def setup_dirs() -> None:
    for path in (CONTENT, ZHIHU, RUNTIME, RUNTIME / "image-cache", RUNTIME / "logs", RUNTIME / "browser-profile"):
        path.mkdir(parents=True, exist_ok=True)
