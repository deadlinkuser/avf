# [NOTE] Reads AVE's active preset (read-only) to generate a matching AVF scan filter automatically.

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .models import ScanPreset

AVE_BUILTIN_MAP: dict[str, dict] = {
    "builtin_hevc_balanced": {"name": "HEVC Balanced", "video_codec": "hevc", "max_height": 1080},
    "builtin_hevc_hq": {"name": "HEVC High Quality", "video_codec": "hevc", "max_height": 1080},
    "builtin_av1_archival": {"name": "AV1 Archival", "video_codec": "av1", "max_height": 1080},
    "builtin_h264_universal": {"name": "H.264 Universal", "video_codec": "h264", "max_height": 1080},
}


def build_preset_from_ave(ave_config_dir: Path) -> Optional[ScanPreset]:
    # [NOTE] Translates AVE's active preset into search rules targeting files that do not yet match it.
    cfg_file = Path(ave_config_dir) / "config.json"
    if not cfg_file.is_file():
        return None

    try:
        cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    except Exception:
        return None

    active_id = cfg.get("default_preset_id") or cfg.get("active_preset_id") or "builtin_hevc_balanced"
    raw_mb = cfg.get("passthrough_max_mb")

    preset_data = AVE_BUILTIN_MAP.get(active_id)
    if preset_data is None:
        custom_file = Path(ave_config_dir) / "custom_presets.json"
        if custom_file.is_file():
            try:
                customs = json.loads(custom_file.read_text(encoding="utf-8"))
                for item in customs:
                    if item.get("id") == active_id:
                        preset_data = item
                        break
            except Exception:
                pass

    if not preset_data:
        return None
    min_mb = int(preset_data.get("passthrough_max_mb") or raw_mb or 50)

    target_out_codec = str(preset_data.get("video_codec", "hevc")).lower()
    all_legacy = ["h264", "hevc", "av1", "mpeg2video", "vc1", "vp9", "mpeg4", "msmpeg4v3"]
    search_codecs = [c for c in all_legacy if c != target_out_codec]

    return ScanPreset(
        id="ave_active_mirror",
        name=f"AVE Active ({preset_data.get('name', active_id)})",
        is_builtin=True,
        containers=[".mkv", ".mp4", ".avi", ".ts", ".m2ts", ".mov", ".webm", ".wmv"],
        target_codecs=search_codecs,
        min_size_mb=max(50, min_mb),
        min_height=0,
    )
