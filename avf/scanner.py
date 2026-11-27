# [NOTE] Background read-only library scanner with ffprobe inspection and parent-folder rollups.

from __future__ import annotations

import json
import os
import subprocess
import threading
from pathlib import Path
from typing import Optional

from .models import FolderRollup, ScanPreset, ScanProgress, ScanState, VideoHit

IGNORED_DIRS = {"_originals", "_failed", "@eaDir", ".Trashes", "lost+found"}


class LibraryScanner:
    # [NOTE] Scans /media read-only in a background thread and maintains transient live results in memory.

    def __init__(self, media_root: Path) -> None:
        self.media_root = Path(media_root)
        self._lock = threading.Lock()
        self._stop_flag = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.progress = ScanProgress()
        self._hits: list[VideoHit] = []
        self.copied_paths: set[str] = set()

    def list_top_folders(self) -> list[str]:
        if not self.media_root.is_dir():
            return []
        folders: list[str] = []
        for entry in self.media_root.iterdir():
            if not entry.is_dir() or entry.name.startswith(".") or entry.name in IGNORED_DIRS:
                continue
            folders.append(entry.name)
            try:
                for sub in entry.iterdir():
                    if sub.is_dir() and not sub.name.startswith(".") and sub.name not in IGNORED_DIRS:
                        folders.append(f"{entry.name}/{sub.name}")
            except OSError:
                continue
        folders.sort(key=lambda s: s.lower())
        return folders

    def start_scan(self, subfolder: str, preset: ScanPreset) -> bool:
        with self._lock:
            if self.progress.state == ScanState.SCANNING:
                return False
            self._stop_flag.clear()
            self._hits.clear()
            self.copied_paths.clear()
            self.progress = ScanProgress(
                state=ScanState.SCANNING,
                target_subfolder=subfolder or "All Media",
                preset_name=preset.name,
            )

        self._thread = threading.Thread(
            target=self._run_scan,
            args=(subfolder, preset),
            daemon=True,
        )
        self._thread.start()
        return True

    def stop_scan(self) -> None:
        self._stop_flag.set()

    def clear_results(self) -> None:
        with self._lock:
            if self.progress.state == ScanState.SCANNING:
                self._stop_flag.set()
            self._hits.clear()
            self.copied_paths.clear()
            self.progress = ScanProgress()

    def get_rollups(self, sort_by: str = "total_size") -> list[FolderRollup]:
        with self._lock:
            hits_copy = list(self._hits)

        grouped: dict[str, FolderRollup] = {}
        for hit in hits_copy:
            grp = grouped.get(hit.parent_folder)
            if grp is None:
                grp = FolderRollup(
                    parent_folder=hit.parent_folder,
                    total_size_bytes=0,
                    largest_file_bytes=0,
                    file_count=0,
                    files=[],
                )
                grouped[hit.parent_folder] = grp
            grp.total_size_bytes += hit.size_bytes
            if hit.size_bytes > grp.largest_file_bytes:
                grp.largest_file_bytes = hit.size_bytes
            grp.file_count += 1
            grp.files.append(hit)

        rollups = list(grouped.values())
        for r in rollups:
            r.files.sort(key=lambda f: f.size_bytes, reverse=True)

        if sort_by == "largest_file":
            rollups.sort(key=lambda r: (r.largest_file_bytes, r.total_size_bytes), reverse=True)
        elif sort_by == "file_count":
            rollups.sort(key=lambda r: (r.file_count, r.total_size_bytes), reverse=True)
        else:
            rollups.sort(key=lambda r: (r.total_size_bytes, r.largest_file_bytes), reverse=True)

        return rollups

    def _run_scan(self, subfolder: str, preset: ScanPreset) -> None:
        scan_root = (self.media_root / subfolder).resolve() if subfolder else self.media_root.resolve()
        media_root_resolved = self.media_root.resolve()

        if not str(scan_root).startswith(str(media_root_resolved)) or not scan_root.is_dir():
            with self._lock:
                self.progress.state = ScanState.IDLE
                self.progress.error_message = f"Folder not found: {subfolder}"
            return

        allowed_exts = {ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in preset.containers}
        allowed_codecs = {c.lower() for c in preset.target_codecs if c}
        min_bytes = max(0, int(preset.min_size_mb)) * 1024 * 1024

        for root, dirs, files in os.walk(scan_root):
            if self._stop_flag.is_set():
                break

            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in IGNORED_DIRS]
            dirs.sort(key=lambda s: s.lower())
            files.sort(key=lambda s: s.lower())

            root_path = Path(root)
            for fname in files:
                if self._stop_flag.is_set():
                    break
                if fname.startswith("."):
                    continue

                fpath = root_path / fname
                if allowed_exts and fpath.suffix.lower() not in allowed_exts:
                    continue

                try:
                    size_bytes = fpath.stat().st_size
                except OSError:
                    continue

                rel_to_media = fpath.relative_to(media_root_resolved)
                parent_label = rel_to_media.parent.as_posix() if rel_to_media.parent != Path(".") else "(Root Files)"

                with self._lock:
                    self.progress.files_checked += 1
                    self.progress.current_path = str(rel_to_media)

                if size_bytes < min_bytes:
                    continue

                probe = self._probe_video(fpath)
                if probe is None:
                    continue

                codec, height, duration = probe
                if allowed_codecs and codec.lower() not in allowed_codecs:
                    continue
                if preset.min_height > 0 and height < preset.min_height:
                    continue

                hit = VideoHit(
                    rel_path=rel_to_media.as_posix(),
                    filename=fname,
                    parent_folder=parent_label,
                    size_bytes=size_bytes,
                    codec=codec,
                    height=height,
                    duration_sec=duration,
                )
                with self._lock:
                    self._hits.append(hit)
                    self.progress.matches_found += 1
                    self.progress.total_matched_bytes += size_bytes

        with self._lock:
            self.progress.current_path = ""
            self.progress.state = ScanState.STOPPED if self._stop_flag.is_set() else ScanState.COMPLETE

    @staticmethod
    def _probe_video(file_path: Path) -> Optional[tuple[str, int, float]]:
        try:
            proc = subprocess.run(
                [
                    "ffprobe",
                    "-v", "error",
                    "-select_streams", "v:0",
                    "-show_entries", "stream=codec_name,height:format=duration",
                    "-of", "json",
                    str(file_path),
                ],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if proc.returncode != 0:
                return None
            data = json.loads(proc.stdout)
            streams = data.get("streams") or []
            if not streams:
                return None
            codec = str(streams[0].get("codec_name", "unknown"))
            height = int(streams[0].get("height", 0) or 0)
            duration = float((data.get("format") or {}).get("duration", 0.0) or 0.0)
            return codec, height, duration
        except Exception:
            return None
            return codec, height, duration
        except Exception:
            return None
