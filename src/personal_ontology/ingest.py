"""Turn normalized records into observed identities and pending proposals."""

from __future__ import annotations

from personal_ontology.heuristics import PHASE_ONE, PHASE_TWO, hints_from_text
from personal_ontology.records import Record
from personal_ontology.store import Store
from personal_ontology.util import slug

# Freemail and the documentation-only TLDs from RFC 2606. A domain outside
# this set is only a weak employer guess, and it stays pending.
_FREEMAIL = {
    "gmail.com",
    "googlemail.com",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "qq.com",
    "163.com",
    "126.com",
    "icloud.com",
    "yahoo.com",
    "proton.me",
    "protonmail.com",
    "foxmail.com",
}
_RESERVED_SUFFIXES = (".example", ".test", ".invalid", ".localhost")

_REL_WORD = {
    "daughter": "女儿",
    "son": "儿子",
    "child": "孩子",
    "kid": "孩子",
    "mother": "妈妈",
    "father": "爸爸",
    "mom": "妈妈",
    "dad": "爸爸",
    "wife": "妻子",
    "husband": "丈夫",
    "spouse": "配偶",
    "partner": "伴侣",
}


def employer_label(email: str) -> str | None:
    """Return a display name for a non-freemail domain, or None.

    Reserved suffixes (.example and the rest of RFC 2606) never become
    organizations. Example data stays inside the sentences that name an
    organization explicitly.
    """
    if "@" not in email:
        return None
    domain = email.rsplit("@", 1)[1].casefold().strip().rstrip(".")
    if not domain or domain in _FREEMAIL or domain.endswith(_RESERVED_SUFFIXES):
        return None
    host = domain.split(".", 1)[0]
    if host in {"mail", "email", "smtp", "mx", "noreply", "no-reply"}:
        return None
    words = [part for part in host.replace("_", "-").split("-") if part]
    if not words:
        return None
    return " ".join(word[:1].upper() + word[1:] for word in words)


def ingest_corpus(store: Store, records: list[Record]) -> dict[str, int]:
    stats = {
        "records": len(records),
        "people": 0,
        "proposals": 0,
    }
    prepared: list[tuple[Record, list, str | None]] = []
    for record in records:
        speaker_id = _observe_participants(store, record)
        prepared.append((record, hints_from_text(record.text), speaker_id))
        stats["people"] += len(record.participants)
        if record.group_name and speaker_id:
            _observe_group(store, record, speaker_id)
        elif speaker_id and not record.group_name:
            _observe_direct(store, record, speaker_id)

    for phase in (PHASE_ONE, PHASE_TWO):
        for record, hints, speaker_id in prepared:
            for hint in hints:
                if hint.kind not in phase:
                    continue
                if _apply_hint(store, record, hint, speaker_id):
                    stats["proposals"] += 1
    stats["merges"] = store.refresh_merge_proposals()
    return stats


def _observe_participants(store: Store, record: Record) -> str | None:
    speaker_id = None
    for person in record.participants:
        if not person.name:
            continue
        snippet = _identity_snippet(record, person.name, person.email, person.username)
        entity_id = store.observe_person(
            person.name,
            email=person.email,
            username=person.username,
            source=record.source,
            locator=record.locator,
            snippet=snippet,
            observed_at=record.observed_at,
        )
        if person.email:
            _propose_employer_from_email(store, record, entity_id, person.email)
        if _is_speaker(record, person):
            speaker_id = entity_id
    return speaker_id


def _is_speaker(record: Record, person) -> bool:
    if record.speaker_email and person.email and record.speaker_email.lower() == person.email.lower():
        return True
    if record.speaker_username and person.username and record.speaker_username == person.username:
        return True
    if record.speaker_name and person.name == record.speaker_name and not record.speaker_email:
        return True
    return False


def _propose_employer_from_email(store: Store, record: Record, person_id: str, email: str) -> None:
    label = employer_label(email)
    if not label:
        return
    person = store.get_entity_row(person_id)
    org_id = store.ensure_mentioned("organization", label)
    org = store.get_entity_row(org_id)
    store.propose(
        kind="relation",
        natural_key=f"relation:works_at:{person_id}->{org_id}",
        payload={
            "type": "works_at",
            "source_id": person_id,
            "target_id": org_id,
            "source_name": person["name"] if person else email,
            "target_name": org["name"] if org else label,
            "key": True,
            "confidence": 0.35,
        },
        reason="邮箱域名只能当作很弱的雇主线索。确认之前不会写入图谱。",
        confidence=0.35,
        source=record.source,
        locator=f"{record.locator}#domain:{slug(label)}",
        snippet=f"{email} uses the domain behind {label}.",
        observed_at=record.observed_at,
        entity_id=person_id,
    )


def _identity_snippet(record: Record, name: str, email: str | None, username: str | None) -> str:
    if record.source == "gmail" and email:
        return f"{name} <{email}> appeared in {record.locator}"
    if username:
        return f"{name} ({username}) appeared in {record.locator}"
    return f"{name} appeared in {record.locator}"


def _observe_group(store: Store, record: Record, speaker_id: str) -> None:
    org = store.find_exact("organization", record.group_name or "")
    if org is None:
        org_id = store.create_entity("organization", record.group_name or "chat", status="confirmed")
        store.update_attributes(org_id, {"subtype": "wechat_group"})
    else:
        org_id = org["id"]
        if org["status"] == "pending":
            store.set_status(org_id, "confirmed")
        attrs = store.attributes_of(org_id)
        attrs["subtype"] = "wechat_group"
        store.update_attributes(org_id, attrs)
    if record.group_username:
        store.add_identifier(org_id, "wechat", record.group_username)
    store.add_observed_relation(
        "participates_in",
        speaker_id,
        org_id,
        source=record.source,
        locator=f"{record.locator}#participates",
        snippet=f"Spoke in the chat {record.group_name}.",
        observed_at=record.observed_at,
        key_relation=False,
    )


def _observe_direct(store: Store, record: Record, speaker_id: str) -> None:
    for person in record.participants:
        other = store.by_identifier("email", person.email.lower()) if person.email else None
        if other is None and person.username:
            other = store.by_identifier("wechat", person.username)
        if other is None:
            continue
        if other["id"] == speaker_id:
            continue
        rel = "corresponded_with" if record.source == "gmail" else "messaged"
        store.add_observed_relation(
            rel,
            speaker_id,
            other["id"],
            source=record.source,
            locator=f"{record.locator}#{rel}:{other['id']}",
            snippet=f"Direct {record.source} exchange with {other['name']}.",
            observed_at=record.observed_at,
            key_relation=False,
        )


def _apply_hint(store: Store, record: Record, hint, speaker_id: str | None) -> bool:
    if hint.kind == "family":
        return _apply_family(store, record, hint, speaker_id)
    if hint.kind == "attends":
        return _apply_org_relation(store, record, hint, "attends", "学校或组织成员关系需要确认。")
    if hint.kind == "works_at":
        return _apply_org_relation(store, record, hint, "works_at", "雇主是关键关系，在你确认之前不会进入图谱。")
    if hint.kind == "event":
        return _apply_event(store, record, hint)
    if hint.kind == "age":
        return _apply_attribute(store, record, hint.data["name"], "age", hint.data["age"], hint.snippet, "年龄是从句子里推断的。")
    if hint.kind == "birthday":
        return _apply_attribute(
            store, record, hint.data["name"], "birthday", hint.data["date"], hint.snippet, "生日是从句子里推断的。"
        )
    if hint.kind == "interest":
        return _apply_attribute(
            store,
            record,
            hint.data["name"],
            "interests",
            hint.data["what"],
            hint.snippet,
            "兴趣是从句子里推断的，确认前不能当成事实。",
        )
    return False


def _apply_family(store: Store, record: Record, hint, speaker_id: str | None) -> bool:
    if not speaker_id:
        return False
    mentioned = store.ensure_mentioned("person", hint.data["name"])
    if hint.data["reversed"]:
        source_id, target_id = mentioned, speaker_id
    else:
        source_id, target_id = speaker_id, mentioned
    if hint.data["rel_type"] == "spouse_of":
        left, right = sorted((source_id, target_id))
        natural = f"relation:spouse_of:{left}|{right}"
    else:
        natural = f"relation:{hint.data['rel_type']}:{source_id}->{target_id}"
    source = store.get_entity_row(source_id)
    target = store.get_entity_row(target_id)
    rel_word = _REL_WORD.get(hint.data["rel_word"], hint.data["rel_word"])
    proposal = store.propose(
        kind="relation",
        natural_key=natural,
        payload={
            "type": hint.data["rel_type"],
            "source_id": source_id,
            "target_id": target_id,
            "source_name": source["name"] if source else source_id,
            "target_name": target["name"] if target else target_id,
            "key": True,
            "confidence": 0.66,
        },
        reason=f"句子把这段关系写成了“{rel_word}”。家人关系必须经过确认。",
        confidence=0.66,
        source=record.source,
        locator=f"{record.locator}#family:{slug(hint.data['name'])}:{hint.data['rel_type']}",
        snippet=hint.snippet,
        observed_at=record.observed_at,
        entity_id=target_id,
    )
    return proposal is not None


def _apply_org_relation(store: Store, record: Record, hint, rel_type: str, reason: str) -> bool:
    person_id = store.ensure_mentioned("person", hint.data["name"])
    org_id = store.ensure_mentioned("organization", hint.data["org"])
    person = store.get_entity_row(person_id)
    org = store.get_entity_row(org_id)
    proposal = store.propose(
        kind="relation",
        natural_key=f"relation:{rel_type}:{person_id}->{org_id}",
        payload={
            "type": rel_type,
            "source_id": person_id,
            "target_id": org_id,
            "source_name": person["name"] if person else hint.data["name"],
            "target_name": org["name"] if org else hint.data["org"],
            "key": True,
            "confidence": 0.5,
        },
        reason=reason,
        confidence=0.5,
        source=record.source,
        locator=f"{record.locator}#{rel_type}:{slug(hint.data['org'])}",
        snippet=hint.snippet,
        observed_at=record.observed_at,
        entity_id=person_id,
    )
    return proposal is not None


def _apply_event(store: Store, record: Record, hint) -> bool:
    person_id = store.ensure_mentioned("person", hint.data["name"])
    event_id = store.ensure_mentioned("event", hint.data["title"])
    attrs = store.attributes_of(event_id)
    if hint.data.get("date") and "when" not in attrs:
        attrs["when"] = hint.data["date"]
        store.update_attributes(event_id, attrs)
    person = store.get_entity_row(person_id)
    event = store.get_entity_row(event_id)
    proposal = store.propose(
        kind="relation",
        natural_key=f"relation:related_to_event:{person_id}->{event_id}",
        payload={
            "type": "related_to_event",
            "source_id": person_id,
            "target_id": event_id,
            "source_name": person["name"] if person else hint.data["name"],
            "target_name": event["name"] if event else hint.data["title"],
            "key": True,
            "confidence": 0.5,
            "when": hint.data.get("date"),
        },
        reason="事件出席是推断出来的，确认前不会出现在图谱里。",
        confidence=0.5,
        source=record.source,
        locator=f"{record.locator}#event:{slug(hint.data['title'])}",
        snippet=hint.snippet,
        observed_at=record.observed_at,
        entity_id=person_id,
    )
    return proposal is not None


def _apply_attribute(store: Store, record: Record, name: str, key: str, value, snippet: str, reason: str) -> bool:
    person_id = store.resolve_mention(name)
    if person_id is None:
        person_id = store.ensure_mentioned("person", name)
    person = store.get_entity_row(person_id)
    text_value = str(value)
    proposal = store.propose(
        kind="attribute",
        natural_key=f"attribute:{person_id}:{key}:{text_value.casefold()}",
        payload={
            "entity_id": person_id,
            "entity_name": person["name"] if person else name,
            "key": key,
            "value": value if key != "age" else int(value),
        },
        reason=reason,
        confidence=0.5,
        source=record.source,
        locator=f"{record.locator}#attr:{key}:{slug(text_value)}",
        snippet=snippet,
        observed_at=record.observed_at,
        attribute_key=key,
        attribute_value=text_value,
        entity_id=person_id,
    )
    return proposal is not None
