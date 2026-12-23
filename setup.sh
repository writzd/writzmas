#!/usr/bin/env bash
# One-time setup on your Mac, using virtualenvwrapper and Python 3.14.
# Run from this folder:  bash setup.sh
#
# Creates the virtualenv "writzmas" (in $WORKON_HOME, usually ~/.virtualenvs) linked to this
# folder, so afterwards `workon writzmas` activates it and cd's here.
# Use a different name with:  VENV_NAME=jeopardy bash setup.sh
set -euo pipefail
cd "$(dirname "$0")"
PROJECT_DIR="$(pwd)"
VENV_NAME="${VENV_NAME:-writzmas}"
PY_VERSION="3.14"

# --- Python 3.14 -------------------------------------------------------------
PYTHON="$(command -v "python$PY_VERSION" || true)"
if [ -z "$PYTHON" ]; then
  echo "Python $PY_VERSION not found. Install it with:  brew install python@$PY_VERSION"
  echo "(or from https://www.python.org/downloads/), then run this again."
  exit 1
fi

# --- virtualenvwrapper ------------------------------------------------------
# Your shell usually exports VIRTUALENVWRAPPER_SCRIPT; otherwise look in the usual places.
WRAPPER="${VIRTUALENVWRAPPER_SCRIPT:-$(command -v virtualenvwrapper.sh || true)}"
for p in /opt/homebrew/bin/virtualenvwrapper.sh /usr/local/bin/virtualenvwrapper.sh \
         "$HOME/.local/bin/virtualenvwrapper.sh"; do
  [ -n "$WRAPPER" ] && break
  [ -f "$p" ] && WRAPPER="$p"
done
if [ -z "$WRAPPER" ] || [ ! -f "$WRAPPER" ]; then
  echo "virtualenvwrapper.sh not found. Install it with:  pip3 install virtualenvwrapper"
  echo "and add to ~/.zshrc:  source \$(which virtualenvwrapper.sh)"
  exit 1
fi
export WORKON_HOME="${WORKON_HOME:-$HOME/.virtualenvs}"
set +eu                       # virtualenvwrapper's own scripts don't run under strict mode
source "$WRAPPER"

if [ -d "$WORKON_HOME/$VENV_NAME" ]; then
  echo "Using the existing virtualenv '$VENV_NAME'"
  workon "$VENV_NAME"
  have="$(python -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
  if [ "$have" != "$PY_VERSION" ]; then
    echo "Note: '$VENV_NAME' uses Python $have, not $PY_VERSION."
    echo "To rebuild it:  rmvirtualenv $VENV_NAME  then run this script again."
  fi
else
  echo "Creating virtualenv '$VENV_NAME' with $("$PYTHON" --version)"
  mkvirtualenv -p "$PYTHON" -a "$PROJECT_DIR" "$VENV_NAME" || { echo "mkvirtualenv failed"; exit 1; }
fi
setvirtualenvproject "$VIRTUAL_ENV" "$PROJECT_DIR" >/dev/null 2>&1
set -euo pipefail

# --- project ----------------------------------------------------------------
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt
[ -f .env ] || cp .env.example .env
python manage.py migrate

if [ -f import_data/questions.json ] && ! python manage.py shell --no-imports -v 0 -c "from jeopardy.models import Question; import sys; sys.exit(0 if Question.objects.exists() else 1)"; then
  echo "Importing the question bank and media (about 150 MB)..."
  python manage.py import_bank import_data
fi
if ! python manage.py shell --no-imports -v 0 -c "from django.contrib.auth.models import User; import sys; sys.exit(0 if User.objects.filter(is_superuser=True).exists() else 1)"; then
  echo
  echo "Create the host login (you'll use it to open the game):"
  python manage.py createsuperuser || true
fi

echo
echo "All set."
echo "  workon $VENV_NAME          # activates the env and cd's to this folder"
echo "  python manage.py runserver  # or: bash run.sh"
