"""Synthetic operator annotations through real RAG maintenance and ASGI, not human/LLM evaluation."""
import hashlib
import json
from pathlib import Path
import secrets
import tempfile

from fastapi.testclient import TestClient

from .access import AccessPolicy, AccessSettings
from .api import create_app
from .conditions import WriteCondition
from .generation import RagService
from .knowledge import KnowledgeStore

TEXT = (Path(__file__).resolve().parents[1]/"examples/facts/review-policy.md").read_text(encoding="utf-8")
CONFIG = {"standards": {"虚构灯塔运维规程": {"name":"虚构灯塔运维规程", "code":"TRAINING-LIGHTHOUSE", "edition":"draft-v1", "synthetic":True}}}
SCOPE = {"standard_code":"TRAINING-LIGHTHOUSE", "edition":"draft-v1", "security_level":"第三级", "security_class":"安全运维管理"}


def card_input(store, name, subject, property, quote, value):
    """Demo's explicit annotation plan, not part of the online answer algorithm."""
    text = store.source(name)["normalized_text"]
    start = text.index(quote)
    value_start = text.index(value, start, start+len(quote))
    with store.connect() as db:
        chunks = db.execute("SELECT chunk_id,metadata FROM chunks WHERE source=?", (name,)).fetchall()
    chunk = next(row for row in chunks if json.loads(row["metadata"])["起始字符"] <= start
                 and start+len(quote) <= json.loads(row["metadata"])["结束字符"])
    return {"subject":subject,"property":property,"chunk_id":chunk["chunk_id"], "start_char":start,
        "end_char":start+len(quote), "value_start_char":value_start, "value_end_char":value_start+len(value)}


def demonstrate():
    from .models import IngestConfig
    tokens = {r:secrets.token_urlsafe(32) for r in ("reader","maintainer")}
    policy = AccessPolicy(AccessSettings(principals=[{"id":"synthetic-"+r,"role":r,
        "token_sha256":hashlib.sha256(v.encode()).hexdigest()} for r,v in tokens.items()]))
    with tempfile.TemporaryDirectory(prefix="rag-reviewed-facts-") as directory:
        store = KnowledgeStore(Path(directory)/"knowledge.sqlite3")
        for name,text in (("primary.md",TEXT),("conflicting.md",TEXT.replace("21天","37天"))):
            store.ingest(text,name,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
        app = create_app(policy)
        app.state.rag_service = RagService(store)
        headers = {r:{"Authorization":"Bearer "+v} for r,v in tokens.items()}
        with TestClient(app) as client:
            def review(name,cards):
                tag = client.post("/v1/facts/source",json={"source_name":name},headers=headers["maintainer"]).headers["etag"]
                response = client.post("/v1/facts/review",json={"source_name":name,"cards":cards},headers={**headers["maintainer"],"If-Match":tag})
                assert response.status_code == 200
                return response
            def grant(name):
                tag = store.source_access(name)["access_etag"]
                assert client.post("/v1/library/access/update",json={"source_name":name,"readers":["synthetic-reader"]},
                    headers={**headers["maintainer"],"If-Match":tag}).status_code == 200
            def ask(items,scope=SCOPE):
                response = client.post("/v1/facts/answer",json={"scope":scope,"items":items},headers=headers["reader"])
                assert response.status_code == 200
                return response.json()
            interval = {"subject":"restore-drill","property":"interval"}
            retention = {"subject":"drill-record","property":"retention"}
            unknown = {"subject":"restore-drill","property":"cipher"}
            review("primary.md",[
                card_input(store,"primary.md",**interval,quote="隔离恢复演练每21天执行一次。",value="21天"),
                card_input(store,"primary.md",**retention,quote="演练结果记录保留150天。",value="150天")])
            denied = ask([interval]); assert denied["reason"] == "fact_not_available"
            grant("primary.md")
            supported = ask([interval,retention]); assert [a["value"] for a in supported["answers"]] == ["21天","150天"]
            missing = ask([unknown]); partial = ask([interval,unknown])
            assert missing["answers"] == partial["answers"] == []
            wrong = ask([interval],{**SCOPE,"edition":"no-such-edition"}); assert wrong["answers"] == []
            review("conflicting.md",[card_input(store,"conflicting.md",**interval,quote="隔离恢复演练每37天执行一次。",value="37天")])
            hidden_conflict = ask([interval]); assert hidden_conflict["status"] == "supported"
            grant("conflicting.md")
            conflict = ask([interval]); assert conflict["reason"] == "fact_conflict" and not conflict["answers"]
            old = store.source("primary.md")["source_etag"]
            old_fact_tag = client.post("/v1/facts/source",json={"source_name":"primary.md"},headers=headers["maintainer"]).headers["etag"]
            changed = client.post("/v1/library/ingest",json={"source_name":"primary.md","text":TEXT.replace("21天","22天"),"config":CONFIG},
                headers={**headers["maintainer"],"If-Match":old})
            assert changed.status_code == 200 and changed.json()["facts_cleared"] == 2
            stale = client.post("/v1/facts/review",json={"source_name":"primary.md","cards":[]},
                headers={**headers["maintainer"],"If-Match":old_fact_tag}); assert stale.status_code == 412
            review_events = [e for e in store.audit_page()["events"] if e["action"] == "source_facts_replaced"]
            assert len(review_events) == 2 and all(e["actor_id"] == "synthetic-maintainer" for e in review_events)
            return {"format":"structured-facts-demo-v1","transport":"in-process-asgi+real-sqlite","real_llm":False,
                "annotation":"ai-assisted-synthetic-operator-plan-not-independent-human-review",
                "before_grant":denied["reason"],"complete_values":[a["value"] for a in supported["answers"]],
                "missing_slot":missing["reason"],"partial_request":partial["reason"],"partial_values_published":0,
                "wrong_edition":wrong["reason"],"unauthorized_conflict_ignored":True,"authorized_conflict":conflict["reason"],
                "replacement_cards_cleared":2,"stale_fact_set_status":stale.status_code,"audited_reviews":2,
                "limits":"Explicit slots and operator labels only; no NL mapping, independent factual truth, real LLM or compliance verdict."}


if __name__ == "__main__":
    print(json.dumps(demonstrate(),ensure_ascii=False,indent=2))
