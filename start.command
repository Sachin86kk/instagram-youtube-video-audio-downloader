#!/bin/bash
set -e
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
missing=()
for tool in python3 yt-dlp ffmpeg deno; do
  if ! command -v "$tool" >/dev/null; then
    if [ "$tool" = python3 ]; then missing+=(python); else missing+=("$tool"); fi
  fi
done
if [ "${#missing[@]}" -gt 0 ]; then
  if ! command -v brew >/dev/null; then
    echo "Install Homebrew from https://brew.sh then run this command again."
    exit 1
  fi
  echo "Required Homebrew packages: ${missing[*]}"
  read -r -p "Install these packages now? [y/N] " answer
  [[ "$answer" =~ ^[Yy]$ ]] || exit 1
  brew install "${missing[@]}"
fi
exec python3 app.py
