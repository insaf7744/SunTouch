#!/bin/zsh
# Для запуска двойным щелчком в Finder.
set -eu
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  echo 'Установите Python 3.11 или новее с python.org и запустите файл ещё раз.'
  exit 1
fi
if ! .venv/bin/python -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
  python3 -m venv .venv
fi
if ! .venv/bin/python -c 'from flask import Flask; from PIL import Image, ImageOps; import sqlalchemy' 2>/dev/null; then
  echo 'Готовлю окружение SunTouch…'
  if .venv/bin/python -c 'import sys, platform; sys.exit(not (sys.version_info[:2] == (3,14) and platform.machine()=="arm64"))'; then
    .venv/bin/python -m pip install --no-index --find-links vendor/mac-arm64-py314 -r requirements.txt
  else
    echo 'Для первой установки на этой версии Python нужен интернет.'
    .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
  fi
fi
echo 'Оставьте это окно открытым. Для остановки нажмите Control + C.'
export SUNTOUCH_OPEN=1
exec .venv/bin/python app.py
