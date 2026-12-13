#!/bin/bash
# CLI built from source against the local server, with an isolated data dir.
# Usage: BW_PASSWORD=... CLIENTS_DIR=/path/to/clients ./cli-check.sh <server-url> <email>
set -u
# The clients checkout: CLIENTS_DIR, or a folder called clients next to this repository.
CLIENTS_DIR="$(cd "${CLIENTS_DIR:-$(dirname "$0")/../../clients}" && pwd)" || exit 1
cd "$(dirname "$0")"
SERVER="$1"; EMAIL="$2"
export BITWARDENCLI_APPDATA_DIR="${BITWARDENCLI_APPDATA_DIR:-$PWD/.cli-data}"
mkdir -p "$BITWARDENCLI_APPDATA_DIR"
bw() { node "$CLIENTS_DIR/apps/cli/build/bw.js" "$@"; }
echo "bw --version: $(bw --version)"
bw logout >/dev/null 2>&1 || true
bw config server "$SERVER"; echo "config server exit=$?"
S=$(bw login "$EMAIL" --passwordenv BW_PASSWORD --raw); RC=$?
echo "login exit=$RC session_key_length=${#S}"
[ $RC -eq 0 ] || exit $RC
bw sync --session "$S"; echo "sync exit=$?"
bw list items --session "$S" | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{const d=JSON.parse(s);console.log(d.length,"items:",d.map(i=>i.name+" / "+(i.login&&i.login.username)).join(", "))})'
bw status --session "$S" | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{const d=JSON.parse(s);console.log("status:",d.status,"serverUrl:",d.serverUrl)})'
bw logout >/dev/null; echo "logout exit=$?"
