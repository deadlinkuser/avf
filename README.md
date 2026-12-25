# AVF — Automatic Video Finder

**Status:** `v1.0.0-beta` — Feature-complete public beta.

AVF is a self-hosted, rootless-container media library scanner with a live Web GUI designed to pair seamlessly with **[AVE (Automatic Video Encoder)](https://https://https://https://https://https://https://https://https://https://https://github.comdeadlinkuser/aid/issuesdeadlinkuser/avfdeadlinkuser/avedeadlinkuser/abrdeadlinkuser/easy-jellyfin-setupdeadlinkuser/aid/issuesdeadlinkuser/avfdeadlinkuser/avedeadlinkuser/abrdeadlinkuser/easy-jellyfin-setup/deadlinkuser/ave)**. Scan your media folders read-only to pinpoint oversized files, legacy codecs (`H.264`, `MPEG-2`, `VC-1`, `VP9`), and space-hogging folders—then sort by total folder size, largest single file, or file count.

## Key Features

* **Live Web GUI (Zero Saved Clutter):** Displays real-time scan progress, parent-folder totals, and expandable file lists in your browser. Click **Clear / Reset Results** when finished so the next batch starts clean.
* **Parent-Folder Rollups & Multi-Sort:** Groups matching videos by parent folder (e.g., show or movie folder) with instant sorting by **Largest Total Size**, **Largest Single File**, or **File Count**.
* **AVE-Style Scan Presets + `"Use Current AVE Preset"`:** Save custom multi-select rules for containers, video codecs, minimum file size, and resolution—or automatically match files that need encoding under your active **[AVE](https://https://https://https://https://https://https://https://https://https://https://github.comdeadlinkuser/aid/issuesdeadlinkuser/avfdeadlinkuser/avedeadlinkuser/abrdeadlinkuser/easy-jellyfin-setupdeadlinkuser/aid/issuesdeadlinkuser/avfdeadlinkuser/avedeadlinkuser/abrdeadlinkuser/easy-jellyfin-setup/deadlinkuser/ave)** preset.
* **Two-Way GUI Navigation & Direct AVE Queueing:** Jump directly between **AVF (`:8489`)** and **AVE (`:8488`)** from the header bar, or copy high-bloat folders straight into `~/containers/ave/watch` with one click.
* **Auto-Detects Jellyfin & AVE Paths:** Automatically detects your media mount from `easy-jellyfin-setup` (`jellyfin.container`) and mounts it strictly **read-only (`:ro`)**.

## Quick Start

### Option B — Quick Start Without `git` (`curl` + `tar`)
```bash
mkdir -p ~/DEV/github-repos/avf
curl -fsSL https://https://https://https://https://https://https://https://https://https://https://github.comdeadlinkuser/aid/issuesdeadlinkuser/avfdeadlinkuser/avedeadlinkuser/abrdeadlinkuser/easy-jellyfin-setupdeadlinkuser/aid/issuesdeadlinkuser/avfdeadlinkuser/avedeadlinkuser/abrdeadlinkuser/easy-jellyfin-setup/deadlinkuser/avf/archive/refs/heads/main.tar.gz | tar -xz --strip-components=1 -C ~/DEV/github-repos/avf
cd ~/DEV/github-repos/avf
./install.sh
```


### Option A — Quick Start With `git`
```bash
mkdir -p ~/DEV/github-repos
git clone https://https://https://https://https://https://https://https://https://https://https://github.comdeadlinkuser/aid/issuesdeadlinkuser/avfdeadlinkuser/avedeadlinkuser/abrdeadlinkuser/easy-jellyfin-setupdeadlinkuser/aid/issuesdeadlinkuser/avfdeadlinkuser/avedeadlinkuser/abrdeadlinkuser/easy-jellyfin-setup/deadlinkuser/avf.git ~/DEV/github-repos/avf
cd ~/DEV/github-repos/avf
./install.sh
```

Once running, open **`http://127.0.0.1:8489`** in your browser.

## Companion Projects

* **[AID — All Inclusive Dashboard](https://https://github.comdeadlinkuser/aid):** Central home server hub to launch, manage, back up, and update your apps.
* **[easy-jellyfin-setup](https://https://github.comdeadlinkuser/easy-jellyfin-setup):** Rootless container installer and backup utility for Jellyfin Media Server.
* **[ABR — Automatic Batch Renamer](https://https://github.comdeadlinkuser/abr):** Batch-rename Jellyfin and Plex media libraries with reusable saved rules and live previews.
* **[AVE — Automatic Video Encoder](https://https://github.comdeadlinkuser/ave):** Predictable watch-to-output video transcoding queue with optional VAAPI hardware acceleration.

## Accessibility & Ease-of-Use

* **Designed for Physical & Cognitive Comfort:** Built for low vision, motor impairments/tremors, color blindness, keyboard navigation, and Speech-to-Text voice control.
* **Unified Suite Interface:** Features a single slide-out `☰ Menu` drawer, `44px+` tap targets, confirmation prompts on destructive actions, wide scrollbars, and zero horizontal scrolling.

## Feedback & Support

* **GitHub Issues:** https://github.com/deadlinkuser/avf/issues
* **No GitHub Account?** Email **`deadlinkuser [at] proton [dot] me`** (or click **Email Feedback** inside the Web UI).

---

## Credits & Contributors
* **Vi** — Systems & Suite Integration (cross-app workflow integration, repository coordination, and release testing)
* **adman99** — Lead UX Testing & Feature Design (workflow feedback and real-world release testing)
