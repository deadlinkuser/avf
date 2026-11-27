# [NOTE] FastAPI Web UI for AVF with live scan polling, parent-folder rollups, presets, and AVE integration.

from __future__ import annotations

import os
import re
import secrets
import shutil
import subprocess
import threading
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from . import __version__
from .ave_bridge import build_preset_from_ave
from .models import ScanPreset
from .presets import ScanPresetManager
from .scanner import LibraryScanner

DATA_DIR = Path(os.environ.get("AVF_DATA_DIR", "/data"))
MEDIA_DIR = Path(os.environ.get("AVF_MEDIA_DIR", "/media"))
AVE_CONFIG_DIR = Path(os.environ.get("AVF_AVE_CONFIG_DIR", "/ave_config"))
AVE_WATCH_DIR = Path(os.environ.get("AVF_AVE_WATCH_DIR", "/ave_watch"))
AVE_PORT = int(os.environ.get("AVE_PORT", "8488"))

WEB_PASSWORD = os.environ.get("AVF_WEB_PASSWORD", "").strip()
WEB_USER = os.environ.get("AVF_WEB_USER", "avf").strip() or "avf"

preset_mgr = ScanPresetManager(DATA_DIR / "config")
scanner = LibraryScanner(MEDIA_DIR)

app = FastAPI(title="AVF — Automatic Video Finder", version=__version__)
app.add_middleware(SessionMiddleware, secret_key=secrets.token_hex(32), max_age=86400 * 7)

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
    if not WEB_PASSWORD or request.url.path in {"/login", "/logout"}:
        return await call_next(request)
    if request.session.get("avf_auth") is True:
        return await call_next(request)
    if request.method == "POST" and request.url.path == "/login":
        return await call_next(request)
    return RedirectResponse(url="/login", status_code=303)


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
        "auth_enabled": bool(WEB_PASSWORD),
        "banner": banner,
    }


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, err: str = ""):
    return templates.TemplateResponse(request, "login.html", {"request": request, "err": err})


@app.post("/login")
def login_submit(request: Request, username: str = Form(""), password: str = Form("")):
    if secrets.compare_digest(username, WEB_USER) and secrets.compare_digest(password, WEB_PASSWORD):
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


@app.post("/api/scan/start")
def api_scan_start(
    subfolder: str = Form(""),
    preset_id: str = Form("builtin_legacy_bloat"),
    sort_by: str = Form("total_size"),
):
    preset = build_preset_from_ave(AVE_CONFIG_DIR) if preset_id == "ave_active_mirror" else None
    if preset is None:
        preset = preset_mgr.get(preset_id) or preset_mgr.all_presets()
    scanner.start_scan(subfolder=subfolder, preset=preset)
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
def api_send_to_ave(rel_path: str = Form(...), sort_by: str = Form("total_size")):
    if not AVE_WATCH_DIR.is_dir():
        return RedirectResponse(url=f"/?sort_by={sort_by}&banner=AVE+watch+folder+not+mounted", status_code=303)
    src = (MEDIA_DIR / rel_path).resolve()
    if not str(src).startswith(str(MEDIA_DIR.resolve())) or not src.exists():
        return RedirectResponse(url=f"/?sort_by={sort_by}&banner=Source+path+not+found", status_code=303)
    dest = AVE_WATCH_DIR / src.name
    scanner.copied_paths.add(rel_path)

    def _bg_copy() -> None:
        if shutil.which("ionice"):
            cmd = ["ionice", "-c", "3", "cp", "-r", str(src), str(AVE_WATCH_DIR) + "/"] if src.is_dir() else ["ionice", "-c", "3", "cp", str(src), str(dest)]
            subprocess.run(cmd, check=False)
        else:
            if src.is_dir():
                shutil.copytree(src, dest, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dest)

    threading.Thread(target=_bg_copy, daemon=True).start()
    return RedirectResponse(url=f"/?sort_by={sort_by}&banner=Copying+{src.name}+to+AVE+in+background+(idle+I/O)", status_code=303)
