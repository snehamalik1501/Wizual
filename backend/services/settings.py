"""One source for production and evaluation search parameters."""
import json
from pathlib import Path

_config = json.loads((Path(__file__).resolve().parents[2] / "evaluation" / "frozen.json")
                     .read_text(encoding="utf8"))
MODEL = _config["model"]
REVISION = _config["revision"]
SIZE = _config["size"]
OVERLAP = _config["overlap"]
TOP_K = _config["top_k"]
THRESHOLD = _config["threshold"]

if not (0 <= OVERLAP < SIZE and TOP_K > 0 and -1 <= THRESHOLD <= 1):
    raise ValueError("Invalid search settings in evaluation/frozen.json")

_profile = json.loads((Path(__file__).resolve().parents[2] / "evaluation" / "week10_settings.json")
                      .read_text(encoding="utf8"))
ADVANCED_METHOD = _profile["selected"]
ADVANCED_THRESHOLD = _profile["thresholds"][ADVANCED_METHOD]
