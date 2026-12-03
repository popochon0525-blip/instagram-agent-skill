#!/usr/bin/env python3
"""
hookscore.py - score the first line of a Reel on the five things strong hooks
have in common, and rank a batch of them against each other.

What this is:  five local heuristics, computed on your machine from the text
alone. They measure properties that hooks which hold attention tend to share -
a length you can say in under three seconds, a concrete marker, something at stake,
the payload at the front rather than the back, and a viewer to aim it at.

What this is NOT:  a view predictor. It was tested against 74 real short-form
hooks, transcribed from the first three seconds of the top eight and bottom
eight performers on five channels. Separating a real hook from a deliberately
bad one it does well: AUC 0.83, and 9 of 10 written-to-be-bad hooks scored
below the real median. Separating a good creator's hits from that same
creator's misses it barely does at all: AUC 0.56, where 0.50 is a coin flip.

So use it for what it measured well. It catches greetings, preambles, hooks
with nothing concrete in them and hooks that take five seconds to say. It will
not tell you which of two decent hooks will travel, and nothing that reads text
can, because that is decided by your face, your edit, your audio and who
Instagram shows it to. Trust the retention graph over this script.

Each check returns 0 to 100. Higher is better.

Usage
  python3 hookscore.py hooks.txt              # one hook per line, ranked
  python3 hookscore.py --hook "I lost $18,000 on one missing contract."
  pbpaste | python3 hookscore.py -
  python3 hookscore.py hooks.txt --json
  python3 hookscore.py --hook "포포가 벽을 짚는다 = 응가 신호" --names 포포

Korean hooks are detected automatically and scored on Korean terms: length in
syllables, tension from word stems (몰래, 절대, 근데...), address from sentence
endings (마라, 하세요). Pass --names so a pet's or a person's name counts as
the concrete marker it is.
"""

import argparse
import json
import re
import statistics
import sys

WORD_RE = re.compile(r"[A-Za-z0-9$%'’-]+")
NUMBER_RE = re.compile(
    r"\$\s?\d[\d,]*(?:\.\d+)?"                       # money, whole
    r"|\b\d[\d,]*(?:\.\d+)?\s?"                      # a figure, with or
    r"(?:%|k\b|x\b|hrs?\b|hours?\b|mins?\b|minutes?\b"  # without a unit
    r"|days?\b|weeks?\b|months?\b|years?\b)?",
    re.IGNORECASE)
PROPER_RE = re.compile(r"(?<!^)\b[A-Z][a-z]{2,}\b")
HASHTAG_RE = re.compile(r"(?:^|\s)#\w+")
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF☀-➿]")

# Spoken hooks say their numbers out loud. "Zero dollars" and "twenty grand"
# are as concrete as "$0" and "$20,000", and counting only digits missed them.
# "one" and "first" are deliberately absent: they are filler far more often
# than they are a quantity.
SPOKEN_NUMBERS = {
    "zero", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "fifteen", "twenty", "thirty", "forty", "fifty",
    "sixty", "seventy", "eighty", "ninety", "hundred", "thousand", "million",
    "billion", "dozen", "half", "twice", "triple",
}
MONEY_WORDS = {
    "dollars", "dollar", "bucks", "grand", "percent", "cents",
    "millionaire", "billionaire", "revenue", "profit", "salary", "rent",
}

# Words that put something on the line. A hook with none of these is a
# statement; a hook with one is a reason to keep watching.
STAKES = {
    "stop", "never", "wrong", "mistake", "mistakes", "lost", "lose", "losing",
    "cost", "costs", "broke", "broken", "failed", "failure", "fail", "nobody",
    "no", "not", "don't", "dont", "doesn't", "didn't", "can't", "won't",
    "quit", "quitting", "fired", "deleted", "delete", "killed", "kills", "kill",
    "replaced", "replaces", "cut", "beat", "free", "paid", "charged", "hired",
    "saved", "first",
    "banned", "illegal", "worst", "hate", "hated", "wasted", "waste", "scam",
    "lie", "lied", "lying", "truth", "secret", "hidden", "stole", "stolen",
    "before", "until", "instead", "but", "except", "unless", "problem",
    "risk", "danger", "warning", "regret", "wish", "should", "shouldn't",
    "still", "already", "only", "without", "versus", "vs", "actually",
}

# Openers that spend the first second saying nothing.
WEAK_OPENERS = [
    "so", "ok", "okay", "hey", "hi", "hello", "guys", "yo", "alright",
    "welcome", "today", "basically", "honestly", "look", "listen", "um",
    "just", "let", "lets", "let's", "i wanted", "i want", "one of",
    "have you", "did you", "do you", "are you", "in this", "in today",
    "the thing", "a lot", "there is", "there are", "this is", "it is",
    "as a", "when it", "if you've", "you know",
]

# Imperatives that earn the front position.
IMPERATIVES = {
    "stop", "steal", "copy", "delete", "try", "watch", "read", "save",
    "use", "build", "make", "write", "send", "take", "start", "quit",
    "never", "always", "don't", "dont", "do", "put", "run", "check",
}

DEALBREAKERS = [
    (re.compile(r"(?i)^\s*(?:stop scrolling|don'?t scroll)"),
     "Opens with \"stop scrolling\". Asking for attention proves you have not earned it."),
    (re.compile(r"(?i)\b(?:in (?:this|today'?s) (?:video|reel)|i'?m going to show you|i'?ll show you how)\b"),
     "Video preamble. Delete it and open on the payoff."),
    (re.compile(r"(?i)^\s*(?:hey |hi |what'?s up |welcome )"),
     "Greeting. Nobody came to the feed to be greeted."),
    (HASHTAG_RE,
     "Hashtag in the hook. Hashtags belong at the bottom of the caption, if anywhere."),
    (EMOJI_RE,
     "Emoji in the hook. On-screen text at hook size has room for words or for an emoji, not both."),
]


# --- Korean -----------------------------------------------------------------
# Korean glues particles and endings onto words, so the English word lists
# above never match it and a whole Korean hook counts as one or two "words".
# Korean hooks are scored on their own terms: syllables for length, word stems
# for tension, sentence endings for who is being addressed.

HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")
KO_SYLLABLES_PER_SEC = 5.5               # on-camera Korean, roughly

KO_STAKES = [
    "절대", "아무도", "하지 마", "하지마", "마라", "마세요", "말고", "실수", "후회",
    "손해", "망했", "망함", "몰래", "비밀", "은밀", "들킴", "들켰", "들킬", "경고",
    "주의", "금지", "처음", "마지막", "결국", "갑자기", "드디어", "근데", "그런데",
    "하지만", "인데", "는데", "대신", "없이", "없던", "무조건", "필수", "신호",
    "레전드", "최악", "최고", "유일", "충격", "반전", "진실", "정체", "이유",
]
KO_NEGATION_RE = re.compile(r"(?:^|\s)(?:안|못)\s")   # "안 해", not "안녕"
KO_COUNT_RE = re.compile(
    r"(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)\s?"
    r"(?:번|개|명|마리|시간|달|살|가지|단계|줄|군데)")
KO_MONEY_RE = re.compile(r"\d[\d,]*\s?(?:원|만원|억)")
KO_WEAK_OPENERS = ["안녕", "여러분", "오늘은", "오늘", "자 ", "그래서", "음 ",
                   "이번 영상", "이 영상", "혹시", "일단", "그냥"]
KO_VIEWER_RE = re.compile(r"여러분|당신|너희|너네|니가|네가|너도|너는|님들")
KO_IMPERATIVE_RE = re.compile(
    r"(?:세요|해라|하라|마라|하지\s?마|해봐|봐봐|보지\s?마|봐|줘|주세요)(?=[\s.!?…~]|$)")
KO_FIRST_RE = re.compile(r"(?:^|\s)(?:나|내|저|제|우리)(?:는|가|도|를|의|랑|만)?(?=\s|$)")

KO_DEALBREAKERS = [
    (re.compile(r"^\s*(?:안녕|여러분\s?안녕)"),
     "Greeting (안녕하세요). Nobody came to the feed to be greeted."),
    (re.compile(r"(?:이번|오늘|이)\s?영상(?:에서|은|에선)|보여\s?드릴게요|알려\s?드릴게요"),
     "Video preamble (이번 영상에서...). Delete it and open on the payoff."),
    (re.compile(r"스크롤\s?(?:멈춰|내리지)"),
     "Opens with \"stop scrolling\". Asking for attention proves you have not earned it."),
    (HASHTAG_RE,
     "Hashtag in the hook. Hashtags belong at the bottom of the caption, if anywhere."),
    (EMOJI_RE,
     "Emoji in the hook. On-screen text at hook size has room for words or for an emoji, not both."),
]


def is_korean(text):
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and len(HANGUL_RE.findall(text)) / len(letters) >= 0.3


def syllables(text):
    """Spoken units: one per Hangul block, one per digit run or latin word."""
    return (len(HANGUL_RE.findall(text))
            + len(re.findall(r"\d[\d,.]*", text))
            + len(re.findall(r"[A-Za-z]+", text)))


def _names_in(text, names):
    return [n for n in names if n and n in text]


def ko_length(text, names=()):
    n = syllables(text)
    secs = n / KO_SYLLABLES_PER_SEC
    chars = len(text.strip())
    if 6 <= n <= 18:
        score = 100.0
    elif n < 6:
        score = clamp(100 - (6 - n) * 12)
    else:
        score = clamp(100 - (n - 18) * 6)
    if chars > 30:                       # two lines of big on-screen text
        score -= 12
    return clamp(score), f"{n} syllables, {chars} chars, ~{secs:.1f}s spoken (want 6-18 syllables)"


def ko_specificity(text, names=()):
    nums = [m.strip() for m in NUMBER_RE.findall(text) if m.strip()]
    counts = KO_COUNT_RE.findall(text) + KO_MONEY_RE.findall(text)
    named = _names_in(text, names)
    hits = len(nums) + len(counts) + len(named)
    score = 15.0 if hits == 0 else clamp(45 + hits * 30)
    found = ", ".join((nums + counts + named)[:4])
    return score, (f"{hits} concrete marker(s)" + (f": {found}" if found else
                   " - no number, no name, nothing checkable"))


def _ko_stakes_found(text):
    found = [s for s in KO_STAKES if s in text]
    if KO_NEGATION_RE.search(" " + text + " "):
        found.append("안/못")
    if re.search(r"\?\s*$|\?\s", text):
        found.append("question")
    if re.search(r"\d[\d,]*\s?(?:원|만원)", text):
        found.append("a price")
    return found


def ko_stakes(text, names=()):
    markers = _ko_stakes_found(text)
    n = len(markers)
    score = {0: 20.0, 1: 70.0}.get(n, 100.0)
    detail = f"{n} tension marker(s)" + (f": {', '.join(markers[:4])}" if markers else
                                         " - nothing is at stake in this line")
    return clamp(score), detail


def ko_frontload(text, names=()):
    chunks = text.split()
    if not chunks:
        return 0.0, "empty"
    penalty, hit = 0, None
    for weak in KO_WEAK_OPENERS:
        if text.lstrip().startswith(weak):
            penalty, hit = 30, weak.strip()
            break
    payload = None
    for i, c in enumerate(chunks):
        if (_ko_stakes_found(c) or NUMBER_RE.search(c) and re.search(r"\d", c)
                or KO_COUNT_RE.search(c) or _names_in(c, names)):
            payload = i
            break
    if payload is None:
        base, where = 30.0, "no payload word anywhere in the line"
    elif payload <= 2:
        base, where = 100.0, f"payload at word {payload + 1}"
    elif payload <= 4:
        base, where = 70.0, f"payload at word {payload + 1}, could move forward"
    else:
        base, where = 40.0, f"payload at word {payload + 1}, too late"
    return clamp(base - penalty), where + (f"; weak opener \"{hit}\"" if hit else "")


def ko_address(text, names=()):
    if KO_VIEWER_RE.search(text):
        return 100.0, "speaks to the viewer"
    if KO_IMPERATIVE_RE.search(text):
        return 90.0, "imperative (마라 / 하세요 / 봐)"
    if KO_FIRST_RE.search(text):
        return 70.0, "first person, no viewer named"
    if _names_in(text, names):
        return 70.0, "about a named character"
    return 35.0, "third person, nobody in the room"


def clamp(n):
    return max(0.0, min(100.0, n))


def words(text):
    # "$18,000" is one word when it is spoken, so it is one word here too.
    return WORD_RE.findall(re.sub(r"(?<=\d),(?=\d)", "", text))


def check_length(text):
    """A hook has to land before the thumb moves. Roughly two seconds."""
    w = words(text)
    n = len(w)
    secs = n / 2.75                      # ~165 words per minute, spoken
    chars = len(text.strip())
    if 5 <= n <= 12:
        score = 100.0
    elif n < 5:
        score = clamp(100 - (5 - n) * 20)
    else:
        score = clamp(100 - (n - 12) * 11)
    if chars > 60:                       # two lines of big on-screen text
        score -= 12
    return clamp(score), f"{n} words, {chars} chars, ~{secs:.1f}s spoken (want 5-12 words)"


def check_specificity(text):
    """One concrete thing beats three abstract ones."""
    nums = [n.strip() for n in NUMBER_RE.findall(text) if n.strip()]
    propers = set(PROPER_RE.findall(text))
    low = [w.lower().strip("'’") for w in words(text)]
    spoken = [w for w in low if w in SPOKEN_NUMBERS or w in MONEY_WORDS]
    hits = len(nums) + len(propers) + len(spoken)
    score = 15.0 if hits == 0 else clamp(45 + hits * 30)
    found = ", ".join(nums[:2] + sorted(propers)[:2] + spoken[:2])
    return score, (f"{hits} concrete marker(s)" + (f": {found}" if found else
                   " - no number, no name, nothing checkable"))


def check_stakes(text):
    """Tension, cost, negation. Something the viewer might lose."""
    w = [x.lower().strip("'’") for x in words(text)]
    hits = [x for x in w if x in STAKES]
    markers = sorted(set(hits))
    if re.search(r"\$\s?\d", text):
        markers.append("a price")
    n = len(markers)
    score = {0: 20.0, 1: 70.0}.get(n, 100.0)
    detail = f"{n} tension marker(s)" + (f": {', '.join(markers[:4])}" if markers else
                                         " - nothing is at stake in this line")
    return clamp(score), detail


def check_frontload(text):
    """The interesting word cannot be in position nine."""
    w = words(text)
    if not w:
        return 0.0, "empty"
    low = [x.lower().strip("'’") for x in w]
    opener = " ".join(low[:2])
    penalty = 0
    hit_opener = None
    for weak in WEAK_OPENERS:
        if opener.startswith(weak) or low[0] == weak:
            penalty, hit_opener = 30, weak
            break
    payload = None
    for i, token in enumerate(low):
        if (token in STAKES or token in SPOKEN_NUMBERS or token in MONEY_WORDS
                or NUMBER_RE.match(w[i]) or (i and PROPER_RE.match(w[i]))):
            payload = i
            break
    if payload is None:
        base = 30.0
        where = "no payload word anywhere in the line"
    elif payload <= 3:
        base = 100.0
        where = f"payload at word {payload + 1}"
    elif payload <= 6:
        base = 70.0
        where = f"payload at word {payload + 1}, could move forward"
    else:
        base = 40.0
        where = f"payload at word {payload + 1}, too late"
    detail = where + (f"; weak opener \"{hit_opener}\"" if hit_opener else "")
    return clamp(base - penalty), detail


def check_address(text):
    """Aimed at one viewer, or floating in the air."""
    low = text.lower()
    w = [x.lower().strip("'’") for x in words(text)]
    if re.search(r"\b(you|your|you're|youre|yourself)\b", low):
        return 100.0, "speaks to the viewer"
    if w and w[0] in IMPERATIVES:
        return 90.0, f"imperative opener (\"{w[0]}\")"
    if re.search(r"\b(i|my|me|we|our)\b", low):
        return 70.0, "first person, no viewer named"
    return 35.0, "third person, nobody in the room"


CHECKS = ["LENGTH", "SPECIFICITY", "STAKES", "FRONTLOAD", "ADDRESS"]


def run(text, names=()):
    if is_korean(text):
        results = {
            "LENGTH": ko_length(text, names),
            "SPECIFICITY": ko_specificity(text, names),
            "STAKES": ko_stakes(text, names),
            "FRONTLOAD": ko_frontload(text, names),
            "ADDRESS": ko_address(text, names),
        }
        flags = [msg for pattern, msg in KO_DEALBREAKERS if pattern.search(text)]
    else:
        results = {
            "LENGTH": check_length(text),
            "SPECIFICITY": check_specificity(text),
            "STAKES": check_stakes(text),
            "FRONTLOAD": check_frontload(text),
            "ADDRESS": check_address(text),
        }
        flags = [msg for pattern, msg in DEALBREAKERS if pattern.search(text)]
    scores = [results[c][0] for c in CHECKS]
    # The weakest property caps the hook, same logic as detect.py: one bad
    # property is enough for the thumb to keep moving.
    overall = statistics.mean(scores) * 0.6 + min(scores) * 0.4 - len(flags) * 15
    overall = clamp(overall)
    verdict = "STRONG" if overall >= 70 and min(scores) >= 55 and not flags else (
        "OK" if overall >= 50 else "WEAK")
    return results, overall, verdict, flags


def bar(score, width=24):
    filled = round(score / 100 * width)
    return "#" * filled + "." * (width - filled)


def render_one(text, results, overall, verdict, flags, out=sys.stdout):
    print("\nHOOK SCORE", file=out)
    print("=" * 62, file=out)
    print(f"  \"{text.strip()}\"\n", file=out)
    for name in CHECKS:
        score, detail = results[name]
        print(f"  {name:<13} {bar(score)} {score:5.1f}", file=out)
        print(f"  {'':<13} {detail}", file=out)
    print("-" * 62, file=out)
    print(f"  {'HOOK SCORE':<13} {bar(overall)} {overall:5.1f}   {verdict}", file=out)
    for f in flags:
        print(f"\n  DEALBREAKER  {f}", file=out)
    if verdict != "STRONG":
        weakest = min(CHECKS, key=lambda c: results[c][0])
        print(f"\n  Weakest property: {weakest}. Fix that one and re-run.", file=out)
    print("", file=out)


def render_table(rows, out=sys.stdout):
    print("\nHOOK RANKING\n" + "=" * 78, file=out)
    for i, r in enumerate(rows, 1):
        mark = "->" if i == 1 else "  "
        hook = r["hook"] if len(r["hook"]) <= 62 else r["hook"][:59] + "..."
        print(f"{mark} {r['score']:5.1f} {r['verdict']:<7} {hook}", file=out)
        print(f"        weakest: {r['weakest']} ({r['checks'][r['weakest']]['score']:.0f})", file=out)
        for f in r["flags"]:
            print(f"        dealbreaker: {f}", file=out)
    print("\nShoot the top one. If the top one is under 50, none of these are the hook.\n",
          file=out)


def main():
    ap = argparse.ArgumentParser(description="Score a Reel hook on five properties.")
    ap.add_argument("input", nargs="?", default="-", help="file with one hook per line, or -")
    ap.add_argument("--hook", help="score a single hook given on the command line")
    ap.add_argument("--names", default="",
                    help="comma-separated names that count as concrete (a pet, a person, a brand)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    names = tuple(n.strip() for n in args.names.split(",") if n.strip())

    if args.hook:
        lines = [args.hook]
    else:
        raw = sys.stdin.read() if args.input == "-" else open(args.input, encoding="utf-8").read()
        lines = [l.strip() for l in raw.splitlines() if l.strip()]
    if not lines:
        print("nothing to score", file=sys.stderr)
        sys.exit(2)

    payload = []
    for line in lines:
        results, overall, verdict, flags = run(line, names)
        payload.append({
            "hook": line,
            "checks": {k: {"score": round(v[0], 1), "detail": v[1]} for k, v in results.items()},
            "weakest": min(CHECKS, key=lambda c: results[c][0]),
            "flags": flags,
            "score": round(overall, 1),
            "verdict": verdict,
        })

    if args.json:
        print(json.dumps(payload if len(payload) > 1 else payload[0], indent=2, ensure_ascii=False))
        return

    if len(payload) == 1:
        results, overall, verdict, flags = run(lines[0], names)
        render_one(lines[0], results, overall, verdict, flags)
    else:
        render_table(sorted(payload, key=lambda r: -r["score"]))

    sys.exit(0 if max(p["score"] for p in payload) >= 70 else 1)


if __name__ == "__main__":
    main()
