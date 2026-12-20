from contextlib import closing
import json
from pathlib import Path
import sqlite3

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from access_support import HEADERS, make_policy
from compliance_rag import audit, facts, recovery
from compliance_rag.api import create_app
from compliance_rag.authorization import ReadIdentity, ReaderGrant
from compliance_rag.conditions import WriteCondition, WriteRejected
from compliance_rag.fact_context_demo import ACTIVATE, CONFIG, OFFLINE, PLANNED, RETAIN, SCOPE, TEXT, activation_card, demonstrate
from compliance_rag.facts_demo import card_input
from compliance_rag.generation import RagService
from compliance_rag.knowledge import KnowledgeStore
from compliance_rag.models import IngestConfig

NAME = "greenhouse.md"
READER = ReadIdentity("synthetic-context-reader","a"*64)
QUERY = {**ACTIVATE,"condition_key":PLANNED[0],"comparison":"fixed-duration"}


@pytest.fixture
def store(tmp_path):
    return KnowledgeStore(tmp_path/"facts.sqlite3")


def mark(store,name,cards):
    request = facts.ReviewRequest(source_name=name,cards=cards)
    return facts.replace(store,name,request.cards,condition=WriteCondition.match(facts.read(store,name)["fact_set_etag"]))


def grant(store,name,enabled=True):
    return store.replace_access(name,[ReaderGrant(READER.principal_id,READER.credential_sha256)] if enabled else [],
        condition=WriteCondition.match(store.source_access(name)["access_etag"]))


def add(store,name=NAME,clause=PLANNED,*,marked=True,visible=True):
    text = TEXT.replace(PLANNED[1],clause[1]).replace(PLANNED[2],clause[2])
    store.ingest(text,name,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
    card = activation_card(store,name,*clause,mark=marked)
    mark(store,name,[card])
    if visible:
        grant(store,name)
    return card


def ask(store,*items,scope=SCOPE):
    return facts.answer(store,facts.AnswerRequest(scope=scope,items=list(items) or [QUERY]),identity=READER)


def assert_refused(result,reason):
    assert (result["status"],result["reason"],result["answers"]) == ("refused",reason,[])


def test_condition_and_value_source_intervals_survive_persistence(store):
    add(store)
    restarted = KnowledgeStore(store.path)
    result = ask(restarted)
    assert result["status"] == "supported"
    answer = result["answers"][0]
    card = answer["citations"][0]
    mark_span = card["condition"]
    source = restarted.source(NAME)["normalized_text"]
    assert answer["condition_key"] == mark_span["key"] == PLANNED[0]
    assert source[mark_span["start_char"]:mark_span["end_char"]] == mark_span["text"] == PLANNED[1]
    assert source[card["value_start_char"]:card["value_end_char"]] == answer["value"] == PLANNED[2]
    assert source[card["start_char"]:card["end_char"]] == card["quote"]
    assert answer["normalized_value"]["numerator"] == "259200"
    assert PLANNED[1] not in json.dumps(store.audit_page()["events"],ensure_ascii=False)


def test_unmarked_legacy_values_are_not_explicit_condition_fallback(store):
    add(store,marked=False)
    answer = ask(store,ACTIVATE)["answers"][0]
    assert set(answer) == {"subject","property","value","citations"}
    assert_refused(ask(store), "fact_not_available")
    add(store,"conditional.md",visible=False)
    assert ask(store,ACTIVATE)["status"] == "supported"
    assert_refused(ask(store), "fact_not_available")
    grant(store,"conditional.md")
    assert_refused(ask(store,ACTIVATE), "fact_condition_required")
    assert [c["source"] for c in ask(store)["answers"][0]["citations"]] == ["conditional.md"]


def test_condition_selection_precedes_comparison_and_never_guesses_scope(store):
    add(store)
    add(store,"other.md",(OFFLINE[0],OFFLINE[1],"1月"))
    assert ask(store)["answers"][0]["value"] == PLANNED[2]
    assert_refused(ask(store,{**QUERY,"condition_key":OFFLINE[0]}),"fact_value_not_comparable")
    assert_refused(ask(store,scope={**SCOPE,"edition":"draft-v2"}),"fact_not_available")
    assert_refused(ask(store,{**QUERY,"condition_key":"unspecified-mode"}),"fact_not_available")


def test_same_key_same_literal_qualifier_still_compares_values(store):
    add(store)
    add(store,"equivalent.md",(PLANNED[0],PLANNED[1],"3天"))
    assert_refused(ask(store,{**QUERY,"comparison":"literal"}),"fact_conflict")
    assert {c["value"] for c in ask(store)["answers"][0]["citations"]} == {"3天","72小时"}
    add(store,"different.md",(PLANNED[0],PLANNED[1],"4天"))
    assert_refused(ask(store),"fact_conflict")


def test_authorization_and_all_six_qualifiers_checked_before_truncating_citations(store):
    for i in range(5):
        add(store,f"good-{i}.md")
    add(store,"z-hidden.md",(PLANNED[0],"当不处于计划演练模式时",PLANNED[2]),visible=False)
    assert len(ask(store)["answers"][0]["citations"]) == 5
    grant(store,"z-hidden.md")
    assert_refused(ask(store),"fact_condition_conflict")


def test_second_field_condition_refusal_clears_first_field(store):
    card = add(store)
    retain = card_input(store,NAME,**RETAIN,quote="温室恢复检查记录保留28天。",value="28天")
    mark(store,NAME,[retain,card])
    assert ask(store,RETAIN)["answers"][0]["value"] == "28天"
    assert_refused(ask(store,RETAIN,ACTIVATE),"fact_condition_required")
    assert_refused(ask(store,RETAIN,{**QUERY,"condition_key":"unknown-mode"}),"fact_not_available")


@pytest.mark.parametrize("case",["out-of-quote","empty","overlaps-value","forged-text","bad-key","bool-offset"])
def test_bad_condition_inputs_do_not_fall_back_to_legacy(store,case):
    card = add(store)
    before = facts.read(store,NAME)
    condition = card["condition"]
    if case == "out-of-quote": condition["start_char"] = card["start_char"]-1
    elif case == "empty": condition["end_char"] = condition["start_char"]
    elif case == "overlaps-value": condition["end_char"] = card["value_end_char"]
    elif case == "forged-text": condition["text"] = "untrusted text"
    elif case == "bad-key": condition["key"] = "UPPER"
    elif case == "bool-offset": condition["start_char"] = True
    with pytest.raises(ValidationError):
        mark(store,NAME,[card])
    assert facts.read(store,NAME) == before


def test_review_rejects_padded_condition_with_no_history_change(store):
    padded = (PLANNED[0],PLANNED[1]+" ",PLANNED[2])
    name = NAME
    store.ingest(TEXT.replace(PLANNED[1],padded[1]),name,IngestConfig.model_validate(CONFIG),
        condition=WriteCondition.create())
    before = store.revision()
    with pytest.raises(ValueError,match="condition span"):
        mark(store,name,[activation_card(store,name,*padded)])
    assert facts.read(store,name)["cards"] == [] and store.revision() == before


def test_condition_changes_are_audited_and_cas_bound_and_source_replace_clears(store):
    card = add(store)
    old = facts.read(store,NAME)
    old_events = store.audit_page()["events"]
    assert mark(store,NAME,[card])["status"] == "unchanged"
    assert store.audit_page()["events"] == old_events
    card["condition"]["key"] = "renamed-mode"
    updated = mark(store,NAME,[card])
    assert updated["fact_set_etag"] != old["fact_set_etag"] and updated["cards"][0]["card_id"] != old["cards"][0]["card_id"]
    assert store.audit_page()["events"][-1]["action"] == "source_facts_replaced"
    with pytest.raises(WriteRejected):
        facts.replace(store,NAME,[],condition=WriteCondition.match(old["fact_set_etag"]))
    source = store.source(NAME)
    store.ingest(TEXT.replace("28天","29天"),NAME,IngestConfig.model_validate(CONFIG),
        condition=WriteCondition.match(source["source_etag"]))
    grant(store,NAME)
    assert_refused(ask(store,{**QUERY,"condition_key":"renamed-mode"}),"fact_not_available")


def test_revocation_during_final_publication_check_discards_condition_and_value(store,monkeypatch):
    add(store)
    original = store.publication_valid
    def revoke(result, identity):
        grant(store,NAME,False)
        return original(result,identity)
    monkeypatch.setattr(store,"publication_valid",revoke)
    assert_refused(ask(store),"knowledge_changed")


def test_http_rejects_forged_qualifier_and_invalid_key_without_echo(store):
    card = add(store)
    app = create_app(make_policy())
    app.state.rag_service = RagService(store)
    with TestClient(app) as client:
        before = store.revision()
        tag = client.post("/v1/facts/source",json={"source_name":NAME},headers=HEADERS).headers["etag"]
        response = client.post("/v1/facts/review",json={"source_name":NAME,
            "cards":[{**card,"condition":{**card["condition"],"text":"PRIVATE_QUALIFIER"}}]},
            headers={**HEADERS,"If-Match":tag})
        assert response.status_code == 422 and "PRIVATE_QUALIFIER" not in response.text
        response = client.post("/v1/facts/answer",json={"scope":SCOPE,"items":[{**QUERY,"condition_key":True}]},headers=HEADERS)
        assert response.status_code == 422 and response.headers["cache-control"] == "no-store"
        assert store.revision() == before


def test_schema5_bundle_and_upgrade_preserve_legacy_rows_and_history(tmp_path):
    from test_audit import NAME as OLD_NAME, schema_three
    path = tmp_path/"legacy.sqlite3"
    schema_three(path)
    with closing(sqlite3.connect(path)) as db, db:
        audit.migrate(db)
        facts.migrate(db)  # Actual historical schema5 table, with an unclassified card.
        db.execute("INSERT INTO source_fact_sets VALUES (?,?,?,?,?)",(OLD_NAME,9,json.dumps([
            {**ACTIVATE,"scope":SCOPE,"value":"72小时","source":OLD_NAME,"card_id":"historical"}
        ]),"local",None))
        tables = ("sources","chunks","source_grants","source_fact_sets","maintenance_events")
        prior = {table:list(db.execute(f"SELECT * FROM {table}")) for table in tables}
    bundle = tmp_path/"backup"
    assert recovery.backup(path,bundle).snapshot.schema_version == "5"
    assert recovery.verify(bundle).snapshot.schema_version == "5"
    upgraded = KnowledgeStore(path)
    assert upgraded.revision() == 9
    with upgraded.connect() as db:
        assert dict(db.execute("SELECT key,value FROM settings"))["schema"] == "6"
        for table,rows in prior.items():
            assert [tuple(row) for row in db.execute(f"SELECT * FROM {table}")] == rows
    assert facts.answer(upgraded,facts.AnswerRequest(scope=SCOPE,items=[ACTIVATE]))["status"] == "supported"
    assert_refused(facts.answer(upgraded,facts.AnswerRequest(scope=SCOPE,items=[QUERY])),"fact_not_available")
    recovery.restore(bundle,tmp_path/"restored")
    restored = KnowledgeStore(tmp_path/"restored"/"knowledge.sqlite3")
    assert facts.read(restored,OLD_NAME)["cards"] == []
    assert restored.audit_page()["events"][-1]["action"] == "store_recovered"


def test_schema6_recovery_never_republishes_condition_approval(store,tmp_path):
    add(store)
    assert recovery.backup(store.path,tmp_path/"bundle").snapshot.schema_version == "6"
    recovery.restore(tmp_path/"bundle",tmp_path/"restored")
    restored = KnowledgeStore(tmp_path/"restored"/"knowledge.sqlite3")
    grant(restored,NAME)
    assert_refused(ask(restored),"fact_not_available")


def test_synthetic_demo_matches_record():
    assert demonstrate() == json.loads(Path("examples/evaluation/fact-context.json").read_text(encoding="utf-8"))
