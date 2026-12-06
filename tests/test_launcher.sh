#!/bin/sh
# Runs bin/kindlemanga with a fake docker and checks the argv it would pass.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
mkdir "$TMP/fakebin"
cat > "$TMP/fakebin/docker" <<'FAKE'
#!/bin/sh
for a in "$@"; do printf '%s\n' "$a"; done
FAKE
chmod +x "$TMP/fakebin/docker"

out=$(PATH="$TMP/fakebin:$PATH" XDG_CONFIG_HOME="$TMP/cfg" \
  KINDLEMANGA_IMAGE=img:test "$ROOT/bin/kindlemanga" get "oyasumi punpun" 1 </dev/null)

fail() { echo "FAIL: $1"; echo "$out"; exit 1; }

printf '%s\n' "$out" | grep -qx 'oyasumi punpun' || fail "query not a single argument"
# the query must come right after the image name
after=$(printf '%s\n' "$out" | sed -n '/^img:test$/{n;p;}')
[ "$after" = "get" ] || fail "image not followed by subcommand"
printf '%s\n' "$out" | sed -n '/^img:test$/,$p' | sed -n 3p | grep -qx 'oyasumi punpun' \
  || fail "query not directly after image + subcommand"
printf '%s\n' "$out" | grep -qx "$(id -u):$(id -g)" || fail "uid:gid missing"
printf '%s\n' "$out" | grep -qx -- '--user' || fail "--user missing"
printf '%s\n' "$out" | grep -qx -- '-it' && fail "-it used without a TTY"
[ -d "$TMP/cfg/kindlemanga" ] || true
echo "ok"
