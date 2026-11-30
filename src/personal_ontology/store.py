"""SQLite graph. Confirmed facts and pending proposals live in one file.

MCP readers only see ``status='confirmed'``. Identity merges and key
relationships are inserted as proposals and stay out of the graph until
``confirm``.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from personal_ontology.util import meaningful_tokens, merge_candidate, name_key, new_id, now_iso

KEY_RELATION_TYPES = {
    "parent_of",
    "spouse_of",
    "attends",
    "works_at",
    "member_of",
    "related_to_event",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS entities (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    status TEXT NOT NULL,
    merged_into TEXT,
    attributes TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS identifiers (
    id TEXT PRIMARY KEY,
    entity_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    value TEXT NOT NULL,
    UNIQUE(kind, value)
);

CREATE TABLE IF NOT EXISTS relations (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    source_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    status TEXT NOT NULL,
    key_relation INTEGER NOT NULL,
    confidence REAL NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(type, source_id, target_id)
);

CREATE TABLE IF NOT EXISTS evidence (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    locator TEXT NOT NULL UNIQUE,
    snippet TEXT NOT NULL,
    observed_at TEXT,
    entity_id TEXT,
    relation_id TEXT,
    proposal_id TEXT,
    attribute_key TEXT,
    attribute_value TEXT,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS proposals (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    natural_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL,
    payload TEXT NOT NULL,
    reason TEXT NOT NULL,
    confidence REAL NOT NULL,
    created_at TEXT NOT NULL
);
"""


class StoreError(Exception):
    pass


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        with self._lock:
            self.conn.close()

    # --- entities ---------------------------------------------------------

    def create_entity(self, kind: str, name: str, *, status: str = "pending") -> str:
        with self._lock:
            entity_id = new_id({"person": "per", "organization": "org", "event": "evt"}.get(kind, "ent"))
            ts = now_iso()
            self.conn.execute(
                """
                INSERT INTO entities (id, kind, name, name_key, status, merged_into, attributes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, NULL, '{}', ?, ?)
                """,
                (entity_id, kind, name.strip(), name_key(name), status, ts, ts),
            )
            self.conn.commit()
            return entity_id

    def get_entity_row(self, entity_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self.conn.execute("SELECT * FROM entities WHERE id = ?", (entity_id,)).fetchone()
            return _row(row) if row else None

    def find_exact(self, kind: str, name: str) -> dict[str, Any] | None:
        with self._lock:
            row = self.conn.execute(
                """
                SELECT * FROM entities
                WHERE kind = ? AND name_key = ? AND status != 'merged'
                ORDER BY CASE status WHEN 'confirmed' THEN 0 ELSE 1 END
                LIMIT 1
                """,
                (kind, name_key(name)),
            ).fetchone()
            return _row(row) if row else None

    def by_identifier(self, kind: str, value: str) -> dict[str, Any] | None:
        with self._lock:
            row = self.conn.execute(
                """
                SELECT e.* FROM entities e
                JOIN identifiers i ON i.entity_id = e.id
                WHERE i.kind = ? AND i.value = ? AND e.status != 'merged'
                """,
                (kind, value),
            ).fetchone()
            return _row(row) if row else None

    def add_identifier(self, entity_id: str, kind: str, value: str | None) -> None:
        if not value:
            return
        with self._lock:
            existing = self.conn.execute(
                "SELECT entity_id FROM identifiers WHERE kind = ? AND value = ?",
                (kind, value),
            ).fetchone()
            if existing:
                return
            self.conn.execute(
                "INSERT INTO identifiers (id, entity_id, kind, value) VALUES (?, ?, ?, ?)",
                (new_id("idn"), entity_id, kind, value),
            )
            self.conn.commit()

    def iter_entities(self, kind: str | None = None, *, include_pending: bool = True) -> list[dict[str, Any]]:
        with self._lock:
            statuses = ("confirmed", "pending") if include_pending else ("confirmed",)
            marks = ",".join("?" for _ in statuses)
            if kind:
                rows = self.conn.execute(
                    f"SELECT * FROM entities WHERE kind = ? AND status IN ({marks}) ORDER BY name",
                    (kind, *statuses),
                ).fetchall()
            else:
                rows = self.conn.execute(
                    f"SELECT * FROM entities WHERE status IN ({marks}) ORDER BY name",
                    statuses,
                ).fetchall()
            return [_row(r) for r in rows]

    def set_status(self, entity_id: str, status: str) -> None:
        with self._lock:
            self.conn.execute(
                "UPDATE entities SET status = ?, updated_at = ? WHERE id = ?",
                (status, now_iso(), entity_id),
            )
            self.conn.commit()

    def update_attributes(self, entity_id: str, attributes: dict[str, Any]) -> None:
        with self._lock:
            self.conn.execute(
                "UPDATE entities SET attributes = ?, updated_at = ? WHERE id = ?",
                (json.dumps(attributes, ensure_ascii=False), now_iso(), entity_id),
            )
            self.conn.commit()

    def attributes_of(self, entity_id: str) -> dict[str, Any]:
        row = self.get_entity_row(entity_id)
        if not row:
            return {}
        return json.loads(row["attributes"] or "{}")

    # --- observation of a real mailbox / chat identity --------------------

    def observe_person(
        self,
        name: str,
        *,
        email: str | None = None,
        username: str | None = None,
        source: str,
        locator: str,
        snippet: str,
        observed_at: str | None = None,
    ) -> str:
        """Record a person who actually appears as a header or chat sender.

        The appearance itself is a confirmed observation. It does not confirm
        family, employment, or that this name is the same as a similar one.
        """
        email_norm = email.lower() if email else None
        if email_norm:
            found = self.by_identifier("email", email_norm)
            if found:
                self.add_identifier(found["id"], "wechat", username)
                self._add_evidence(
                    source=source,
                    locator=f"{locator}#identity:{email_norm}",
                    snippet=snippet,
                    observed_at=observed_at,
                    entity_id=found["id"],
                    status="confirmed",
                )
                return found["id"]
        if username:
            found = self.by_identifier("wechat", username)
            if found:
                self._add_evidence(
                    source=source,
                    locator=f"{locator}#identity:{username}",
                    snippet=snippet,
                    observed_at=observed_at,
                    entity_id=found["id"],
                    status="confirmed",
                )
                return found["id"]
        exact = self.find_exact("person", name)
        if exact:
            self.add_identifier(exact["id"], "email", email_norm)
            self.add_identifier(exact["id"], "wechat", username)
            frag = email_norm or username or name_key(name)
            self._add_evidence(
                source=source,
                locator=f"{locator}#identity:{frag}",
                snippet=snippet,
                observed_at=observed_at,
                entity_id=exact["id"],
                status="confirmed",
            )
            return exact["id"]
        entity_id = self.create_entity("person", name, status="confirmed")
        self.add_identifier(entity_id, "email", email_norm)
        self.add_identifier(entity_id, "wechat", username)
        frag = email_norm or username or name_key(name)
        self._add_evidence(
            source=source,
            locator=f"{locator}#identity:{frag}",
            snippet=snippet,
            observed_at=observed_at,
            entity_id=entity_id,
            status="confirmed",
        )
        return entity_id

    def ensure_mentioned(self, kind: str, name: str) -> str:
        exact = self.find_exact(kind, name)
        if exact:
            return exact["id"]
        if kind == "person":
            resolved = self.resolve_mention(name)
            if resolved:
                return resolved
        return self.create_entity(kind, name, status="pending")

    def resolve_mention(self, name: str) -> str | None:
        """Attach a textual mention only when one person uniquely contains it.

        Two observed identities that both fit (Tansy Marlow and Tansy M.) do
        not resolve. That case stays a pending merge instead of a silent link.
        """
        exact = self.find_exact("person", name)
        if exact:
            return exact["id"]
        mention = meaningful_tokens(name)
        if not mention:
            return None
        matches = []
        for person in self.iter_entities("person", include_pending=True):
            tokens = meaningful_tokens(person["name"])
            if mention <= tokens:
                matches.append(person)
        if len(matches) > 1:
            # "Tansy" fits both "Tansy Marlow" and the shorter chat name
            # "Tansy M.". Keep the longer name for the sentence, and leave the
            # chat identity as its own person plus a pending merge.
            kept = []
            for person in matches:
                shorter = False
                for other in matches:
                    if other["id"] == person["id"]:
                        continue
                    if meaningful_tokens(person["name"]) < meaningful_tokens(other["name"]) and merge_candidate(
                        person["name"], other["name"]
                    ):
                        shorter = True
                        break
                if not shorter:
                    kept.append(person)
            matches = kept
        if len(matches) == 1:
            return matches[0]["id"]
        return None

    # --- relations that were directly observed ----------------------------

    def add_observed_relation(
        self,
        rel_type: str,
        source_id: str,
        target_id: str,
        *,
        source: str,
        locator: str,
        snippet: str,
        observed_at: str | None = None,
        key_relation: bool = False,
    ) -> str | None:
        if source_id == target_id:
            return None
        with self._lock:
            existing = self.conn.execute(
                "SELECT id FROM relations WHERE type = ? AND source_id = ? AND target_id = ?",
                (rel_type, source_id, target_id),
            ).fetchone()
            if existing:
                relation_id = existing["id"]
            else:
                relation_id = new_id("rel")
                self.conn.execute(
                    """
                    INSERT INTO relations
                    (id, type, source_id, target_id, status, key_relation, confidence, created_at)
                    VALUES (?, ?, ?, ?, 'confirmed', ?, 1.0, ?)
                    """,
                    (relation_id, rel_type, source_id, target_id, int(key_relation), now_iso()),
                )
                self.conn.commit()
        self._add_evidence(
            source=source,
            locator=locator,
            snippet=snippet,
            observed_at=observed_at,
            relation_id=relation_id,
            entity_id=source_id,
            status="confirmed",
        )
        return relation_id

    # --- proposals --------------------------------------------------------

    def propose(
        self,
        *,
        kind: str,
        natural_key: str,
        payload: dict[str, Any],
        reason: str,
        confidence: float,
        source: str,
        locator: str,
        snippet: str,
        observed_at: str | None = None,
        attribute_key: str | None = None,
        attribute_value: str | None = None,
        entity_id: str | None = None,
    ) -> str | None:
        with self._lock:
            existing = self.conn.execute(
                "SELECT id, status FROM proposals WHERE natural_key = ?",
                (natural_key,),
            ).fetchone()
            if existing:
                return None
            proposal_id = new_id("prp")
            try:
                self.conn.execute(
                    """
                    INSERT INTO proposals
                    (id, kind, natural_key, status, payload, reason, confidence, created_at)
                    VALUES (?, ?, ?, 'pending', ?, ?, ?, ?)
                    """,
                    (
                        proposal_id,
                        kind,
                        natural_key,
                        json.dumps(payload, ensure_ascii=False),
                        reason,
                        confidence,
                        now_iso(),
                    ),
                )
                self.conn.execute(
                    """
                    INSERT INTO evidence
                    (id, source, locator, snippet, observed_at, entity_id, relation_id, proposal_id,
                     attribute_key, attribute_value, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, 'pending', ?)
                    """,
                    (
                        new_id("ev"),
                        source,
                        locator,
                        _clip(snippet),
                        observed_at,
                        entity_id,
                        proposal_id,
                        attribute_key,
                        attribute_value,
                        now_iso(),
                    ),
                )
                self.conn.commit()
            except sqlite3.IntegrityError:
                self.conn.rollback()
                return None
            return proposal_id

    def list_proposals(self, status: str = "pending", kind: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if kind:
                rows = self.conn.execute(
                    "SELECT * FROM proposals WHERE status = ? AND kind = ? ORDER BY created_at",
                    (status, kind),
                ).fetchall()
            else:
                rows = self.conn.execute(
                    "SELECT * FROM proposals WHERE status = ? ORDER BY created_at",
                    (status,),
                ).fetchall()
            out = []
            for row in rows:
                item = _row(row)
                item["payload"] = json.loads(item["payload"])
                ev = self.conn.execute(
                    "SELECT * FROM evidence WHERE proposal_id = ? ORDER BY created_at LIMIT 1",
                    (item["id"],),
                ).fetchone()
                item["evidence"] = _evidence_dict(ev) if ev else None
                out.append(item)
            return out

    def get_proposal(self, proposal_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self.conn.execute("SELECT * FROM proposals WHERE id = ?", (proposal_id,)).fetchone()
            if not row:
                return None
            item = _row(row)
            item["payload"] = json.loads(item["payload"])
            return item

    def confirm(self, proposal_id: str) -> dict[str, Any]:
        proposal = self.get_proposal(proposal_id)
        if proposal is None:
            raise StoreError(f"Unknown proposal {proposal_id}")
        if proposal["status"] != "pending":
            raise StoreError(f"Proposal {proposal_id} is {proposal['status']}, not pending")
        kind = proposal["kind"]
        payload = proposal["payload"]
        if kind == "relation":
            relation_id = self._confirm_relation(payload)
            self._release_evidence(proposal_id, relation_id=relation_id, entity_id=payload.get("source_id"))
        elif kind == "attribute":
            self._confirm_attribute(payload)
            self._release_evidence(
                proposal_id,
                entity_id=payload["entity_id"],
                attribute_key=payload["key"],
                attribute_value=str(payload["value"]),
            )
        elif kind == "merge":
            survivor = self._confirm_merge(payload)
            self._release_evidence(proposal_id, entity_id=survivor)
        elif kind == "entity":
            self.set_status(payload["entity_id"], "confirmed")
            self._release_evidence(proposal_id, entity_id=payload["entity_id"])
        else:
            raise StoreError(f"Unknown proposal kind {kind}")
        with self._lock:
            self.conn.execute("UPDATE proposals SET status = 'confirmed' WHERE id = ?", (proposal_id,))
            self.conn.commit()
        proposal["status"] = "confirmed"
        return proposal

    def reject(self, proposal_id: str) -> dict[str, Any]:
        proposal = self.get_proposal(proposal_id)
        if proposal is None:
            raise StoreError(f"Unknown proposal {proposal_id}")
        if proposal["status"] != "pending":
            raise StoreError(f"Proposal {proposal_id} is {proposal['status']}, not pending")
        with self._lock:
            self.conn.execute("UPDATE proposals SET status = 'rejected' WHERE id = ?", (proposal_id,))
            self.conn.commit()
        proposal["status"] = "rejected"
        return proposal

    def reopen(self, proposal_id: str) -> dict[str, Any]:
        proposal = self.get_proposal(proposal_id)
        if proposal is None:
            raise StoreError(f"Unknown proposal {proposal_id}")
        if proposal["status"] != "rejected":
            raise StoreError(f"Proposal {proposal_id} is {proposal['status']}, not rejected")
        with self._lock:
            self.conn.execute("UPDATE proposals SET status = 'pending' WHERE id = ?", (proposal_id,))
            self.conn.commit()
        proposal["status"] = "pending"
        return proposal

    def _confirm_relation(self, payload: dict[str, Any]) -> str:
        self._confirm_entity_if_pending(payload["source_id"])
        self._confirm_entity_if_pending(payload["target_id"])
        rel_type = payload["type"]
        with self._lock:
            existing = self.conn.execute(
                "SELECT id FROM relations WHERE type = ? AND source_id = ? AND target_id = ?",
                (rel_type, payload["source_id"], payload["target_id"]),
            ).fetchone()
            if existing:
                relation_id = existing["id"]
                self.conn.execute(
                    "UPDATE relations SET status = 'confirmed', key_relation = ? WHERE id = ?",
                    (1 if payload.get("key", rel_type in KEY_RELATION_TYPES) else 0, relation_id),
                )
            else:
                relation_id = new_id("rel")
                self.conn.execute(
                    """
                    INSERT INTO relations
                    (id, type, source_id, target_id, status, key_relation, confidence, created_at)
                    VALUES (?, ?, ?, ?, 'confirmed', ?, ?, ?)
                    """,
                    (
                        relation_id,
                        rel_type,
                        payload["source_id"],
                        payload["target_id"],
                        1 if payload.get("key", rel_type in KEY_RELATION_TYPES) else 0,
                        float(payload.get("confidence") or 0.6),
                        now_iso(),
                    ),
                )
            self.conn.commit()
            return relation_id

    def _confirm_attribute(self, payload: dict[str, Any]) -> None:
        self._confirm_entity_if_pending(payload["entity_id"])
        attrs = self.attributes_of(payload["entity_id"])
        key = payload["key"]
        value = payload["value"]
        if key == "interests":
            current = list(attrs.get("interests") or [])
            if value not in current:
                current.append(value)
            attrs["interests"] = current
        elif key == "age":
            attrs["age"] = int(value)
        else:
            attrs[key] = value
        self.update_attributes(payload["entity_id"], attrs)

    def _confirm_merge(self, payload: dict[str, Any]) -> str:
        left = self.get_entity_row(payload["left_id"])
        right = self.get_entity_row(payload["right_id"])
        if left is None or right is None:
            raise StoreError("Merge refers to a missing person")
        survivor, other = _pick_survivor(self, left, right)
        self._move_identifiers(other["id"], survivor["id"])
        self._retarget_relations(other["id"], survivor["id"])
        self._retarget_evidence(other["id"], survivor["id"])
        self._retarget_pending_payloads(other["id"], survivor["id"])
        with self._lock:
            self.conn.execute(
                """
                UPDATE entities
                SET status = 'merged', merged_into = ?, updated_at = ?
                WHERE id = ?
                """,
                (survivor["id"], now_iso(), other["id"]),
            )
            self.conn.execute(
                "UPDATE entities SET status = 'confirmed', updated_at = ? WHERE id = ?",
                (now_iso(), survivor["id"]),
            )
            self.conn.commit()
        # Keep the nickname as an alias by storing it on the survivor.
        attrs = self.attributes_of(survivor["id"])
        aliases = list(attrs.get("merged_names") or [])
        if other["name"] not in aliases and other["name"] != survivor["name"]:
            aliases.append(other["name"])
        attrs["merged_names"] = aliases
        self.update_attributes(survivor["id"], attrs)
        return survivor["id"]

    def _confirm_entity_if_pending(self, entity_id: str) -> None:
        row = self.get_entity_row(entity_id)
        if row and row["status"] == "pending":
            self.set_status(entity_id, "confirmed")

    def _release_evidence(
        self,
        proposal_id: str,
        *,
        entity_id: str | None = None,
        relation_id: str | None = None,
        attribute_key: str | None = None,
        attribute_value: str | None = None,
    ) -> None:
        with self._lock:
            self.conn.execute(
                """
                UPDATE evidence
                SET status = 'confirmed',
                    entity_id = COALESCE(?, entity_id),
                    relation_id = COALESCE(?, relation_id),
                    attribute_key = COALESCE(?, attribute_key),
                    attribute_value = COALESCE(?, attribute_value)
                WHERE proposal_id = ?
                """,
                (entity_id, relation_id, attribute_key, attribute_value, proposal_id),
            )
            self.conn.commit()

    def _move_identifiers(self, src: str, dst: str) -> None:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM identifiers WHERE entity_id = ?",
                (src,),
            ).fetchall()
            for row in rows:
                clash = self.conn.execute(
                    "SELECT 1 FROM identifiers WHERE kind = ? AND value = ? AND id != ?",
                    (row["kind"], row["value"], row["id"]),
                ).fetchone()
                if clash:
                    self.conn.execute("DELETE FROM identifiers WHERE id = ?", (row["id"],))
                else:
                    self.conn.execute(
                        "UPDATE identifiers SET entity_id = ? WHERE id = ?",
                        (dst, row["id"]),
                    )
            self.conn.commit()

    def _retarget_relations(self, src: str, dst: str) -> None:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM relations WHERE source_id = ? OR target_id = ?",
                (src, src),
            ).fetchall()
            for row in rows:
                new_source = dst if row["source_id"] == src else row["source_id"]
                new_target = dst if row["target_id"] == src else row["target_id"]
                if new_source == new_target:
                    self.conn.execute("DELETE FROM relations WHERE id = ?", (row["id"],))
                    continue
                clash = self.conn.execute(
                    """
                    SELECT id FROM relations
                    WHERE type = ? AND source_id = ? AND target_id = ? AND id != ?
                    """,
                    (row["type"], new_source, new_target, row["id"]),
                ).fetchone()
                if clash:
                    self.conn.execute("DELETE FROM relations WHERE id = ?", (row["id"],))
                else:
                    self.conn.execute(
                        "UPDATE relations SET source_id = ?, target_id = ? WHERE id = ?",
                        (new_source, new_target, row["id"]),
                    )
            self.conn.commit()

    def _retarget_evidence(self, src: str, dst: str) -> None:
        with self._lock:
            self.conn.execute(
                "UPDATE evidence SET entity_id = ? WHERE entity_id = ?",
                (dst, src),
            )
            self.conn.commit()

    def _retarget_pending_payloads(self, src: str, dst: str) -> None:
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, payload FROM proposals WHERE status = 'pending'"
            ).fetchall()
            for row in rows:
                payload = json.loads(row["payload"])
                changed = False
                for key in ("source_id", "target_id", "entity_id", "left_id", "right_id"):
                    if payload.get(key) == src:
                        payload[key] = dst
                        changed = True
                if payload.get("left_id") and payload.get("left_id") == payload.get("right_id"):
                    self.conn.execute(
                        "UPDATE proposals SET status = 'rejected' WHERE id = ?",
                        (row["id"],),
                    )
                    continue
                if changed:
                    self.conn.execute(
                        "UPDATE proposals SET payload = ? WHERE id = ?",
                        (json.dumps(payload, ensure_ascii=False), row["id"]),
                    )
            self.conn.commit()

    def refresh_merge_proposals(self) -> int:
        people = self.iter_entities("person", include_pending=True)
        created = 0
        for i, left in enumerate(people):
            for right in people[i + 1 :]:
                if not merge_candidate(left["name"], right["name"]):
                    continue
                a, b = sorted((left["id"], right["id"]))
                proposal = self.propose(
                    kind="merge",
                    natural_key=f"merge:{a}|{b}",
                    payload={
                        "left_id": left["id"],
                        "right_id": right["id"],
                        "left_name": left["name"],
                        "right_name": right["name"],
                    },
                    reason=(
                        f"“{left['name']}”和“{right['name']}”名字有重叠，但是并不相同。"
                        "在你确认之前，它们保持为两个人。"
                    ),
                    confidence=0.55,
                    source="ontology",
                    locator=f"ontology:merge:{a}|{b}",
                    snippet=f"{left['name']}  ?  {right['name']}",
                    entity_id=None,
                )
                if proposal:
                    created += 1
        return created

    # --- reads used by MCP ------------------------------------------------

    def search_confirmed(self, query: str, kind: str | None, limit: int) -> list[dict[str, Any]]:
        rows = self.iter_entities(kind, include_pending=False)
        needle = query.casefold().strip()
        found = []
        for row in rows:
            blob = " ".join(
                [
                    row["name"],
                    json.dumps(json.loads(row["attributes"] or "{}"), ensure_ascii=False),
                    " ".join(self.identifier_values(row["id"])),
                ]
            ).casefold()
            if needle and needle not in blob:
                continue
            found.append(self.public_entity(row["id"]))
            if len(found) >= limit:
                break
        return found

    def public_entity(self, entity_id: str, *, confirmed_only: bool = True) -> dict[str, Any] | None:
        row = self.get_entity_row(entity_id)
        if row is None:
            return None
        if confirmed_only and row["status"] != "confirmed":
            return None
        if row["status"] == "merged":
            return None
        attrs = json.loads(row["attributes"] or "{}")
        merged_names = list(attrs.pop("merged_names", []) or [])
        return {
            "id": row["id"],
            "kind": row["kind"],
            "name": row["name"],
            "status": row["status"],
            "attributes": attrs,
            "aliases": merged_names,
            "identifiers": self.identifiers(row["id"]),
        }

    def identifiers(self, entity_id: str) -> list[dict[str, str]]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT kind, value FROM identifiers WHERE entity_id = ? ORDER BY kind, value",
                (entity_id,),
            ).fetchall()
            return [{"kind": r["kind"], "value": r["value"]} for r in rows]

    def identifier_values(self, entity_id: str) -> list[str]:
        return [item["value"] for item in self.identifiers(entity_id)]

    def relations_for(self, entity_id: str, rel_type: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT * FROM relations
                WHERE status = 'confirmed' AND (source_id = ? OR target_id = ?)
                ORDER BY type, created_at
                """,
                (entity_id, entity_id),
            ).fetchall()
        out = []
        for row in rows:
            if rel_type and row["type"] != rel_type:
                continue
            direction = "outgoing" if row["source_id"] == entity_id else "incoming"
            other_id = row["target_id"] if direction == "outgoing" else row["source_id"]
            other = self.get_entity_row(other_id)
            out.append(
                {
                    "id": row["id"],
                    "type": row["type"],
                    "direction": direction,
                    "key": bool(row["key_relation"]),
                    "from_id": row["source_id"],
                    "to_id": row["target_id"],
                    "other_id": other_id,
                    "other_name": other["name"] if other else other_id,
                    "other_kind": other["kind"] if other else None,
                }
            )
        return out

    def confirmed_evidence(
        self,
        *,
        entity_id: str | None = None,
        relation_id: str | None = None,
        evidence_id: str | None = None,
    ) -> list[dict[str, Any]]:
        with self._lock:
            if evidence_id:
                row = self.conn.execute("SELECT * FROM evidence WHERE id = ?", (evidence_id,)).fetchone()
                if row is None or row["status"] != "confirmed":
                    return []
                return [_evidence_dict(row)]
            if relation_id:
                relation = self.conn.execute(
                    "SELECT status FROM relations WHERE id = ?",
                    (relation_id,),
                ).fetchone()
                if relation is None or relation["status"] != "confirmed":
                    return []
                rows = self.conn.execute(
                    "SELECT * FROM evidence WHERE status = 'confirmed' AND relation_id = ? ORDER BY created_at",
                    (relation_id,),
                ).fetchall()
                return [_evidence_dict(r) for r in rows]
            if entity_id:
                entity = self.get_entity_row(entity_id)
                if entity is None or entity["status"] != "confirmed":
                    return []
                rel_ids = [
                    r["id"]
                    for r in self.conn.execute(
                        """
                        SELECT id FROM relations
                        WHERE status = 'confirmed' AND (source_id = ? OR target_id = ?)
                        """,
                        (entity_id, entity_id),
                    ).fetchall()
                ]
                rows = self.conn.execute(
                    "SELECT * FROM evidence WHERE status = 'confirmed' AND entity_id = ? ORDER BY created_at",
                    (entity_id,),
                ).fetchall()
                if rel_ids:
                    marks = ",".join("?" for _ in rel_ids)
                    extra = self.conn.execute(
                        f"""
                        SELECT * FROM evidence
                        WHERE status = 'confirmed' AND relation_id IN ({marks})
                        ORDER BY created_at
                        """,
                        rel_ids,
                    ).fetchall()
                else:
                    extra = []
                seen: set[str] = set()
                out = []
                for row in list(rows) + list(extra):
                    if row["id"] in seen:
                        continue
                    seen.add(row["id"])
                    out.append(_evidence_dict(row))
                return out
            return []

    def evidence_for_attribute(self, entity_id: str, key: str, value: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT * FROM evidence
                WHERE status = 'confirmed' AND entity_id = ? AND attribute_key = ? AND attribute_value = ?
                ORDER BY created_at
                """,
                (entity_id, key, value),
            ).fetchall()
            return [_evidence_dict(r) for r in rows]

    def _add_evidence(
        self,
        *,
        source: str,
        locator: str,
        snippet: str,
        observed_at: str | None,
        status: str,
        entity_id: str | None = None,
        relation_id: str | None = None,
        proposal_id: str | None = None,
        attribute_key: str | None = None,
        attribute_value: str | None = None,
    ) -> None:
        with self._lock:
            try:
                self.conn.execute(
                    """
                    INSERT INTO evidence
                    (id, source, locator, snippet, observed_at, entity_id, relation_id, proposal_id,
                     attribute_key, attribute_value, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        new_id("ev"),
                        source,
                        locator,
                        _clip(snippet),
                        observed_at,
                        entity_id,
                        relation_id,
                        proposal_id,
                        attribute_key,
                        attribute_value,
                        status,
                        now_iso(),
                    ),
                )
                self.conn.commit()
            except sqlite3.IntegrityError:
                self.conn.rollback()


def _pick_survivor(store: Store, left: dict[str, Any], right: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    ta = meaningful_tokens(left["name"])
    tb = meaningful_tokens(right["name"])
    if ta < tb:
        return right, left
    if tb < ta:
        return left, right

    def rank(entity: dict[str, Any]) -> tuple[int, int, int, int]:
        with store._lock:
            key_rels = store.conn.execute(
                """
                SELECT COUNT(*) AS n FROM relations
                WHERE status = 'confirmed' AND key_relation = 1
                  AND (source_id = ? OR target_id = ?)
                """,
                (entity["id"], entity["id"]),
            ).fetchone()["n"]
            evidence_n = store.conn.execute(
                "SELECT COUNT(*) AS n FROM evidence WHERE entity_id = ? AND status = 'confirmed'",
                (entity["id"],),
            ).fetchone()["n"]
        return (
            int(key_rels),
            1 if entity["status"] == "confirmed" else 0,
            len(entity["name"]),
            int(evidence_n),
        )

    if rank(left) >= rank(right):
        return left, right
    return right, left


def _row(row: sqlite3.Row | None) -> dict[str, Any]:
    if row is None:
        return {}
    return {key: row[key] for key in row.keys()}


def _clip(snippet: str, limit: int = 400) -> str:
    text = " ".join((snippet or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def _evidence_dict(row: sqlite3.Row) -> dict[str, Any]:
    supports = []
    if row["relation_id"]:
        supports.append(f"relation:{row['relation_id']}")
    if row["attribute_key"]:
        supports.append(f"attribute:{row['attribute_key']}={row['attribute_value']}")
    if row["entity_id"] and not supports:
        supports.append(f"entity:{row['entity_id']}")
    return {
        "id": row["id"],
        "source": row["source"],
        "locator": row["locator"],
        "snippet": row["snippet"],
        "observed_at": row["observed_at"],
        "entity_id": row["entity_id"],
        "relation_id": row["relation_id"],
        "attribute_key": row["attribute_key"],
        "attribute_value": row["attribute_value"],
        "status": row["status"],
        "supports": supports,
    }
