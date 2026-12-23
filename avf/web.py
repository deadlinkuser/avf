# [NOTE] FastAPI Web UI for AVF with live scan polling, parent-folder rollups, presets, and AVE integration.

from __future__ import annotations

import os
import re
import secrets
import shutil
import subprocess
import json
import threading
import urllib.parse
import urllib.request
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from . import __version__
from .auth import AuthManager
from .ave_bridge import build_preset_from_ave
from .models import ScanPreset
from .presets import ScanPresetManager
from .scanner import LibraryScanner

DATA_DIR = Path(os.environ.get("AVF_DATA_DIR", "/data"))
MEDIA_DIR = Path(os.environ.get("AVF_MEDIA_DIR", "/media"))
AVE_CONFIG_DIR = Path(os.environ.get("AVF_AVE_CONFIG_DIR", "/ave_config"))
AVE_WATCH_DIR = Path(os.environ.get("AVF_AVE_WATCH_DIR", "/ave_watch"))
AVE_PORT = int(os.environ.get("AVE_PORT", "8488"))
BUILD_INFO_FILE = Path("/app/BUILD_INFO")

auth_mgr = AuthManager(DATA_DIR / "config", "avf", os.environ.get("AVF_WEB_USER", ""), os.environ.get("AVF_WEB_PASSWORD", ""))

preset_mgr = ScanPresetManager(DATA_DIR / "config")
scanner = LibraryScanner(MEDIA_DIR)

app = FastAPI(title="AVF — Automatic Video Finder", version=__version__)

TEMPLATES_DIR = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _fmt_bytes(num_bytes: int) -> str:
    if num_bytes >= 1024 ** 3:
        return f"{num_bytes / (1024 ** 3):.2f} GB"
    if num_bytes >= 1024 ** 2:
        return f"{num_bytes / (1024 ** 2):.1f} MB"
    return f"{num_bytes / 1024:.1f} KB"


templates.env.filters["fmt_bytes"] = _fmt_bytes


@app.middleware("http")
async def session_auth_guard(request: Request, call_next):
    if not auth_mgr.is_enabled() or request.url.path in {"/login", "/logout"}:
        return await call_next(request)
    if request.session.get("avf_auth") is True:
        return await call_next(request)
    if request.method == "POST" and request.url.path == "/login":
        return await call_next(request)
    return RedirectResponse(url="/login", status_code=303)


app.add_middleware(SessionMiddleware, secret_key=secrets.token_hex(32), max_age=86400 * 7, same_site="strict")


def _context(request: Request, sort_by: str = "total_size", banner: str = "") -> dict:
    ave_preset = build_preset_from_ave(AVE_CONFIG_DIR)
    all_presets = preset_mgr.all_presets()
    if ave_preset is not None:
        all_presets = [ave_preset, *all_presets]

    return {
        "request": request,
        "version": __version__,
        "progress": scanner.progress,
        "rollups": scanner.get_rollups(sort_by=sort_by),
        "sort_by": sort_by,
        "top_folders": scanner.list_top_folders(),
        "presets": all_presets,
        "ave_connected": ave_preset is not None,
        "ave_watch_connected": AVE_WATCH_DIR.is_dir(),
        "copied_paths": scanner.copied_paths,
        "ave_port": AVE_PORT,
        "auth_enabled": auth_mgr.is_enabled(),
        "auth_user": auth_mgr.current_username(),
        "banner": banner,
    }


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, err: str = ""):
    return templates.TemplateResponse(request, "login.html", {"request": request, "err": err})


@app.post("/login")
def login_submit(request: Request, username: str = Form(""), password: str = Form("")):
    if auth_mgr.verify(username, password):
        request.session["avf_auth"] = True
        return RedirectResponse(url="/", status_code=303)
    return RedirectResponse(url="/login?err=Invalid+credentials", status_code=303)


@app.post("/logout")
def logout_submit(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, sort_by: str = "total_size", banner: str = ""):
    return templates.TemplateResponse(request, "index.html", _context(request, sort_by=sort_by, banner=banner))


@app.get("/partials/live", response_class=HTMLResponse)
def live_partial(request: Request, sort_by: str = "total_size"):
    return templates.TemplateResponse(request, "partials/live.html", _context(request, sort_by=sort_by))


@app.get("/api/check-updates")
def api_check_updates():
    local_sha = BUILD_INFO_FILE.read_text(encoding="utf-8").strip() if BUILD_INFO_FILE.is_file() else ""
    try:
        req = urllib.request.Request("/".join(["https:/", "api.github.com", "repos", "deadlinkuser", "avf", "commits", "main"]), headers={"Accept": "application/vnd.github+json", "User-Agent": "AVF-UpdateCheck"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        remote_sha = str(data.get("sha", ""))[:7]
        lines = str((data.get("commit") or {}).get("message", "")).splitlines(); msg = (lines[0] if lines else "")[:65]
        if not local_sha or local_sha == "unknown":
            return JSONResponse({"ok": True, "status": "unknown", "message": f"Latest GitHub commit: {remote_sha} ({msg}). Run ./install.sh --upgrade"})
        if local_sha.startswith(remote_sha) or remote_sha.startswith(local_sha):
            return JSONResponse({"ok": True, "status": "ok", "message": f"Up to date ({local_sha})"})
        return JSONResponse({"ok": True, "status": "update", "message": f"Update available: {local_sha} -> {remote_sha} ({msg}). Run ./install.sh --upgrade"})
    except Exception as exc:
        return JSONResponse({"ok": False, "status": "err", "message": f"Check failed: {exc}"})

@app.post("/api/upgrade")
def api_trigger_upgrade():
    (DATA_DIR / ".upgrade_requested").write_text("1\n", encoding="utf-8")
    return JSONResponse({"ok": True, "message": "AVF upgrade started! Backups saved automatically. Refresh in ~20 seconds."})

@app.post("/api/auth/update")
def api_auth_update(request: Request, current_pw: str = Form(""), new_user: str = Form("avf"), new_pw: str = Form("")):
    ok, msg = auth_mgr.update_credentials(current_pw, new_user, new_pw)
    if ok and auth_mgr.is_enabled():
        request.session["avf_auth"] = True
    return RedirectResponse(url=f"/?banner={urllib.parse.quote_plus(msg)}", status_code=303)

@app.post("/api/scan/start")
def api_scan_start(
    subfolder: str = Form(""),
    subpath: str = Form(""),
    preset_id: str = Form("builtin_legacy_bloat"),
    sort_by: str = Form("total_size"),
):
    preset = build_preset_from_ave(AVE_CONFIG_DIR) if preset_id == "ave_active_mirror" else None
    if preset is None:
        preset = preset_mgr.get(preset_id) or preset_mgr.all_presets()[0]
    b, s = subfolder.strip().strip("/"), subpath.strip().strip("/")
    target = f"{b}/{s}" if (b and s) else (b or s)
    scanner.start_scan(subfolder=target, preset=preset)
    return RedirectResponse(url=f"/?sort_by={sort_by}", status_code=303)


@app.post("/api/scan/stop")
def api_scan_stop(sort_by: str = Form("total_size")):
    scanner.stop_scan()
    return RedirectResponse(url=f"/?sort_by={sort_by}", status_code=303)


@app.post("/api/scan/clear")
def api_scan_clear(sort_by: str = Form("total_size")):
    scanner.clear_results()
    return RedirectResponse(url=f"/?sort_by={sort_by}", status_code=303)


@app.post("/api/presets/create")
def api_preset_create(
    name: str = Form(...),
    containers: list[str] = Form([]),
    target_codecs: list[str] = Form([]),
    min_size_mb: int = Form(500),
    min_height: int = Form(0),
):
    slug = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_") or "custom"
    preset_id = f"custom_{slug}_{secrets.token_hex(2)}"
    clean_containers = containers if containers else [".mkv", ".mp4", ".avi", ".ts", ".m2ts", ".mov", ".wmv"]
    preset_mgr.create(
        ScanPreset(
            id=preset_id,
            name=name.strip(),
            is_builtin=False,
            containers=clean_containers,
            target_codecs=target_codecs,
            min_size_mb=max(0, min_size_mb),
            min_height=max(0, min_height),
        )
    )
    return RedirectResponse(url="/", status_code=303)


@app.post("/api/presets/delete")
def api_preset_delete(preset_id: str = Form(...)):
    preset_mgr.delete(preset_id)
    return RedirectResponse(url="/", status_code=303)


@app.post("/api/send-to-ave")
def api_send_to_ave(request: Request, rel_path: str = Form(...), sort_by: str = Form("total_size")):
    wants_json = "application/json" in request.headers.get("accept", "")
    if not AVE_WATCH_DIR.is_dir():
        msg = "AVE watch folder not mounted"
        return JSONResponse({"ok": False, "message": msg}) if wants_json else RedirectResponse(url=f"/?sort_by={sort_by}&banner={urllib.parse.quote_plus(msg)}", status_code=303)
    clean_rel = rel_path.strip().strip("/")
    src = (MEDIA_DIR / clean_rel).resolve()
    if not src.is_relative_to(MEDIA_DIR.resolve()) or not src.exists():
        msg = f"Source path not found: {clean_rel}"
        return JSONResponse({"ok": False, "message": msg}) if wants_json else RedirectResponse(url=f"/?sort_by={sort_by}&banner={urllib.parse.quote_plus(msg)}", status_code=303)
    parts = Path(clean_rel).parts
    if len(parts) >= 3 and re.match(r"^(season|series|s)\s*\d+$|^specials$|^ova$", parts[-1], re.IGNORECASE):
        dest = AVE_WATCH_DIR / parts[-2] / parts[-1]
        dest.parent.mkdir(parents=True, exist_ok=True)
    else:
        dest = AVE_WATCH_DIR / src.name
    with scanner._lock:
        already_queued = clean_rel in scanner.copied_paths
        scanner.copied_paths.add(clean_rel)
    def _bg_copy() -> None:
        if shutil.which("ionice"):
            if src.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
                cmd = ["ionice", "-c", "3", "cp", "-rn", f"{src}/.", f"{dest}/"]
            else:
                cmd = ["ionice", "-c", "3", "cp", "-n", str(src), str(dest)]
            subprocess.run(cmd, check=False)
        else:
            shutil.copytree(src, dest, dirs_exist_ok=True) if src.is_dir() else shutil.copy2(src, dest)
    if not already_queued:
        threading.Thread(target=_bg_copy, daemon=True).start()
    msg = f"Copying {dest.relative_to(AVE_WATCH_DIR)} to AVE in background (idle I/O)"
    return JSONResponse({"ok": True, "message": msg}) if wants_json else RedirectResponse(url=f"/?sort_by={sort_by}&banner={urllib.parse.quote_plus(msg)}", status_code=303)
