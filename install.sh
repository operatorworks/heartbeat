#!/bin/sh
set -eu
if [ "$#" -gt 1 ]; then
    printf 'Usage: %s [destination-directory]\n' "$0" >&2
    exit 2
fi
destination=${1:-"$HOME/.local/bin"}
mkdir -p "$destination"
source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cp "$source_dir/heartbeat" "$destination/heartbeat"
chmod 755 "$destination/heartbeat"
printf 'Installed heartbeat. Add the destination directory to PATH if needed.\n'
