#!/usr/bin/env python3
"""
beats.py - turn a Reel script into a timed beat sheet before you record it.

Estimates how long each line takes to say, stacks them into timecodes, and
flags the four things that kill a Reel in the edit: a hook that runs past the
three-second mark, a beat long enough for the viewer to leave, a run of lines
with nothing concrete in them, and a total length that does not match what you
said you were making.

The timings are an estimate from word count at a words-per-minute rate. They
are close enough to plan an edit and not a substitute for recording it. Set
your own rate with --wpm once you have timed yourself reading a script out
loud: most people land between 150 and 200, and the default here is 165.

Usage
  python3 beats.py script.txt
  python3 beats.py script.txt --target 30
  python3 beats.py script.txt --wpm 185 --target 45
  pbpaste | python3 beats.py -
  python3 beats.py script.txt --json
  python3 beats.py cards.txt --cards --target 15

Korean scripts are detected automatically and timed in syllables at --sps
(default 5.5 syllables a second) instead of words per minute.

--cards is for footage that is already shot and carries no voice: a pet clip,
a silent day-in-the-life. Each line is a timed on-screen card,

    0-2      포포가 벽을 짚는다 = 응가 신호
    2-3.8    은밀하게...
    12-13.5  노크 좀 하세요

and the sheet checks what matters for text nobody hears: the hook card is up
at frame 1, every card stays long enough to read, no card is too long to read
at a glance, and the last card echoes the first.
"""

import argparse
import json
import re
import sys

WORD_RE = re.compile(r"[A-Za-z0-9$%'’-]+")
HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")
KO_PARTICLES = re.compile(r"(?:으로|에서|까지|부터|처럼|하고|이랑|은|는|이|가|을|를|에|의|도|로|랑|만|요)$")
CARD_RE = re.compile(r"^\s*(\d+(?:[:.]\d+)*)\s*-\s*(\d+(?:[:.]\d+)*)\s+(.+?)\s*$")
SENT_RE = re.compile(r"[^.!?]+[.!?]*")
CONCRETE_RE = re.compile(r"\$\s?\d|\b\d[\d,.]*\b|(?<!^)\b[A-Z][a-z]{2,}\b", re.MULTILINE)
STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "of", "to", "in", "on", "for",
    "with", "that", "this", "it", "is", "are", "was", "were", "be", "been",
    "you", "your", "i", "my", "me", "we", "our", "they", "them", "he", "she",
    "so", "just", "not", "no", "do", "did", "does", "have", "has", "had",
    "will", "can", "at", "as", "by", "from", "out", "up", "off", "one", "all",
}

HOOK_WINDOW = 3.0        # seconds. Past this, the thumb has already decided.
MAX_BEAT = 4.0           # seconds on one idea with no change on screen.
ABSTRACT_RUN = 3         # beats in a row with nothing checkable in them.


def words(text):
    # "$18,000" is one word when it is spoken, so it is one word here too.
    return WORD_RE.findall(re.sub(r"(?<=\d),(?=\d)", "", text))


def is_korean(text):
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and len(HANGUL_RE.findall(text)) / len(letters) >= 0.3


def units(text, korean):
    """What gets timed: syllables for Korean, words for everything else."""
    if not korean:
        return len(words(text))
    return (len(HANGUL_RE.findall(text)) + len(re.findall(r"\d[\d,.]*", text))
            + len(re.findall(r"[A-Za-z]+", text)))


def loop_terms(text, korean):
    """Content words, for checking whether the last beat echoes the first."""
    if not korean:
        return {w.lower() for w in words(text) if w.lower() not in STOPWORDS}
    # Korean bolts endings onto the word ("신호예요", "신호는"), so compare the
    # first two syllables of each word once the particle is off.
    out = set()
    for chunk in re.findall(r"[\uac00-\ud7a3A-Za-z0-9]+", text):
        stem = KO_PARTICLES.sub("", chunk)
        if len(stem) < 2:                 # "응가" is a word, not "응" + 가
            stem = chunk
        if len(stem) >= 2:
            out.add(stem[:2])
    return out


NAMES = ()


def concrete(text):
    return len(CONCRETE_RE.findall(text)) + sum(1 for n in NAMES if n in text)


def seconds(stamp):
    """'12', '12.5', '0:12', '0:12.5' -> seconds."""
    parts = stamp.split(":")
    total = 0.0
    for p in parts:
        total = total * 60 + float(p)
    return total


def pretty(token):
    """Put the thousands separator back for display."""
    return re.sub(r"(\d)(?=(\d{3})+$)", r"\1,", token)


def tc(seconds):
    m, s = divmod(seconds, 60)
    return f"{int(m)}:{s:04.1f}"


def split_beats(raw, wps, korean=False):
    """One line is one beat, unless a line is too long to be one."""
    beats = []
    for line in [l.strip() for l in raw.splitlines()]:
        if not line:
            continue
        if units(line, korean) / wps <= MAX_BEAT * 1.5:
            beats.append(line)
            continue
        # Long paragraph: break it at sentence ends so the timings mean
        # something, and let the report say it was split.
        parts = [p.strip() for p in SENT_RE.findall(line) if p.strip()]
        buf = ""
        for part in parts:
            candidate = (buf + " " + part).strip()
            if buf and units(candidate, korean) / wps > MAX_BEAT:
                beats.append(buf)
                buf = part
            else:
                buf = candidate
        if buf:
            beats.append(buf)
    return beats


def analyse(raw, wpm=165, target=None, sps=5.5):
    korean = is_korean(raw)
    wps = sps if korean else wpm / 60.0
    beats = split_beats(raw, wps, korean)
    if not beats:
        return None

    rows, clock = [], 0.0
    for i, text in enumerate(beats):
        n = units(text, korean)
        dur = n / wps
        rows.append({
            "n": i + 1,
            "start": round(clock, 2),
            "dur": round(dur, 2),
            "words": n,
            "text": text,
            "concrete": concrete(text),
            "label": "",
            "flags": [],
        })
        clock += dur
    total = clock

    # Label the structural positions a Reel is actually built around.
    for r in rows:
        if r["n"] == 1 or r["start"] + r["dur"] <= HOOK_WINDOW:
            r["label"] = "HOOK"
    rows[-1]["label"] = "CTA" if rows[-1]["label"] != "HOOK" else "HOOK/CTA"
    half = total / 2
    for r in rows:
        if not r["label"] and r["start"] <= half < r["start"] + r["dur"]:
            r["label"] = "MID"

    notes = []
    if rows[0]["dur"] > HOOK_WINDOW:
        rows[0]["flags"].append(f"hook runs {rows[0]['dur']:.1f}s, past the {HOOK_WINDOW:.0f}s mark")
        notes.append(f"Beat 1 takes {rows[0]['dur']:.1f}s to say. Cut it to "
                     f"{int(HOOK_WINDOW * wps)} {'syllables' if korean else 'words'} or fewer, "
                     "or the hook lands after "
                     "the decision has been made.")
    if rows[0]["concrete"] == 0:
        notes.append("Beat 1 has no number and no name in it. Hooks without something "
                     "checkable are the ones that get scrolled.")

    for r in rows:
        if r["dur"] > MAX_BEAT:
            r["flags"].append(f"{r['dur']:.1f}s on one beat")
    long_beats = [r["n"] for r in rows if r["dur"] > MAX_BEAT]
    if long_beats:
        notes.append(f"Beat(s) {', '.join(map(str, long_beats))} run past {MAX_BEAT:.0f}s. "
                     "Either split the line or change what is on screen inside it. "
                     "A static frame is where people leave.")

    run, start = 0, None
    for r in rows:
        if r["concrete"] == 0:
            run += 1
            start = start if start is not None else r["n"]
            if run == ABSTRACT_RUN:
                notes.append(f"Beats {start}-{r['n']} have nothing concrete in them. "
                             "Put a number, a name or a price in one of them.")
        else:
            run, start = 0, None

    # Does the last line hand you back to the first one?
    first = loop_terms(rows[0]["text"], korean)
    last = loop_terms(rows[-1]["text"], korean)
    loop = sorted(pretty(w) for w in first & last)
    if loop:
        notes.append(f"Loops: the last beat repeats \"{', '.join(loop[:3])}\" from the hook. "
                     "Second watches are free reach.")
    else:
        notes.append("No loop. The last beat shares no word with the hook, so the video "
                     "ends flat. Echoing one word from beat 1 is the cheapest replay you get.")

    unit = "syllables" if korean else "words"
    if target:
        delta = total - target
        if abs(delta) <= target * 0.1:
            notes.append(f"Length is on target ({total:.1f}s against {target}s).")
        elif delta > 0:
            notes.append(f"{delta:.1f}s over target. Cut about {int(delta * wps)} {unit}.")
        else:
            notes.append(f"{-delta:.1f}s under target. Either add {int(-delta * wps)} {unit} "
                         "or shoot it short. Short is usually right.")

    return {
        "wpm": wpm, "target": target, "korean": korean,
        "rate": f"{sps} syllables/s" if korean else f"{wpm:g} wpm",
        "total_seconds": round(total, 2),
        "total_words": sum(r["words"] for r in rows),
        "unit": unit,
        "beats": rows,
        "notes": notes,
    }


def analyse_cards(raw, target=None):
    """Timed on-screen cards for footage with no voice."""
    cards, bad = [], []
    for line in raw.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = CARD_RE.match(line)
        if not m:
            bad.append(line.strip())
            continue
        start, end = seconds(m.group(1)), seconds(m.group(2))
        cards.append({"start": start, "end": end, "dur": round(end - start, 2),
                      "text": m.group(3), "flags": []})
    if not cards:
        return None
    cards.sort(key=lambda c: c["start"])
    korean = is_korean(" ".join(c["text"] for c in cards))
    # Reading, not speaking: about 9 Hangul syllables or 3.5 words a second,
    # plus the half second it takes to notice a new card at all.
    rate, unit = (9.0, "syllables") if korean else (3.5, "words")
    max_units = 16 if korean else 6

    notes = []
    for i, c in enumerate(cards):
        c["n"] = i + 1
        c["units"] = units(c["text"], korean)
        need = 0.5 + c["units"] / rate
        if c["dur"] <= 0:
            c["flags"].append("ends before it starts")
        elif c["dur"] < need:
            c["flags"].append(f"{c['dur']:.1f}s on screen, needs ~{need:.1f}s to read")
        if c["units"] > max_units:
            c["flags"].append(f"{c['units']} {unit}, over {max_units}: too long to read at a glance")
        if c["dur"] > MAX_BEAT:
            c["flags"].append(f"{c['dur']:.1f}s on one card: make sure the picture changes under it")
        if i and c["start"] < cards[i - 1]["end"] - 0.05:
            c["flags"].append(f"overlaps card {i}")

    if cards[0]["start"] > 0.2:
        notes.append(f"The first card appears at {cards[0]['start']:.1f}s. The hook card "
                     "has to be up at frame 1; muted viewers decide before it arrives.")
    if cards[0]["end"] > HOOK_WINDOW + 0.5 and len(cards) > 1:
        notes.append("The hook card stays past 3.5s. Fine if the shot is moving; if not, "
                     "hand over to the next card sooner.")
    for a, b in zip(cards, cards[1:]):
        if b["start"] - a["end"] > 3.0:
            notes.append(f"{b['start'] - a['end']:.1f}s with no card between "
                         f"{tc(a['end'])} and {tc(b['start'])}. Silent footage with no text "
                         "is where muted viewers leave, unless the picture is the joke.")
    flagged = [c["n"] for c in cards if c["flags"]]
    if flagged:
        notes.append(f"Card(s) {', '.join(map(str, flagged))} need a fix (see ^ above).")
    loop = sorted(loop_terms(cards[0]["text"], korean) & loop_terms(cards[-1]["text"], korean))
    if loop:
        notes.append(f"Loops: the last card repeats \"{', '.join(loop[:3])}\" from the hook.")
    else:
        notes.append("No loop: the last card shares nothing with the first. Optional for a "
                     "visual gag, but echoing one word from card 1 is the cheapest replay.")
    total = max(c["end"] for c in cards)
    if target:
        delta = total - target
        if abs(delta) <= target * 0.1:
            notes.append(f"Length is on target ({total:.1f}s against {target:g}s).")
        else:
            notes.append(f"Cards run to {total:.1f}s against a {target:g}s target: trim the "
                         "footage, not the reading time.")
    for line in bad:
        notes.append(f"Could not read this line, expected 'start-end text': {line}")
    return {"mode": "cards", "korean": korean, "target": target,
            "total_seconds": round(total, 2), "cards": cards, "notes": notes, "unit": unit}


def render_cards(a, out=sys.stdout):
    head = (f"CARD SHEET  ·  {len(a['cards'])} on-screen cards  ·  {a['total_seconds']:.1f}s"
            + (f"  ·  target {a['target']:g}s" if a["target"] else ""))
    print("\n" + head, file=out)
    print("=" * max(len(head), 72), file=out)
    for c in a["cards"]:
        label = "HOOK    " if c["n"] == 1 else " " * 8
        print(f"  {tc(c['start'])}-{tc(c['end'])}  {c['dur']:4.1f}s  {label}{c['text']}", file=out)
        for f in c["flags"]:
            print(f"  {'':>15}  {'':>5}  {'':<8}^ {f}", file=out)
    print("-" * max(len(head), 72), file=out)
    for n in a["notes"]:
        print(f"  - {n}", file=out)
    print("", file=out)


def render(a, out=sys.stdout):
    head = (f"BEAT SHEET  ·  {a['total_words']} {a['unit']}  ·  ~{a['total_seconds']:.1f}s "
            f"at {a['rate']}" + (f"  ·  target {a['target']}s" if a["target"] else ""))
    print("\n" + head, file=out)
    print("=" * max(len(head), 72), file=out)
    for r in a["beats"]:
        label = f"{r['label']:<8}" if r["label"] else " " * 8
        print(f"  {tc(r['start'])}  {r['dur']:4.1f}s  {label}{r['text']}", file=out)
        for f in r["flags"]:
            print(f"  {'':>6}  {'':>5}  {'':<8}^ {f}", file=out)
    print("-" * max(len(head), 72), file=out)
    for n in a["notes"]:
        print(f"  - {n}", file=out)
    print("", file=out)


def main():
    ap = argparse.ArgumentParser(description="Time a Reel script into a beat sheet.")
    ap.add_argument("input", nargs="?", default="-", help="script file, or - for stdin")
    ap.add_argument("--wpm", type=float, default=165, help="speaking rate (default 165)")
    ap.add_argument("--target", type=float, help="target length in seconds")
    ap.add_argument("--sps", type=float, default=5.5,
                    help="Korean speaking rate in syllables per second (default 5.5)")
    ap.add_argument("--cards", action="store_true",
                    help="input is timed on-screen cards ('0-2 text'), for footage with no voice")
    ap.add_argument("--names", default="",
                    help="comma-separated names that count as concrete (a pet, a person, a brand)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    global NAMES
    NAMES = tuple(n.strip() for n in args.names.split(",") if n.strip())

    raw = sys.stdin.read() if args.input == "-" else open(args.input, encoding="utf-8").read()
    if args.cards:
        a = analyse_cards(raw, target=args.target)
        if not a:
            print("no cards. Expected lines like '0-2 hook text'", file=sys.stderr)
            sys.exit(2)
        if args.json:
            print(json.dumps(a, indent=2, ensure_ascii=False))
        else:
            render_cards(a)
        sys.exit(0)
    a = analyse(raw, wpm=args.wpm, target=args.target, sps=args.sps)
    if not a:
        print("empty script", file=sys.stderr)
        sys.exit(2)
    if args.json:
        print(json.dumps(a, indent=2, ensure_ascii=False))
    else:
        render(a)
    sys.exit(0)


if __name__ == "__main__":
    main()
