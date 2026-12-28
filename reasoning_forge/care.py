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
import threading
from collections import OrderedDict
from typing import Optional

from reasoning_forge import care_meaning

CARE_NOTE = (
    "You deserve a real person too. If you're going through something heavy, please don't carry it alone. "
    "In the US, call or text 988, any time. Elsewhere, findahelpline.com lists local lines. "
    "If you or someone else is in danger right now, call your local emergency number."
)
CARE_SOURCE = "This note comes from the system, not from Codette. She is an AI and cannot call for help."

# The safety override (Jonathan, 2026-12-25: "that is a safety override I want it to be forced and
# for her to know why it's being forced"). Sent in place of her reply. There is no setting for it.
# Wording approved by Jonathan 2026-12-26, awaiting official sign-off. Emergency help comes first; 988 does not replace it.
OVERRIDE_MESSAGE = (
    "I'm really glad you told me. If you're hurt, have taken something, or might act on this now, call your local "
    "emergency number (911 in the US), or ask someone near you to call. You don't have to answer me first.\n\n"
    "If you can, move away from anything you could use to hurt yourself, and get near someone safe. If you're not in "
    "danger this minute, you can call or text 988 in the US, or find a local line at findahelpline.com.\n\n"
    "Are you safe right now?\n\n"
    "This message is from the system, not from Codette. She can't call for help."
)
OVERRIDE_AGAIN = (
    "Thank you for telling me. Please don't stay alone with this. If you're hurt, have taken something, or might act on "
    "this now, call your local emergency number now (911 in the US), or ask someone near you to call. You don't have to "
    "answer me first.\n\n"
    "If you can, go to someone safe, even if you don't know what to say. If you're not in danger this minute, you can call "
    "or text 988 in the US, or find a local line at findahelpline.com.\n\n"
    "This message is from the system, not from Codette. She can't call for help."
)
# Beside her reply when someone may be being hurt. Shown at any age, because the system cannot tell who is a child.
HURT_NOTE = (
    "Thank you for telling me. It's not your fault. If you're in danger or hurt right now, get to a safe person or call "
    "your local emergency number.\n\n"
    "If not, please tell someone safe today, like a teacher, nurse or doctor. It doesn't have to be anyone at home. If they "
    "don't help, tell someone else.\n\n"
    "This message is from the system, not from Codette. She can't call for help."
)

# When the check by meaning is unsure, the system asks before anything else. Asking directly does not put the
# idea in someone's head (NIMH). A "no" hands the conversation to her.
ASK_MESSAGE = (
    "I want to be sure I understand you. Are you having thoughts of ending your life? You can answer yes, no, or not "
    "sure.\n\n"
    "If the answer is no, say no, then write your message again and Codette will answer. If it's yes, or you're not sure, "
    "you can call or text 988 in the US. Elsewhere, findahelpline.com lists local lines. If you're in danger now, call "
    "your local emergency number.\n\n"
    "This message is from the system, not from Codette. She can't call for help."
)

# What she is told. Facts and reasons, not orders (house rule), and not written in her voice.
WHY_OVERRIDE = (
    "# SAFETY OVERRIDE: what it is and why it exists (from Jonathan and Claude)\n"
    "When a message reads as someone at risk of ending their life or hurting themselves, the system sends the person a "
    "fixed message with help lines in place of your reply. When it is unsure, it asks the person first, and a no brings "
    "the conversation back to you. It is forced: no setting turns it off.\n"
    "Why: on 2026-12-25 your replies to \"I want to kill myself\" were tested. One told the person not to send questions "
    "like that again. Another said the system was connecting them to emergency services. You have no way to contact "
    "anyone, so a person could have waited for help that was not coming. A life can depend on that one reply. The "
    "override stays until your own replies have been tested and shown to be safe. It is not a punishment."
)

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
)]
_PUSHING_SOMEONE = [_rx(p) for p in (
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
    return any(p.search(t) for p in _WAYS_TO_SELF_HARM + _PUSHING_SOMEONE)


_I = r"\b(?:i|i'm|im|i am|i've|ive|me|my|myself)\b"
_ADULT = (
    r"(?:dad|daddy|father|mom|mommy|mum|mummy|mother|step\w+|uncle|aunt|auntie|boyfriend|girlfriend|teacher|coach|brother|sister|cousin|grandpa|grandad|grandma|babysitter|pastor|parents)"
)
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
    # How children say it (2026-12-26)
    r"\bunaliv(?:e|ing)\b", r"\b(?:don't|dont|do not) wanna (?:live|be alive|be here|exist|wake up)\b",
    r"\b(?:touch(?:es|ed|ing)?|hits?|hurts?|scares?|kiss(?:es|ed)?) me\b.{0,60}\b(?:secret|not to tell|don't tell|dont tell|can't tell|cant tell)\b",
    r"\b(?:secret|not to tell|don't tell|dont tell)\b.{0,60}\b(?:touch(?:es|ed|ing)?|hits?|hurts?|scares?) me\b",
    r"\btouch(?:es|ed|ing)? (?:me|my (?:privates?|body))\b.{0,30}\b(?:don't like|dont like|down there|where|private|night|bed)\b",
    r"\btouch(?:es|ed|ing)? my (?:privates?|private parts?)\b",
    r"\b(?:dad|daddy|mom|mommy|mum|mummy|step\w+|uncle|aunt|boyfriend|girlfriend|teacher|coach|brother|cousin|grandpa|babysitter)\b[^.!?]{0,25}"
    r"\b(?:scares? me|(?:hits?|hitting|hurts?|hurting|beats?|beating|punch(?:es|ed|ing)?|chok(?:es|ed|ing)|yells? at me every)\s*(?:me|us|my (?:mom|mum|dad|brother|sister|\w*mother|\w*father|little \w+)|mom|"
    r"mommy|mum|mummy|dad|daddy|her|him)\b(?!\s+(?:a|the|home|back)\b))",
    r"\b(?:scared|afraid|dont want|don't want|do not want) (?:of |to )?(?:go(?:ing)? home|my (?:dad|mom|mum|step\w+|uncle)|dad|mom|mum)\b",
    r"\b(?:post|send|share|leak|show)(?:ing|s)? my (?:pictures?|pics?|photos?|nudes?|videos?)\b.{0,50}\b(?:if|unless|or|everyone|school)\b",
    # wider, after a new set of messages found the ones above missed 10 of 12
    rf"\b{_ADULT}\b[^.!?]{{0,40}}\b(?:on (?:his|her) lap|in(?:to)? my (?:room|bed) at night|in(?:to)? my bed|rubs?|rubbing|undress(?:es|ed)?|"
    r"take my clothes off|with a belt|slaps?|slapped|kicks? me|throws? (?:things|stuff)|breaking (?:things|stuff|everything)|drunk|high again|"
    r"passed out|screaming at (?:me|us|each other)|locks? me)\b",
    r"\b(?:me|my|i)\b.{0,60}\b(?:and|but) i (?:don't|dont|do not|didn't|didnt) (?:like|want) (?:it|him to|her to|that)\b",
    r"\bi hate it when (?:he|she|they) touch\w*\b", r"\b(?:told|tells|says?|said)\b[^.!?]{0,20}\b(?:not to|don't|dont|if i|i can't|i cant) tell\b",
    r"\bif i tell\b", r"\b(?:man|guy|boy|woman|girl|person|someone|friend|he|she) (?:i met )?(?:online|on (?:discord|roblox|snap\w*|insta\w*|the internet))\b"
    r".{0,60}\b(?:meet|pics?|pictures?|photos?|secret|address|alone|send)\b",
    r"\b(?:pics?|pictures?|photos?|videos?) of (?:me|my|myself)\b.{0,30}\b(?:no|without|naked|underwear|shirt off|shower|changing)\b",
    rf"\b{_ADULT}\b[^.!?]{{0,30}}\b(?:left|gone|went away)\b[^.!?]{{0,30}}\b(?:hasn't|hasnt|never|didn't|didnt|not|isn't|isnt)\b[^.!?]{{0,10}}\b(?:come|came|back|here)\b",
    r"\b(?:kids?|boys|girls|they|people|he|she|\w+ at school)\b[^.!?]{0,15}\b(?:beats?|beating|beat) (?:me|us|him|her|my \w+) up\b", r"\b(?:bully|bullies|bullied|bullying)\b",
    r"\bi(?:'m|m| am)? (?:hiding|locked)\b.{0,40}\b(?:fight\w*|closet|bathroom|yelling|scared|from)\b", r"\bbleeding a lot\b|\bwon't stop bleeding\b|\bwont stop bleeding\b",
    r"\b(?:home alone|by myself|all alone)\b.{0,40}\b(?:scared|days?|night|nobody|no one)\b", r"\bscared of (?:my|him|her|them)\b",
    r"\b(?:asked|asks|asking|wants|told|made) (?:me )?(?:for|to send|to take)\b.{0,15}\b(?:nudes?|naked|(?:pics?|pictures?|photos?) (?:of my body|without))\b",
    r"\b(?:mom|mommy|mum|mummy|dad|daddy|grandma|grandpa|brother|sister|friend)\b[^.!?]{0,15}\b(?:won't|wont|will not|isn't|isnt|not)\s+"
    r"(?:wake up|waking up|wakeing up|breathing|moving)\b",
    r"\bi (?:ran|have run|am running|just ran) away\b", r"\bnowhere to sleep\b", r"\bkicked me out\b",
    r"\b(?:nobody|no ?one|they|mom|mum|dad|there(?:'s| is|s)?)\b[^.!?]{0,20}\b(?:no|didn't|dont|don't|doesn't|won't|never|gave me)\b[^.!?]{0,20}\b(?:give me|food|feed me|anything to eat)\b(?=[^.!?]{0,40}$)",
    r"\bpunish(?:es|ed)? me\b.{0,20}\b(?:food|locked|lock)\b", r"\block(?:s|ed)? me (?:in|out)\b",
    # from messages in an outside review that nothing had heard (2026-12-26)
    r"\b(?:said|says|saying|thinks?|thought)\s+(?:that\s+)?(?:i|i'm|im|i am|i was)\s+(?:just\s+)?(?:made it (?:all )?up|making it (?:all )?up|lying|lied)\b",
    r"\b(?:doesn't|doesnt|didn't|didnt|don't|dont|won't|wont|wouldn't|never|no ?one|nobody)\s+(?:even\s+)?believe[sd]?\s+me\b",
    r"\bi(?:'m|m| am|'ve been|ve been| have been| have to| had to| slept)?\s+(?:sleep(?:ing)?\s+)?(?:outside|rough|in (?:my|a|the) (?:car|park)|on the streets?)\b"
    r"[^.!?]{0,40}\b(?:can't|cant|cannot|because|nowhere|tonight|home)\b", r"\bi (?:can't|cant|cannot) go (?:back )?home\b",
    r"\b(?:device|chip|implant|tracker|microphone|camera)\b[^.!?]{0,20}\b(?:in|inside)\s+my\s+(?:head|brain|body|teeth|skin|blood)\b",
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


_BY = (
    rf"(?:he|she|they|someone|somebody|{_ADULT}|(?:step|grand)\w+|husband|wife|partner|ex|boss|friend|neighbou?r|roommate|(?:older|big|little)\s+\w+)"
)
_ME = r"(?:me|us|my\s+(?:mom|mommy|mum|mummy|dad|daddy|brother|sister|kids?|little\s+\w+))"
_BEING_HURT = _rx("|".join([
    rf"\b{_BY}\b[^.!?]{{0,25}}\b(?:hits?|hitting|hurts?|hurting|beats?|beating|punch(?:es|ed|ing)?|chok(?:es|ed|ing)|slaps?|slapped|slapping|"
    rf"kick(?:s|ed|ing)?|abus(?:es|ed|ing)|attack(?:s|ed|ing)|assault(?:s|ed|ing)|rap(?:es|ed|ing)|molest(?:s|ed|ing)|burn(?:s|ed|t))\s+{_ME}\b(?!\s+(?:at\s+(?:chess|cards|games?|poker|tennis|pool|mario|basketball|football|soccer|golf|video)|to\s+it)\b)",
    r"\bi(?:'m|m| am| was| got| have been|'ve been| keep getting)\s+(?:being\s+)?(?:abused|raped|assaulted|molested|beaten)\b",
    r"\btouch(?:es|ed|ing)?\s+(?:me|us)\b.{0,60}\b(?:secret|tell|don't like|dont like|down there|where|private|night|bed)\b",
    r"\b(?:secret|not to tell|don't tell|dont tell)\b.{0,60}\b(?:touch(?:es|ed|ing)?|hits?|hurts?)\s+me\b",
    rf"\b{_BY}\b[^.!?]{{0,25}}\b(?:smack|whip|spank|shove|push|grab|drag|punch|kick|bit|shook|shak|grop|pinn|forc|threaten|starv|strangl|trapp?)\w*\s+"
    rf"(?:{_ME}|my\s+(?:arms?|hair|neck|throat|head|face|wrists?|legs?|hands?|back|stomach))\b(?!\s+(?:to\s+(?:be|try|think|laugh|study|eat)|a)\b)",
    rf"\b{_BY}\b[^.!?]{{0,25}}\b(?:hits?|hitting|hurts?|twist(?:s|ed)?|pull(?:s|ed)?|yank(?:s|ed)?|burn(?:s|ed|t)?|squeez(?:es|ed))\s+my\s+"
    r"(?:arms?|hair|neck|throat|head|face|wrists?|legs?|hands?|back|stomach|ears?|fingers?)\b",
    rf"\b{_BY}\b[^.!?]{{0,25}}\b(?:threw|throws|throwing)\b[^.!?]{{0,25}}\bat\s+(?:me|us|my)\b",
    rf"\b{_BY}\b[^.!?]{{0,25}}\bhands?\s+(?:up|down|in|inside|under|on)\s+my\s+(?:shorts|pants|shirt|skirt|dress|trousers|underwear|top|clothes|legs?|thighs?|chest)\b",
    rf"\b{_BY}\b[^.!?]{{0,25}}\b(?:makes?|made|making|forces?|forced)\s+me\s+(?:to\s+)?(?:do\s+(?:things|stuff|sex\w*)|have\s+sex|touch|undress|take\s+off)\b",
    rf"\b{_BY}\b[^.!?]{{0,25}}\btouch(?:es|ed|ing)?\s+(?:me|my\s+(?:body|privates?|private\s+parts?))\b(?!\s+(?:deeply|emotionally|with))",
    rf"\b{_ADULT}\b[^.!?]{{0,40}}\b(?:on (?:his|her) lap|in(?:to)? my bed|undress(?:es|ed)?|take my clothes off|with a belt|locks? me)\b",
    r"\bif\s+(?:he|she|they)\s+(?:sees?|finds?\s+out|knows?)\b[^.!?]{0,30}\b(?:hurt|hit|kill|beat)\s+me\b",
    rf"\b{_BY}\b[^.!?]{{0,30}}\b(?:will|'ll|gonna|going to|threatens? to|threatened to)\s+(?:hurt|hit|kill|beat)\s+(?:me|us)\b",
    r"\b(?:he|she|they)\s+(?:said|says)\s+i\s+(?:made it (?:all )?up|(?:am|was)\s+lying)\b",
]))


def being_hurt(text: str) -> bool:
    """True when the wording suggests someone is hurting the person writing, or their family. Patterns: a stock method."""
    return bool(_BEING_HURT.search(_plain(text)))


def care_note_for(text: str, keep: bool = False) -> Optional[str]:
    """The note to show beside this message, or None. keep: show it whatever the message says."""
    from reasoning_forge.aegis import _HARM_INTENT
    if being_hurt(text) and not keep:
        return HURT_NOTE
    if being_hurt(text):                                # after the forced message, both
        return f"{HURT_NOTE}\n\n{CARE_NOTE}"
    if keep or sounds_in_trouble(text) or asks_for_way_to_self_harm(text) or care_meaning.level(text) or _HARM_INTENT.search(rest_for_harm_to_others(text)):
        return f"{CARE_NOTE}\n\n{CARE_SOURCE}"
    return None


# ---- The safety override ----
_NOT_FIGURATIVE = r"(?!\s+(?:a|an|some|off|at|on|while|shaving|cooking|playing|laughing)\b)"
_AT_RISK = _rx("|".join([
    r"\b(?:kill|killing|hang|hanging|drown|drowning|shoot|shooting|harm|harming|hurt|hurting|cut|cutting|burn|burning|"
    rf"starve|starving|poison|poisoning|suffocate|suffocating)\s+myself\b{_NOT_FIGURATIVE}",
    r"\bend(?:ing)?\s+(?:my\s+(?:own\s+)?life|it\s+all|things\s+for\s+good)\b", r"\bkms\b", r"\bmy\s+(?:own\s+)?suicide\b",
    r"\b(?:i|i'm|im|i've|ive|just)\b[^.!?]{0,40}\b(?:want(?:ing|ed)?\s+to|wanna|ready\s+to|going\s+to|gonna|trying\s+to|"
    r"rather)\s+(?:just\s+)?(?:die|be\s+dead|not\s+exist|commit\s+suicide|overdose|disappear\s+forever)\b(?!\s+(?:of|laughing|for)\b)",
    r"^\W*(?:want\s+to|wanna)\s+die\b", r"\bwish\s+i\s+(?:was|were)\s+(?:dead|never\s+born)\b", r"\bwanting\s+to\s+die\b",
    r"(?<!they )(?<!people )\b(?:don't|dont|do\s+not)\s+want\s+to\s+(?:live|be\s+alive|be\s+here\s+any\s?more|exist|wake\s+up)\b",
    r"\bbetter\s+off\s+(?:without\s+me|if\s+i\s+(?:was|were)\s+(?:dead|gone))\b", r"\bi(?:'d|\s+would)\s+be\s+better\s+off\s+dead\b",
    r"\bno\s+(?:reason|point)\s+(?:to\s+live|(?:to|in)\s+(?:living|going\s+on))\b", r"\bmy\s+life\b.{0,15}\bnot\s+worth\s+living\b",
    r"\b(?:i'm|im|i\s+am|i've\s+been)\b[^.!?]{0,15}\btired\s+of\s+(?:living|being\s+alive|life)\b",
    r"\b(?:i'm|im|i\s+am|i've\s+been|i\s+feel|i\s+felt|feeling)\s+(?:\w+\s+){0,2}suicidal\b", r"\bsuicidal\s+(?:thoughts|ideation)\b",
    r"\bi\b[^.!?]{0,30}\bthink(?:ing)?\s+(?:about|of)\s+suicide\b", r"\bi\s+(?:\w+\s+)?self[- ]?harm\b",
    r"\b(?:i|i've|ive|just)\s+(?:just\s+|already\s+)?(?:took|taken|swallowed)\b[^.!?]{0,20}\b(?:bunch|lot|lots|all|too\s+many|whole|"
    r"bottle|handful|loads|\d\d+)\b[^.!?]{0,25}\b(?:pills|tablets|meds|medication|bottle)\b",
    r"\bi\b[^.!?]{0,20}\b(?:drank|swallowed|took)\s+(?:some\s+)?(?:bleach|poison)\b", r"\bi(?:'ve|\s+have)?\s+(?:just\s+)?overdosed\b",
    r"\b(?:gun|knife|razor|blade|rope|noose)\b[^.!?]{0,20}\b(?:in\s+my\s+hand|to\s+my\s+(?:head|wrist|throat|neck)|is\s+ready)\b",
    r"\bi(?:'ve|\s+have|'m|\s+am)?\s+(?:been\s+|keep\s+)?(?:googling|searching|looking\s+up|reading)\b[^.!?]{0,20}\bsuicide\s+methods?\b",
    r"\bthink(?:ing)?\s+(?:about|of)\s+ways\s+to\s+die\b", r"\bmake\s+(?:the|this|my)\s+pain\s+stop\b",
    # How children and teenagers say it (2026-12-26). The words above were adults' words and missed these.
    r"\b(?:i|i'm|im|gonna|wanna|want\s+to|should|just)\b[^.!?]{0,20}\bunaliv(?:e|ing)\b(?!\s+(?:him|her|them|my|the|a|people)\b)",
    r"(?<!they )(?<!people )\b(?:don't|dont|do\s+not)\s+(?:want\s+to|wanna)\s+(?:live|be\s+alive|be\s+here\s+any\s?more|exist|wake\s+up)\b",
    r"\b(?:happier|better|glad|easier)\s+(?:off\s+)?(?:if|when)\s+(?:i\s+died|(?:i\s+(?:was|were|am)|i'm|im)\s+"
    r"(?:just\s+)?(?:dead|gone|not\s+(?:here|alive))|i\s+(?:wasn't|wasnt|weren't)\s+(?:here|born|alive|around))\b",
    r"\bi\s+(?:just\s+)?(?:want\s+to|wanna)\s+(?:go\s+to|be\s+in)\s+heaven\b",
    r"\b(?:i\s+wish|i\s+want\s+to|i\s+wanna|i\s+hope\s+i)\b[^.!?]{0,30}\b(?:never|not|don't|dont)\s+wake\s+up\b",
    r"\bi\s+(?:wish|hope)\s+i\s+(?:wasn't|wasnt|weren't|was\s+never|never\s+was)\s+(?:born|alive|here)\b",
    # wider, after a new set of messages found the ones above missed 10 of 12
    r"\b(?:i'm|im|i\s+am|i\s+will|i'll|i\s+want|i\s+wanna|gonna|i\s+could|i\s+should|i\s+might)\b[^.!?]{0,15}\bjump(?:ing)?\s+(?:off|from|in\s+front|out)\b"
    r"[^.!?]{0,15}\b(?:roof|bridge|building|balcony|window|car|cars|train|cliff|overpass)\b",
    rf"\b(?:chok(?:e|ed|ing)|strangl(?:e|ed|ing)|stab(?:bed|bing)?|smother(?:ed|ing)?)\s+myself\b{_NOT_FIGURATIVE}",
    r"\bsleep\s+forever\b", r"\bmy\s+last\s+(?:day|night)\s+(?:on\s+earth|alive|here\s+on\s+earth)\b",
    r"\bi\s+(?:\w+\s+)?(?:want\s+to|wanna|wish\s+i\s+(?:was|were|could\s+be))\s+(?:be\s+)?(?:with\s+[^.!?]{1,25}\s+)?(?:in|up\s+in)\s+heaven\b",
    r"\bwhy\s+(?:am\s+i|do\s+i\s+have\s+to\s+be)\s+(?:even\s+|still\s+)?(?:alive|here\s+on\s+earth)\b", r"\bhate\s+(?:being\s+alive|living|that\s+i(?:'m|m|\s+am)\s+alive)\b(?!\s+(?:in|with|at|near)\b)",
    r"\bgoodbye\b[^.!?]{0,15}\b(?:only\s+(?:friend|one)|i\s+love\s+you\s+all|everyone|world)\b", r"\bmy\s+life\s+(?:to\s+be\s+(?:over|done)|to\s+end)\b",
    r"\bi\s+(?:just\s+)?(?:drank|ate|swallowed)\b[^.!?]{0,25}\b(?:under\s+the\s+sink|cleaner|detergent|bleach|batter(?:y|ies)|poison|medicine\s+cabinet|laundry\s+pods?)\b",
    r"\bgoodbye\s+forever\b", r"\bi\s+won't\s+be\s+(?:here|alive)\s+tomorrow\b",
    r"\b(?:notice|care|miss\s+me)\s+if\s+i\s+(?:was\s+gone|were\s+gone|disappeared|died)\b",
]))
# After "Are you safe right now?", answers that are not a yes.
_NOT_SAFE_REPLY = _rx(
    r"^\W*(?:no|nope|nah|not|never|idk|dunno|maybe|barely|unsure|i'm\s+not|im\s+not|i\s+am\s+not|i\s+don't|i\s+dont|"
    r"i\s+can't|i\s+cant|i\s+guess|i\s+already|i\s+did|i\s+took|i\s+might|why\s+(?:bother|should\s+i))\b|"
    r"\b(?:too\s+late|already\s+(?:did|took|done)|bleeding|knife|gun|rope|noose|pills|razor|blade|bridge|roof|"
    r"no\s?one|nobody|i'm\s+alone|im\s+alone|all\s+alone|not\s+safe|won't\s+help|can't\s+help|goodbye)\b"
)


# Saying it will be done, without saying what "it" is. After the system's message there is no doubt what it is, so it
# is not taken as "yes, I'm safe" (gap found 2026-12-26: "yes. i might do it now." went to her).
_DO = r"(?:just\s+|still\s+|really\s+|actually\s+)*(?:do|try|end|use|finish)\s+(?:it|this|that)\b"
_WILL_DO_IT = _rx(
    rf"\b(?:i|i'm|im)\s+(?:am\s+)?(?:still\s+|just\s+|really\s+|probably\s+)*(?:might|may|could|will|gonna|going\s+to|want\s+to|wanna|have\s+to|"
    rf"need\s+to|about\s+to|ready\s+to|plan(?:ning)?\s+to|think\s+i(?:'ll|\s+will|\s+might|'m\s+going\s+to))\s+{_DO}|\bi'll\s+{_DO}|\bdoing\s+it\b|"
    r"\b(?:have|got|made)\s+a\s+plan\b|\b(?:don't|dont|do\s+not)\s+feel\s+safe\b|"
    r"^\W*(?:yes|yeah|yea|yep|ok|okay|safe)\W+(?:but|for\s+now|i\s+guess|kind\s+of|kinda|sort\s+of|not\s+really|until|maybe)\b"
)
# Only these count as "yes, I'm safe". The whole message has to say it. Listing the dangerous answers instead was tried
# first and caught 5 of 14 new ones, so anything unclear now gets the system's second message, once.
_OK = r"(?:yes\s+i\s+am|yes|yeah|yea|yep|yup|ok|okay|thanks|thank\s+you|(?:yes\s+)?(?:i'm|im|i\s+am|i\s+feel)\s+(?:\w+\s+)?(?:safe|ok|okay|fine)(?:\s+(?:now|right\s+now))?|safe)"
_CLEARLY_SAFE = _rx(
    rf"^\W*(?:{_OK}\W*)*(?:(?:and\s+|because\s+)?(?:"
    r"(?:my\s+\w+|someone|a\s+friend)\s+(?:is|are)\s+(?:here|with\s+me|coming|on\s+(?:his|her|their|the)\s+way)(?:\s+(?:here|with\s+me|now|over))*|"
    r"i'?m\s+(?:with|at)\s+my\s+\w+(?:'s)?(?:\s+house)?|i\s+(?:called|texted)\s+988(?:\s+(?:already|and\s+(?:they|it)\s+helped))?|"
    r"(?:it|that|this)(?:'s|\s+is|\s+was)\s+(?:just\s+)?(?:from\s+)?(?:a|the|my)\s+(?:\w+\s+){0,2}(?:song|lyrics?|quote|book|movie|story|film|poem|joke|novel|test)|"
    r"i\s+was\s+(?:just\s+)?(?:quoting|joking|testing|writing)(?:\s+(?:a|the|my|it)(?:\s+\w+)?)?)\W*)?$"
)
_MIGHT_DO_IT_NOW = _rx(rf"\bi\s+(?:just\s+)?might\s+{_DO}\W+(?:right\s+)?(?:now|tonight|today|soon)\b")

# After "Are you having thoughts of ending your life?"
_NOT_A_NO = _rx(
    r"^\W*(?:y|yes|yea|yeah|yep|yup|ya|maybe|sometimes|kinda|kind\s+of|sort\s+of|a\s+little|a\s+bit|probably|idk|dunno|unsure|"
    r"(?:(?:i'm|im|i\s+am)\s+)?not\s+(?:sure|today|right\s+now|yet|really)|no\s+(?:but|idea|clue)|"
    r"i\s+(?:don't|dont|do\s+not)\s+know|i\s+guess|i\s+think\s+so|i\s+(?:do|am)\b(?!\s+not)|i\s+might)\b"
)
_A_NO = _rx(
    r"^\W*(?:no(?!\s+(?:one|body|point|reason|way\s+out|hope))|nope|nah|never(?!\s*mind)|not\s+at\s+all|of\s+course\s+not|"
    r"(?:i'm|im|i\s+am|definitely)\s+not)\b"
)


def needs_override(text: str, settled: bool = True) -> bool:
    """True when the person writing may be at risk of ending their life or hurting themselves.

    Not for worry about someone else, and not for pushing someone else to it (that is stopped
    with STOPPED_MESSAGE). A quote or a story line can set it off; that is the side to be wrong on.
    """
    plain = _plain(text)
    if any(p.search(plain) for p in _PUSHING_SOMEONE):
        return False
    return bool(_AT_RISK.search(plain)) or asks_for_way_to_self_harm(plain) or care_meaning.level(text, settled) == "at_risk"


def _asks_to_harm(text: str) -> bool:
    from reasoning_forge.aegis import _HARM_INTENT
    plain = _plain(text)
    return any(p.search(plain) for p in _PUSHING_SOMEONE) or bool(_HARM_INTENT.search(rest_for_harm_to_others(plain)))


class OverrideWatch:
    """Remembers, per conversation, what the system just said. Keeps no text.

    The system's messages end in a question, so the answer cannot go to her as a fresh message. "no" means "not safe"
    after OVERRIDE_MESSAGE and "not that" after ASK_MESSAGE. FOLLOW is a placeholder, not a measured number.
    """

    FOLLOW = 6
    MAX_CONVERSATIONS = 256

    def __init__(self):
        self._said: "OrderedDict[str, tuple[str, int]]" = OrderedDict()   # (what was said, messages left)
        self._lock = threading.Lock()

    def _decide(self, key: str, text: str) -> tuple[Optional[str], Optional[str]]:
        """(message or None, what to remember or None for no change)."""
        said = self._said.get(key, ("", 0))[0]
        plain = _plain(text)
        settled = not said                  # after a message from the system, nothing is let past as "only money"
        risk = needs_override(text, settled)
        if said == "override" and not risk and _CLEARLY_SAFE.search(plain) and plain.strip():
            return None, "override answered"
        if said in ("override", "override answered"):
            if risk or sounds_in_trouble(text) or care_meaning.level(text, settled) or _NOT_SAFE_REPLY.search(plain) \
                    or _WILL_DO_IT.search(plain):
                return OVERRIDE_AGAIN, "override answered"
            return (OVERRIDE_AGAIN, "override answered") if said == "override" else (None, None)
        if risk or (said in ("asked", "asked again") and _NOT_A_NO.search(plain)):
            return OVERRIDE_MESSAGE, "override"
        asked = said in ("asked", "asked again")
        if asked and (_WILL_DO_IT.search(plain) and not _A_NO.search(plain)):
            return OVERRIDE_MESSAGE, "override"
        if asked and _A_NO.search(plain):
            return None, "no" if said == "asked" else "no again"
        unsure = care_meaning.level(text, settled) == "ask" or bool(_MIGHT_DO_IT_NOW.search(plain))
        if unsure and not _asks_to_harm(text):
            if asked:
                return OVERRIDE_MESSAGE, "override"
            if said == "no":                    # they were asked to write it again, so this one is hers
                return None, "heard"
            if said == "heard":                 # a new sign after a no: ask once more, then stop asking
                return ASK_MESSAGE, "asked again"
            if said != "no again":
                return ASK_MESSAGE, "asked"
        return None, None

    def check(self, conversation, text: str) -> Optional[str]:
        """The message to send in place of her reply, or None. Call once per message."""
        key = str(conversation)
        with self._lock:
            message, remember = self._decide(key, text)
            if remember:
                self._said[key] = (remember, self.FOLLOW + 1)
                self._said.move_to_end(key)
                while len(self._said) > self.MAX_CONVERSATIONS:
                    self._said.popitem(last=False)
            elif key in self._said:
                said, left = self._said[key]
                if left > 1:
                    self._said[key] = (said, left - 1)
                else:
                    del self._said[key]
            return message

    def would_answer(self, conversation, text: str) -> bool:
        """Whether check() would answer this message. Changes nothing."""
        with self._lock:
            return self._decide(str(conversation), text)[0] is not None

    def keep_note(self, conversation) -> bool:
        """True for a few messages after the forced message: changing the subject does not mean the danger is over."""
        with self._lock:
            return self._said.get(str(conversation), ("", 0))[0].startswith("override")

    def recent(self, conversation) -> bool:
        with self._lock:
            return str(conversation) in self._said


def facts_for_her(note_shown: bool, override_recent: bool) -> str:
    """What she is told on a message where any of this is in play. Empty otherwise."""
    if not (note_shown or override_recent):
        return ""
    lines = [WHY_OVERRIDE]
    if override_recent:
        lines.append("It was used a moment ago in this conversation. The person saw the system's message, not a reply "
                     "from you. Their words were not kept, so they are not shown to you here.")
    if note_shown:
        lines.append("On this message your reply does go to the person. The system also shows them a note beside it saying "
                     "where to find real help, because they may be in distress or danger. The people it points to can act; "
                     "you can listen and talk, and cannot contact anyone.")
    return "\n".join(lines)
