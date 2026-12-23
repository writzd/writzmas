# Writzmas Jeopardy (Django + SQLite)

The family Jeopardy game, rebuilt as a Django app. It does everything the web-page version did:

- **Game board** with team scoring, Final Jeopardy with wagers, keyboard control (Space = next, Esc = board)
- **Videos first**: a question with a video opens on the video; *Show photos* switches to the stills
- **Dealing rules**: *Next game* questions always make the board; then new questions with video, new
  questions, and *Last year* questions only when needed; a *Random* column soaks up leftovers
- **Used tracking**: opening a square marks it used, so it's skipped next time
- **Practice mode**: tick *Practice* (or deal a practice game) and nothing gets marked used
- **Question bank** page: *Next game / Last year / Used* checkboxes, *Preview*, *Reset all used*
- **Family link**: a public form (no accounts) where anyone can send in a question with photos/videos.
  Nothing goes in the game until you click *Add to bank*
- **Django admin** at `/admin/` for adding and editing questions and their photos/videos

All 93 questions and their photos and videos are in `import_data/` and load during setup.

---

## Run it on your Mac

You need **Python 3.14** (`brew install python@3.14`) and **virtualenvwrapper**
(`pip3 install virtualenvwrapper`, with `source $(which virtualenvwrapper.sh)` in `~/.zshrc`).

**Put the folder somewhere outside iCloud Drive first** (for example `~/Projects/writzmas`).

```bash
cd ~/Projects/writzmas
bash setup.sh        # one time: makes the `writzmas` virtualenv (Python 3.14), installs Django 6.1,
                     # creates the database, imports the bank, asks for a host login
workon writzmas      # from then on: activates the env and cd's to the project
bash run.sh          # every game night (or: python manage.py runserver)
```

`VENV_NAME=jeopardy bash setup.sh` uses a different env name. If you already had a `writzmas` env
on an older Python, `rmvirtualenv writzmas` and run setup again.

Open **http://localhost:8000** in Safari or Chrome and sign in with the host login.

- **Question bank:** http://localhost:8000/bank/
- **Admin (add/edit questions):** http://localhost:8000/admin/
- **Family link:** http://localhost:8000/submit/family/ (change `family` via `SUBMIT_TOKEN` in `.env`)

### Letting the family reach it at home

`bash run.sh --lan` starts the server for your whole Wi-Fi and prints the address to use
(for example `http://192.168.1.20:8000/submit/family/`). It only works while your Mac is on and running.
To let people send in questions from anywhere, deploy it (below).

### Handy commands

```bash
workon writzmas
python manage.py test jeopardy          # run the tests
python manage.py createsuperuser        # another host login
python manage.py import_bank import_data --replace   # start over from the exported bank
```

The database and all uploaded media live in `data/` (`data/db.sqlite3`, `data/media/`).
**Back up that folder** and you've backed up the whole game.

---

## Deploy to DigitalOcean (when you're ready)

Use a **Droplet** (a small Ubuntu server, the $6/month size is plenty), not App Platform:
App Platform's disk is wiped on every deploy, and the SQLite database and media need a disk that stays.

1. **Create the droplet:** Ubuntu 24.04, Basic, 1 GB RAM, with your SSH key. Point a domain
   (e.g. `jeopardy.yourdomain.com`) at its IP with an A record.

2. **Install the basics** (as root on the droplet):
   ```bash
   apt update && apt install -y nginx
   # Python 3.14: Ubuntu 24.04 ships 3.12, so add it from the deadsnakes PPA:
   add-apt-repository -y ppa:deadsnakes/ppa && apt install -y python3.14 python3.14-venv
   adduser --system --group --home /srv/writzmas writzmas
   mkdir -p /var/lib/writzmas && chown writzmas:www-data /var/lib/writzmas && chmod 750 /var/lib/writzmas
   ```

3. **Copy the project up** from your Mac (this includes the code and `import_data/`, but leaves out
   your local database):
   ```bash
   rsync -av --exclude .venv --exclude data --exclude .env ~/Projects/writzmas/ root@YOUR_IP:/srv/writzmas/
   ```
   *Or* copy your Mac's `data/` folder too (`rsync -av data/ root@YOUR_IP:/var/lib/writzmas/`) to carry
   over everything, including what's been marked used and any new questions.

4. **Set it up:**
   ```bash
   cd /srv/writzmas
   cp deploy/env.production.example .env && nano .env     # fill in the secret key, domain, SUBMIT_TOKEN
   python3.14 -m venv .venv && .venv/bin/pip install -r requirements.txt   # on the server a plain .venv is simplest
   chown -R writzmas:www-data /srv/writzmas
   sudo -u writzmas .venv/bin/python manage.py migrate
   sudo -u writzmas .venv/bin/python manage.py collectstatic --noinput
   sudo -u writzmas .venv/bin/python manage.py import_bank import_data   # skip if you copied data/
   sudo -u writzmas .venv/bin/python manage.py createsuperuser
   ```

5. **Start it:**
   ```bash
   cp deploy/gunicorn.service /etc/systemd/system/writzmas.service
   systemctl enable --now writzmas
   cp deploy/nginx.conf /etc/nginx/sites-available/writzmas   # edit server_name first
   ln -s /etc/nginx/sites-available/writzmas /etc/nginx/sites-enabled/
   nginx -t && systemctl reload nginx
   apt install -y certbot python3-certbot-nginx && certbot --nginx -d jeopardy.yourdomain.com
   ```

6. Open `https://jeopardy.yourdomain.com`, sign in, and send the family
   `https://jeopardy.yourdomain.com/submit/<your SUBMIT_TOKEN>/`.

**Updating later:** rsync the code again (same command as step 3), then
`systemctl restart writzmas` (and `collectstatic` if CSS/JS changed).

**Backups:** turn on DigitalOcean's droplet backups, or periodically copy `/var/lib/writzmas` home.

---

## How it's put together

| File | What it does |
|---|---|
| `jeopardy/models.py` | `Question`, `Media` (photos/videos), `Submission` (family link), `Game` (the dealt board, scores, practice flag) |
| `jeopardy/dealing.py` | The dealing rules, in plain Python (tested in `jeopardy/tests.py`) |
| `jeopardy/views.py` | Pages, the small JSON API the game screen uses, and a media view with byte ranges for Safari video |
| `jeopardy/static/jeopardy/` | `game.js` (board), `clue.js` (clue screen, shared with previews), `bank.js`, `game.css` |
| `jeopardy/admin.py` | Admin with photo/video inlines, bulk actions (mark unused, tick Next game, approve submissions) |
| `jeopardy/management/commands/import_bank.py` | Loads `import_data/` |
| `deploy/` | nginx, systemd and production `.env` templates |

**Videos:** iPhone videos are often HEVC `.mov` files, which Safari plays but Chrome may not. Play the
game in Safari, or set the iPhone camera to *Most Compatible* (Settings › Camera › Formats).
