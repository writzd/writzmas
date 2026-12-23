"""Load the question bank exported from the web-page version.

    python manage.py import_bank import_data            # into an empty bank
    python manage.py import_bank import_data --replace  # wipe the bank first

The folder holds questions.json and a media/ folder with the photos and videos.
"""
import json
import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from jeopardy.models import Media, MediaKind, Question


class Command(BaseCommand):
    help = "Import questions.json + media/ exported from the web-page version of the game."

    def add_arguments(self, parser):
        parser.add_argument("folder", nargs="?", default="import_data")
        parser.add_argument("--replace", action="store_true", help="Delete the current bank first.")

    def handle(self, folder, replace, **opts):
        src = Path(folder)
        data_file = src / "questions.json"
        if not data_file.exists():
            raise CommandError(f"{data_file} not found")
        rows = json.loads(data_file.read_text())

        if Question.objects.exists() and not replace:
            raise CommandError("The bank already has questions. Use --replace to wipe it and import again.")

        dest_root = Path(settings.MEDIA_ROOT) / "imported"
        copied = 0
        with transaction.atomic():
            if replace:
                Question.objects.all().delete()
            for r in rows:
                q = Question.objects.create(
                    category=r["category"], value=r.get("value") or 0, is_final=r.get("is_final", False),
                    question=r["question"], answer=r["answer"], link=r.get("link", ""),
                    used=r.get("used", False), next_game=r.get("next_game", False),
                    last_year=r.get("last_year", False), source=r.get("from_user", ""),
                )
                order = 0
                for key, kind in (("q_photos", MediaKind.Q_PHOTO), ("a_photos", MediaKind.A_PHOTO),
                                  ("videos", MediaKind.VIDEO)):
                    for rel in r.get(key, []):
                        f = src / "media" / rel
                        if not f.exists():
                            self.stderr.write(f"  missing {rel} (question: {q.question[:40]})")
                            continue
                        target = dest_root / rel
                        target.parent.mkdir(parents=True, exist_ok=True)
                        if not target.exists():
                            shutil.copy2(f, target)
                            copied += 1
                        Media.objects.create(question=q, kind=kind, order=order,
                                             file=str(target.relative_to(settings.MEDIA_ROOT)))
                        order += 1
        self.stdout.write(self.style.SUCCESS(f"Imported {len(rows)} questions and {copied} media files."))
