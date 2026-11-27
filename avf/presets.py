# [NOTE] Manages built-in and custom AVF scan presets with atomic writes and .bak auto-recovery.

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Optional

from .models import ScanPreset

BUILTIN_PRESETS: list[ScanPreset] = [
    ScanPreset(
        id="builtin_legacy_bloat",
        name="Legacy Codecs (> 500 MB)",
        is_builtin=True,
        containers=[".mkv", ".mp4", ".avi", ".ts", ".m2ts", ".mov", ".wmv"],
        target_codecs=["h264", "mpeg2video", "vc1", "vp9", "mpeg4", "msmpeg4v3"],
        min_size_mb=500,
        min_height=0,
    ),
    ScanPreset(
        id="builtin_heavy_hd",
        name="Bloated 1080p+ Files (> 2 GB)",
        is_builtin=True,
        containers=[".mkv", ".mp4", ".avi", ".ts", ".m2ts", ".mov"],
        target_codecs=["h264", "hevc", "mpeg2video", "vc1", "vp9"],
        min_size_mb=2048,
        min_height=1080,
    ),
    ScanPreset(
        id="builtin_4k_oversized",
        name="4K / 2160p Space Hogs (> 5 GB)",
        is_builtin=True,
        containers=[".mkv", ".mp4", ".ts", ".m2ts"],
        target_codecs=["h264", "hevc", "av1", "vp9"],
        min_size_mb=5120,
        min_height=2160,
    ),
    ScanPreset(
        id="builtin_all_large",
        name="All Large Videos (> 1 GB)",
        is_builtin=True,
        containers=[".mkv", ".mp4", ".avi", ".ts", ".m2ts", ".mov", ".webm", ".wmv"],
        target_codecs=[],
        min_size_mb=1024,
        min_height=0,
    ),
]


class ScanPresetManager:
    # [NOTE] Stores custom scan presets in config/scan_presets.json with .bak backup recovery.

    def __init__(self, config_dir: Path) -> None:
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.custom_file = self.config_dir / "scan_presets.json"
        self.backup_file = self.config_dir / "scan_presets.json.bak"
        self._custom: dict[str, ScanPreset] = {}
        self.load()

    def load(self) -> None:
        self._custom.clear()
        raw_list = self._read_valid_json(self.custom_file)
        if raw_list is None and self.backup_file.exists():
            raw_list = self._read_valid_json(self.backup_file)
            if raw_list is not None:
                shutil.copy2(self.backup_file, self.custom_file)

        if isinstance(raw_list, list):
            for item in raw_list:
                try:
                    preset = ScanPreset(**item)
                    preset.is_builtin = False
                    self._custom[preset.id] = preset
                except Exception:
                    continue

    @staticmethod
    def _read_valid_json(path: Path) -> Optional[list]:
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else None
        except Exception:
            return None

    def save(self) -> None:
        if self.custom_file.is_file():
            shutil.copy2(self.custom_file, self.backup_file)
        tmp = self.custom_file.with_suffix(".json.tmp")
        payload = [p.to_dict() for p in self._custom.values()]
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(tmp, self.custom_file)

    def all_presets(self) -> list[ScanPreset]:
        return [*BUILTIN_PRESETS, *self._custom.values()]

    def get(self, preset_id: str) -> Optional[ScanPreset]:
        for bp in BUILTIN_PRESETS:
            if bp.id == preset_id:
                return bp
        return self._custom.get(preset_id)

    def create(self, preset: ScanPreset) -> ScanPreset:
        preset.is_builtin = False
        self._custom[preset.id] = preset
        self.save()
        return preset

    def delete(self, preset_id: str) -> bool:
        if preset_id in self._custom:
            del self._custom[preset_id]
            self.save()
            return True
        return False
