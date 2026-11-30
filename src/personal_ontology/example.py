"""The fictional Marlow household, used by ``serve --example`` and tests.

Cinder Wharf, the Conservatory, and Brass Lantern Studio are made up.
Nothing here is a real person, school, employer, or mailbox.
"""

from __future__ import annotations

import json
from pathlib import Path

from personal_ontology.gmail_source import parse_gmail_message
from personal_ontology.ingest import ingest_corpus
from personal_ontology.records import Record
from personal_ontology.store import Store
from personal_ontology.wechat_source import parse_wechat_history

_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "marlow.json"

_CONFIRMED_RELATIONS = {"parent_of", "spouse_of", "attends", "related_to_event"}
_CONFIRMED_INTERESTS = {"tin whistles", "river stones", "illustrated star maps"}


def load_fixture() -> dict:
    return json.loads(_FIXTURE.read_text(encoding="utf-8"))


def fixture_records() -> list[Record]:
    payload = load_fixture()
    records = [parse_gmail_message(message) for message in payload["gmail"]]
    for history in payload["wechat"]:
        records.extend(parse_wechat_history(history))
    return records


def demo_should_confirm(proposal: dict) -> bool:
    """What the fictional user already accepted in the ready-made example.

    The employer guess and the "Tansy M." merge are deliberately left pending
    so a client can see that unconfirmed key facts are not in the graph.
    """
    payload = proposal["payload"]
    if proposal["kind"] == "relation":
        return payload.get("type") in _CONFIRMED_RELATIONS
    if proposal["kind"] == "attribute":
        if payload.get("key") == "interests":
            return payload.get("value") in _CONFIRMED_INTERESTS
        return payload.get("key") in {"age", "birthday"}
    return False


def load_example_store(path: Path, *, confirm_demo: bool) -> Store:
    store = Store(path)
    ingest_corpus(store, fixture_records())
    if confirm_demo:
        for proposal in store.list_proposals("pending"):
            if demo_should_confirm(proposal):
                store.confirm(proposal["id"])
    return store
