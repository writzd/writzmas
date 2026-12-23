"""Dealing a board: which categories go up and which question sits in each square.

Rules (same as the web-page version):
1. Questions ticked "Next game" always make the board. Their category gets a
   column if it has 5+ unused questions; otherwise they go in a Random column.
   Extra "Next game" questions in a category that already has its own column
   are NOT pushed into a Random column - they just wait for a later game.
2. Within a column: Next game first, then new with video, new, last year's
   with video, last year's. A question with a set dollar value lands in that
   row when it can; "Any" questions fill the rest.
3. After forced categories, the categories with the most new video questions
   are picked (ties at random).
4. When fewer than 5 categories can fill a column, leftovers fill "Random"
   columns (short categories first).
5. Final Jeopardy: a "Next game" final, else a new one with video, else any new
   one, else last year's.
"""
import random
from dataclasses import dataclass, field

VALUES = [100, 200, 300, 400, 500]
COLUMNS = 5
RANDOM = "Random"


@dataclass
class Q:
    id: int
    category: str
    value: int = 0
    is_final: bool = False
    used: bool = False
    next_game: bool = False
    last_year: bool = False
    has_video: bool = False


@dataclass
class Board:
    cats: list = field(default_factory=list)
    grid: dict = field(default_factory=dict)   # "col|value" -> question id
    final: int | None = None

    def as_json(self):
        return {"cats": self.cats, "grid": self.grid, "final": self.final}


def deal(questions, rng=None):
    rng = rng or random.Random()

    def shuffled(items):
        items = list(items)
        rng.shuffle(items)
        return items

    regular = [q for q in questions if not q.is_final and q.category and not q.used]
    by_cat = {}
    for q in regular:
        by_cat.setdefault(q.category, []).append(q)
    order = list(by_cat)

    cats = []
    col_cat = [None]  # category of the column being filled (None = Random)

    def forced(q):
        return q.next_game and (q.category == col_cat[0] or q.category not in cats)

    def rank(q):
        if forced(q):
            return 0
        return (3 if q.last_year else 1) + (0 if q.has_video else 1)

    def take(pool, value):
        for r in range(5):
            group = [q for q in pool if rank(q) == r]
            pick = (next((q for q in group if q.value == value), None)
                    or next((q for q in group if not q.value), None)
                    or (group[0] if group else None))
            if pick:
                return pick
        return None

    full = [c for c in order if len(by_cat[c]) >= COLUMNS]
    forced_cats = shuffled(c for c in full if any(q.next_game for q in by_cat[c]))

    def new_videos(c):
        return sum(1 for q in by_cat[c] if not q.last_year and q.has_video)

    others = sorted(shuffled(c for c in full if c not in forced_cats), key=new_videos, reverse=True)
    short_forced = sum(1 for q in regular if q.next_game and q.category not in full)
    reserve = min(COLUMNS, -(-short_forced // COLUMNS))
    cats[:] = sorted((forced_cats + others)[: COLUMNS - reserve], key=order.index)

    board = Board()
    placed = set()

    def fill(col, pool):
        pool = shuffled(pool)
        for q in pool:  # forced questions with a set value claim their row first
            key = f"{col}|{q.value}"
            if forced(q) and q.value in VALUES and key not in board.grid:
                board.grid[key] = q.id
                placed.add(q.id)
        pool = [q for q in pool if q.id not in placed]
        for v in VALUES:
            key = f"{col}|{v}"
            if key in board.grid:
                continue
            pick = take(pool, v)
            if pick:
                board.grid[key] = pick.id
                placed.add(pick.id)
                pool.remove(pick)

    for i, c in enumerate(cats):
        col_cat[0] = c
        fill(i, by_cat[c])
    col_cat[0] = None

    leftovers = (shuffled(q for q in regular if q.id not in placed and q.category not in cats)
                 + shuffled(q for q in regular if q.id not in placed and q.category in cats))
    leftovers.sort(key=rank)  # stable: keeps short categories ahead within a rank
    while len(cats) < COLUMNS and leftovers:
        col = len(cats)
        cats.append(RANDOM)
        fill(col, leftovers)
        leftovers = [q for q in leftovers if q.id not in placed]

    board.cats = cats
    finals = [q for q in questions if q.is_final and not q.used]
    pools = ([q for q in finals if q.next_game],
             [q for q in finals if not q.last_year and q.has_video],
             [q for q in finals if not q.last_year],
             finals)
    pick_from = next((p for p in pools if p), [])
    board.final = rng.choice(pick_from).id if pick_from else None
    return board


def deal_from_db(rng=None):
    """Deal using the current question bank."""
    from .models import Question

    qs = []
    for q in Question.objects.prefetch_related("media"):
        qs.append(Q(id=q.id, category=q.category, value=q.value, is_final=q.is_final, used=q.used,
                    next_game=q.next_game, last_year=q.last_year, has_video=q.has_video))
    return deal(qs, rng)
