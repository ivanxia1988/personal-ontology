from pathlib import Path

from personal_ontology.example import load_example_store
from personal_ontology.graph_api import GraphAPI
from personal_ontology.ingest import ingest_corpus
from personal_ontology.records import Participant, Record
from personal_ontology.store import Store


def test_key_relation_is_invisible_until_confirmed(tmp_path: Path):
    store = Store(tmp_path / "graph.db")
    parent = store.observe_person(
        "Nia Marlow",
        email="nia.marlow@cinderwharf.example",
        source="gmail",
        locator="gmail:message/msg-test",
        snippet="Nia Marlow <nia.marlow@cinderwharf.example>",
    )
    child = store.create_entity("person", "Tansy Marlow", status="pending")
    proposal = store.propose(
        kind="relation",
        natural_key=f"relation:parent_of:{parent}->{child}",
        payload={
            "type": "parent_of",
            "source_id": parent,
            "target_id": child,
            "source_name": "Nia Marlow",
            "target_name": "Tansy Marlow",
            "key": True,
            "confidence": 0.66,
        },
        reason="家人关系必须确认。",
        confidence=0.66,
        source="gmail",
        locator="gmail:message/msg-test#family",
        snippet="Tansy Marlow is my daughter.",
        entity_id=child,
    )
    api = GraphAPI(store)
    assert api.get_relations(parent)["relations"] == []
    assert api.get_entity(child)["error"] == "not_confirmed"
    assert api.get_evidence(entity_id=child)["available"] is False
    assert api.search_entities("Tansy")["count"] == 0

    store.confirm(proposal)
    relations = api.get_relations(parent)["relations"]
    assert len(relations) == 1
    assert relations[0]["type"] == "parent_of"
    assert relations[0]["other_name"] == "Tansy Marlow"
    evidence = api.get_evidence(relation_id=relations[0]["id"])
    assert evidence["available"] is True
    assert "daughter" in evidence["evidence"][0]["snippet"]


def test_example_extract_keeps_employer_and_merge_pending(tmp_path: Path):
    store = load_example_store(tmp_path / "raw.db", confirm_demo=False)
    api = GraphAPI(store)
    kinds = {(item["kind"], item["payload"].get("type") or item["payload"].get("key")) for item in store.list_proposals()}
    assert ("relation", "works_at") in kinds
    assert ("merge", None) in kinds
    assert api.search_entities("Brass Lantern", kind="organization")["count"] == 0
    assert api.get_brief("Tansy Marlow")["error"] == "not_found"
    assert api.search_entities("Tansy Marlow")["count"] == 0
    people = {item["name"] for item in api.search_entities("", kind="person", limit=20)["entities"]}
    assert "Tansy M." in people
    assert "Tansy Marlow" not in people


def test_confirming_the_demo_does_not_confirm_the_employer_or_the_merge(tmp_path: Path):
    store = load_example_store(tmp_path / "demo.db", confirm_demo=True)
    api = GraphAPI(store)
    brief = api.get_brief("Tansy Marlow")
    assert {item["value"] for item in brief["interests"]} >= {
        "tin whistles",
        "river stones",
        "illustrated star maps",
    }
    assert all(item["type"] != "works_at" for item in api.get_relations(
        api.get_brief("Nia Marlow")["entity"]["id"]
    )["relations"])
    matches = api.search_entities("Tansy", kind="person")["entities"]
    assert {item["name"] for item in matches} == {"Tansy Marlow", "Tansy M."}
    assert "Tansy M." not in brief["entity"]["aliases"]
    pending = store.list_proposals("pending")
    pending_kinds = {item["kind"] for item in pending}
    assert "merge" in pending_kinds
    assert any(item["payload"].get("type") == "works_at" for item in pending)


def test_confirming_merge_collapses_the_nickname(tmp_path: Path):
    store = load_example_store(tmp_path / "merge.db", confirm_demo=True)
    merge = next(item for item in store.list_proposals("pending") if item["kind"] == "merge")
    store.confirm(merge["id"])
    api = GraphAPI(store)
    matches = api.search_entities("Tansy", kind="person")["entities"]
    assert [item["name"] for item in matches] == ["Tansy Marlow"]
    brief = api.get_brief("Tansy Marlow")
    assert "Tansy M." in brief["entity"]["aliases"]
    assert any(item["value"] == "wxid_tansy_m_example" for item in brief["entity"]["identifiers"])


def test_reject_keeps_a_fact_out_and_reopen_brings_it_back(tmp_path: Path):
    store = load_example_store(tmp_path / "reject.db", confirm_demo=False)
    works = next(item for item in store.list_proposals() if item["payload"].get("type") == "works_at")
    store.reject(works["id"])
    assert store.list_proposals("pending", "relation") == [
        item for item in store.list_proposals("pending") if item["kind"] == "relation"
    ]
    assert all(item["id"] != works["id"] for item in store.list_proposals("pending"))
    store.reopen(works["id"])
    assert any(item["id"] == works["id"] for item in store.list_proposals("pending"))


def test_chinese_family_and_school_stay_pending(tmp_path: Path):
    store = Store(tmp_path / "zh.db")
    record = Record(
        source="wechat",
        locator="wechat:wxid_example_cloud/msg-1",
        text="蒲公英是我女儿。蒲公英喜欢纸飞机。蒲公英就读于云码头小学。",
        participants=[Participant(name="云雀", username="wxid_lark_example")],
        speaker_name="云雀",
        speaker_username="wxid_lark_example",
    )
    ingest_corpus(store, [record])
    api = GraphAPI(store)
    assert api.search_entities("蒲公英")["count"] == 0
    assert api.search_entities("云码头")["count"] == 0
    kinds = {item["kind"] for item in store.list_proposals()}
    assert "relation" in kinds
    assert "attribute" in kinds
    for proposal in list(store.list_proposals()):
        if proposal["kind"] == "relation" and proposal["payload"]["type"] in {"parent_of", "attends"}:
            store.confirm(proposal["id"])
        if proposal["kind"] == "attribute" and proposal["payload"]["value"] == "纸飞机":
            store.confirm(proposal["id"])
    brief = api.get_brief("蒲公英")
    assert brief["entity"]["name"] == "蒲公英"
    assert brief["interests"][0]["value"] == "纸飞机"
    assert any(item["other_name"] == "云码头小学" for item in brief["organizations"])
    evidence = api.get_evidence(entity_id=brief["entity"]["id"])
    assert evidence["available"] is True
    assert any("纸飞机" in item["snippet"] for item in evidence["evidence"])


def test_second_extract_does_not_duplicate_proposals(tmp_path: Path):
    from personal_ontology.example import fixture_records

    store = Store(tmp_path / "twice.db")
    ingest_corpus(store, fixture_records())
    first = len(store.list_proposals("pending"))
    ingest_corpus(store, fixture_records())
    assert len(store.list_proposals("pending")) == first
