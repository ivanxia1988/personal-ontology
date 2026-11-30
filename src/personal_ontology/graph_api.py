"""Read API shared by the MCP server, the sample query, and tests.

Pending merges and unconfirmed key relationships are not returned.
"""

from __future__ import annotations

from personal_ontology.store import Store


class GraphAPI:
    def __init__(self, store: Store):
        self.store = store

    def search_entities(self, query: str = "", kind: str | None = None, limit: int = 20) -> dict:
        if kind not in {None, "", "person", "organization", "event"}:
            return {"entities": [], "error": "bad_kind"}
        entities = self.store.search_confirmed(query or "", kind or None, max(1, min(limit, 100)))
        return {"entities": entities, "count": len(entities)}

    def get_entity(self, entity_id: str) -> dict:
        row = self.store.get_entity_row(entity_id)
        if row is None or row["status"] == "merged":
            return {"error": "not_found", "message": "No confirmed entity with that id."}
        if row["status"] != "confirmed":
            return {
                "error": "not_confirmed",
                "message": "This entity is still pending. It is not part of the confirmed graph.",
            }
        entity = self.store.public_entity(entity_id)
        return {"entity": entity, "relations": self.store.relations_for(entity_id)}

    def get_relations(self, entity_id: str, type: str | None = None) -> dict:
        row = self.store.get_entity_row(entity_id)
        if row is None or row["status"] != "confirmed":
            return {
                "relations": [],
                "error": "not_confirmed",
                "message": "Relations are available only for confirmed entities.",
            }
        relations = self.store.relations_for(entity_id, type or None)
        return {"entity_id": entity_id, "relations": relations}

    def get_brief(self, name_or_id: str) -> dict:
        resolved = self._resolve(name_or_id)
        if "error" in resolved or resolved.get("ambiguous"):
            return resolved
        entity = resolved["entity"]
        relations = self.store.relations_for(entity["id"])
        key = [item for item in relations if item["key"]]
        attributes = entity.get("attributes") or {}
        interests = []
        for value in attributes.get("interests") or []:
            evidence = self.store.evidence_for_attribute(entity["id"], "interests", value)
            interests.append({"value": value, "evidence_ids": [item["id"] for item in evidence]})
        age = attributes.get("age")
        birthday = attributes.get("birthday")
        return {
            "entity": entity,
            "interests": interests,
            "age": age,
            "birthday": birthday,
            "age_evidence_ids": [
                item["id"] for item in self.store.evidence_for_attribute(entity["id"], "age", str(age))
            ]
            if age is not None
            else [],
            "birthday_evidence_ids": [
                item["id"]
                for item in self.store.evidence_for_attribute(entity["id"], "birthday", str(birthday))
            ]
            if birthday
            else [],
            "household": [
                item for item in key if item["type"] in {"parent_of", "spouse_of", "child_of"}
            ],
            "organizations": [
                item
                for item in key
                if item["type"] in {"attends", "works_at", "member_of"}
            ],
            "events": [item for item in key if item["type"] == "related_to_event"],
            "note": (
                "Only confirmed facts. Pending identity merges and unconfirmed "
                "key relationships are omitted on purpose."
            ),
        }

    def list_events(self, person: str | None = None, limit: int = 20) -> dict:
        events = self.store.search_confirmed("", "event", max(1, min(limit, 100)))
        if person:
            resolved = self._resolve(person)
            if "error" in resolved or resolved.get("ambiguous"):
                return resolved
            related = {
                item["other_id"]
                for item in self.store.relations_for(resolved["entity"]["id"], "related_to_event")
            }
            # The person is the source of related_to_event, so the event is other_id
            # when direction is outgoing. relations_for filtered by type still
            # includes incoming. Keep events that appear as the other end.
            events = [event for event in events if event["id"] in related]
        return {"events": events[:limit]}

    def get_evidence(
        self,
        entity_id: str | None = None,
        relation_id: str | None = None,
        evidence_id: str | None = None,
    ) -> dict:
        if not any((entity_id, relation_id, evidence_id)):
            return {
                "available": False,
                "reason": "missing_pointer",
                "evidence": [],
                "message": "Pass an entity_id, relation_id, or evidence_id.",
            }
        evidence = self.store.confirmed_evidence(
            entity_id=entity_id,
            relation_id=relation_id,
            evidence_id=evidence_id,
        )
        if not evidence:
            return {
                "available": False,
                "reason": "not_confirmed",
                "evidence": [],
                "message": (
                    "No confirmed evidence for that pointer. "
                    "Unconfirmed merges and key relationships stay out of this tool."
                ),
            }
        return {"available": True, "evidence": evidence}

    def sample_gift_query(self) -> dict:
        """The example question: what would the child like, and how do we know?"""
        people = self.search_entities("", kind="person", limit=100)["entities"]
        children = []
        for person in people:
            relations = self.get_relations(person["id"])["relations"]
            if any(item["type"] == "parent_of" and item["direction"] == "incoming" for item in relations):
                children.append(self.get_brief(person["id"]))
        evidence = []
        for child in children:
            entity_id = child.get("entity", {}).get("id")
            if entity_id:
                evidence.extend(self.get_evidence(entity_id=entity_id).get("evidence") or [])
        return {
            "question": "What would be a good gift for the child, and how do you know?",
            "children": children,
            "evidence": evidence,
        }

    def validate_sample(self, result: dict) -> list[str]:
        problems: list[str] = []
        children = result.get("children") or []
        if len(children) != 1:
            problems.append(f"expected one confirmed child, found {len(children)}")
            return problems
        child = children[0]
        if child.get("entity", {}).get("name") != "Tansy Marlow":
            problems.append("confirmed child is not Tansy Marlow")
        interests = {item["value"] for item in child.get("interests") or []}
        for expected in ("tin whistles", "river stones", "illustrated star maps"):
            if expected not in interests:
                problems.append(f"missing interest {expected}")
        if child.get("age") != 8:
            problems.append("age is not 8")
        parents = {
            item["other_name"]
            for item in child.get("household") or []
            if item["type"] == "parent_of" and item["direction"] == "incoming"
        }
        if parents != {"Nia Marlow", "Ellis Marlow"}:
            problems.append(f"unexpected parents: {sorted(parents)}")
        orgs = {item["other_name"] for item in child.get("organizations") or []}
        if "Cinder Wharf Conservatory" not in orgs:
            problems.append("missing school")
        blob = _dump(result)
        if "Brass Lantern" in blob:
            problems.append("unconfirmed employer leaked into the sample answer")
        if "Tansy M." in blob:
            problems.append("unconfirmed merge leaked into the sample answer")
        snippets = [item.get("snippet", "") for item in result.get("evidence") or []]
        if not any("tin whistle" in snippet for snippet in snippets):
            problems.append("sample evidence does not contain the tin whistle snippet")
        if not any(str(item.get("locator", "")).startswith("gmail:message/") for item in result.get("evidence") or []):
            problems.append("sample evidence has no gmail locator")
        return problems

    def _resolve(self, name_or_id: str) -> dict:
        direct = self.store.public_entity(name_or_id)
        if direct is not None:
            return {"entity": direct}
        matches = self.store.search_confirmed(name_or_id, "person", 20)
        exact = [item for item in matches if item["name"].casefold() == name_or_id.casefold()]
        chosen = exact or matches
        if not chosen:
            pending = self.store.get_entity_row(name_or_id)
            if pending and pending["status"] == "pending":
                return {
                    "error": "not_confirmed",
                    "message": "That entity exists only as a pending candidate.",
                }
            return {"error": "not_found", "message": f"No confirmed person or entity matches {name_or_id!r}."}
        if len(chosen) > 1 and not exact:
            return {
                "ambiguous": True,
                "candidates": [{"id": item["id"], "name": item["name"]} for item in chosen],
                "message": (
                    "More than one confirmed person matches. "
                    "Do not assume a pending merge makes them the same person."
                ),
            }
        if len(exact) > 1:
            return {
                "ambiguous": True,
                "candidates": [{"id": item["id"], "name": item["name"]} for item in exact],
                "message": "More than one confirmed entity has that exact name.",
            }
        return {"entity": chosen[0]}


def _dump(payload: dict) -> str:
    import json

    return json.dumps(payload, ensure_ascii=False)
