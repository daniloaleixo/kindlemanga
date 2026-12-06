#!/bin/sh
# Installs the kindlemanga launcher and config skeleton.
set -eu

IMAGE=${KINDLEMANGA_IMAGE:-ghcr.io/daniloaleixo/kindlemanga:latest}
CFG=${XDG_CONFIG_HOME:-$HOME/.config}/kindlemanga
BIN=$HOME/.local/bin
HERE=$(cd "$(dirname "$0")" && pwd)

if ! command -v docker >/dev/null 2>&1; then
  echo "error: docker is not installed or not on your PATH; install Docker first" >&2
  exit 1
fi

mkdir -p "$BIN" "$CFG/sources" "$CFG/kindlegen"
if [ -f "$HERE/bin/kindlemanga" ]; then
  cp "$HERE/bin/kindlemanga" "$BIN/kindlemanga"
else
  # Run through a pipe: there is no clone next to the script, so download the launcher.
  if ! command -v curl >/dev/null 2>&1; then
    echo "error: curl is required to download the launcher" >&2
    exit 1
  fi
  curl -fsSL -o "$BIN/kindlemanga" \
    "https://raw.githubusercontent.com/daniloaleixo/kindlemanga/${KINDLEMANGA_REF:-main}/bin/kindlemanga"
fi
chmod +x "$BIN/kindlemanga"

case ":$PATH:" in
  *":$BIN:"*) ;;
  *) echo "warning: $BIN is not on your PATH; add it to use 'kindlemanga'" >&2 ;;
esac

if [ ! -e "$CFG/config.toml" ]; then
  cat > "$CFG/config.toml" <<'CONF'
# kindlemanga configuration. Uncomment a line to change it.
# source = "Mangapill"
# device = "K810"      # KCC device profile
# format = "MOBI"      # MOBI, EPUB, CBZ, KFX or PDF
# manga = true         # right-to-left reading
# batch = 10           # chapters converted per batch
CONF
fi

echo "Put the Linux kindlegen binary at: $CFG/kindlegen/kindlegen"
docker pull --platform linux/amd64 "$IMAGE"
