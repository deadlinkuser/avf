# AVF — Automatic Video Finder

**Status:** `v1.0.0-beta` — Feature-complete public beta.

AVF is a self-hosted, rootless-container media library scanner with a live Web GUI designed to pair seamlessly with **[AVE (Automatic Video Encoder)](https://github.com/deadlinkuser/ave)**. Scan your media folders read-only to pinpoint oversized files, legacy codecs (`H.264`, `MPEG-2`, `VC-1`, `VP9`), and space-hogging folders—then sort by total folder size, largest single file, or file count.

## Key Features

* **Live Web GUI (Zero Saved Clutter):** Displays real-time scan progress, parent-folder totals, and expandable file lists in your browser. Click **Clear / Reset Results** when finished so the next batch starts clean.
* **Parent-Folder Rollups & Multi-Sort:** Groups matching videos by parent folder (e.g., show or movie folder) with instant sorting by **Largest Total Size**, **Largest Single File**, or **File Count**.
* **AVE-Style Scan Presets + `"Use Current AVE Preset"`:** Save custom multi-select rules for containers, video codecs, minimum file size, and resolution—or automatically match files that need encoding under your active **[AVE](https://github.com/deadlinkuser/ave)** preset.
* **Two-Way GUI Navigation & Direct AVE Queueing:** Jump directly between **AVF (`:8489`)** and **AVE (`:8488`)** from the header bar, or copy high-bloat folders straight into `~/containers/ave/watch` with one click.
* **Auto-Detects Jellyfin & AVE Paths:** Automatically detects your media mount from `easy-jellyfin-setup` (`jellyfin.container`) and mounts it strictly **read-only (`:ro`)**.

## Quick Start

### Option B — Quick Start Without `git` (`curl` + `tar`)
```bash
mkdir -p ~/DEV/github-repos/avf
curl -fsSL https://github.com/deadlinkuser/avf/archive/refs/heads/main.tar.gz | tar -xz --strip-components=1 -C ~/DEV/github-repos/avf
cd ~/DEV/github-repos/avf
./install.sh
```


### Option A — Quick Start With `git`
```bash
mkdir -p ~/DEV/github-repos
git clone https://github.com/deadlinkuser/avf.git ~/DEV/github-repos/avf
cd ~/DEV/github-repos/avf
./install.sh
```

Once running, open **`http://127.0.0.1:8489`** in your browser.


## Reporting Issues & Feedback

* **GitHub:** Open a [GitHub Issue](https://github.com).
* **No GitHub Account?** Email **`deadlinkuser [at] proton [dot] me`** (or click **Email Feedback** in the Web UI) with a quick description of your setup and what happened.

## Companion Projects

* **[AVE — Automatic Video Encoder](https://github.com/deadlinkuser/ave):** Rootless container video transcoding queue with Web GUI and optional VAAPI hardware acceleration.
* **[easy-jellyfin-setup](https://github.com/deadlinkuser/easy-jellyfin-setup):** Rootless container installer and backup utility for Jellyfin Media Server.

## Feedback & Bug Reports

* See **[REPORTING_BUGS.txt](REPORTING_BUGS.txt)** for instructions on exporting logs.
* Submit feedback or issues at **[GitHub Issues](https://github.com/deadlinkuser/avf/issues)**.

## License

Licensed under the **GNU Affero General Public License v3.0 (AGPLv3)**. See [LICENSE](LICENSE) for full terms.
