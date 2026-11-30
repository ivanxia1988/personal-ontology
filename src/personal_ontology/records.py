"""A normalized message, independent of Gmail or WeChat."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Participant:
    name: str
    email: str | None = None
    username: str | None = None


@dataclass
class Record:
    source: str
    locator: str
    text: str
    participants: list[Participant] = field(default_factory=list)
    observed_at: str | None = None
    speaker_name: str | None = None
    speaker_email: str | None = None
    speaker_username: str | None = None
    group_name: str | None = None
    group_username: str | None = None
