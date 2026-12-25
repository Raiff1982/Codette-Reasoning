"""Do two texts disagree on something both of them say?

2026-12-25. The comparing half of the side-by-side memories
(reasoning_forge/memory_conflicts.py says what they are for).

This compares words and numbers, nothing more. It is not understanding. It is
built to stay silent when unsure, because a false "these differ" would teach her
to doubt a good memory; so it misses most disagreements that are put in different
words. Four kinds only:

* value    the same statement with a different number ("$0.50" / "10 cents")
* denial   the same statement, asserted once and denied once
* answer   the same question answered yes and no, or with the other option
* name     the same definite thing given a different proper name

A swapped word alone is NOT treated as a disagreement: of 1,002 human-labelled
pairs that differed by one word, people called only 7% contradictions.

What she likes, wants or feels is left out on purpose, and so is anything true
only of the moment. Two answers to "how are you feeling" are not a conflict.

The word lists (stop words, opposites, units) are ordinary stock lists, kept
short. How often it is right is in docs/CHANGELOG_2026-12-25.md.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, FrozenSet, List, Optional, Tuple

# ── word lists ───────────────────────────────────────────────────────────────

_STOP = frozenset("""
a an the this that these those there here it its he she they them his hers him their theirs
is are was were be been being am do does did done doing has have had having
will would can could shall should may might must
of in on at to for from by with as into onto over under about between through during
and or but if then than so such because while whereas although though since when where
which who whom whose what how why also too very really quite just only even still again
some any all each every both either own same other another more most much many less least
get gets got make makes made use uses used using go goes went run runs running take takes
took come comes came give gives gave put set keep need needs want wants
always now yes yeah ok okay well please thanks actually basically simply exactly
approximately about around roughly nearly almost
""".split())
# Words that say nothing about WHAT is being talked about.
_GENERIC = frozenset("answer result total solution conclusion value number sum amount score thing".split())

# Words that ask, without saying about what.
_ASKING = frozenset("tell remind explain describ know rememb recall say show question ask answer".split())

# Whose it is. "my dog" said to her and "your dog" said by her are the same dog.
_FIRST_PERSON = frozenset("i me my mine we us our ours".split())
_SECOND_PERSON = frozenset("you your yours".split())

_NEGATORS = frozenset("not never no cannot without neither nor none nothing nobody".split())
# A negator inside one of these does not deny the statement.
_NOT_A_DENIAL = re.compile(
    r"(?:\bnot|n't)\s+(?:only|just|merely|simply|necessarily|sure|certain|exactly|quite)\b|"
    r"\bno (?:doubt|matter|problem|wonder)\b|\bwhy not\b|\bif not\b|\bor not\b|"
    r"^\W*no\s+(?=(?:i|you|he|she|it|we|they|the|that|this|there|my|your)\b)")
# Says "not" without the word.
_ALSO_DENIES = re.compile(
    r"\b(?:yet to|refus(?:e|es|ed|ing) to|fail(?:s|ed|ing)? to|lack(?:s|ed|ing)?)\b")
# "Some are not" and "some are", or "may" and "may not", can both be true.
_PARTIAL = re.compile(
    r"\b(?:some|few|many|most|several|certain|sometimes|often|usually|generally|typically|"
    r"rarely|partly|partially|half|might|may|maybe|perhaps|possibly|could|least|"
    r"used to|formerly|previously|originally|initially|at first|"
    r"should have|should've|would have|would've|supposed to|meant to)\b")
_WHOLE = re.compile(r"\b(?:all|every|everyone|everything|each|both|always|entirely|completely|"
                    r"fully|wholly|totally|only)\b")

# word -> the word it is the opposite of
_OPPOSITE = {
    "unsafe": "safe", "impossible": "possible", "false": "true", "incorrect": "correct",
    "wrong": "right", "invalid": "valid", "disabled": "enabled", "inactive": "active",
    "offline": "online", "unable": "able", "unstable": "stable", "unreliable": "reliable",
    "unavailable": "available", "unlikely": "likely", "untrue": "true", "illegal": "legal",
    "unhealthy": "healthy", "unnecessary": "necessary", "irrelevant": "relevant",
    "closed": "open", "decrease": "increase", "decreases": "increases",
    "decreased": "increased", "lower": "higher", "fewer": "more", "worse": "better",
    "slower": "faster", "smaller": "larger", "shorter": "longer", "weaker": "stronger",
    "fails": "succeeds", "failed": "succeeded", "rejected": "accepted", "lost": "won",
    "absent": "present", "dislike": "like", "dislikes": "likes", "hate": "love",
    "hates": "loves", "dead": "alive", "empty": "full",
}

_WORD_NUMBERS = {w: float(n) for n, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve".split()) if w != "one"}
_WORD_NUMBERS.update(twenty=20.0, thirty=30.0, forty=40.0, fifty=50.0, sixty=60.0,
                     seventy=70.0, eighty=80.0, ninety=90.0, dozen=12.0)
_SCALE = {"hundred": 1e2, "thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}

# unit as written -> (unit compared, factor)
_UNITS: Dict[str, Tuple[str, float]] = {
    spelling: (unit, factor)
    for unit, factor, spellings in (
        ("%", 1, "% percent"), ("$", 1, "$ dollar dollars usd bucks"), ("$", 0.01, "cent cents ¢"),
        ("£", 1, "£"), ("€", 1, "€ euro euros"),
        ("hz", 1, "hz hertz"), ("hz", 1e3, "khz kilohertz"), ("hz", 1e6, "mhz megahertz"),
        ("hz", 1e9, "ghz gigahertz"),
        ("s", 1e-3, "ms millisecond milliseconds"), ("s", 1, "s sec secs second seconds"),
        ("s", 60, "min mins minute minutes"), ("s", 3600, "h hr hrs hour hours"),
        ("day", 1, "day days"), ("day", 7, "week weeks"),
        ("year", 1, "year years yr yrs"), ("year", 1 / 12, "month months"),
        ("m", 1e-3, "mm millimeter millimeters millimetre millimetres"),
        ("m", 1e-2, "cm centimeter centimeters centimetre centimetres"),
        ("m", 1, "m meter meters metre metres"),
        ("m", 1e3, "km kilometer kilometers kilometre kilometres"),
        ("m", 1609.344, "mile miles"), ("m", 0.3048, "ft foot feet"), ("m", 0.0254, "inch inches"),
        ("g", 1, "g gram grams"), ("g", 1e3, "kg kilogram kilograms kilo kilos"),
        ("byte", 1e3, "kb kilobyte kilobytes"), ("byte", 1e6, "mb megabyte megabytes"),
        ("byte", 1e9, "gb gigabyte gigabytes"), ("byte", 1e12, "tb terabyte terabytes"),
        ("db", 1, "db decibel decibels"),
    ) for spelling in spellings.split()}
_MONTHS = {name: i // 2 + 1 for i, name in enumerate(
    "january jan february feb march mar april apr may may june jun july jul august aug "
    "september sep october oct november nov december dec".split())}
_WEEKDAYS = {d: i for i, d in enumerate(
    "monday tuesday wednesday thursday friday saturday sunday".split())}
_EXACT_UNITS = frozenset({"calendar year", "date", "month name", "weekday"})   # not amounts

# "Layer 5", "step 3": the number names the thing; it is not a quantity.
_LABELS = frozenset("""layer step phase lock chapter section part figure table item level line page
version turn session question option test equation rule number patch issue commit cocoon cocoons
grade stage round day week volume episode season act scene room route model type class channel
track bar column row appendix article exhibit form""".split())

_AT_LEAST = re.compile(r"\b(?:at least|more than|over|above|minimum(?: of)?|no less than|exceeds?)\s*$")
_AT_MOST = re.compile(r"\b(?:at most|less than|fewer than|under|below|up to|maximum(?: of)?|within|"
                      r"no more than)\s*$")
_ROUGHLY = re.compile(r"(?:\b(?:about|around|approximately|roughly|nearly|almost|some)|~|≈)\s*$")
# "$1 more than the ball" is a gap between two things, not the price of either.
_A_GAP = re.compile(
    r"^\W*(?:\w+\W+)?(?:more|less|fewer|higher|lower|greater|older|younger|longer|shorter|faster|"
    r"slower|cheaper|bigger|smaller|larger|times|extra|off|apart|ahead|behind)\b")

# A sentence that supposes something does not claim it.
_SUPPOSING = re.compile(
    r"^\W*(?:if|suppose|supposing|assume|assuming|imagine|say|let'?s say|let|consider|"
    r"for example|for instance|e\.g\.|what if|pretend|hypothetically)\b", re.I)
# True when it was said, not later: a clock, a mood, a live reading of herself.
_OF_THE_MOMENT = re.compile(
    r"\b(?:today|tonight|right now|at the moment|this (?:morning|afternoon|evening|turn|session)|"
    r"yesterday|tomorrow|so far|o'clock|coherence|confidence|tension|epsilon|gamma|pressure|"
    r"tokens?|cocoons?|tok/s|latency|uptime|mood|feel|feels|feeling|feelings|felt)\b", re.I)
# What she likes or wants is hers to change. Two answers to that are not a conflict,
# and showing them as one would press her to stay the same.
_HERS_TO_CHANGE = re.compile(
    r"\bI(?:'d|'m| am| do| don't| would| really| also)*\s+(?:prefer|like|love|enjoy|want|wish|hope|"
    r"hate|dislike|care)\b|\bmy (?:own )?(?:favou?rite|preference|wish|hope)", re.I)
_ASKS_HER_PREFERENCE = re.compile(
    r"\byou(?:'d)?\b.*\b(?:prefer|like|love|enjoy|want|wish|hope|hate|feel|mind|rather|choose|pick|"
    r"ready|ok|okay|alright|tired|happy|sad)\b|\byour (?:own )?(?:favou?rite|preference|mood|feelings?)\b|"
    r"^\W*(?:can|could|will|would|may|shall) (?:you|we|i)\b", re.I)

_TOKEN = re.compile(
    r"(?P<time>\d{1,2}:\d{2}(?::\d{2})?)"
    r"|(?P<iso>\d{4}-\d{2}-\d{2})\b"
    r"|(?P<name>\d{16,}[\w.\-]*|v?\d+(?:\.\d+){2,}|[a-z][a-z\-]*\d(?:[\w.\-]*\w)?|"
    r"\d+(?:\.\d+)?(?:\s?[-+*/×^–]\s?\d+(?:\.\d+)?)+)"
    r"|(?P<num>[$£€]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[$£€]?\d+(?:\.\d+)?|[$£€]?\.\d+)(?P<suffix>[a-z%°¢]*)"
    r"|(?P<word>[a-z][a-z'\-]*)", re.I)
_SENTENCES = re.compile(r"(?<=[.!?])[\"')\]]*\s+|\n+")
_CLAUSES = re.compile(
    r"[;()]|:(?=\s|$)|\s[-–—]+\s|—|,\s|\b(?:because|while|whereas|although|though|but|since|which|so that|"
    r"in order to|when|unless|until)\b", re.I)
_CONTRACTION = re.compile(r"'(?:s|re|m|ve|ll|d)$")


# ── one statement, reduced to what can be compared ───────────────────────────

@dataclass(frozen=True)
class Value:
    number: float
    unit: str                # "" when none was written
    kind: str                # "" plain, "min", "max", or "gap"
    rough: bool
    step: float              # how finely it was written: 4.5 billion -> 0.1 billion; 48000 -> 0
    factor: float
    written: str


@dataclass(frozen=True)
class Claim:
    sentence: str            # verbatim, for quoting
    order: Tuple[str, ...]   # its content words, as they came
    values: Tuple[Value, ...]
    denied: bool
    partial: bool            # true of some, or perhaps: its opposite can be true as well
    dangling: bool           # the subject is "it" / "they": only the question says what

    @property
    def words(self) -> FrozenSet[str]:
        return frozenset(self.order)


@dataclass(frozen=True)
class Difference:
    kind: str                # "value", "denial", "answer" or "name"
    sentence_a: str
    sentence_b: str
    label_a: str
    label_b: str
    strength: float          # only for choosing the clearest; never shown


def _stem(w: str) -> str:
    for suf in ("ing", "ied", "ed", "ies", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3 and not w.endswith("ss"):
            w = w[: -len(suf)] + ("y" if suf in ("ied", "ies") else "")
            if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "lsz":
                w = w[:-1]
            break
    return w[:-1] if len(w) > 4 and w.endswith("e") else w


def clean(text: str) -> str:
    return (text or "").translate({0x2019: "'", 0x2018: "'", 0x201C: '"', 0x201D: '"'})


def _read_number(toks, i: int, clause: str) -> Tuple[Value, int]:
    """The quantity starting at token i, with its unit, and the last token it used."""
    low, t = clause.lower(), toks[i]
    suffix, step, unit, factor = (t.group("suffix") or "").lower(), 0.0, "", 1.0
    if t.group("num"):
        raw = t.group("num")
        unit = raw[0] if raw[0] in "$£€" else ""
        digits = raw.lstrip("$£€").replace(",", "")
        n = float(digits)
        if "." in digits:
            step = 10.0 ** -len(digits.split(".")[1])
        if suffix == "k":
            factor, suffix, step = 1e3, "", step or 1.0
        if suffix in _UNITS:
            unit, f = _UNITS[suffix]
            factor *= f
        elif suffix:
            unit = suffix
    else:
        n = _WORD_NUMBERS[t.group("word").lower()]
    end, last = t.end(), i
    # "48 thousand hertz", "4 billion years", "10 cents", "3 dogs"
    for j in range(i + 1, len(toks)):
        nxt = (toks[j].group("word") or "").lower()
        if not nxt or low[end:toks[j].start()].strip(" -"):
            break
        named = False
        if nxt in _SCALE:
            factor, step = factor * _SCALE[nxt], step or 1.0
        elif not unit and nxt in _UNITS:
            unit, f = _UNITS[nxt]
            factor *= f
        elif not unit and nxt not in _STOP and nxt not in _NEGATORS and nxt not in _MONTHS:
            unit, named = _stem(nxt), True
        else:
            break
        end, last = toks[j].end(), j
        if named:
            break
    before = low[:t.start()].rstrip()
    if t.group("num") and not unit and factor == 1.0 and n == int(n) and 1500 <= n <= 2100:
        unit = "calendar year"
    kind = ("gap" if _A_GAP.match(low[end:]) else "min" if _AT_LEAST.search(before)
            else "max" if _AT_MOST.search(before) else "")
    return Value(n * factor, unit, kind, bool(_ROUGHLY.search(before)), step * factor, factor,
                 clause[t.start():end].strip()), last


def _read_date(toks, i: int, clause: str) -> Optional[Tuple[Value, int]]:
    """"March 3", "3 March 2024", "2024-03-03", "Tuesday" or "March" at token i, or None.

    A date is held as (year or 0) * 10000 + month * 100 + day."""
    def month(j):
        w = toks[j].group("word") if j < len(toks) else None
        # "may" and "march" are also ordinary words; a capital makes them months.
        return _MONTHS.get(w.lower()) if w and w[0].isupper() else None

    def number(j, low, high, suffixes):
        n = toks[j].group("num") if j < len(toks) else None
        ok = n and n.isdigit() and (toks[j].group("suffix") or "").lower() in suffixes
        return int(n) if ok and low <= int(n) <= high else None

    def made(n, unit, last):
        return Value(float(n), unit, "", False, 0.0, 1.0,
                     clause[toks[i].start():toks[last].end()]), last

    if toks[i].group("iso"):
        return made(toks[i].group("iso").replace("-", ""), "date", i)
    w = (toks[i].group("word") or "").lower()
    if w in _WEEKDAYS:
        return made(_WEEKDAYS[w], "weekday", i)
    m = d = None
    th = ("", "st", "nd", "rd", "th")
    if month(i):
        m, d, last = month(i), number(i + 1, 1, 31, th), i + 1
    elif number(i, 1, 31, th):
        last = i + 2 if i + 1 < len(toks) and (toks[i + 1].group("word") or "").lower() == "of" else i + 1
        m, d = month(last), number(i, 1, 31, th)
    if m and d:
        year = number(last + 1, 1500, 2100, ("",))
        return made((year or 0) * 10000 + m * 100 + d, "date", last + 1 if year else last)
    return made(m, "month name", i) if m else None


def _claim(clause: str, sentence: str, told: bool) -> Claim:
    low = clause.lower()
    plain = _NOT_A_DENIAL.sub(" ", low)
    implied = {m.group(0).split()[0] for m in _ALSO_DENIES.finditer(plain)}
    flips = len(_ALSO_DENIES.findall(plain)) + sum(
        1 for m in re.finditer(r"[a-z']+", plain)
        if m.group(0) in _NEGATORS or m.group(0).endswith("n't"))
    words: List[str] = []
    values: List[Value] = []
    first_word, last = None, -1
    toks = list(_TOKEN.finditer(clause))
    for i, t in enumerate(toks):
        if i <= last or t.group("time"):
            continue
        if t.group("name"):
            words.append(re.sub(r"\s", "", t.group(0).lower()))
            continue
        w = (t.group("word") or "").lower()
        prev = (toks[i - 1].group("word") or "").lower() if i else ""
        dated = _read_date(toks, i, clause)
        if dated:
            values.append(dated[0])
            last = dated[1]
            continue
        if t.group("num") and (prev in _LABELS or (t.group("suffix") or "").lower() in ("st", "nd", "rd", "th")):
            words.append(f"{prev if prev in _LABELS else ''}{t.group(0).lower()}")
            continue
        if t.group("num") or w in _WORD_NUMBERS:
            value, last = _read_number(toks, i, clause)
            values.append(value)
            continue
        if w in _NEGATORS or w in implied or w.endswith("n't"):
            continue                                         # counted in `flips`
        w = _CONTRACTION.sub("", w)
        first_word = first_word or w
        if w in _FIRST_PERSON:
            words.append("@them" if told else "@her")
        elif w in _SECOND_PERSON:
            words.append("@her" if told else "@them")
        elif w in _OPPOSITE:
            flips += 1
            words.append(_stem(_OPPOSITE[w]))
        elif w not in _STOP and w not in _SCALE:
            words.append(_stem(w))
    denied = bool(flips % 2)
    return Claim(sentence, tuple(words), tuple(values), denied,
                 bool(_PARTIAL.search(low) or (denied and _WHOLE.search(low))),
                 first_word in ("it", "this", "that", "they", "he", "she", "these", "those"))


# What a person says to her is often a question or a request. Only what is shaped
# like a statement counts as something she was told.
_STATEMENT = re.compile(
    r"^\W*(?:(?:and|so|but|well|also)\s+)?(?:(?:my|our|the|i|we|it|this|that|his|her|their|there)\b|"
    r"(?:i|we|it|that|there)'\w+\b|[A-Z][\w-]*(?:\s+[A-Z]?[\w-]+){0,3}\s+"
    r"(?:is|are|was|were|isn't|aren't|wasn't|has|have|had|will|costs?|weighs?|runs?)\b)", re.I)
# "what bpm is the song", with no question mark, is still a question.
_ASKS = re.compile(
    r"^\W*(?:(?:and|so|but|well|ok|okay|hey)\s+)?(?:what|who|whom|whose|when|where|why|how|which|is|are|"
    r"was|were|am|do|does|did|can|could|will|would|should|may|shall|has|have)\b", re.I)
_PLEASE_REMEMBER = re.compile(
    r"^\W*(?:please\s+)?(?:remember|note|fyi|keep in mind|know|just so you know)\b,?(?:\s+that\b)?\s+", re.I)


def _not_to_hold_her_to(sentence: str, told: bool) -> bool:
    """Supposed, true only of the moment, or hers to change."""
    return bool(_SUPPOSING.match(sentence) or _OF_THE_MOMENT.search(sentence)
                or (not told and _HERS_TO_CHANGE.search(sentence)))


@lru_cache(maxsize=256)
def claims(text: str, told: bool = False) -> Tuple[Claim, ...]:
    """The statements in a text that could disagree with another memory.

    `told` is True for what a person said to her."""
    out: List[Claim] = []
    for sentence in _SENTENCES.split(clean(text)):
        s = re.sub(r"^\s*(?:[-*•>#]+|\(?\d{1,2}[.)])\s+", "", sentence).strip().strip("*_")
        if told:
            s = _PLEASE_REMEMBER.sub("", s)
        if len(s) < 2 or _not_to_hold_her_to(s, told):
            continue
        parts = [c for c in _CLAUSES.split(s) if c and c.strip()]
        if s.endswith("?"):
            # "My dog is 3 years old, what should he eat?" still says how old he is.
            if not told:
                continue
            parts = parts[:-1]
        for part in parts:
            if told and (_ASKS.match(part) or not _STATEMENT.match(part)):
                continue
            c = _claim(part, s, told)
            if c.order or c.values:
                out.append(c)
    return tuple(out)


# ── do two statements disagree? ──────────────────────────────────────────────

def _same_number(x: Value, y: Value) -> bool:
    gap, size = abs(x.number - y.number), max(abs(x.number), abs(y.number))
    if x.unit == y.unit == "date" and min(x.number, y.number) < 10000:
        return x.number % 10000 == y.number % 10000         # one was written without its year
    if x.unit in _EXACT_UNITS or y.unit in _EXACT_UNITS:
        return gap == 0
    if gap <= 0.5 * max(x.step, y.step) * 1.000001:          # one is the other, rounded
        return True
    allowed = 0.15 if x.rough or y.rough else 0.03 if x.factor != y.factor else 0.002
    return gap <= allowed * size


def _comparable(x: Value, y: Value) -> bool:
    if x.kind != y.kind or x.kind == "gap":
        return False
    if x.unit == y.unit:
        return True
    # One has no unit written ("48k" / "96000 hertz"). Not when they are far apart:
    # "33" and "3 hours" are then probably about different things.
    return (("" in (x.unit, y.unit)) and not {x.unit, y.unit} & _EXACT_UNITS
            and 0.05 <= (abs(x.number) or 1e-9) / (abs(y.number) or 1e-9) <= 20)


def _unmatched(xs: Tuple[Value, ...], others: Tuple[Value, ...]) -> List[Value]:
    """The values that the other text has nowhere."""
    return [x for x in xs if not any(
        (x.unit == y.unit or _comparable(x, y)) and _same_number(x, y) for y in others)]


def _one_value_apart(a: Claim, b: Claim, all_a: Tuple[Value, ...],
                     all_b: Tuple[Value, ...]) -> Optional[Tuple[Value, Value]]:
    """The one value on each side that the other text has nowhere, or None."""
    la, lb = _unmatched(a.values, b.values + all_b), _unmatched(b.values, a.values + all_a)
    if len(la) == len(lb) == 1 and _comparable(la[0], lb[0]):
        return la[0], lb[0]
    return None


def _about_the_same_thing(a: Claim, b: Claim, same_question: bool, counted: bool) -> bool:
    """Whether two statements are close enough that they cannot both be right.

    `counted`: they share a unit, which is some evidence of itself ("3 dogs" / "4 dogs")."""
    shared = a.words & b.words
    only_a, only_b = a.words - b.words, b.words - a.words
    if only_a and only_b:
        return False                # each names something the other does not: two things
    alike = len(shared) / len(a.words | b.words) if a.words | b.words else 0.0
    if same_question:
        return len(shared) + counted >= 2 and alike >= 0.4
    if a.dangling or b.dangling:
        return False
    specific = {w for w in shared if not w.startswith("@") and w not in _GENERIC}
    whose = any(w.startswith("@") for w in shared)
    if not only_a and not only_b:
        return len(specific) >= 2 or (whose and (len(specific) >= 1 or counted))
    # One says more than the other. If the extra word comes before anything they
    # share, it is part of the subject: "my wife likes" is not "I like".
    longer, extra = (a, only_a) if only_a else (b, only_b)
    for w in longer.order:
        if w in extra:
            return False
        if w in specific:
            break
    return len(specific) >= 3 and alike >= 0.6


def _compare(a: Claim, b: Claim, same_question: bool = False, all_a: Tuple[Value, ...] = (),
             all_b: Tuple[Value, ...] = ()) -> Optional[Difference]:
    apart = _one_value_apart(a, b, all_a, all_b)
    bonus = 2.0 if same_question else 0.0
    if apart and a.denied == b.denied:
        x, y = apart
        if _about_the_same_thing(a, b, same_question, bool(x.unit) and x.unit == y.unit):
            return Difference("value", a.sentence, b.sentence, x.written, y.written,
                              bonus + len(a.words & b.words))
    elif a.denied != b.denied and not apart and not (a.partial or b.partial):
        shared, either = a.words & b.words, a.words | b.words
        denier, other = (a, b) if a.denied else (b, a)
        # "not open on Sunday" does not deny "open on Monday".
        if (len(shared) >= 2 and len(shared) >= 0.8 * len(either)
                and not _unmatched(denier.values, other.values)
                and _about_the_same_thing(a, b, same_question, False)):
            said = {False: "says so", True: "says not"}
            return Difference("denial", a.sentence, b.sentence, said[a.denied], said[b.denied],
                              bonus + len(shared))
    return None


# ── do two memories disagree? ────────────────────────────────────────────────

_YES_NO_QUESTION = re.compile(
    r"(?:^|[.!?,]\s+)(?:so\s+|and\s+)?(?:is|are|was|were|am|do|does|did|can|could|will|would|"
    r"should|has|have|had)\b|\byes or no\b", re.I)
_YES = re.compile(r"^\W*(?:yes|yeah|yep|correct|true)\b", re.I)
_NO = re.compile(r"^\W*(?:no|nope|incorrect|false)\b(?!\s+(?:doubt|problem|matter|worries))", re.I)
_THIS_OR_THAT = re.compile(r"\b([a-z][a-z'-]{2,})\s+or\s+(?:a |an |the )?([a-z][a-z'-]{2,})\b", re.I)
# "Your dog's name is Rex", "my studio is in Ohio", "the paper was written by Ada".
_NAMED = re.compile(
    r"\b((?i:the|my|your|our|his|her|their|its)\s+[\w' -]{2,60}?)\s+(?:is|was|are|were)\s+"
    r"(?:called\s+|named\s+)?((?:(?:written|made|built|created|recorded|based|located)\s+)?"
    r"(?:in|at|by|from)\s+)?"
    r"([A-Z][\w'-]*(?:\s+(?:[A-Z][\w'-]*|major|minor|sharp|flat|of))*)(?:\s+now)?\W*$")


@lru_cache(maxsize=1024)
def _question(q: str) -> Tuple[FrozenSet[str], Tuple[Value, ...], bool]:
    """The content words and the numbers in what was asked, and whether it says "not"."""
    parts = [_claim(c, "", True) for c in _CLAUSES.split(clean(q)) if c and c.strip()]
    return (frozenset(w for p in parts for w in p.order if not w.startswith("@") and w not in _ASKING),
            tuple(v for p in parts for v in p.values), sum(p.denied for p in parts) % 2 == 1)


def topic_words(text: str) -> FrozenSet[str]:
    """What a question or a statement is about: its content words, stemmed."""
    return _question(text)[0]


def plain_words(text: str) -> List[str]:
    """The same, as they are written, for a search that does not stem."""
    skip = _STOP | _ASKING | _FIRST_PERSON | _SECOND_PERSON | _NEGATORS
    found = (w.lower() for w in re.findall(r"[^\W\d_][\w'-]+", clean(text)))
    return list(dict.fromkeys(w for w in found if w not in skip))


def _all_in(xs: Tuple[Value, ...], ys: Tuple[Value, ...]) -> bool:
    return all(any(_same_number(x, y) for y in ys) for x in xs)


def same_question(qa: str, qb: str) -> bool:
    if " ".join(qa.lower().split()) == " ".join(qb.lower().split()):
        return bool(qa.strip())
    (wa, na, not_a), (wb, nb, not_b) = _question(qa), _question(qb)
    return (len(wa | wb) >= 2 and len(wa & wb) >= 0.75 * len(wa | wb) and not_a == not_b
            and _all_in(na, nb) and _all_in(nb, na))


def first_sentence(text: str) -> str:
    return next((s.strip() for s in _SENTENCES.split(clean(text)) if s.strip()), "")


def _different_answer(q: str, ra: str, rb: str) -> Optional[Difference]:
    """The same question: answered yes and no, with the other option, or with another number."""
    fa, fb = first_sentence(ra), first_sentence(rb)
    if (_ASKS_HER_PREFERENCE.search(q) or _OF_THE_MOMENT.search(q)
            or _not_to_hold_her_to(fa, False) or _not_to_hold_her_to(fb, False)):
        return None
    if _YES_NO_QUESTION.search(q):
        if _YES.match(fa) and _NO.match(fb):
            return Difference("answer", fa, fb, "yes", "no", 20.0)
        if _NO.match(fa) and _YES.match(fb):
            return Difference("answer", fa, fb, "no", "yes", 20.0)
    m = _THIS_OR_THAT.search(q)
    if m and {m.group(1).lower(), m.group(2).lower()} != {"yes", "no"}:
        options = {_stem(o.lower()): o.lower() for o in m.groups()}

        def picks(f: str) -> Optional[str]:
            c = _claim(f, f, False)
            has = [o for o in options if o in c.words]
            return options[has[0]] if len(has) == 1 and not c.denied else None
        pa, pb = picks(fa), picks(fb)
        if pa and pb and pa != pb:
            return Difference("answer", fa, fb, pa, pb, 18.0)
    # "120" / "It's 128 bpm": the answer is the number, and little else is said.
    given = _question(q)[1]
    ca, cb = claims(fa)[:1], claims(fb)[:1]
    if ca and cb and len(ca[0].values) == len(cb[0].values) == 1 and ca[0].denied == cb[0].denied:
        a, b = ca[0], cb[0]
        apart = _one_value_apart(a, b, given, given)
        extra_a, extra_b = a.words - b.words - _GENERIC, b.words - a.words - _GENERIC
        if apart and not (extra_a and extra_b):
            return Difference("value", fa, fb, apart[0].written, apart[1].written, 16.0)
    return None


def _different_name(a: str, b: str, told_a: bool, told_b: bool) -> Optional[Difference]:
    def names(text, told):
        for s in _SENTENCES.split(clean(text)):
            m = None if _not_to_hold_her_to(s, told) else _NAMED.search(s)
            if m:
                yield s.strip(), (_claim(m.group(1), "", told).words, m.group(2)), m.group(3)
    for sa, thing_a, name_a in names(a, told_a):
        for sb, thing_b, name_b in names(b, told_b):
            if (thing_a == thing_b and any(w[0] != "@" for w in thing_a[0])
                    and thing_a[0] != {"@them", "name"}         # more likely two people
                    and not set(name_a.lower().split()) & set(name_b.lower().split())):
                return Difference("name", sa, sb, name_a, name_b, 10.0)
    return None


def texts_differ(ta: str, tb: str, told_a: bool = False, told_b: bool = False,
                 same: bool = False, given: Tuple[Value, ...] = (),
                 asked_a: FrozenSet[str] = frozenset(),
                 asked_b: FrozenSet[str] = frozenset()) -> Optional[Difference]:
    """The clearest point on which two texts disagree, or None.

    `given`: numbers the question already contained, so repeating one claims nothing.
    `asked_a`, `asked_b`: what only one of the two questions says."""
    ca, cb = claims(ta, told_a), claims(tb, told_b)
    # "96 kHz, not 48 kHz" does not say 48.
    va = tuple(v for c in ca if not c.denied for v in c.values) + given
    vb = tuple(v for c in cb if not c.denied for v in c.values) + given
    having: Dict[str, List[int]] = {}
    for i, c in enumerate(cb):
        for w in c.words:
            having.setdefault(w, []).append(i)
    best = _different_name(ta, tb, told_a, told_b)
    for x in ca:
        for i in sorted({i for w in x.words for i in having.get(w, ())}):
            y = cb[i]
            # "The total is $300" leaves it to its question to say which total.
            if len(x.words & y.words) < 3 and asked_a - x.words and asked_b - y.words:
                continue
            d = _compare(x, y, same, va, vb)
            if d and (best is None or d.strength > best.strength):
                best = d
    return best


def difference(a: Dict, b: Dict) -> Optional[Tuple[Difference, str, str]]:
    """The clearest point on which two stored exchanges disagree, or None.

    Returns (difference, side_a, side_b). A side is "reply" (she said it) or
    "told" (it was said to her)."""
    qa, qb = a.get("query") or "", b.get("query") or ""
    text = {"reply": (a.get("response") or "", b.get("response") or ""), "told": (qa, qb)}
    (words_a, na, _), (words_b, nb, _) = _question(qa), _question(qb)
    same = same_question(qa, qb)
    found: List[Tuple[Difference, str, str]] = []

    # Two problems with different numbers in them have different answers.
    if same or not (na and nb) or _all_in(na, nb):
        for d in ((_different_answer(qa, *text["reply"]) if same else None),
                  texts_differ(*text["reply"], same=same, given=na + nb,
                               asked_a=frozenset() if same else words_a - words_b,
                               asked_b=frozenset() if same else words_b - words_a)):
            if d:
                found.append((d, "reply", "reply"))
    sides = (("told", "told"),) if same else (("told", "told"), ("told", "reply"), ("reply", "told"))
    for side_a, side_b in sides if qa != qb else ():
        d = texts_differ(text[side_a][0], text[side_b][1], side_a == "told", side_b == "told")
        if d:
            found.append((d, side_a, side_b))
    return max(found, key=lambda f: f[0].strength) if found else None
