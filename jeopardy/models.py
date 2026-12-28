import mimetypes
from pathlib import Path

from django.db import models
from django.utils import timezone

VALUE_CHOICES = [(0, "Any"), (100, "$100"), (200, "$200"), (300, "$300"), (400, "$400"), (500, "$500")]
VIDEO_EXTS = {".mp4", ".m4v", ".mov", ".webm"}


def is_video_name(name):
    """True when a file name or upload looks like a video."""
    ext = Path(name or "").suffix.lower()
    if ext in VIDEO_EXTS:
        return True
    guessed, _ = mimetypes.guess_type(name or "")
    return bool(guessed and guessed.startswith("video/"))


class MediaKind(models.TextChoices):
    Q_PHOTO = "q_photo", "Question photo"
    A_PHOTO = "a_photo", "Answer photo"
    VIDEO = "video", "Video"


class Question(models.Model):
    category = models.CharField(max_length=80, help_text="For Final Jeopardy, the topic shown before the question.")
    value = models.PositiveSmallIntegerField(choices=VALUE_CHOICES, default=0,
                                             help_text="Leave as Any to let the game place it.")
    is_final = models.BooleanField("Final Jeopardy", default=False)
    question = models.TextField()
    answer = models.TextField()
    link = models.URLField("Album or video link", blank=True)

    used = models.BooleanField(default=False, help_text="Played already; skipped when dealing.")
    used_at = models.DateTimeField(null=True, blank=True)
    year_played = models.CharField(max_length=100, blank=True, default="", help_text="Comma-separated list of years played (e.g., 2024,2025).")
    next_game = models.BooleanField(default=False, help_text="Always put this on the next board.")
    last_year = models.BooleanField(default=False, help_text="Only used when there aren't enough new questions.")
    source = models.CharField(max_length=120, blank=True, help_text="Who sent it in, if it came from the family link.")

    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["is_final", "category", "value", "id"]

    def __str__(self):
        return f"{self.category}: {self.question[:60]}"

    def mark_used(self, used=True):
        self.used = used
        self.used_at = timezone.now() if used else None
        if used:
            current_year = str(timezone.now().year)
            years = set(self.year_played.split(",")) if self.year_played else set()
            years.discard("")
            years.add(current_year)
            self.year_played = ",".join(sorted(years))
        self.save(update_fields=["used", "used_at", "year_played", "updated"])

    def media_urls(self, kind):
        return [m.file.url for m in self.media.all() if m.kind == kind]

    @property
    def has_video(self):
        return any(m.kind == MediaKind.VIDEO for m in self.media.all())

    def as_clue(self):
        """The data the game screen needs to show this question."""
        return {
            "id": self.id,
            "category": self.category,
            "value": self.value,
            "final": self.is_final,
            "q": self.question,
            "a": self.answer,
            "link": self.link,
            "qPhotos": self.media_urls(MediaKind.Q_PHOTO),
            "aPhotos": self.media_urls(MediaKind.A_PHOTO),
            "videos": self.media_urls(MediaKind.VIDEO),
            "used": self.used,
            "nextGame": self.next_game,
            "lastYear": self.last_year,
        }


class MediaBase(models.Model):
    kind = models.CharField(max_length=10, choices=MediaKind.choices, default=MediaKind.Q_PHOTO)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        abstract = True
        ordering = ["order", "id"]

    def save(self, *args, **kwargs):
        # A video dropped into a photo slot is still a video.
        if self.file and is_video_name(self.file.name):
            self.kind = MediaKind.VIDEO
        super().save(*args, **kwargs)


class Media(MediaBase):
    question = models.ForeignKey(Question, related_name="media", on_delete=models.CASCADE)
    file = models.FileField(upload_to="questions/%Y/")

    class Meta(MediaBase.Meta):
        verbose_name_plural = "media"

    def __str__(self):
        return Path(self.file.name).name


class Submission(models.Model):
    """A question sent in through the family link, waiting for approval."""
    submitter = models.CharField("Your name", max_length=80)
    category = models.CharField(max_length=80)
    value = models.PositiveSmallIntegerField(choices=VALUE_CHOICES, default=0)
    is_final = models.BooleanField("Final Jeopardy", default=False)
    question = models.TextField()
    answer = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created"]

    def __str__(self):
        return f"{self.submitter}: {self.question[:60]}"

    def approve(self):
        """Copy into the bank (files included) and remove the submission."""
        q = Question.objects.create(
            category=self.category.strip(), value=0 if self.is_final else self.value, is_final=self.is_final,
            question=self.question, answer=self.answer, source=self.submitter,
        )
        for m in self.media.all():
            # Point the new row at the same file on disk (deleting rows never deletes files).
            Media.objects.create(question=q, kind=m.kind, order=m.order, file=m.file.name)
        self.delete()
        return q


class SubmissionMedia(MediaBase):
    submission = models.ForeignKey(Submission, related_name="media", on_delete=models.CASCADE)
    file = models.FileField(upload_to="submissions/%Y/")


class Game(models.Model):
    """One dealt board. The newest one is the game on screen."""
    board = models.JSONField(default=dict)    # {"cats": [...], "grid": {"0|100": qid}, "final": qid}
    played = models.JSONField(default=list)   # slot keys like "2|300", plus "final"
    teams = models.JSONField(default=list)    # [{"name": "Team 1", "score": 0}]
    wagers = models.JSONField(default=dict)
    practice = models.BooleanField(default=False, help_text="Practice games don't mark questions used.")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]
        get_latest_by = "created"

    def __str__(self):
        return f"Game {self.created:%Y-%m-%d %H:%M}{' (practice)' if self.practice else ''}"
