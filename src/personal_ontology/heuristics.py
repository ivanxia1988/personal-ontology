"""Local, deterministic hints. Nothing here calls a model or leaves the machine.

Hints always become pending proposals. A sentence is evidence, not a fact,
until a person confirms the proposal it produced.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Hint:
    kind: str
    snippet: str
    data: dict = field(default_factory=dict)


_SENTENCE = re.compile(r"(?<=[.!?。！？])\s+|\n+")

_FAMILY_EN = re.compile(
    r"\b(?P<name>[A-Z][a-z]+(?: [A-Z][a-z]+)*) is my "
    r"(?P<rel>daughter|son|child|kid|wife|husband|spouse|partner|mother|father|mom|dad)\b"
)
_FAMILY_ZH = re.compile(
    r"(?P<name>[\u4e00-\u9fff]{2,6})是我(?:的)?"
    r"(?P<rel>女儿|儿子|孩子|老婆|老公|妻子|丈夫|妈妈|爸爸)"
)
_LOVES_EN = re.compile(
    r"\b(?P<name>[A-Z][a-z]+(?: [A-Z][a-z]+)*) (?:loves|likes|enjoys) "
    r"(?P<what>[a-z][a-z0-9 '\-]{2,48})"
)
_LOVES_ZH = re.compile(
    r"(?P<name>[\u4e00-\u9fff]{2,6})(?:很)?喜欢(?P<what>[\u4e00-\u9fffA-Za-z0-9]{1,16})"
)
_AGE = re.compile(
    r"\b(?P<name>[A-Z][a-z]+(?: [A-Z][a-z]+)*) is (?P<age>[1-9]\d?) years old\b"
)
_BIRTHDAY = re.compile(
    r"\b(?P<name>[A-Z][a-z]+(?: [A-Z][a-z]+)*)'s birthday is "
    r"(?P<date>\d{1,2} [A-Z][a-z]+)\b"
)
_ATTENDS = re.compile(
    r"\b(?P<name>[A-Z][a-z]+(?: [A-Z][a-z]+)*) attends "
    r"(?P<org>[A-Z][A-Za-z0-9&'.\-]+(?: [A-Z][A-Za-z0-9&'.\-]+)*)"
)
_SCHOOL_ZH = re.compile(
    r"(?P<name>[\u4e00-\u9fff]{2,6})就读于(?P<org>[\u4e00-\u9fffA-Za-z0-9]{2,24})"
)
_WORKS = re.compile(
    r"\b(?P<name>[A-Z][a-z]+(?: [A-Z][a-z]+)*) works at "
    r"(?P<org>[A-Z][A-Za-z0-9&'.\-]+(?: [A-Z][A-Za-z0-9&'.\-]+)*)"
)
_WORKS_ZH = re.compile(
    r"(?P<name>[\u4e00-\u9fff]{2,6})在(?P<org>[\u4e00-\u9fffA-Za-z0-9]{2,24})(?:上班|工作|实习)"
)
_EVENT = re.compile(
    r"\b(?P<name>[A-Z][a-z]+(?: [A-Z][a-z]+)*) is going to "
    r"(?P<title>[A-Z][A-Za-z0-9&'.\-]+(?: [A-Za-z0-9&'.\-]+)*) on "
    r"(?P<date>\d{1,2} [A-Z][a-z]+)"
)

_FAMILY = {
    "daughter": ("parent_of", False),
    "son": ("parent_of", False),
    "child": ("parent_of", False),
    "kid": ("parent_of", False),
    "mother": ("parent_of", True),
    "father": ("parent_of", True),
    "mom": ("parent_of", True),
    "dad": ("parent_of", True),
    "wife": ("spouse_of", False),
    "husband": ("spouse_of", False),
    "spouse": ("spouse_of", False),
    "partner": ("spouse_of", False),
    "女儿": ("parent_of", False),
    "儿子": ("parent_of", False),
    "孩子": ("parent_of", False),
    "妈妈": ("parent_of", True),
    "爸爸": ("parent_of", True),
    "老婆": ("spouse_of", False),
    "老公": ("spouse_of", False),
    "妻子": ("spouse_of", False),
    "丈夫": ("spouse_of", False),
}

PHASE_ONE = {"family", "attends", "works_at", "event"}
PHASE_TWO = {"interest", "age", "birthday"}


def sentences(text: str) -> list[str]:
    parts = _SENTENCE.split(text or "")
    return [part.strip(" \t-") for part in parts if part.strip()]


def _clean_tail(value: str) -> str:
    return value.strip(" \t.,;:。！？!?'\"")


def hints_from_text(text: str) -> list[Hint]:
    found: list[Hint] = []
    for sentence in sentences(text):
        found.extend(_hints_in_sentence(sentence))
    return found


def _hints_in_sentence(sentence: str) -> list[Hint]:
    found: list[Hint] = []
    for pattern in (_FAMILY_EN, _FAMILY_ZH):
        for match in pattern.finditer(sentence):
            rel = match.group("rel")
            mapped = _FAMILY.get(rel)
            if not mapped:
                continue
            rel_type, reversed_ = mapped
            found.append(
                Hint(
                    "family",
                    sentence,
                    {
                        "name": match.group("name"),
                        "rel_type": rel_type,
                        "reversed": reversed_,
                        "rel_word": rel,
                    },
                )
            )
    for match in _ATTENDS.finditer(sentence):
        found.append(
            Hint("attends", sentence, {"name": match.group("name"), "org": _clean_tail(match.group("org"))})
        )
    for match in _SCHOOL_ZH.finditer(sentence):
        found.append(
            Hint("attends", sentence, {"name": match.group("name"), "org": _clean_tail(match.group("org"))})
        )
    for match in _WORKS.finditer(sentence):
        found.append(
            Hint("works_at", sentence, {"name": match.group("name"), "org": _clean_tail(match.group("org"))})
        )
    for match in _WORKS_ZH.finditer(sentence):
        found.append(
            Hint("works_at", sentence, {"name": match.group("name"), "org": _clean_tail(match.group("org"))})
        )
    for match in _EVENT.finditer(sentence):
        found.append(
            Hint(
                "event",
                sentence,
                {
                    "name": match.group("name"),
                    "title": _clean_tail(match.group("title")),
                    "date": match.group("date"),
                },
            )
        )
    for match in _AGE.finditer(sentence):
        found.append(Hint("age", sentence, {"name": match.group("name"), "age": int(match.group("age"))}))
    for match in _BIRTHDAY.finditer(sentence):
        found.append(
            Hint("birthday", sentence, {"name": match.group("name"), "date": match.group("date")})
        )
    for pattern in (_LOVES_EN, _LOVES_ZH):
        for match in pattern.finditer(sentence):
            what = _clean_tail(match.group("what"))
            if len(what) < 2:
                continue
            found.append(Hint("interest", sentence, {"name": match.group("name"), "what": what}))
    return found
