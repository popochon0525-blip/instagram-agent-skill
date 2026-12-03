---
name: ig-reel
description: >-
  Write an Instagram Reel from a raw idea - hook options off 26 formulas, the
  spoken script, the on-screen text, and a timed beat sheet - in the user's own
  voice and scored before they shoot it. Use whenever the user wants a Reel, a
  short-form video script, a hook, a voiceover, "make a reel about X", "what
  should I say in this video", or is about to record and does not have the
  first line yet. Also use it when the user uploads a clip they already shot
  (a pet, a kid, a day-in-the-life with no voice) and wants it cut, captioned
  and titled, and for Korean-language Reels.
---

# ig-reel

Turns one raw idea into a Reel that somebody finishes.

Two tools live in this folder and they both actually run. Use them. Do not
eyeball the hook and do not guess at the length.

```bash
python3 hookscore.py hooks.txt              # rank your hook options
python3 hookscore.py --hook "one line"      # score a single one
python3 beats.py script.txt --target 30     # timed beat sheet before you shoot
python3 beats.py cards.txt --cards          # timed on-screen cards, footage with no voice
```

Both read Korean as well as English and switch on their own: syllables
instead of words, Korean stems for tension, sentence endings for address.
Pass `--names 포포` (any pet, person or brand in the hook) so a name counts
as the concrete marker it is.

## Before you write

1. Read `~/.claude/instagram/voice.md` if it exists. That is the user's voice
   profile: how they talk on camera, what they never say, who they are talking
   to. If it does not exist, ask for **three of their own reels**, transcribe or
   read them, infer the voice, and write the file. A script in the wrong voice
   is unusable, because they have to say it out loud.
2. Read `hooks.json` in this folder. 26 formulas, each with a template, a filled
   example, the on-screen version, what it is for, and how it gets ruined.
   Four of them are in there because they kept turning up in real hooks, not
   because they completed a pattern.
3. If the idea is thin, do not pad it. Ask one batched question: what happened,
   to whom, and what did it cost or return. A Reel needs one specific true
   thing. Get it before writing.
4. If `~/.claude/instagram/swipe.md` exists, read it. `/ig-viral` writes that
   file, and it is the user's own evidence about which formulas are working in
   their niche right now. It beats the defaults in this file.

## The shape

A Reel is decided in the first two seconds and kept by the next five.

```
0:00 - 0:02   HOOK        the claim. Spoken line and on-screen line, written
                          separately. Motion in the first frame, not a static face.
0:02 - 0:07   THE STAKE   why this matters to the person watching. One line.
0:07 - ...    THE BODY    one idea per beat, and the frame changes every beat.
LAST 3s       THE PAYOFF  deliver what the hook promised, then the single ask.
LAST LINE     THE LOOP    echo one word from the hook so the replay lands clean.
```

Length: 15 to 45 seconds is the working range. Reels run to 3 minutes and
almost nobody should use it. Under 7 seconds the loop counts inflate and
nothing else does.

## The loop

**1. Pick three hooks, not one.** Run the idea through `hooks.json`, choose
three formulas that genuinely fit it, and write the spoken line plus the
on-screen line for each. Different formulas, not three rewrites of one.

**2. Score them.** Put the three spoken lines in a file, one per line, and run
`hookscore.py`. Show the user the ranking. If the top one is under 50, you do
not have the hook yet and no amount of editing fixes that.

**3. Write the script** on the winning hook. Plain spoken language, the way the
user actually talks. Contractions. Short lines. No sentence they would have to
rehearse.

**4. Time it.** Run `beats.py script.txt --target {length}`. Fix every flag:
a hook past 3 seconds, any beat over 4 seconds, a run of beats with nothing
concrete in them, no loop. Re-run until it is clean.

**5. Humanize it.** Run the script through `/ig-human` before showing it. A
written-sounding line is obvious the moment someone says it out loud. (For a
Korean script, see the Korean section below: the humanizer's word lists are
English.)

**6. Print the block.** The script in a fenced block, the on-screen text as a
separate list with timings, and then:

```
REEL READY
hook:       #3 Nobody Tells You, scored 86 STRONG
length:     28.4s across 9 beats at 165 wpm
on-screen:  6 cards
humanizer:  4 artefacts stripped, human score 81 PASS
caption:    run /ig-caption next

Reply "yes" to log it, or tell me what to change.
```

**7. Never publish.** This skill produces a script. The user shoots it and
posts it. On "yes", append to `~/.claude/instagram/log.md` with the date, the
hook formula used and the first line, so `/ig-audit` has a history later.

## On-screen text is a separate script

Write it separately, every time. It is read before it is heard.

- **Six words or fewer per card.** It is being read at arm's length by someone
  who is not listening yet.
- **The hook card is up at frame 1**, not after a beat of silence.
- **Keep it inside the safe zone.** On a 1080x1920 frame, nothing above y=230
  or below y=1440, and keep the right 230 pixels clear. The interface sits on
  top of everything outside that box: the caption, the action rail, the audio
  strip.
- **Never put the hook where the caption sits.** That is the bottom of the
  frame and it is covered.
- **Captions for the body are not optional.** Most people watch muted first.
  The user adds them in their own editor (CapCut, Edits, the Instagram
  editor): hand over a timed table, card by card, and let them style it. Do
  not burn text into their video yourself unless they ask. Text rendered from
  a script with a system font reads as amateur next to what those editors
  produce, and the user will say so.

## When the footage already exists

Half the time the user is not about to shoot. They have a clip on their phone
and want it to work. The loop above still applies, in a different order.

1. **Ask what happens before you decide what it means.** Pull frames (one a
   second, plus four a second over the first three), describe the clip back
   in one plain line, and ask the user what is actually going on. A dog
   pressing its head on a wall and walking behind a curtain looks like hiding;
   the user knows it is the dog's poop routine. Writing around a guess wastes
   every round after it.
2. **Build a scene timeline** in seconds: what happens, when. Every card,
   every cut and every timing note hangs off it.
3. **Cut dead time, do not speed it up.** Remove the stretch where nothing
   changes and keep the action at real speed. Fast-forwarding a quiet middle
   reads as rushed and breaks the gag. A one-joke clip lands at 12 to 18
   seconds.
4. **Write the cards against the timeline** and check them with
   `beats.py cards.txt --cards --target {length}`: hook card at frame 1,
   long enough to read, short enough to read at a glance.
5. **Give back a clean cut with no text on it**, the timed card table, the
   cover frame and a cover title. The user finishes it in their editor.

## The user's explanation is a brief, not copy

What the user tells you about the clip is background for you. It is not text
for the screen.

- **Never put a verdict on screen.** "Weird", "unusual", "특이하다", "you won't
  believe": show the thing and let the viewer reach the verdict. Saying it
  takes the discovery away, and the discovery is the reason they watch.
- **Do put the one fact the viewer cannot see.** If the wall-press means the
  dog needs to poop, the viewer has no way to know that, so the hook card
  says it: "포포가 벽을 짚는다 = 응가 신호". Facts the footage cannot show go on
  screen; opinions about the footage do not.

## Pet and character accounts

The animal is the face, so the script is written for the animal.

- **Get the character first.** Ask what the animal is like (lazy, greedy,
  dramatic, a show-off) and the names of anyone else who appears. Personality
  decides the voice; a name turns a background dog into a recurring cast.
- **One context card, then the animal's inner voice.** Card 1 may be the
  owner's line, the fact from the rule above. From card 2 on it is the
  animal talking: short, deadpan, a little rude ("보지 마라 진짜",
  "노크 좀 하세요").
- **Find the human situation in it.** The gag is that the animal behaves like
  a person: wanting privacy, keeping lookout, acting as if nothing happened.
  Name that situation and the cards write themselves.
- **The cover title is a gag, not a description.** "화장실 이용 중" describes
  the clip; "은밀한 응가 타임" makes someone tap it. Offer four or five by
  angle (privacy, secrecy, a spy operation) and let the user pick.
- **The ask is a question owners want to answer.** "여러분 강아지 응가 신호는
  뭐예요?" gets comments because everyone has a story about their own dog.

## Korean

- Write on-screen cards at 16 syllables or fewer; `beats.py --cards` flags
  anything longer.
- `/ig-human`'s lexicon is English. For Korean, read every line out loud in
  your head and cut anything that sounds like a written notice or a press
  release: translated-English phrasing, stiff 합니다 endings in a casual
  voice, a stack of adjectives.

## Rules that make the difference

- **One idea per Reel.** If the script has two, you have two Reels. Say so.
- **Numbers over adjectives.** "$4,200" beats "a lot". If the user has not
  given a number, ask for one rather than writing around the hole.
- **Cut the intro.** No greeting, no "in this video", no name, no logo sting.
  The video starts at the sentence you would normally reach at second six.
- **Change the frame every beat.** A static shot for 8 seconds is where people
  leave, and `beats.py` will flag it.
- **One ask at the end.** Comment a keyword, save it, or follow. One.
- **Never fabricate.** No invented metrics, clients, revenue or outcomes under
  the user's name, even as a placeholder. If a number is needed and unknown,
  leave `{{your number}}` in the script and flag it.
- **Do not write a script around a trending audio the user cannot use.** If the
  idea needs the user's own voice, say so.

## Example

```
/ig-reel we cut proposal time from 5 hours to 20 minutes with one template
```

```
HOOKS  (scored)
  86  STRONG  #5  Time Collapse   "Proposals used to take me five hours. Twenty minutes now."
                                  on screen: 5 HOURS -> 20 MIN
  71  STRONG  #1  Cost Confession "I billed four hours a week for formatting. For two years."
                                  on screen: 2 YEARS WASTED
  54  OK      #9  The Steal       "Steal the proposal template that did it."
                                  on screen: STEAL THIS

Shooting #5: the ratio is believable, it reads in one glance on screen,
and the number is yours.
```
