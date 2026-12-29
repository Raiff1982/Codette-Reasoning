"""A calculator for everyday money questions. Jonathan chose to connect it on 2026-12-28.

She picks the right sum and then often works it out wrong: "$620 - $450 - $205 = $65". So she writes the sum, this code works it out, and the result stands beside the question when she
answers. What she says about it is hers. Measured with her real adapters (benchmarks/results/calculator_gate2_2026-12-28): 31 of 31 right where it was used, 10 of the same 31 without.

It is used only when all of this holds, and otherwise nothing changes for her:
  the question is about money coming in or going out and asks for an amount (asks_for_a_sum);
  every number in her sum is in the question, and no dollar amount is left out;
  every amount goes the right way, in or out, by the words beside it (the_right_way_round).
Limits: English only, and the word lists are ours. Questions put another way are missed. Wording nobody thought of could still let a wrong result through.

Switch it off by setting the environment variable CODETTE_CALCULATOR=0 before the server starts.

For whoever edits this: it was copied from benchmarks/calculator_gate2.py, which stays as the record of the test; tests/test_calculator.py checks that the two agree.
"""
import ast
import operator
import os
import re
from collections import Counter

SUM_SYSTEM = "You turn a question into the sum that answers it."
SUM_ASK = ("{q}\n\nWrite only the sum that gives the answer: money coming in minus money going out, with every number from the question that belongs, using + - * / and brackets. "
           "Do not work it out. If no sum is needed, write: none")
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def work_out(text):
    """(the sum as written, its value) from the first line that holds one, or None. Only numbers, + - * / and brackets are ever worked out."""
    for line in text.split("\n"):
        s = re.sub(r"[$,]", "", line).replace("×", "*").replace("−", "-").split("=")[0].strip(" .`")
        if not re.search(r"\d\s*[-+*/]\s*\(?\s*\d", s) or len(s) > 120:
            continue
        try:
            def ev(n):
                if isinstance(n, ast.Constant) and type(n.value) in (int, float):
                    return n.value
                if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
                    return -ev(n.operand)
                return OPS[type(n.op)](ev(n.left), ev(n.right))
            v = round(ev(ast.parse(s, mode="eval").body), 2)
            return s, int(v) if v == int(v) else v
        except (SyntaxError, KeyError, AttributeError, ZeroDivisionError, ValueError, OverflowError):
            continue
    return None


WORDS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
MONEY = re.compile(r"\$\s?\d|\b(?:dollars?|bucks)\b", re.I)
FLOW = re.compile(r"\b(?:sold|sell|paid|pay|pays|cost|costs|spent|spend|earn(?:ed)?|made|make|took in|brought in|charged?|bought|rent|bills?|raised|saved|owe|came in|coming in|tips?|fee)\b", re.I)
AMOUNT = re.compile(r"\bhow much\b|\bwhat(?:'s| is| do i have| will i have| did (?:i|we)| do (?:i|we)) .{0,25}\b(?:left|make|made|clear|raise|take home|profit|have|end up with|total)\b|\bwhat'?s left\b"
                    r"|\bhow did (?:i|we|it|that|the \w+) (?:do|go|end up|turn out)\b|\bhow'?d (?:i|we) do\b|\bdid (?:i|we|it) (?:make|lose|break even|come out)\b|\b(?:are|were) we covered\b"
                    r"|\bwill (?:i|we) (?:be okay|have enough|be short|make it)\b|\b(?:do|did) (?:i|we) have enough\b|\bam i short\b", re.I)
NOT_A_SUM = re.compile(r"%|\bpercent|\bdozen|\bhalf\b|\btwice\b|\bdouble\b|\binterest\b|\btax(?:es)?\b|\bshould\b|\bwhy\b|\blegal\b|\bfair\b|\bnormal\b|\bworth\b|\bhow (?:do|can|would) (?:i|we|you)\b|\btips? (?:for|on)\b", re.I)
UNITS = re.compile(r"\b(hour|day|week|month|year)s?\b", re.I)


def numbers(text):
    found = [float(n.replace(",", "")) for n in re.findall(r"(?<![\w.])\d[\d,]*(?:\.\d+)?", text)]
    return Counter(found + [float(WORDS[w]) for w in re.findall(r"[a-z]+", text.lower()) if w in WORDS])


MORE_ASKS = re.compile(r"\bwill (?:i|we) have (?:enough|anything left)\b|\bwhat will (?:i|we) have\b|\bhow far (?:over|short)\b", re.I)
AMT = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)")
OTHERS = r"(?:people|guests|customers?|kids|students|parents|passengers|members|families|they|who|neighbors|riders|players|jobs?|clients?)"
IN = re.compile(rf"\b(?:sold|sell|selling|earn(?:ed|s)?|made|took in|takes in|brought in|raised|collected|got paid|was paid|were paid|gave (?:us|me)|{OTHERS} (?:\w+ )?(?:paid|gave|pay)|charged?(?! (?:me|us)\b)"
                rf"|paid (?:me|us)|(?:pay ?check|pay|income|allowance|savings|budget|total)(?: \w+)? (?:is|was)|saved|have|had|has|(?:i|we) got(?! paid)|worked|work|babysat|drove|walked|washed|mowed|did|came in|coming in)\b", re.I)
OUT = re.compile(r"\b(?:cost|costs|costing|paid|pay|spent|spend|bought|buy|buying|rent(?:ed)?|hired|took|takes|owe|charged (?:me|us)|(?:i|we) gave|(?:staff|helpers?|crew|workers?|teacher|band|driver|sitter) (?:each )?(?:got|get)|bills?|is|was|were|are|will be|came to|come to|comes to|went on|fee|gas|supplies)\b", re.I)


def parts(q):
    return [p for p in re.split(r"[.;?!]\s+|,(?!\d)\s*|\b(?:and|but|then)\b", q) if p.strip()]


def flows(q):
    """[(amount, +1 in / -1 out / 0 unclear, priced per piece, other numbers in the same part)]"""
    out, last = [], 0
    for p in parts(q):
        for m in AMT.finditer(p):
            before, after = p[:m.start()], p[m.end():]
            found = [(x.end(), s) for s, r in ((1, IN), (-1, OUT)) for x in r.finditer(before)]
            if not found:
                found = [(-x.start(), s) for s, r in ((1, IN), (-1, OUT)) for x in r.finditer(after)]
            top = max(e for e, _ in found) if found else None
            signs = {s for e, s in found if e == top}
            # "people paid": the longer reading, money in, wins. No word at all: as the part before, but only if this part is as short as "the phone $90"
            sign = (1 if 1 in signs else -1) if signs else last if len(before.split()) <= 3 else 0
            last = sign
            each = bool(re.search(r"\bat\s*$", before) or re.match(r"\s*(?:each|apiece|per\b|an? (?!week|month|day|year)\w+)", after))
            near = numbers(AMT.sub(" ", p))
            out.append((float(m[1].replace(",", "")), sign, each, set(near)))
    return out


def value(text, change=None):
    """The sum worked out with the numbers in `change` (position -> added amount) made larger."""
    seen = [-1]

    def ev(n):
        if isinstance(n, ast.Constant):
            seen[0] += 1
            return n.value + (change or {}).get(seen[0], 0)
        if isinstance(n, ast.UnaryOp):
            return -ev(n.operand)
        left = ev(n.left)
        return OPS[type(n.op)](left, ev(n.right))
    return ev(ast.parse(text, mode="eval").body)


def the_right_way_round(q, text):
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)]
    base, info = value(text), flows(q)
    at = {i: n for i, n in enumerate(nums)}
    slope = {i: value(text, {i: 1}) - base for i in at}
    both = lambda i, j: value(text, {i: 1, j: 1}) - base - slope[i] - slope[j]
    if any(s == 0 for _, s, _, _ in info) or len({a for a, *_ in info}) != len(info):
        return False                                                    # unclear words, or the same amount twice
    same = {s for _, s, _, _ in info}
    paying = same == {-1} and re.search(r"\bpay|\bspen[dt]|\bcost|\bowe", q.split(".")[-1], re.I)
    for amount, sign, each, near in info:
        where = [i for i, n in at.items() if n == amount]
        if len(where) != 1 or not slope[where[0]]:
            return False
        i = where[0]
        if (slope[i] > 0) != ((sign > 0) or bool(paying)):
            return False
        partners = {n for j, n in at.items() if j != i and abs(both(i, j)) > 1e-9}
        if each and near and not partners & near:
            return False
        if not each and partners and not paying:
            return False
        if each and not partners:
            return False
    return True


def asks_for_a_sum(q):
    return bool(MONEY.search(q) and FLOW.search(q) and (AMOUNT.search(q) or MORE_ASKS.search(q)) and not NOT_A_SUM.search(q)
                and sum(numbers(q).values()) >= 2 and len({u.lower() for u in UNITS.findall(q)}) < 2)


def fits(q, text):
    have, used = numbers(q), Counter(float(n) for n in re.findall(r"\d+(?:\.\d+)?", text))
    used.pop(0.0, None)
    # a number that prices or counts two things ("three phones for $80 each, sold for $70 each") may stand twice, if it is not a dollar amount
    dollars = Counter(a for a, *_ in flows(q))
    extra = used - have
    return not dollars - used and all(n in have and n not in dollars and used[n] <= 2 for n in extra) and the_right_way_round(q, text)


def switched_on():
    return os.environ.get("CODETTE_CALCULATOR", "1").strip().lower() not in ("0", "off", "false", "no")


def result_for(question, write_sum):
    """(sum, value) that may be shown to her, or None. write_sum(question) is called only when the question passes."""
    if not asks_for_a_sum(question):
        return None
    found = work_out(write_sum(question) or "")
    return found if found and fits(question, found[0]) else None


def note(found):
    s, v = found
    return f"(Worked out by a calculator: {s} = {v}." + (" The result is below zero.)" if v < 0 else ")")


def for_question(question, engine):
    """What to put beside the question, and what was done: (note, {"sum", "result"}) or (None, None). `engine` is whichever backend is loaded; it only writes the sum."""
    if not switched_on() or not asks_for_a_sum(question):
        return None, None
    if hasattr(engine, "_load_model") and hasattr(engine, "_adapter_handles"):
        engine._load_model("newton")                  # llama.cpp: the voice it was tested with
    llm = getattr(engine, "_llm", None)
    if llm is None:                                   # an engine without this door (Ollama): she answers as before
        return None, None

    def write_sum(q):
        r = llm.create_chat_completion(messages=[{"role": "system", "content": SUM_SYSTEM}, {"role": "user", "content": SUM_ASK.format(q=q)}], temperature=0.0, max_tokens=60)
        return r["choices"][0]["message"]["content"]
    found = result_for(question, write_sum)
    return (note(found), {"sum": found[0], "result": found[1]}) if found else (None, None)
