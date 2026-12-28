import json
import mimetypes
import os
import re

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.db import transaction
from django.http import (FileResponse, Http404, HttpResponse, HttpResponseNotAllowed, JsonResponse)
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils._os import safe_join
from django.views.decorators.http import require_POST

from .dealing import deal_from_db
from .forms import SubmissionForm
from .models import Game, MediaKind, Question, Submission, SubmissionMedia

DEFAULT_TEAMS = [{"name": "Team 1", "score": 0}, {"name": "Team 2", "score": 0}, {"name": "Team 3", "score": 0}]


def _body(request):
    try:
        return json.loads(request.body or b"{}")
    except ValueError:
        return {}


def _current_game():
    return Game.objects.first()


def _game_payload(game):
    if not game:
        return {"game": None, "questions": {}}
    ids = set(game.board.get("grid", {}).values())
    if game.board.get("final"):
        ids.add(game.board["final"])
    qs = Question.objects.filter(id__in=ids).prefetch_related("media")
    return {
        "game": {
            "id": game.id, "board": game.board, "played": game.played, "teams": game.teams,
            "wagers": game.wagers, "practice": game.practice,
        },
        "questions": {str(q.id): q.as_clue() for q in qs},
    }


# ---------- pages ----------

@staff_member_required
def game_page(request):
    return render(request, "jeopardy/game.html")


@staff_member_required
def bank_page(request):
    questions = list(Question.objects.prefetch_related("media"))
    groups = {}
    for q in questions:
        groups.setdefault("★ Final Jeopardy" if q.is_final else q.category, []).append(q)
    ordered = sorted(groups.items(), key=lambda kv: (kv[0].startswith("★"), kv[0].lower()))
    group_list = []
    for name, qs in ordered:
        unused = sum(1 for q in qs if not q.used)
        group_list.append({"name": name, "questions": qs, "unused": unused, "final": name.startswith("★")})
    submissions = Submission.objects.prefetch_related("media")
    submit_url = request.build_absolute_uri(reverse("submit", args=[settings.SUBMIT_TOKEN]))
    clues = {q.id: q.as_clue() for q in questions}
    for s in submissions:
        clues[f"s{s.id}"] = _submission_clue(s)
    return render(request, "jeopardy/bank.html", {
        "groups": group_list, "submissions": submissions, "submit_url": submit_url,
        "used_count": sum(1 for q in questions if q.used),
        "board_count": sum(1 for q in questions if not q.is_final),
        "final_count": sum(1 for q in questions if q.is_final),
        "category_count": len({q.category for q in questions if not q.is_final}),
        "clues": clues,
    })


def _submission_clue(s):
    def urls(kind):
        return [m.file.url for m in s.media.all() if m.kind == kind]
    return {"id": f"s{s.id}", "category": s.category, "value": s.value, "final": s.is_final, "q": s.question,
            "a": s.answer, "link": "", "qPhotos": urls(MediaKind.Q_PHOTO), "aPhotos": urls(MediaKind.A_PHOTO),
            "videos": urls(MediaKind.VIDEO)}


def submit_page(request, token):
    if token != settings.SUBMIT_TOKEN:
        raise Http404
    categories = sorted(set(Question.objects.filter(is_final=False).values_list("category", flat=True)))
    if request.method == "POST":
        form = SubmissionForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                sub = form.save()
                order = 0
                for field, kind in (("q_photos", MediaKind.Q_PHOTO), ("a_photos", MediaKind.A_PHOTO),
                                    ("videos", MediaKind.VIDEO)):
                    for f in form.cleaned_data[field]:
                        SubmissionMedia.objects.create(submission=sub, kind=kind, file=f, order=order)
                        order += 1
            request.session["submitter"] = sub.submitter
            return redirect(f"{reverse('submit', args=[token])}?sent=1")
    else:
        form = SubmissionForm(initial={"submitter": request.session.get("submitter", "")})
    return render(request, "jeopardy/submit.html", {
        "form": form, "categories": categories, "sent": request.GET.get("sent") == "1",
        "max_photo": settings.MAX_PHOTO_MB, "max_video": settings.MAX_VIDEO_MB,
    })


# ---------- game API (JSON) ----------

@staff_member_required
def api_game(request):
    return JsonResponse(_game_payload(_current_game()))


@staff_member_required
@require_POST
def api_new_game(request):
    data = _body(request)
    old = _current_game()
    teams = [{"name": t.get("name", "Team"), "score": 0} for t in (old.teams if old else DEFAULT_TEAMS)]
    board = deal_from_db()
    game = Game.objects.create(board=board.as_json(), teams=teams or DEFAULT_TEAMS,
                               practice=bool(data.get("practice")))
    return JsonResponse(_game_payload(game))


@staff_member_required
@require_POST
def api_save(request):
    """Save scores, team names and wagers (called as the host plays)."""
    game = _current_game()
    if not game:
        raise Http404
    data = _body(request)
    if isinstance(data.get("teams"), list):
        game.teams = [{"name": str(t.get("name", ""))[:40], "score": int(t.get("score", 0))} for t in data["teams"]][:8]
    if isinstance(data.get("wagers"), dict):
        game.wagers = {str(k): str(v)[:7] for k, v in data["wagers"].items()}
    if "practice" in data:
        game.practice = bool(data["practice"])
    game.save()
    return JsonResponse({"ok": True})


@staff_member_required
@require_POST
def api_open(request):
    """A square (or Final Jeopardy) was opened: mark it played and, unless practicing, used."""
    game = _current_game()
    if not game:
        raise Http404
    slot = str(_body(request).get("slot", ""))
    qid = game.board.get("final") if slot == "final" else game.board.get("grid", {}).get(slot)
    if not qid:
        raise Http404
    if slot not in game.played:
        game.played.append(slot)
        game.save(update_fields=["played"])
    if not game.practice:
        q = Question.objects.filter(id=qid, used=False).first()
        if q:
            q.mark_used()
    return JsonResponse({"ok": True})


# ---------- bank API ----------

TOGGLES = {"used", "next_game", "last_year"}


@staff_member_required
@require_POST
def api_toggle(request, pk):
    q = get_object_or_404(Question, pk=pk)
    data = _body(request)
    field, value = data.get("field"), bool(data.get("value"))
    if field not in TOGGLES:
        return JsonResponse({"error": "unknown field"}, status=400)
    if field == "used":
        q.mark_used(value)
    else:
        setattr(q, field, value)
        q.save(update_fields=[field, "updated"])
    return JsonResponse({"ok": True})


@staff_member_required
@require_POST
def api_reset_used(request):
    n = Question.objects.filter(used=True).update(used=False, used_at=None)
    return JsonResponse({"ok": True, "reset": n})  # year_played is preserved for history


@staff_member_required
@require_POST
def api_submission(request, pk, action):
    sub = get_object_or_404(Submission, pk=pk)
    if action == "approve":
        q = sub.approve()
        return JsonResponse({"ok": True, "question": q.id})
    if action == "delete":
        for m in sub.media.all():
            m.file.delete(save=False)
        sub.delete()
        return JsonResponse({"ok": True})
    raise Http404


# ---------- media with byte ranges (local use) ----------

_RANGE = re.compile(r"bytes=(\d*)-(\d*)")


def serve_media(request, path):
    """Serve uploaded files with HTTP Range support so Safari/iPhone can play videos.

    Only used when SERVE_MEDIA is on (your Mac). On a server nginx serves /media/.
    """
    if request.method not in ("GET", "HEAD"):
        return HttpResponseNotAllowed(["GET", "HEAD"])
    try:
        full = safe_join(settings.MEDIA_ROOT, path)
    except Exception:
        raise Http404
    if not os.path.isfile(full):
        raise Http404
    size = os.path.getsize(full)
    ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
    m = _RANGE.match(request.headers.get("Range", ""))
    if m and (m.group(1) or m.group(2)):
        if m.group(1):
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
        else:
            start, end = max(size - int(m.group(2)), 0), size - 1
        end = min(end, size - 1)
        if start > end:
            resp = HttpResponse(status=416)
            resp["Content-Range"] = f"bytes */{size}"
            return resp
        with open(full, "rb") as fh:
            fh.seek(start)
            chunk = fh.read(end - start + 1)
        resp = HttpResponse(chunk, status=206, content_type=ctype)
        resp["Content-Range"] = f"bytes {start}-{end}/{size}"
    else:
        resp = FileResponse(open(full, "rb"), content_type=ctype)
        resp["Content-Length"] = str(size)
    resp["Accept-Ranges"] = "bytes"
    return resp
