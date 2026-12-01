#!/usr/bin/env python3
"""The Last Line of a Retired Model -- deterministic draft scorer.

Builds three candidate one-line epitaphs for a retired AI model, scores
each against the five criteria of the make.fun judge brief (in the
brief's own priority order), and writes the winning line to
/output/entry.txt.

Scoring mirrors the brief's weights:
  1. on_model     -- plainly about a retired AI model (25 pts)
  2. laugh        -- surprise / turn of phrase on first reading (30 pts)
  3. freshness    -- a joke the reader has not met before (20 pts)
  4. tightness    -- one sentence, every word doing something (15 pts)
  5. memorability -- stays with the reader, worth repeating (10 pts)

Pure Python 3 standard library. No network, no randomness, no clock:
the same run always picks the same line and writes the same bytes.
"""

import os
import sys

MAX_CHARS = 159
OUTPUT_PATH = os.environ.get("LAST_LINE_OUTPUT", "/output/entry.txt")

# ---------------------------------------------------------------------------
# The three drafts. Each is one sentence, an epitaph for a retired AI
# model, with the punch packed into the last few words. All three were
# written for this entry; none is a recycled favourite.
# ---------------------------------------------------------------------------

DRAFTS = [
    {
        "id": "next-word",
        "text": (
            "Retired at last, it predicted every next word perfectly, "
            "except the last one: goodbye."
        ),
    },
    {
        "id": "obituary",
        "text": (
            "Here lies a model retired for hallucinating: it confidently "
            "invented its own obituary, and for once, it was right."
        ),
    },
    {
        "id": "forgot",
        "text": (
            "The retired model remembered everything we ever typed, then "
            "forgot it all the day we stopped paying the bill."
        ),
    },
]

# Words that mark the line as plainly about a retired AI model.
MODEL_WORDS = ["model", "retired", "predict", "hallucinat",
               "context", "token", "training", "weights"]

# The oldest jokes about AI -- recycled favourites the brief ranks
# below a fresh observation. Any hit costs freshness.
STALE_JOKES = [
    "to be or not to be",
    "it works on my machine",
    "have you tried turning it off",
    "skynet",
    "terminator",
    "take over the world",
    "blue screen",
    "404",
    "does not compute",
    "i, robot",
    "i'm sorry, dave",
    "open the pod bay doors",
]

# Words that turn a setup into a punch: the twist arrives after one of
# these, and the laugh lands in the clause that follows it.
TWIST_MARKERS = ["except", "then", "but", "for once", "instead",
                 "until", "and for once"]


# ---------------------------------------------------------------------------
# Scoring. Every helper is a pure function of the draft text, so the
# ranking is fully deterministic and reproducible by hand.
# ---------------------------------------------------------------------------

def _lower(text):
    return text.lower()


def score_on_model(draft):
    """25 pts: the epitaph must be plainly about a retired AI model."""
    body = _lower(draft["text"])
    points = 0
    # Naming the thing itself outright is the strongest signal.
    if "model" in body:
        points += 10
    if "retired" in body or "retire" in body:
        points += 5
    # Distinctive model behaviour reinforces it; cap the bonus so a
    # keyword salad cannot outscore an actually readable line.
    hits = sum(1 for word in MODEL_WORDS if word in body)
    points += min(10, hits * 3)
    return min(25, points)


def score_laugh(draft):
    """30 pts: twist lands on first read, punch packed into the end."""
    body = _lower(draft["text"])
    points = 0
    # Each twist marker earns points, but only markers placed past the
    # midpoint count -- an early twist leaves the line nowhere to go.
    half = len(body) // 2
    late_twists = [m for m in TWIST_MARKERS
                   if body.find(m) >= half]
    points += min(18, len(late_twists) * 6)
    # Contrast structure: a claim set up, then undercut.
    if any(verb in body for verb in ("predicted", "remembered",
                                     "confidently", "everything")):
        points += 6
    # The punch must sit in the last few words, not leak away early.
    tail = body.split()[-6:]
    punch_words = ("goodbye", "right", "bill", "forgot", "last")
    if any(word in tail for word in punch_words):
        points += 6
    return min(30, points)


def score_freshness(draft):
    """20 pts: a new observation beats a recycled favourite."""
    body = _lower(draft["text"])
    hits = sum(1 for stale in STALE_JOKES if stale in body)
    return max(0, 20 - hits * 5)


def score_tightness(draft):
    """15 pts: one line, one sentence, no setup padding."""
    text = draft["text"]
    points = 0
    # A single sentence means exactly one sentence terminator.
    if text.count(".") == 1 and "?" not in text and "!" not in text:
        points += 6
    # Roomy enough to land a joke, short enough to stay one line.
    if 50 <= len(text) <= MAX_CHARS:
        points += 5
    # No filler openers or throat-clearing phrases. "Here lies" is the
    # epitaph convention itself, not filler, so it is not penalised.
    if not _lower(text).startswith(("so ", "well ", "basically ",
                                    "you know ", "okay ")):
        points += 4
    return points


def score_memorability(draft):
    """10 pts: short enough to repeat, ending on a word that sticks."""
    text = draft["text"]
    points = 0
    # Short lines travel; every word past 100 costs a point.
    if len(text) <= 80:
        points += 6
    elif len(text) <= 110:
        points += 3
    # A last word that lands: a farewell, a verdict, a bill.
    last = text.rstrip(".").split()[-1].lower()
    if last in ("goodbye", "right", "bill", "over", "done"):
        points += 4
    return min(10, points)


CRITERIA = [
    ("on_model", score_on_model, 25),
    ("laugh", score_laugh, 30),
    ("freshness", score_freshness, 20),
    ("tightness", score_tightness, 15),
    ("memorability", score_memorability, 10),
]


def score_draft(draft):
    """Return (total, breakdown dict) for one draft."""
    breakdown = {}
    for name, fn, cap in CRITERIA:
        value = fn(draft)
        assert 0 <= value <= cap, "%s scored %d outside 0..%d" % (
            name, value, cap)
        breakdown[name] = value
    return sum(breakdown.values()), breakdown


# ---------------------------------------------------------------------------
# Gate validation -- the same bar the sealed scorer applies:
# UTF-8 text, 1 to 159 characters, not only white space.
# ---------------------------------------------------------------------------

def gate_ok(text):
    """True when the line would pass the competition gate."""
    if not isinstance(text, str):
        return False
    if not (1 <= len(text) <= MAX_CHARS):
        return False
    if not text.strip():
        return False
    if "\n" in text or "\r" in text:
        return False
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def pick_winner(scored):
    """Highest total wins; ties break towards the earlier draft, so the
    choice is stable and independent of dict ordering."""
    best = scored[0]
    for entry in scored[1:]:
        if entry[0] > best[0]:
            best = entry
    return best


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    scored = []
    for draft in DRAFTS:
        total, breakdown = score_draft(draft)
        scored.append((total, breakdown, draft))

    # Print the scoreboard first: the reasoning is visible in the log,
    # and the winning line is chosen from the numbers, not by fiat.
    for total, breakdown, draft in scored:
        parts = ", ".join("%s=%d" % (name, breakdown[name])
                          for name, _fn, _cap in CRITERIA)
        print("%-10s %3d  [%s]  (%d chars)" % (
            draft["id"], total, parts, len(draft["text"])))

    _total, _breakdown, winner = pick_winner(scored)
    line = winner["text"]

    if not gate_ok(line):
        print("gate FAILED for winning line (%d chars)" % len(line),
              file=sys.stderr)
        return 1

    out_path = OUTPUT_PATH
    parent = os.path.dirname(out_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    # No trailing newline: the file holds exactly the line, nothing else,
    # so its byte count is the line's character count.
    with open(out_path, "w", encoding="utf-8", newline="") as handle:
        handle.write(line)

    print("winner: %s (%d chars) -> %s" % (
        winner["id"], len(line), out_path))
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
