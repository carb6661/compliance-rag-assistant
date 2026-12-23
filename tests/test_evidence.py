import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from compliance_rag import evidence, facts, recovery
from compliance_rag.access import AccessPolicy, AccessSettings
from compliance_rag.api import create_app
from compliance_rag.authorization import ReadIdentity, ReaderGrant
from compliance_rag.conditions import WriteCondition
from compliance_rag.evidence_demo import CONFIG, ITEM, SCOPE, TEXT, demonstrate, locator
from compliance_rag.facts_demo import card_input
from compliance_rag.generation import AskRequest, RagService
from compliance_rag.knowledge import KnowledgeStore
from compliance_rag.models import IngestConfig

NAME = "visible.md"
TOKENS = {role:"synthetic_evidence_"+role+"_"+"x"*43 for role in ("reader","analyst","maintainer")}
IDENTITY = ReadIdentity("reader",hashlib.sha256(TOKENS["reader"].encode()).hexdigest())


@pytest.fixture
def store(tmp_path):
    store = KnowledgeStore(tmp_path/"knowledge.sqlite3")
    for name in (NAME,"hidden.md"):
        store.ingest(TEXT,name,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
    grant(store,NAME)
    return store


def grant(store,name,enabled=True):
    store.replace_access(name,[ReaderGrant(IDENTITY.principal_id,IDENTITY.credential_sha256)] if enabled else [],
        condition=WriteCondition.match(store.source_access(name)["access_etag"]))


def reference(store,name=NAME,text="回放记录保留46天。"):
    draft = card_input(store,name,**ITEM,quote=text,value="46天")
    source = store.source(name)
    return {"source_name":name,"chunk_id":draft["chunk_id"],"source_etag":source["source_etag"],
            "source_sha256":source["source_sha256"],"scope":SCOPE,
            "start_char":draft["start_char"],"end_char":draft["end_char"]}


def replay(store,body,identity=IDENTITY):
    return evidence.replay(store,evidence.EvidenceRequest(**body),identity=identity)


@pytest.fixture
def client(store):
    entries = [{"id":role,"role":role,"token_sha256":hashlib.sha256(token.encode()).hexdigest()}
               for role,token in TOKENS.items()]
    app = create_app(AccessPolicy(AccessSettings(principals=entries)))
    app.state.rag_service = RagService(store)
    with TestClient(app) as client:
        yield client


def headers(role="reader"):
    return {"Authorization":"Bearer "+TOKENS[role]}


def test_original_selection_context_lines_and_highlight_are_replayed(store):
    body = reference(store)
    result = replay(store,body)
    original = store.source(NAME)["normalized_text"]
    assert result["source_sha256"] == body["source_sha256"]
    assert result["selection"]["text"] == "回放记录保留46天。"
    for interval in (result["selection"],result["context"]):
        start,end = interval["start_char"],interval["end_char"]
        assert original[start:end] == interval["text"]
        assert interval["start_line"] == original[:start].count("\n")+1
        assert interval["end_line"] == original[:end-1].count("\n")+1
    context = result["context"]["text"]
    highlight = result["selection_in_context"]
    assert context[highlight["start_char"]:highlight["end_char"]] == result["selection"]["text"]
    assert "仅针对隔离演练" in context and "日常交接不适用该期限" in context
    assert "NETWORK-SECTION-BOUNDARY" not in context and "二级封存" not in context
    assert len(context) <= 3000


def test_zero_context_and_max_context_are_bounded_by_chunk(store):
    body = reference(store)
    assert replay(store,{**body,"context_chars":0})["selection"] == replay(store,{**body,"context_chars":0})["context"]
    result = replay(store,{**body,"context_chars":500})
    assert result["context"]["start_char"] >= result["metadata"]["起始字符"]
    assert result["context"]["end_char"] <= result["metadata"]["结束字符"]


def test_normal_ask_citations_work_through_the_same_replay_entry(store):
    answer = RagService(store).ask(AskRequest(question="回放记录保留多久？",scope=SCOPE),identity=IDENTITY)
    assert answer["citations"]
    for citation in answer["citations"]:
        result = replay(store,locator(citation,SCOPE))
        assert result["selection"]["text"] == citation["quote"]
        assert result["selection"]["start_line"] == citation["start_line"]


def test_bom_crlf_and_astral_unicode_use_normalized_character_offsets(store):
    text = TEXT.replace("仅针对隔离演练","仅针对🧪隔离演练")
    store.ingest("\ufeff"+text.replace("\n","\r\n"),"unicode.md",IngestConfig.model_validate(CONFIG),
        condition=WriteCondition.create())
    grant(store,"unicode.md")
    body = reference(store,"unicode.md")
    result = replay(store,body)
    assert "🧪" in result["context"]["text"]
    assert text[body["start_char"]:body["end_char"]] == result["selection"]["text"]
    assert "\r" not in result["context"]["text"] and "\ufeff" not in result["context"]["text"]


def test_second_occurrence_uses_supplied_coordinates(store):
    quote = "回放记录保留46天。"
    text = TEXT.replace(quote,quote+"再次核对，"+quote)
    store.ingest(text,"repeated.md",IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
    grant(store,"repeated.md")
    body = reference(store,"repeated.md")
    second = text.index(quote,body["start_char"]+1)
    body.update(start_char=second,end_char=second+len(quote))
    result = replay(store,body)
    assert result["selection"]["start_char"] == second
    assert result["selection"]["text"] == quote


@pytest.mark.parametrize("change",[
    {"source_name":"hidden.md"},{"chunk_id":"f"*64},{"source_sha256":"0"*64},
    {"source_etag":'"'+"0"*64+'"'},{"scope":{**SCOPE,"edition":"draft-v2"}},
    {"scope":{**SCOPE,"security_level":"第二级"}},
    {"scope":{**SCOPE,"security_class":"安全通信网络"}},
    {"start_char":0,"end_char":15}
],ids=["source","chunk","hash","version","edition","level","class","outside-chunk"])
def test_unavailable_references_do_not_return_any_content(store,change):
    with pytest.raises(evidence.EvidenceUnavailable):
        replay(store,{**reference(store),**change})


def test_hidden_source_is_filtered_before_metadata_decode(store):
    body = reference(store,"hidden.md")
    with store.connect() as db:
        db.execute("UPDATE chunks SET metadata='UNREADABLE_PRIVATE_METADATA' WHERE source='hidden.md'")
    with pytest.raises(evidence.EvidenceUnavailable):
        replay(store,body)


def test_credential_rotation_and_maintainer_and_local_semantics(store):
    body = reference(store)
    rotated = ReadIdentity(IDENTITY.principal_id,"b"*64)
    with pytest.raises(evidence.EvidenceUnavailable):
        replay(store,body,rotated)
    assert replay(store,reference(store,"hidden.md"),None)["source"] == "hidden.md"
    maintainer = ReadIdentity("maintainer","c"*64,True)
    assert replay(store,reference(store,"hidden.md"),maintainer)["source"] == "hidden.md"


def test_actual_content_change_and_delete_recreate_never_replay_old_tag(store):
    body = reference(store)
    config = IngestConfig.model_validate(CONFIG)
    store.ingest(TEXT.replace("46天","47天"),NAME,config,condition=WriteCondition.match(body["source_etag"]))
    grant(store,NAME)
    with pytest.raises(evidence.EvidenceUnavailable):
        replay(store,body)
    latest = store.source(NAME)["source_etag"]
    store.delete(NAME,condition=WriteCondition.match(latest))
    store.ingest(TEXT,NAME,config,condition=WriteCondition.create())
    grant(store,NAME)
    with pytest.raises(evidence.EvidenceUnavailable):
        replay(store,body)


def test_restore_identity_invalidates_old_reference_even_after_regrant(store,tmp_path):
    body = reference(store)
    recovery.backup(store.path,tmp_path/"bundle")
    recovery.restore(tmp_path/"bundle",tmp_path/"restored")
    restored = KnowledgeStore(tmp_path/"restored"/"knowledge.sqlite3")
    grant(restored,NAME)
    with pytest.raises(evidence.EvidenceUnavailable):
        replay(restored,body)


def test_reading_has_no_revision_trace_or_audit_writes(store):
    def rows():
        with store.connect() as db:
            return {table:[tuple(row) for row in db.execute(f"SELECT * FROM {table} ORDER BY 1")]
                    for table in ("settings","sources","source_grants","source_fact_sets","maintenance_events","traces")}
    before = rows()
    replay(store,reference(store))
    with pytest.raises(evidence.EvidenceUnavailable):
        replay(store,reference(store,"hidden.md"))
    assert rows() == before


def test_field_card_removal_does_not_claim_source_quote_was_deleted(store):
    body = reference(store)
    facts.replace(store,NAME,[],condition=WriteCondition.match(facts.read(store,NAME)["fact_set_etag"]))
    assert replay(store,body)["selection"]["text"] == "回放记录保留46天。"


def test_revoke_at_publication_check_returns_no_response_body(store,monkeypatch):
    original = store.publication_valid
    def revoked(check,identity):
        grant(store,NAME,False)
        return original(check,identity)
    monkeypatch.setattr(store,"publication_valid",revoked)
    with pytest.raises(evidence.EvidenceChanged):
        replay(store,reference(store))


@pytest.mark.parametrize("changes",[
    {"context_chars":True},{"context_chars":501},{"context_chars":-1},{"start_char":True},
    {"end_char":1},{"source_name":"../private.md"},{"source_etag":'W/"'+"a"*64+'"'},
    {"identity":"client-controlled"},{"scope":None}
])
def test_input_contract_rejects_bad_shapes_without_querying(store,changes):
    with pytest.raises(ValidationError):
        evidence.EvidenceRequest(**{**reference(store),**changes})


@pytest.mark.parametrize("role",["reader","analyst","maintainer"])
def test_route_is_available_to_all_query_roles_with_current_source_authorization(client,store,role):
    if role == "analyst":
        store.replace_access(NAME,[ReaderGrant(role,hashlib.sha256(TOKENS[role].encode()).hexdigest())],
            condition=WriteCondition.match(store.source_access(NAME)["access_etag"]))
    response = client.post("/v1/evidence",json=reference(store),headers=headers(role))
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"


def test_http_missing_auth_private_missing_and_stale_errors_are_content_free(client,store):
    body = reference(store)
    assert client.post("/v1/evidence",json=body).status_code == 401
    hidden = client.post("/v1/evidence",json=reference(store,"hidden.md"),headers=headers())
    wrong = client.post("/v1/evidence",json={**body,"source_sha256":"0"*64},headers=headers())
    assert hidden.status_code == wrong.status_code == 404
    assert hidden.json() == wrong.json() == {"error":"evidence_unavailable"}
    assert hidden.headers["cache-control"] == wrong.headers["cache-control"] == "no-store"
    invalid = client.post("/v1/evidence",json={**body,"source_name":"PRIVATE_USER_INPUT/../../secret"},headers=headers())
    assert invalid.status_code == 422 and "PRIVATE_USER_INPUT" not in invalid.text


def test_http_midflight_change_returns_static_conflict(client,store,monkeypatch):
    monkeypatch.setattr(store,"publication_valid",lambda check,identity:False)
    response = client.post("/v1/evidence",json=reference(store),headers=headers())
    assert response.status_code == 409 and response.json() == {"error":"knowledge_or_access_changed"}
    assert response.headers["cache-control"] == "no-store"


def test_public_demo_reproduces_the_fixed_report():
    report = json.loads(Path("examples/evaluation/evidence-replay.json").read_text(encoding="utf-8"))
    assert demonstrate() == report
