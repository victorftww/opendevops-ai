#!/usr/bin/env bash
# Installs a private, unprivileged copy. Does not start a service or modify the firewall.
set -euo pipefail
umask 077
if [[ $(id -u) == 0 ]]; then echo 'Run as a normal user, not root.' >&2; exit 1; fi
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
DEST="$HOME/.local/share/opendevops-ai"
CONF="$HOME/.config/opendevops-ai"
python3 -c 'import sys; assert sys.version_info >= (3,10) and sys.platform == "linux"'
for path in "$DEST" "$CONF"; do
    if [[ -e "$path" || -L "$path" ]]; then echo "Already exists: $path; no files changed." >&2; exit 1; fi
done
mkdir -p -- "$(dirname "$DEST")" "$(dirname "$CONF")"
mkdir -m 700 -- "$DEST"
mkdir -m 700 -- "$CONF"
cp -R -- "$SRC/opendevops" "$DEST/"
cp -- "$SRC/examples/config.json" "$CONF/config.json"
python3 -c 'import secrets; print("export OPENDEVOPS_TOKEN="+secrets.token_urlsafe(32))' > "$CONF/environment"
cat > "$DEST/start.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
source "$HOME/.config/opendevops-ai/environment"
cd "$HOME/.local/share/opendevops-ai"
exec python3 -B -m opendevops --config "$HOME/.config/opendevops-ai/config.json" serve "$@"
EOF
chmod 700 "$DEST/start.sh"
printf 'Installed. Start: %s/start.sh\nToken: read privately from %s/environment\n' "$DEST" "$CONF"
