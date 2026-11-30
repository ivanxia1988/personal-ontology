import json
from pathlib import Path

from personal_ontology.example import load_example_store
from personal_ontology.graph_api import GraphAPI


def test_sample_gift_query_cites_evidence_and_hides_pending_facts(tmp_path: Path):
    store = load_example_store(tmp_path / "example.db", confirm_demo=True)
    api = GraphAPI(store)
    result = api.sample_gift_query()
    assert api.validate_sample(result) == []
    child = result["children"][0]
    whistle = next(item for item in child["interests"] if item["value"] == "tin whistles")
    assert whistle["evidence_ids"]
    evidence = {item["id"]: item for item in result["evidence"]}
    pointer = evidence[whistle["evidence_ids"][0]]
    assert pointer["source"] == "gmail"
    assert pointer["locator"].startswith("gmail:message/msg-gifts")
    assert "tin whistle" in pointer["snippet"]
    assert pointer["supports"]
    # Asking for the pending employer evidence by its id must not promote it.
    works = next(item for item in store.list_proposals("pending") if item["payload"].get("type") == "works_at")
    hidden = api.get_evidence(evidence_id=works["evidence"]["id"])
    assert hidden["available"] is False
    assert hidden["reason"] == "not_confirmed"


def test_how_did_you_know_round_trip(tmp_path: Path):
    store = load_example_store(tmp_path / "example.db", confirm_demo=True)
    api = GraphAPI(store)
    brief = api.get_brief("Tansy Marlow")
    school = next(item for item in brief["organizations"] if item["type"] == "attends")
    evidence = api.get_evidence(relation_id=school["id"])
    assert evidence["available"] is True
    assert any("Cinder Wharf Conservatory" in item["snippet"] for item in evidence["evidence"])
    assert all(item["locator"].startswith("gmail:message/") for item in evidence["evidence"])
    dumped = json.dumps(evidence, ensure_ascii=False)
    assert "Brass Lantern" not in dumped
    events = api.list_events(person="Tansy Marlow")["events"]
    assert [item["name"] for item in events] == ["Star-map night"]
    assert api.search_entities("Brass", kind="organization")["count"] == 0
