from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from compliance_rag import audit, facts
from compliance_rag.access import AccessPolicy, AccessSettings
from compliance_rag.api import create_app
from compliance_rag.authorization import ReaderGrant, ReadIdentity
from compliance_rag.conditions import WriteCondition, WriteRejected
from compliance_rag.facts_demo import TEXT, CONFIG, SCOPE, card_input
from compliance_rag.generation import RagService
from compliance_rag.knowledge import KnowledgeStore
from compliance_rag.models import IngestConfig

NAME = "synthetic.md"
ITEM = {"subject":"restore-drill","property":"interval"}
READER = ReadIdentity("synthetic-reader","a"*64)


@pytest.fixture
def store(tmp_path):
    store = KnowledgeStore(tmp_path/"facts.sqlite3")
    store.ingest(TEXT,NAME,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
    return store


def draft(store):
    return facts.CardInput(**card_input(store,NAME,**ITEM,quote="隔离恢复演练每21天执行一次。",value="21天"))


def condition(store):
    return WriteCondition.match(facts.read(store,NAME)["fact_set_etag"])


def review(store,cards=None,tag=None):
    return facts.replace(store,NAME,[draft(store)] if cards is None else cards,condition=tag or condition(store))


def answer(store,items=None,scope=None,identity=None):
    return facts.answer(store,facts.AnswerRequest(scope=scope or SCOPE,items=items or [ITEM]),identity=identity)


def grant(store,readers=(ReaderGrant(READER.principal_id,READER.credential_sha256),)):
    store.replace_access(NAME,list(readers),condition=WriteCondition.match(store.source_access(NAME)["access_etag"]))


def state(store):
    with store.connect() as db:
        return {t:[tuple(r) for r in db.execute(f"SELECT * FROM {t} ORDER BY 1")] for t in (
            "sources","source_grants","source_fact_sets","settings","maintenance_events")}


def test_exact_values_and_source_spans_survive_restart(store):
    result = review(store)
    assert result["status"] == "updated"
    item = answer(KnowledgeStore(store.path))["answers"][0]
    assert item["value"] == "21天"
    for citation in item["citations"]:
        assert TEXT[citation["start_char"]:citation["end_char"]] == citation["quote"]
        assert TEXT[citation["value_start_char"]:citation["value_end_char"]] == citation["value"]
        assert citation["scope"] == SCOPE and "actor_id" not in citation


def test_card_review_is_not_itself_source_read_authorization(store):
    review(store)
    assert answer(store,identity=READER)["reason"] == "fact_not_available"
    grant(store)
    assert answer(store,identity=READER)["status"] == "supported"
    rotated = ReadIdentity(READER.principal_id,"b"*64)
    assert answer(store,identity=rotated)["answers"] == []


def test_partial_requested_fields_fail_closed_without_partial_values(store):
    review(store)
    result = answer(store,items=[ITEM,{"subject":"restore-drill","property":"undeclared-property"}])
    assert result["reason"] == "fact_not_available" and result["answers"] == []


@pytest.mark.parametrize("changes", [{"edition":"v9"},{"security_level":"第二级"},
    {"security_class":"安全物理环境"},{"standard_code":"OTHER"}])
def test_scope_is_mandatory_even_for_an_exact_slot(store,changes):
    review(store)
    assert answer(store,scope={**SCOPE,**changes})["answers"] == []


def test_conflicts_use_only_authorized_sets(store):
    review(store); grant(store)
    other = "conflict.md"
    store.ingest(TEXT.replace("21天","37天"),other,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
    card = facts.CardInput(**card_input(store,other,**ITEM,quote="隔离恢复演练每37天执行一次。",value="37天"))
    facts.replace(store,other,[card],condition=WriteCondition.match(facts.read(store,other)["fact_set_etag"]))
    assert answer(store,identity=READER)["answers"][0]["value"] == "21天"
    store.replace_access(other,[ReaderGrant(READER.principal_id,READER.credential_sha256)],
        condition=WriteCondition.match(store.source_access(other)["access_etag"]))
    result = answer(store,identity=READER)
    assert result["reason"] == "fact_conflict" and result["answers"] == []


def test_card_and_source_etags_have_separate_cas_and_noop_semantics(store):
    old_source = store.source(NAME)["source_etag"]
    old_access = store.source_access(NAME)["access_etag"]
    tag = condition(store)
    review(store,tag=tag)
    assert store.source(NAME)["source_etag"] == old_source and store.source_access(NAME)["access_etag"] == old_access
    baseline = state(store)
    assert review(store)["status"] == "unchanged" and state(store) == baseline
    with pytest.raises(WriteRejected):
        review(store,[],tag)
    with pytest.raises(WriteRejected):
        review(store,[],WriteCondition.match(old_source))
    review(store,[])
    assert answer(store)["answers"] == []
    with pytest.raises(WriteRejected):
        review(store,tag=tag)  # Empty -> marked -> empty ABA is not the initial empty tag.


def test_source_replacement_and_delete_recreate_clear_cards(store):
    review(store); grant(store)
    stale = condition(store)
    result = store.ingest(TEXT.replace("21天","22天"),NAME,IngestConfig.model_validate(CONFIG),
        condition=WriteCondition.match(store.source(NAME)["source_etag"]))
    assert result["facts_cleared"] == 1 and facts.read(store,NAME)["cards"] == []
    with pytest.raises(WriteRejected):
        review(store,[],stale)
    store.delete(NAME,condition=WriteCondition.match(store.source(NAME)["source_etag"]))
    store.ingest(TEXT,NAME,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
    assert answer(store)["answers"] == []
    with pytest.raises(WriteRejected):
        review(store,[],stale)


@pytest.mark.parametrize("stage",["before-event","after-event"])
def test_fact_changes_and_audit_are_one_transaction(store,monkeypatch,stage):
    before = state(store)
    original = audit.append
    def fail(db,**kwargs):
        if stage == "after-event": original(db,**kwargs)
        raise sqlite3.OperationalError("synthetic event error")
    with monkeypatch.context() as context:
        context.setattr(audit,"append",fail)
        with pytest.raises(sqlite3.Error): review(store)
    assert state(store) == before


def test_review_obeys_existing_audit_capacity(store,monkeypatch):
    before = state(store)
    monkeypatch.setattr(audit,"MAX_EVENTS",1)
    with pytest.raises(audit.AuditCapacityError): review(store)
    assert state(store) == before


def test_same_old_fact_etag_has_one_concurrent_winner(store):
    tag = condition(store)
    card = draft(store)
    def change(_):
        try: return review(store,[card],tag)["status"]
        except WriteRejected: return "conflict"
    with ThreadPoolExecutor(4) as pool: results=list(pool.map(change,range(8)))
    assert results.count("updated") == 1 and results.count("conflict") == 7
    assert len([e for e in store.audit_page()["events"] if e["action"] == "source_facts_replaced"]) == 1


@pytest.mark.parametrize("change",["revoke","unmark"])
def test_revocation_or_unmark_at_publication_discards_all_values(store,monkeypatch,change):
    review(store); grant(store)
    original = store.publication_valid
    def revoke(result,identity):
        if change == "revoke": grant(store,())
        else: review(store,[])
        return original(result,identity)
    monkeypatch.setattr(store,"publication_valid",revoke)
    result=answer(store,identity=READER)
    assert result["reason"] == "knowledge_changed" and result["answers"] == []


def test_unauthorized_sets_are_not_decoded_before_filtering(store):
    review(store); grant(store)
    store.ingest(TEXT,"hidden.md",IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
    with store.connect() as db:
        # Read-path probe: malformed hidden JSON would throw if decoding preceded SQL ACL.
        db.execute("INSERT INTO source_fact_sets VALUES (?,?,?,?,?)",("hidden.md",0,"NOT_JSON","local",None))
    assert answer(store,identity=READER)["answers"][0]["value"] == "21天"


@pytest.mark.parametrize("changes", [{"start_char":True},{"end_char":-1},{"value_end_char":1048577},
    {"value_start_char":0},{"subject":"UNSAFE SPACE"},{"value":"FORGED"},{"chunk_id":"bad"}])
def test_strict_card_schema(store,changes):
    with pytest.raises(ValidationError): facts.CardInput.model_validate({**draft(store).model_dump(),**changes})


@pytest.mark.parametrize("mutation", ["unknown-chunk","outside-chunk","blank-value","duplicate","too-many"])
def test_bad_reviews_leave_current_state_untouched(store,mutation):
    before=state(store); card=draft(store); cards=[card]
    if mutation == "unknown-chunk": cards=[card.model_copy(update={"chunk_id":"f"*64})]
    elif mutation == "outside-chunk": cards=[facts.CardInput(**{**card.model_dump(),"start_char":0})]
    elif mutation == "blank-value":
        pos=TEXT.index("\n",card.end_char)
        cards=[facts.CardInput(**{**card.model_dump(),"end_char":pos+1,"value_start_char":pos,"value_end_char":pos+1})]
    elif mutation == "duplicate": cards=[card,card]
    else: cards=[card]*21
    with pytest.raises(ValueError): review(store,cards)
    assert state(store) == before


def test_independent_schema4_migration_preserves_rows_and_adds_no_review_history(tmp_path):
    from test_audit import schema_three
    path=tmp_path/"legacy.sqlite3"; schema_three(path)
    with sqlite3.connect(path) as db:
        # Explicit historical schema4 DDL, not current schema relabeled as legacy.
        db.execute("CREATE TABLE maintenance_events(seq INTEGER PRIMARY KEY AUTOINCREMENT,revision INTEGER NOT NULL UNIQUE,at_utc TEXT NOT NULL,actor_kind TEXT NOT NULL,actor_id TEXT,action TEXT NOT NULL,source TEXT NOT NULL,before_state TEXT,after_state TEXT)")
        db.execute("INSERT INTO settings VALUES ('audit_start_revision','9')")
        db.execute("UPDATE settings SET value='4' WHERE key='schema'")
        prior={t:list(db.execute(f"SELECT * FROM {t}")) for t in ("sources","chunks","source_grants","maintenance_events")}
    store=KnowledgeStore(path)
    with store.connect() as db:
        for t,rows in prior.items(): assert [tuple(r) for r in db.execute(f"SELECT * FROM {t}")] == rows
        assert db.execute("SELECT count(*) FROM source_fact_sets").fetchone()[0] == 0
    assert store.revision() == 9 and store.audit_page()["events"] == []


def test_migration_ddl_failure_rolls_back_new_table_and_schema(tmp_path,monkeypatch):
    from test_audit import schema_three
    path=tmp_path/"legacy.sqlite3"; schema_three(path)
    original=facts.migrate
    def fail(db): original(db); raise RuntimeError("synthetic migration fault")
    with monkeypatch.context() as context:
        context.setattr(facts,"migrate",fail)
        with pytest.raises(RuntimeError): KnowledgeStore(path)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT value FROM settings WHERE key='schema'").fetchone()[0] == "3"
        assert db.execute("SELECT name FROM sqlite_master WHERE name='source_fact_sets'").fetchone() is None
        assert db.execute("SELECT name FROM sqlite_master WHERE name='maintenance_events'").fetchone() is None


@pytest.fixture
def client(store):
    tokens={role:"synthetic_facts_"+role+"_"+"q"*43 for role in ("reader","analyst","maintainer")}
    policy=AccessPolicy(AccessSettings(principals=[{"id":"synthetic-"+r,"role":r,
        "token_sha256":hashlib.sha256(t.encode()).hexdigest()} for r,t in tokens.items()]))
    app=create_app(policy); app.state.rag_service=RagService(store)
    with TestClient(app) as client:
        client.synthetic_headers={r:{"Authorization":"Bearer "+t} for r,t in tokens.items()}
        yield client


@pytest.mark.parametrize("role,expected",[(None,401),("reader",403),("analyst",403),("maintainer",200)])
def test_only_maintainers_read_card_review_context(client,role,expected):
    response=client.post("/v1/facts/source",json={"source_name":NAME},headers=client.synthetic_headers.get(role,{}))
    assert response.status_code == expected and response.headers["cache-control"] == "no-store"


def test_actual_api_review_actor_and_answer_privacy(client,store):
    headers=client.synthetic_headers["maintainer"]
    tag=client.post("/v1/facts/source",json={"source_name":NAME},headers=headers).headers["etag"]
    response=client.post("/v1/facts/review",json={"source_name":NAME,"cards":[draft(store).model_dump()]},headers={**headers,"If-Match":tag})
    assert response.status_code == 200 and response.json()["actor_id"] == "synthetic-maintainer"
    grant(store,(ReaderGrant("synthetic-reader",hashlib.sha256(("synthetic_facts_reader_"+"q"*43).encode()).hexdigest()),))
    response=client.post("/v1/facts/answer",json={"scope":SCOPE,"items":[ITEM]},headers=client.synthetic_headers["reader"])
    assert response.status_code == 200 and response.json()["status"] == "supported"
    assert "synthetic-maintainer" not in response.text
    assert "21天" not in json.dumps(store.audit_page()["events"],ensure_ascii=False)


def test_api_precondition_and_forged_values_fail_closed(client,store):
    headers=client.synthetic_headers["maintainer"]
    payload={"source_name":NAME,"cards":[draft(store).model_dump()]}
    assert client.post("/v1/facts/review",json=payload,headers=headers).status_code == 428
    response=client.post("/v1/facts/review",json={**payload,"actor_id":"FORGED_PRIVATE"},headers=headers)
    assert response.status_code == 422 and "FORGED_PRIVATE" not in response.text
    assert client.post("/v1/facts/answer",json={"scope":SCOPE,"items":[ITEM],"question":"NO_FREE_TEXT"},headers=headers).status_code == 422


def test_api_unlisted_query_is_refused_and_extra_items_are_bounded(client):
    headers=client.synthetic_headers["reader"]
    payload={"scope":SCOPE,"items":[ITEM]}
    assert client.post("/v1/facts/answer",json=payload,headers=headers).json()["answers"] == []
    assert client.post("/v1/facts/answer",json={**payload,"items":[ITEM]*6},headers=headers).status_code == 422


def test_public_demo_matches_record():
    from compliance_rag.facts_demo import demonstrate
    expected=json.loads(Path("examples/evaluation/structured-facts.json").read_text(encoding="utf-8"))
    assert demonstrate() == expected
