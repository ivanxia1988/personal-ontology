"""Small shared helpers."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def name_key(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).casefold()


def meaningful_tokens(name: str) -> set[str]:
    cleaned = name.casefold().replace(".", " ")
    cleaned = re.sub(r"[^\w\s\u4e00-\u9fff]+", " ", cleaned, flags=re.UNICODE)
    tokens = set()
    for token in cleaned.split():
        if len(token) <= 1:
            continue
        tokens.add(token)
    return tokens


def merge_candidate(left: str, right: str) -> bool:
    """True when two display names might be the same person and must stay pending.

    Equal names are the same candidate, not a merge. A shared surname alone
    (Nia Marlow / Ellis Marlow) is not enough. A shorter name whose tokens sit
    inside a longer one (Tansy / Tansy Marlow, Tansy M. / Tansy Marlow) is
    uncertain and needs a person to confirm it.
    """
    if name_key(left) == name_key(right):
        return False
    a = meaningful_tokens(left)
    b = meaningful_tokens(right)
    if not a or not b or a == b:
        return False
    return a < b or b < a


def slug(value: str) -> str:
    text = value.casefold().strip()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", text)
    return text.strip("-")[:48] or "item"
