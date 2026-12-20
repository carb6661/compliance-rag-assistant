"""Synthetic before/after experiment on real SQLite and FastAPI ASGI."""
import hashlib
import json
from pathlib import Path
import secrets
import tempfile

from fastapi.testclient import TestClient

from .access import AccessPolicy, AccessSettings
from .api import create_app
from .conditions import WriteCondition
from .facts_demo import card_input
from .generation import RagService
from .knowledge import KnowledgeStore
from .models import IngestConfig

TEXT = (Path(__file__).resolve().parents[1]/"examples/facts/greenhouse-activation.md").read_text(encoding="utf-8")
CONFIG = {"standards":{"虚构温室恢复规程":{"name":"虚构温室恢复规程","code":"TRAINING-GREENHOUSE","edition":"draft-v1","synthetic":True}}}
SCOPE = {"standard_code":"TRAINING-GREENHOUSE","edition":"draft-v1","security_level":"第三级","security_class":"安全运维管理"}
ACTIVATE = {"subject":"spare-collector","property":"activation-buffer"}
RETAIN = {"subject":"drill-record","property":"retention"}
PLANNED = ("planned-drill","当处于计划演练模式时","72小时")
OFFLINE = ("offline-replacement","当处于离线替换模式时","6小时")


def activation_card(store, name, key, phrase, value, *, mark=True):
    quote = f"{phrase}，备用采集器的启用缓冲时间为{value}。"
    draft = card_input(store,name,**ACTIVATE,quote=quote,value=value)
    if mark:
        start = draft["start_char"]
        draft["condition"] = {"key":key,"start_char":start,"end_char":start+len(phrase)}
    return draft


def demonstrate():
    tokens = {role:secrets.token_urlsafe(32) for role in ("reader","maintainer")}
    policy = AccessPolicy(AccessSettings(principals=[{"id":"synthetic-"+role,"role":role,
        "token_sha256":hashlib.sha256(value.encode()).hexdigest()} for role,value in tokens.items()]))
    headers = {role:{"Authorization":"Bearer "+value} for role,value in tokens.items()}
    with tempfile.TemporaryDirectory(prefix="rag-fact-context-") as directory:
        store = KnowledgeStore(Path(directory)/"knowledge.sqlite3")
        name = "training-greenhouse.md"
        store.ingest(TEXT,name,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
        app = create_app(policy)
        app.state.rag_service = RagService(store)
        with TestClient(app) as client:
            def review(mark):
                tag = client.post("/v1/facts/source",json={"source_name":name},headers=headers["maintainer"]).headers["etag"]
                cards = [activation_card(store,name,*clause,mark=mark) for clause in (PLANNED,OFFLINE)]
                cards.append(card_input(store,name,**RETAIN,quote="温室恢复检查记录保留28天。",value="28天"))
                response = client.post("/v1/facts/review",json={"source_name":name,"cards":cards},
                    headers={**headers["maintainer"],"If-Match":tag})
                assert response.status_code == 200
            def ask(*items):
                response = client.post("/v1/facts/answer",json={"scope":SCOPE,"items":list(items)},headers=headers["reader"])
                assert response.status_code == 200
                return response.json()
            tag = store.source_access(name)["access_etag"]
            assert client.post("/v1/library/access/update",json={"source_name":name,"readers":["synthetic-reader"]},
                headers={**headers["maintainer"],"If-Match":tag}).status_code == 200
            review(False)
            legacy = ask(ACTIVATE)
            assert legacy["reason"] == "fact_conflict"
            review(True)
            missing = ask(RETAIN, ACTIVATE)
            assert missing["reason"] == "fact_condition_required" and missing["answers"] == []
            wrong = ask({**ACTIVATE,"condition_key":"unknown-mode"})
            assert wrong["reason"] == "fact_not_available" and wrong["answers"] == []
            results = {}
            for key,phrase,value in (PLANNED,OFFLINE):
                answer = ask({**ACTIVATE,"condition_key":key,"comparison":"fixed-duration"})
                assert answer["status"] == "supported"
                field = answer["answers"][0]
                assert field["value"] == value and field["citations"][0]["condition"]["text"] == phrase
                results[key] = {"value":value,"condition_text":phrase,"seconds":field["normalized_value"]["numerator"]}
            assert ask(RETAIN)["answers"][0]["value"] == "28天"
            return {"format":"fact-context-demo-v1","transport":"in-process-asgi+real-sqlite",
                "data":"ai-assisted-original-synthetic-policy-and-annotation-plan","real_llm":False,
                "before_condition_review":legacy["reason"],"missing_condition":missing["reason"],
                "partial_values_published":len(missing["answers"]),"unknown_condition":wrong["reason"],
                "explicit_context_results":results,"unmarked_field_unchanged":True}


if __name__ == "__main__":
    print(json.dumps(demonstrate(),ensure_ascii=False,indent=2))
