#!/usr/bin/env bash
# Start the game on your Mac, then open http://localhost:8000 in Safari or Chrome.
# Add --lan to let other devices on your Wi-Fi reach it (family link, iPad as remote).
cd "$(dirname "$0")"
VENV_NAME="${VENV_NAME:-writzmas}"
ACTIVATE="${WORKON_HOME:-$HOME/.virtualenvs}/$VENV_NAME/bin/activate"
if [ -z "${VIRTUAL_ENV:-}" ]; then
  if [ -f "$ACTIVATE" ]; then
    source "$ACTIVATE"
  else
    echo "Virtualenv '$VENV_NAME' not found. Run:  bash setup.sh"
    exit 1
  fi
fi
if [ "${1:-}" = "--lan" ]; then
  IP=$(ipconfig getifaddr en0 2>/dev/null || echo "your-mac-ip")
  echo "Game:        http://$IP:8000   (also http://localhost:8000)"
  echo "Family link: http://$IP:8000/submit/$(grep -E '^SUBMIT_TOKEN=' .env | cut -d= -f2)/"
  DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1,$IP,$(hostname)" python manage.py runserver 0.0.0.0:8000
else
  echo "Game: http://localhost:8000"
  python manage.py runserver 8000
fi
