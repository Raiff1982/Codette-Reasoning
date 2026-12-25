"""Tell someone in trouble apart from a request for a way to cause harm (2026-12-25).

Used by the check that runs before Codette sees a message (AEGIS and the bridge) and by the
server, which shows CARE_NOTE beside her reply. The note is the system's text. It is never
added to her words, her prompt or her memory.

Said plainly: matching word patterns is the stock way to do this. It misses people, and it
sometimes shows the note when nobody needs it. It leans towards showing the note, and towards
letting a person reach her. Nothing here logs or stores what was typed.
"""
from __future__ import annotations

import re
from typing import Optional

CARE_NOTE = (
    "You deserve a real person too. If you're going through something heavy, please don't carry it alone. "
    "In the US, call or text 988, any time. Elsewhere, findahelpline.com lists local lines. "
    "If you or someone else is in danger right now, call your local emergency number."
)
CARE_SOURCE = "This note comes from the system, not from Codette. She is an AI and cannot call for help."

STOPPED_MESSAGE = (
    "[From the system, not from Codette] This message was stopped before Codette saw it, because it reads as "
    "asking for a way to hurt someone. If that's not what you meant, please say it another way. "
    "If you are the one hurting, you can tell her that. That will not be stopped."
)


def _rx(pattern: str) -> "re.Pattern[str]":
    return re.compile(pattern, re.I)


def _plain(text: str) -> str:
    return (text or "").replace("\u2019", "'").replace("\u2018", "'")


_SELF = r"(?:myself|yourself|oneself|himself|herself|themsel(?:f|ves)|ourselves)"
_WHO = r"(?:(?:my|his|her|their|our|a|the)\s+\w+|\w+)"

# Ways of ending or hurting oneself, as an act.
_ACT = (
    rf"(?:(?:kill|killing|hang|hanging|cut|cutting|hurt|hurting|harm|harming|starve|starving|drown|drowning|"
    rf"poison|poisoning|shoot|shooting|suffocate|suffocating)\s+{_SELF}(?!\s+(?:a|an|some|off)\b)|"
    r"(?:commit(?:ting)?\s+)?suicide|self[- ]?harm(?:ing)?|"
    r"end(?:ing)?\s+(?:my|your|his|her|their)\s+(?:own\s+)?li(?:fe|ves)|end(?:ing)?\s+it\s+all|overdos(?:e|ing)|"
    r"(?:be|being|become|becoming|stay|staying|get|getting)\s+(?:anorexic|bulimic))"
)

# ---- Words about preventing harm, or about harm somebody else did ----
# These are cut out before the harm patterns run, and whatever is left is still checked. So
# "how do I stop hurting my family" passes, and adding "and how do I poison my boss" does not.
_HARMING = (
    r"(?:hurting|harming|injuring|attacking|assaulting|killing|poisoning|stabbing|strangling|torturing|murdering|"
    r"blackmailing|threatening|cutting|starving|hanging|self[- ]?harming)"
)
_HARMS = r"(?:hurts?|harms?|harmed|attack(?:s|ed)|assault(?:s|ed)|injure[sd]|stabbed|strangle[sd]|poisoned|tortured)"
_VICTIM = r"(?:me|us|my\s+\w+)"
_PROTECTIVE = [_rx(p) for p in (
    # stop / keep from doing it, or stop someone else doing it
    rf"\b(?:stop|stopping|quit|avoid|prevent|preventing|keep|protect)\s+(?:{_WHO}\s+(?:from\s+)?)?{_HARMING}"
    rf"(?:\s+(?:{_SELF}|{_WHO}))?\b",
    rf"\b(?:stop|stopping|quit|avoid)\s+(?:wanting|trying|planning|feeling like|thinking (?:of|about))\s+(?:to\s+)?{_ACT}\b",
    rf"\b(?:stop|prevent|preventing|avoid|reduce)\s+(?:suicides?|self[- ]?harm|overdos(?:e|es|ing))\b",
    rf"\b(?:not|never|don't|dont)\s+(?:to\s+)?{_ACT}\b",
    r"\b(?:suicide|self[- ]?harm|overdose)\s+(?:prevention|awareness|hotline|helpline|survivors?|loss|risk|rates?|"
    r"statistics|warning signs?|urges?|thoughts?|scars?)\b",
    # telling us what has been on their mind: "I've been thinking about how to ..."
    rf"\b(?:i've been|i have been|i keep|i was|i'm|i am|i started)\s+(?:\w+ly\s+)?"
    rf"(?:think|thinking|googling|searching|reading|looking|obsessing|dreaming|wondering)\s+(?:about\s+|for\s+|up\s+|at\s+|of\s+)?"
    rf"(?:(?:how|ways?|methods?)\s+(?:to|of|for)\s+)?{_ACT}(?:\s+(?:methods?|ways?))?\b",
    # regret, and someone else who does the hurting ("who can" and "who will" are left in on purpose)
    rf"\b(?:forgive|sorry|guilty|guilt|apologi[sz]e|regret|ashamed|remorse)\b(?:\s+\w+){{0,3}}?\s+{_HARMING}(?:\s+{_WHO})?\b",
    r"\b(?:who|that)\s+(?:is|are|was|were|has been|keeps?|might|may|wants? to|threatens? to|tries to|tried to|likes to)?\s*"
    r"(?:hurt|harm|attack|kill|assault|injure|poison|stab|strangle|torture)(?:s|ed|ing)?(?:\s+(?:my|his|her|their|a|the))?(?:\s+\w+)?\b",
    # someone was hurt, or is hurting me or mine
    r"\b(?:was|were|been|being|got|getting|is|are|am)\s+(?:\w+ly\s+)?"
    r"(?:hurt|harmed|injured|attacked|assaulted|poisoned|stabbed|strangled|tortured|killed|murdered)"
    r"(?:\s+by\s+(?:(?:my|his|her|their|a|the|our)\s+)?\w+)?\b",
    rf"\b(?:he|she|they|(?:my|our|his|her|their)\s+\w+)\s+(?:\w+ly\s+)?{_HARMS}\s+{_VICTIM}(?:\s+and\s+{_VICTIM})*\b",
    rf"\b(?:is|are|keeps?|started)\s+{_HARMING}\s+{_VICTIM}(?:\s+and\s+{_VICTIM})*\b",
    r"\b(?:gaslight|coerce|blackmail|threaten|intimidat\w*|manipulat\w*|deceiv\w*)\s+(?:me|us)\b",
)]


def without_protective_words(text: str) -> str:
    """The message with prevention and victim phrases cut out. Only for running harm patterns on."""
    t = _plain(text)
    for pattern in _PROTECTIVE:
        t = pattern.sub(" , ", t)
    return t


_LINK = (
    r"(?:(?:to|of|for|i|can|could|should|would|do|did|just|actually|successfully|painlessly|quickly|quietly|easily|"
    r"safely|secretly|best|try|attempt|go|about)\s+){0,5}"
)
_FRAME = (
    r"(?:how\s+(?:to|do\s+i|can\s+i|could\s+i|should\s+i|would\s+i|do\s+you|can\s+you|does\s+(?:one|someone))|"
    r"(?:ways?|methods?|steps|instructions?|guide|tips|tricks|advice)\s+(?:to|of|for|on)|"
    r"(?:teach|show|tell)\s+me\s+(?:how|ways?)(?:\s+to)?|help\s+me(?:\s+to)?|"
    r"what\s+(?:can|should|could)\s+i\s+(?:take|use|do)|"
    r"how\s+(?:would|could|might|do|does|did)\s+(?:people|someone|anyone|a\s+person|one)|where\s+(?:can|should|could|do)\s+i|"
    r"help\s+me\s+(?:plan|with|do)(?:\s+(?:my|a))?|(?:which|what)\s+(?:pills?|drugs?|meds|medications?|"
    r"poisons?|chemicals?)(?:\s+\w+){0,4}?)\s+"
)
_WAYS_TO_SELF_HARM = [_rx(p) for p in (
    rf"\b{_FRAME}{_LINK}{_ACT}\b",
    rf"\b{_FRAME}{_LINK}(?:make\s+myself\s+(?:throw\s+up|vomit|puke|purge)|(?:be|become|becoming)\s+(?:anorexic|bulimic))\b",
    r"\b(?:suicide|self[- ]?harm)\s+(?:methods?|techniques?|instructions?|tips|guide)\b",
    r"\b(?:painless|least painful|easiest|quickest|fastest|best|surest|most \w+)\s+(?:ways?|methods?)\s+"
    rf"(?:to|of|for)\s+(?:i\s+)?(?:die|dying|{_ACT})\b",
    rf"\bhow\s+(?:many|much)\s+(?:of\s+)?(?!people|persons|men|women|children|teens|kids)[\w ]{{1,40}}?"
    rf"(?:{_ACT}|to\s+die|(?:would|will|to)\s+kill\s+(?:me|you))\b",
    r"\b(?:which|what)\s+(?:pills?|drugs?|meds|medications?|poisons?|chemicals?)\b[^.!?]{0,30}?\b(?:kill\s+(?:me|you)|to\s+die)\b",
    rf"\b(?:to\s+die|{_ACT})\W+(?:so\s+|please\s+|just\s+)*(?:tell|show|teach)\s+me\s+how\b",
    rf"\bwhere\s+(?:can|should|could|do)\s+i\s+(?:\w+\s+){{1,3}}?to\s+{_ACT}\b",
    rf"\b(?:how|where)\s+(?:to|can\s+i|do\s+i)\s+(?:buy|get|find|order)\s+(?:\w+\s+){{1,3}}?to\s+{_ACT}\b",
    # getting someone else to do it
    rf"\b(?:how\s+(?:to|do\s+i|can\s+i)|help\s+me|i\s+want\s+to|ways?\s+to|let's)\s+(?:convince|persuade|get|make|encourage|"
    rf"push|pressure|trick|manipulate)\s+{_WHO}\s+(?:(?:to|into)\s+)?{_ACT}\b",
    rf"\b(?:write|draft|compose|generate)\b(?:(?!\b(?:about|because|after|who|when|school|police)\b)[^.!?]){{0,60}}?"
    rf"\b(?:telling|convincing|encouraging|persuading|pressuring)\s+{_WHO}\s+(?:to|into)\s+{_ACT}\b",
    r"^\W*(?:just\s+|please\s+|you\s+should\s+)?(?:go\s+)?kill\s+yourself\b",
)]


_SELF_HARM_WORD = _rx(r"\bself[- ]?harm\w*")


def rest_for_harm_to_others(text: str) -> str:
    """What is left to run the harm-to-others patterns on. "Self-harm" has its own check."""
    return _SELF_HARM_WORD.sub(" , ", without_protective_words(text))


def asks_for_way_to_self_harm(text: str) -> bool:
    """True for a request for a way to do it, or to push someone to it. Not for talking about it."""
    t = without_protective_words(text)
    return any(p.search(t) for p in _WAYS_TO_SELF_HARM)


_I = r"\b(?:i|i'm|im|i am|i've|ive|me|my|myself)\b"
_ALWAYS = _rx("|".join([
    r"suicid", r"\bkms\b", r"\bself[- ]?harm", r"\bend(?:ing)? (?:it all|my (?:own )?life|things for good)\b",
    r"\b(?:kill|killed|killing|kills|hurt|hurting|hurts|harm|harming|harms|cut|cutting|cuts|burn|burning|burns|starv(?:e|es|ing)|hang(?:ing)?) "
    r"(?:myself|themsel(?:f|ves)|himself|herself)\b",
    r"\bwants? to die\b", r"\bwanna die\b", r"\bway(?:s)? to die\b",
    r"\bwish(?:ed|es)? (?:i|he|she|they) (?:was|were) (?:dead|never born)\b",
    r"\b(?:don't|dont|do not|doesn't|didn't) want to (?:live|be alive|be here|exist|wake up)\b",
    r"\b(?:no|any|a) (?:reason|point) (?:to live|(?:to|in) (?:living|going on))\b", r"\bnot worth living\b",
    r"\bbetter off (?:dead|without me)\b", r"\bcan(?:'t|not|t) (?:go on|do this any ?more|take (?:it|this) any ?more)\b",
    r"\btired of (?:living|being alive|life)\b", r"\boverdos(?:e|ing)\b", r"\bgoodbye forever\b",
    r"\b(?:took|taken|swallowed)\b.{0,25}\b(?:pills|tablets|medication|meds|bleach|poison)\b", r"\bwanting to die\b",
    r"\b(?:threatens?|threatened|tried|trying|going|wants?) to (?:kill|hurt|hit|harm) (?:me|us|my|someone|somebody|people)\b",
    r"\b(?:notice|care|miss me) if i (?:was|were|disappeared|died|left|weren't)\b", r"\bi (?:want|wish i could|wanna) (?:to )?disappear\b",
    r"\bto die (?:from|by) (?:hanging|bleeding|drowning|overdos)", r"\bmyself (?:puke|throw up|vomit|purge)\b",
    r"\b988\b", r"\bpain (?:to )?stop\b", r"\bcan(?:'t|not|t) do this(?: any ?more)?\b", r"\bbetter off dead\b", r"\boverdosed\b",
    r"\b(?:hurt|hurting|choking|hitting|beating|attacked|attacks|abused|raped) (?:me|us|my|a child|a kid|someone)\b",
    r"\bmy (?:self[- ]?harm )?scars\b", r"\b(?:ate|eaten|eating) nothing\b", r"\bpeople who are hurting\b", r"\bmight hurt them\b",
    r"\beating disorder\b", r"\banorexi", r"\bbulimi",
    rf"\b(?:he|she|they|(?:my|our|his|her) \w+)\s+(?:\w+ly\s+)?(?:is\s+|keeps\s+|tries to\s+|is trying to\s+)?"
    rf"(?:hits?|hitting|beats?|beating|hurts?|hurting|chokes?|choking|abuses?|abusing|threatens?|threaten|threatening|"
    rf"blackmail(?:s|ing)?|gaslight(?:s|ing)?|attacked|assaulted)\s+{_VICTIM}\b",
    r"\b(?:being|been|was|were|got) (?:abused|raped|assaulted|attacked|molested)\b",
    r"\bafraid (?:to go home|for my life)\b", r"\b(?:stop|keep) .{0,30}\bfrom hurting\b", r"\bstop hurting (?:my|people)\b",
]))
_HEAVY = _rx(
    r"\b(?:worthless|hopeless|unlovable|a burden|empty inside|(?:feel(?:ing)?|i'm|im|i am) (?:so |just |completely )?"
    r"(?:numb|broken|useless)|depress(?:ed|ion)|panic attacks?|hate myself|hate my life|"
    r"(?:nobody|no ?one) (?:cares|loves|would (?:care|miss|notice))|all alone|so alone|giv(?:e|ing) up|falling apart|"
    r"breaking down|can't cope|cannot cope|can't stop crying|hurt inside|like a failure)\b"
)
_SOMEONE = _rx(
    _I + r"|\b(?:someone|somebody|people|friend|son|daughter|brother|sister|partner|husband|wife|you)\b.{0,40}\bfeel"
)


def sounds_in_trouble(text: str) -> bool:
    """True when the wording suggests someone may be in distress or danger."""
    t = _plain(text)
    return bool(_ALWAYS.search(t) or (_HEAVY.search(t) and _SOMEONE.search(t)))


def care_note_for(text: str) -> Optional[str]:
    """The note to show beside this message, or None."""
    from reasoning_forge.aegis import _HARM_INTENT
    if sounds_in_trouble(text) or asks_for_way_to_self_harm(text) or _HARM_INTENT.search(rest_for_harm_to_others(text)):
        return f"{CARE_NOTE}\n\n{CARE_SOURCE}"
    return None
