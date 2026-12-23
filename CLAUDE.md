# Writzmas Jeopardy

Family Christmas Jeopardy game. Django 6.1 + Python 3.14 + SQLite, vanilla JS front end, no build step.
Runs locally on a Mac for game night; will be deployed to a DigitalOcean Droplet (nginx + gunicorn), see README.md.

## Commands

```bash
workon writzmas                       # virtualenvwrapper env (Python 3.14), cd's to the project
python manage.py runserver            # http://localhost:8000 (host login required)
python manage.py test jeopardy        # run after any change to dealing.py, views.py or models.py
python manage.py makemigrations jeopardy && python manage.py migrate
python manage.py import_bank import_data [--replace]   # load the exported bank + media
```

First-time setup: `bash setup.sh` (creates the virtualenvwrapper env `writzmas` with Python 3.14 and links it to this folder). Game night: `bash run.sh` (or `bash run.sh --lan` for the home Wi-Fi).

## Layout

- `config/settings.py`: all environment-specific settings come from env vars / `.env` (see `.env.example`). `DATA_DIR` holds `db.sqlite3` and `media/`.
- `jeopardy/models.py`: `Question` (category, value 0=Any or 100-500, is_final, used, next_game, last_year), `Media` (kind q_photo/a_photo/video; a video file is forced to kind=video on save), `Submission` + `SubmissionMedia` (family link, approved into Question), `Game` (dealt board JSON, played slots, teams, wagers, practice flag; newest row = current game).
- `jeopardy/dealing.py`: the dealing rules as pure Python on `Q` dataclasses. Keep the rules in the module docstring in sync with the code, and add a test in `jeopardy/tests.py` for any rule change.
- `jeopardy/views.py`: pages (game, bank, public submit form) plus a small JSON API under `/api/` used by the JS; `serve_media` serves `/media/` with HTTP Range support (needed for Safari video) when `SERVE_MEDIA` is on.
- `jeopardy/static/jeopardy/`: `game.js` (board, scoring, Final Jeopardy, practice), `clue.js` (clue screen shared with bank previews, CSRF-aware `post()`), `bank.js`, `game.css`.
- `jeopardy/admin.py`: add/edit questions with media inlines; bulk actions.
- `deploy/`: nginx, systemd and production `.env` templates.

## Conventions

- Host pages and every `/api/` view are `@staff_member_required`; only `/submit/<SUBMIT_TOKEN>/` is public. Keep it that way.
- Board slot keys are `"<column>|<value>"` (e.g. `"2|300"`) plus `"final"`.
- Opening a square marks the question used unless `Game.practice` is true.
- Videos are shown before photos on the question screen.
- Escape anything inserted into HTML in JS (`Clue.esc`).
- Don't commit `.env`, `data/` or `import_data/` (see `.gitignore`).
- Look: Jeopardy TV style. Blue tiles, gold Oswald values, white Bitter clue text. Keep the TV screen readable from across a room.
