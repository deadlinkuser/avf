# [NOTE] Core data structures for AVF scan presets, file hits, parent-folder rollups, and live scan state.

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum


class ScanState(str, Enum):
    IDLE = "IDLE"
    SCANNING = "SCANNING"
    COMPLETE = "COMPLETE"
    STOPPED = "STOPPED"


@dataclass
class ScanPreset:
    id: str
    name: str
    is_builtin: bool = False
    containers: list[str] = field(default_factory=lambda: [".mkv", ".mp4", ".avi", ".ts", ".m2ts", ".mov", ".wmv"])
    target_codecs: list[str] = field(default_factory=lambda: ["h264", "mpeg2video", "vc1", "vp9", "msmpeg4v3"])
    min_size_mb: int = 500
    min_height: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class VideoHit:
    rel_path: str
    filename: str
    parent_folder: str
    size_bytes: int
    codec: str
    height: int
    duration_sec: float


@dataclass
class FolderRollup:
    parent_folder: str
    total_size_bytes: int
    largest_file_bytes: int
    file_count: int
    files: list[VideoHit] = field(default_factory=list)


@dataclass
class ScanProgress:
    state: ScanState = ScanState.IDLE
    target_subfolder: str = ""
    preset_name: str = ""
    files_checked: int = 0
    matches_found: int = 0
    total_matched_bytes: int = 0
    current_path: str = ""
    error_message: str = ""
