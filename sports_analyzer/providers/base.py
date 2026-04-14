from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class JsonFileProvider:
    def __init__(self, base_path: Path):
        self.base_path = base_path

    def load(self, relative_path: str) -> list[dict[str, Any]]:
        file_path = self.base_path / relative_path
        with file_path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
