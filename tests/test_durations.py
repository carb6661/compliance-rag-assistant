from fractions import Fraction
import json
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from access_support import make_policy, HEADERS
from compliance_rag import facts
from compliance_rag.api import create_app
from compliance_rag.authorization import ReadIdentity, ReaderGrant
from compliance_rag.conditions import WriteCondition
from compliance_rag.durations import fixed_seconds, normalized
from compliance_rag.durations_demo import TEXT, CONFIG, SCOPE, WAIT, SAMPLE
from compliance_rag.facts_demo import card_input
from compliance_rag.generation import RagService
from compliance_rag.knowledge import KnowledgeStore
from compliance_rag.models import IngestConfig

READER=ReadIdentity("synthetic-quantity-reader","a"*64)


@pytest.mark.parametrize("text,numerator,denominator", [
    ("3天",259200,1),("72小时",259200,1),("1.5小时",5400,1),("90分钟",5400,1),
    ("0.1秒",1,10),("0.100001秒",100001,1000000),("0.000001秒",1,1000000),
    ("0周",0,1),("0003.000天",259200,1),("1周",604800,1),("0.5天",43200,1),
    ("1.001分钟",3003,50),("999999999.999999周",377999999999999622,625),
])
def test_exact_fixed_duration_grammar(text,numerator,denominator):
    assert fixed_seconds(text) == Fraction(numerator,denominator)
    result=normalized(fixed_seconds(text))
    assert result == {"schema":"fixed-duration-v1","unit":"second","numerator":str(numerator),"denominator":str(denominator)}
    assert isinstance(json.loads(json.dumps(result))["numerator"],str)


BAD = [None,True,3,0.1,"","3","至少3天","3天以内","1月","1年","1工作日","P3D","+3天","-3天",
       "1e3秒","1_000秒","１天","3 天","3天\n"," 3天","3天 ","3.0000001天","1000000000秒",
       ".5小时","NaN秒","inf秒","1/2小时","3day","9"*1000+"秒"]


@pytest.mark.parametrize("text",BAD,ids=[f"rejected-{i}" for i in range(len(BAD))])
def test_no_calendar_inequality_folding_or_number_extraction(text):
    with pytest.raises(ValueError,match="supported fixed duration"):
        fixed_seconds(text)


@pytest.fixture
def store(tmp_path):
    return KnowledgeStore(tmp_path/"quantity.sqlite3")


def add(store,name,wait,sample="90分钟",authorized=True):
    text=TEXT.replace("为72小时。",f"为{wait}。").replace("为90分钟。",f"为{sample}。")
    store.ingest(text,name,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
    cards=[facts.CardInput(**card_input(store,name,**WAIT,quote=f"回放验证等待窗口为{wait}。",value=wait)),
           facts.CardInput(**card_input(store,name,**SAMPLE,quote=f"日志采样观察时长为{sample}。",value=sample))]
    facts.replace(store,name,cards,condition=WriteCondition.match(facts.read(store,name)["fact_set_etag"]))
    if authorized:
        store.replace_access(name,[ReaderGrant(READER.principal_id,READER.credential_sha256)],
            condition=WriteCondition.match(store.source_access(name)["access_etag"]))


def ask(store,items=None,identity=READER):
    request=facts.AnswerRequest(scope=SCOPE,items=items or [{**WAIT,"comparison":"fixed-duration"}])
    return facts.answer(store,request,identity=identity)


def test_explicit_equivalence_preserves_raw_evidence_and_store_state(store):
    add(store,"alpha.md","72小时"); add(store,"beta.md","3天","1.5小时")
    before={name:facts.read(store,name) for name in ("alpha.md","beta.md")}
    revision=store.revision(); events=store.audit_page()["events"]
    assert ask(store,[WAIT])["reason"] == "fact_conflict"
    result=ask(store)
    assert result["status"] == "supported"
    entry=result["answers"][0]
    assert entry["normalized_value"]["numerator"] == "259200"
    assert {c["value"] for c in entry["citations"]} == {"72小时","3天"}
    for citation in entry["citations"]:
        original=store.source(citation["source"])["normalized_text"]
        assert original[citation["start_char"]:citation["end_char"]] == citation["quote"]
        assert original[citation["value_start_char"]:citation["value_end_char"]] == citation["value"]
    assert {name:facts.read(store,name) for name in before} == before
    assert store.revision() == revision and store.audit_page()["events"] == events


def test_literal_default_and_former_python_slot_input_are_unchanged(store):
    add(store,"alpha.md","72小时")
    result=ask(store,[facts.Slot(**WAIT)])
    assert set(result["answers"][0]) == {"subject","property","value","citations"}
    assert result["answers"][0]["value"] == "72小时"
    assert facts.CardInput.model_fields.keys() == {"subject","property","chunk_id","start_char","end_char","value_start_char","value_end_char"}


def test_hidden_unsupported_unit_does_not_influence_authorized_user(store):
    add(store,"alpha.md","72小时"); add(store,"hidden.md","1月",authorized=False)
    assert ask(store)["status"] == "supported"
    store.replace_access("hidden.md",[ReaderGrant(READER.principal_id,READER.credential_sha256)],
        condition=WriteCondition.match(store.source_access("hidden.md")["access_etag"]))
    result=ask(store,[{**SAMPLE,"comparison":"fixed-duration"},{**WAIT,"comparison":"fixed-duration"}])
    assert result["reason"] == "fact_value_not_comparable" and result["answers"] == []


@pytest.mark.parametrize("last_value,reason",[("4天","fact_conflict"),("至少3天","fact_value_not_comparable")])
def test_all_candidates_checked_before_five_citation_limit(store,last_value,reason):
    for i in range(5): add(store,f"a-{i}.md","72小时")
    add(store,"z-sixth.md",last_value)
    result=ask(store)
    assert result["reason"] == reason and not result["answers"]


def test_tiny_difference_is_not_float_rounded_to_equivalence(store):
    add(store,"alpha.md","0.1秒"); add(store,"beta.md","0.100001秒")
    assert ask(store)["reason"] == "fact_conflict"


def test_mixed_item_policies_are_explicit(store):
    add(store,"alpha.md","72小时"); add(store,"beta.md","3天","90分钟")
    result=ask(store,[{**WAIT,"comparison":"fixed-duration"},SAMPLE])
    assert result["status"] == "supported"
    assert "normalized_value" in result["answers"][0] and "normalized_value" not in result["answers"][1]


def test_operator_omitted_qualifier_remains_an_explicit_semantic_limit(store):
    name="qualified.md"
    text=TEXT.replace("为72小时。","为至少3天。")
    store.ingest(text,name,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
    # Intentionally incomplete operator value: parser sees only 3天, not the quote's 至少.
    card=facts.CardInput(**card_input(store,name,**WAIT,quote="回放验证等待窗口为至少3天。",value="3天"))
    facts.replace(store,name,[card],condition=WriteCondition.match(facts.read(store,name)["fact_set_etag"]))
    result=ask(store,identity=None)
    assert result["status"] == "supported"  # Quantity normalization is not a condition/entailment proof.
    assert "至少" in result["answers"][0]["citations"][0]["quote"]


def test_duplicate_slot_cannot_request_two_policies():
    with pytest.raises(ValidationError):
        facts.AnswerRequest(scope=SCOPE,items=[WAIT,{**WAIT,"comparison":"fixed-duration"}])


@pytest.mark.parametrize("comparison",[True,"auto","calendar","PRIVATE_POLICY",1])
def test_policy_validation(comparison):
    with pytest.raises(ValidationError):
        facts.AnswerRequest(scope=SCOPE,items=[{**WAIT,"comparison":comparison}])


def test_publication_invalidation_removes_derived_values_too(store,monkeypatch):
    add(store,"alpha.md","72小时")
    original=store.publication_valid
    def change(result,identity):
        facts.replace(store,"alpha.md",[],condition=WriteCondition.match(facts.read(store,"alpha.md")["fact_set_etag"]))
        return original(result,identity)
    monkeypatch.setattr(store,"publication_valid",change)
    result=ask(store)
    assert result["reason"] == "knowledge_changed" and result["answers"] == []
    assert "259200" not in json.dumps(result)


def test_api_policy_validation_and_exact_json_output(store):
    add(store,"alpha.md","999999999.999999周")
    app=create_app(make_policy()); app.state.rag_service=RagService(store)
    with TestClient(app,headers=HEADERS) as client:
        payload={"scope":SCOPE,"items":[{**WAIT,"comparison":"fixed-duration"}]}
        response=client.post("/v1/facts/answer",json=payload)
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        output=response.json()["answers"][0]["normalized_value"]
        assert output["numerator"] == "377999999999999622" and output["denominator"] == "625"
        response=client.post("/v1/facts/answer",json={**payload,"items":[{**WAIT,"comparison":"PRIVATE_POLICY"}]})
        assert response.status_code == 422 and "PRIVATE_POLICY" not in response.text


def test_fixed_duration_demo_matches_report():
    from compliance_rag.durations_demo import demonstrate
    expected=json.loads(Path("examples/evaluation/fixed-duration.json").read_text(encoding="utf-8"))
    assert demonstrate() == expected
