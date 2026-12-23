import random

from django.test import TestCase
from django.urls import reverse

from .dealing import Q, deal
from .models import Game, Question


def bank(spec, start=1):
    """spec: list of (category, count, kwargs) -> list of Q."""
    out, i = [], start
    for cat, n, kw in spec:
        for _ in range(n):
            out.append(Q(id=i, category=cat, **kw))
            i += 1
    return out


class DealingTests(TestCase):
    def test_five_full_columns(self):
        qs = bank([(c, 6, {}) for c in "ABCDEF"])
        for seed in range(50):
            b = deal(qs, random.Random(seed))
            self.assertEqual(len(b.cats), 5)
            self.assertEqual(len(b.grid), 25)
            self.assertEqual(len(set(b.grid.values())), 25)
            self.assertNotIn("Random", b.cats)

    def test_used_questions_skipped(self):
        qs = bank([("A", 5, {}), ("A", 5, {"used": True}), ("B", 5, {}), ("C", 5, {}), ("D", 5, {}), ("E", 5, {})])
        used = {q.id for q in qs if q.used}
        b = deal(qs, random.Random(1))
        self.assertFalse(used & set(b.grid.values()))

    def test_next_game_always_on_board(self):
        qs = bank([(c, 6, {}) for c in "ABCDEF"]) + bank([("Bobby", 3, {"next_game": True})], start=100)
        for seed in range(100):
            ids = set(deal(qs, random.Random(seed)).grid.values())
            self.assertTrue({100, 101, 102} <= ids)

    def test_extra_next_game_not_forced_into_random(self):
        qs = bank([(c, 6, {}) for c in "ABCD"]) + bank([("Bobby", 8, {"next_game": True})], start=100)
        for seed in range(50):
            b = deal(qs, random.Random(seed))
            self.assertIn("Bobby", b.cats)
            self.assertNotIn("Random", b.cats)
            self.assertEqual(sum(1 for v in b.grid.values() if v >= 100), 5)

    def test_videos_preferred_and_last_year_last(self):
        qs = (bank([("A", 3, {"last_year": True}), ("A", 3, {"has_video": True}), ("A", 3, {})])
              + bank([(c, 5, {}) for c in "BCDE"], start=50))
        for seed in range(50):
            ids = set(deal(qs, random.Random(seed)).grid.values())
            self.assertTrue({4, 5, 6} <= ids)          # all A videos
            self.assertFalse({1, 2, 3} & ids)          # no last-year A

    def test_random_column_from_short_categories(self):
        qs = bank([(c, 5, {}) for c in "ABCD"] + [("X", 3, {}), ("Y", 2, {})])
        b = deal(qs, random.Random(3))
        self.assertEqual(b.cats[-1], "Random")
        self.assertEqual(len(b.grid), 25)

    def test_set_value_lands_in_its_row(self):
        qs = bank([(c, 5, {}) for c in "ABCDE"])
        qs[0].value = 500
        b = deal(qs, random.Random(2))
        col = b.cats.index("A")
        self.assertEqual(b.grid[f"{col}|500"], qs[0].id)

    def test_final_prefers_next_game(self):
        qs = bank([(c, 5, {}) for c in "ABCDE"]) + [Q(id=900, category="F", is_final=True),
                                                       Q(id=901, category="F", is_final=True, next_game=True)]
        self.assertEqual(deal(qs, random.Random(0)).final, 901)


class ViewTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        self.user = User.objects.create_superuser("host", "h@example.com", "pw-for-tests")
        for c in "ABCDE":
            for i in range(5):
                Question.objects.create(category=c, question=f"{c}{i}?", answer="x")

    def test_game_requires_login(self):
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_new_game_and_practice(self):
        self.client.force_login(self.user)
        r = self.client.post("/api/game/new/", {"practice": True}, content_type="application/json")
        self.assertEqual(len(r.json()["game"]["board"]["grid"]), 25)
        g = Game.objects.first()
        self.client.post("/api/game/open/", {"slot": "0|100"}, content_type="application/json")
        self.assertEqual(Question.objects.filter(used=True).count(), 0)   # practice: nothing used
        g.practice = False
        g.save()
        self.client.post("/api/game/open/", {"slot": "0|200"}, content_type="application/json")
        self.assertEqual(Question.objects.filter(used=True).count(), 1)

    def test_submit_link(self):
        from django.conf import settings
        self.assertEqual(self.client.get("/submit/wrong/").status_code, 404)
        url = reverse("submit", args=[settings.SUBMIT_TOKEN])
        r = self.client.post(url, {"submitter": "Aunt Sue", "category": "A", "value": 0,
                                   "question": "Q?", "answer": "A"})
        self.assertEqual(r.status_code, 302)
        from .models import Submission
        s = Submission.objects.get()
        q = s.approve()
        self.assertEqual(q.source, "Aunt Sue")
        self.assertFalse(Submission.objects.exists())
