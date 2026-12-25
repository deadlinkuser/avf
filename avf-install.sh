#!/usr/bin/env bash
# [NOTE] Interactive lifecycle manager for AVF (--install, --upgrade, --backup, --uninstall).

set -euo pipefail
# [NOTE] Keep ~/avf-install.sh synced with latest main during --upgrade
if [[ "${1:-}" == "--upgrade" && -z "${AVF_SELF_SYNCED:-}" ]]; then
  RAW_URL="https://raw.githubusercontent.com/deadlinkuser/avf/main/avf-install.sh"
  if curl -fsSL "$RAW_URL" -o "$HOME/avf-install.sh.tmp" 2>/dev/null && grep -q "set -euo pipefail" "$HOME/avf-install.sh.tmp"; then
    mv "$HOME/avf-install.sh.tmp" "$HOME/avf-install.sh" && chmod +x "$HOME/avf-install.sh"
    export AVF_SELF_SYNCED=1
    exec "$HOME/avf-install.sh" "$@"
  fi
  rm -f "$HOME/avf-install.sh.tmp"
fi

ACTION="${1:---install}"
DATA_DIR="${AVF_DATA_DIR:-$HOME/containers/avf}"
BACKUP_DIR="${AVF_BACKUP_DIR:-$HOME/backups/avf}"
IMAGE="${AVF_IMAGE:-ghcr.io/deadlinkuser/avf:latest}"
QUADLET_FILE="$HOME/.config/containers/systemd/avf.container"
JF_QUADLET="$HOME/.config/containers/systemd/jellyfin.container"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE}")" && pwd)"

detect_runtime() {
    if command -v podman >/dev/null 2>&1; then
        echo "podman"
    elif command -v docker >/dev/null 2>&1; then
        echo "docker"
    else
        echo "[ERROR] Neither Podman nor Docker was found."
        exit 1
    fi
}

detect_jellyfin_media() {
    local found=""
    if [[ -f "$JF_QUADLET" ]]; then
        found=$(grep -E '^Volume=.*:/media(:|$)' "$JF_QUADLET" | head -n1 | sed -E 's/^Volume=([^:]+):\/media.*/\1/')
        found="${found/#%h/$HOME}"
    fi
    if [[ -z "$found" ]] && command -v podman >/dev/null 2>&1; then
        found=$(podman inspect jellyfin --format '{{range .Mounts}}{{if eq .Destination "/media"}}{{.Source}}{{end}}{{end}}' 2>/dev/null || true)
    fi
    if [[ -z "$found" ]]; then
        for candidate in "/mnt/media/data/media" "/mnt/media" "$HOME/Videos"; do
            if [[ -d "$candidate" ]]; then
                found="$candidate"
                break
            fi
        done
    fi
    echo "$found"
}

backup_config() {
    if [[ ! -d "$DATA_DIR/config" ]]; then
        echo "[AVF] No config directory found at $DATA_DIR/config — nothing to back up."
        return 0
    fi
    mkdir -p "$BACKUP_DIR"
    local stamp archive
    stamp="$(date +%Y-%m-%d_%H%M%S)"
    archive="$BACKUP_DIR/avf-config-$stamp.tar.gz"
    tar -czf "$archive" -C "$DATA_DIR" config
    echo "[AVF] Saved lightweight config backup to: $archive"
}

case "$ACTION" in
    --backup)
        backup_config
        exit 0
        ;;

    --uninstall)
        RUNTIME="$(detect_runtime)"
        read -r -p "Save a final config backup in $BACKUP_DIR before removing? (Y/n): " DO_BAK
        if [[ "${DO_BAK,,}" != "n" && "${DO_BAK,,}" != "no" ]]; then
            backup_config
        fi
        if [[ -f "$QUADLET_FILE" ]]; then
            systemctl --user stop avf.service 2>/dev/null || true
            systemctl --user disable avf.service 2>/dev/null || true
            rm -f "$QUADLET_FILE"
            systemctl --user daemon-reload
            systemctl --user enable --now avf-upgrade.path 2>/dev/null || true 2>/dev/null || true
        fi
        "$RUNTIME" stop avf >/dev/null 2>&1 || true
        "$RUNTIME" rm avf >/dev/null 2>&1 || true
        "$RUNTIME" rmi localhost/avf:latest >/dev/null 2>&1 || true
        echo "[AVF] Container and service removed. Config at $DATA_DIR left untouched."
        exit 0
        ;;

    --upgrade)
        RUNTIME="$(detect_runtime)"
        backup_config
        echo "[AVF] Pulling latest pre-built image ($IMAGE)..."
        if ! "$RUNTIME" pull "$IMAGE"; then
            if [[ -f "$SCRIPT_DIR/Containerfile" ]]; then
                echo "[AVF] Pull unavailable — building locally from $SCRIPT_DIR/Containerfile..."
                IMAGE="localhost/avf:latest"
                "$RUNTIME" build -t "$IMAGE" -f "$SCRIPT_DIR/Containerfile" "$SCRIPT_DIR"
            else
                echo "[ERROR] Could not pull $IMAGE and no local Containerfile found."
                exit 1
            fi
        fi
        if [[ -f "$QUADLET_FILE" ]]; then
            sed -i "s|^Image=.*|Image=$IMAGE|" "$QUADLET_FILE"
            systemctl --user daemon-reload
            systemctl --user restart avf.service
            echo "[AVF] Upgraded and restarted avf.service ($IMAGE)."
        else
            echo "[AVF] Image updated. Re-run ./avf-install.sh to recreate container."
        fi
        exit 0
        ;;

    --install|*)
        RUNTIME="$(detect_runtime)"
        echo "=========================================="
        echo "  AVF — Automatic Video Finder Installer  "
        echo "=========================================="
        echo "[AVF] Runtime detected: $RUNTIME"

        read -r -p "Host data path [$DATA_DIR]: " INPUT_DATA_DIR
        DATA_DIR="${INPUT_DATA_DIR:-$DATA_DIR}"
        DATA_DIR="${DATA_DIR/#\~/$HOME}"
        mkdir -p "$DATA_DIR/config"

        DEFAULT_MEDIA="$(detect_jellyfin_media)"
        if [[ -n "$DEFAULT_MEDIA" ]]; then
            echo "[AVF] Auto-detected Jellyfin media path: $DEFAULT_MEDIA"
            read -r -p "Parent media folder to scan [$DEFAULT_MEDIA]: " INPUT_MEDIA
            MEDIA_DIR="${INPUT_MEDIA:-$DEFAULT_MEDIA}"
        else
            read -r -p "Parent media folder to scan (e.g. /mnt/media/data/media): " MEDIA_DIR
        fi
        MEDIA_DIR="${MEDIA_DIR/#\~/$HOME}"
        if [[ -z "$MEDIA_DIR" || ! -d "$MEDIA_DIR" ]]; then
            echo "[ERROR] Media folder '$MEDIA_DIR' does not exist."
            exit 1
        fi

        WEB_PORT="8489"
        read -r -p "Web GUI port [$WEB_PORT]: " INPUT_PORT
        WEB_PORT="${INPUT_PORT:-$WEB_PORT}"

        read -r -p "Allow access from other devices on your LAN? (y/N): " ALLOW_LAN
        BIND_IP="127.0.0.1"
        WEB_USER="avf"
        WEB_PASS=""
        if [[ "${ALLOW_LAN,,}" == "y" || "${ALLOW_LAN,,}" == "yes" ]]; then
            BIND_IP="0.0.0.0"
            read -r -p "Set a Web GUI username [avf]: " INPUT_USER
            WEB_USER="${INPUT_USER:-avf}"
            read -r -s -p "Set a Web GUI password (leave blank for none): " WEB_PASS
            echo ""
        fi

        AVE_DIR="$HOME/containers/ave"
        if [[ -f "$HOME/.config/containers/systemd/ave.container" ]]; then
            DETECTED_AVE="$(grep -E '^Volume=.*:/data' "$HOME/.config/containers/systemd/ave.container" | head -n1 | sed -E 's/^Volume=([^:]+):\/data.*/\1/' | sed "s|^%h|$HOME|")"
            [[ -n "$DETECTED_AVE" && -d "$DETECTED_AVE/config" ]] && AVE_DIR="$DETECTED_AVE"
        fi
        AVE_LINK="false"
        if [[ -d "$AVE_DIR/config" ]]; then
            echo "[AVF] Detected AVE installation at $AVE_DIR (enables 'Use Current AVE Preset' & queue copy)."
            AVE_LINK="true"
        fi

        echo "[AVF] Pulling pre-built container image ($IMAGE)..."
        if ! "$RUNTIME" pull "$IMAGE"; then
            echo "[AVF] Pull unavailable — building locally..."
            IMAGE="localhost/avf:latest"
            "$RUNTIME" build -t "$IMAGE" -f "$SCRIPT_DIR/Containerfile" "$SCRIPT_DIR"
        fi

        "$RUNTIME" stop avf >/dev/null 2>&1 || true
        "$RUNTIME" rm avf >/dev/null 2>&1 || true

        if [[ "$RUNTIME" == "podman" && "$(uname -s)" == "Linux" ]]; then
            read -r -p "Start AVF automatically on system boot? (Y/n): " AUTO_BOOT
            mkdir -p "$(dirname "$QUADLET_FILE")"
            {
                echo "[Unit]"
                echo "Description=AVF — Automatic Video Finder"
                echo "After=network-online.target"
                echo ""
                echo "[Container]"
                echo "Image=$IMAGE"
                echo "ContainerName=avf"
                echo "Network=pasta:--dns-forward,1.1.1.1"
                echo "PublishPort=$BIND_IP:$WEB_PORT:8489"
                echo "Volume=$DATA_DIR:/data:Z"
                echo "Volume=$MEDIA_DIR:/media:ro"
                if [[ "$AVE_LINK" == "true" ]]; then
                    echo "Volume=$AVE_DIR/config:/ave_config:ro"
                    [[ -d "$AVE_DIR/watch" ]] && echo "Volume=$AVE_DIR/watch:/ave_watch:Z"
                fi
                if [[ -n "$WEB_PASS" ]]; then
                    echo "Environment=AVF_WEB_USER=$WEB_USER"
                    echo "Environment=AVF_WEB_PASSWORD=$WEB_PASS"
                fi
                echo ""
                echo "[Service]"
                echo "Restart=on-failure"
                echo "TimeoutStartSec=120"
                echo "MemoryHigh=50%"
                echo "MemoryMax=65%"
                if [[ "${AUTO_BOOT,,}" != "n" && "${AUTO_BOOT,,}" != "no" ]]; then
                    echo ""
                    echo "[Install]"
                    echo "WantedBy=default.target"
                fi
            } > "$QUADLET_FILE"

            systemctl --user daemon-reload
            systemctl --user restart avf.service
            if [[ "${AUTO_BOOT,,}" != "n" && "${AUTO_BOOT,,}" != "no" ]]; then
                loginctl enable-linger "$USER" 2>/dev/null || true
                echo "[AVF] Enabled and started avf.service on boot."
            else
                echo "[AVF] Started avf.service (manual start only)."
            fi
        else
            RUN_ARGS=(-d --name avf --restart unless-stopped -p "$BIND_IP:$WEB_PORT:8489" -v "$DATA_DIR:/data" -v "$MEDIA_DIR:/media:ro")
            if [[ "$AVE_LINK" == "true" ]]; then
                RUN_ARGS+=(-v "$AVE_DIR/config:/ave_config:ro")
                [[ -d "$AVE_DIR/watch" ]] && RUN_ARGS+=(-v "$AVE_DIR/watch:/ave_watch")
            fi
            [[ -n "$WEB_PASS" ]] && RUN_ARGS+=(-e "AVF_WEB_USER=$WEB_USER" -e "AVF_WEB_PASSWORD=$WEB_PASS")
            "$RUNTIME" run "${RUN_ARGS[@]}" "$IMAGE" >/dev/null
        fi

        echo ""
        echo "=========================================="
        echo "  AVF is ready!                           "
        echo "  Web GUI: http://127.0.0.1:$WEB_PORT (use http://, not https:// — allow exception if browser uses HTTPS-Only Mode)     "
        echo "  Scanning root: $MEDIA_DIR (read-only)   "
        echo "=========================================="
        ;;
esac
