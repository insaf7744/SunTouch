#!/bin/zsh
set -eu
cd "$(dirname "$0")"
# Каждая репетиция получает свой файл. Рабочая адресная книга не меняется.
mkdir -p instance/demos
folder=$(mktemp -d "instance/demos/$(date +%Y%m%d-%H%M%S)-XXXXXX")
export SUNTOUCH_DB="$folder/suntouch.db"
export SUNTOUCH_DEMO=1
export SUNTOUCH_EXPLAIN=1
export PORT=0
echo "База этой репетиции — $SUNTOUCH_DB"
exec ./Start.command
