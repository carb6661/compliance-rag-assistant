"""Synthetic same-scope unit variants; real SQLite/ASGI, no LLM or human label attestation."""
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

TEXT = (Path(__file__).resolve().parents[1]/"examples/facts/duration-policy.md").read_text(encoding="utf-8")
CONFIG = {"standards":{"虚构轨道验证规程":{"name":"虚构轨道验证规程","code":"TRAINING-ORBIT","edition":"draft-v1","synthetic":True}}}
SCOPE = {"standard_code":"TRAINING-ORBIT","edition":"draft-v1","security_level":"第三级","security_class":"安全运维管理"}
WAIT = {"subject":"replay-check","property":"wait-window"}
SAMPLE = {"subject":"log-sampling","property":"observation"}


def demonstrate():
    tokens = {r:secrets.token_urlsafe(32) for r in ("reader","maintainer")}
    policy = AccessPolicy(AccessSettings(principals=[{"id":"synthetic-"+r,"role":r,
        "token_sha256":hashlib.sha256(t.encode()).hexdigest()} for r,t in tokens.items()]))
    headers = {r:{"Authorization":"Bearer "+t} for r,t in tokens.items()}
    with tempfile.TemporaryDirectory(prefix="rag-fixed-duration-") as directory:
        store=KnowledgeStore(Path(directory)/"knowledge.sqlite3")
        app=create_app(policy); app.state.rag_service=RagService(store)
        with TestClient(app) as client:
            def marked(name, wait, sample):
                text=TEXT.replace("为72小时。",f"为{wait}。").replace("为90分钟。",f"为{sample}。")
                store.ingest(text,name,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
                cards=[card_input(store,name,**WAIT,quote=f"回放验证等待窗口为{wait}。",value=wait),
                       card_input(store,name,**SAMPLE,quote=f"日志采样观察时长为{sample}。",value=sample)]
                tag=client.post("/v1/facts/source",json={"source_name":name},headers=headers["maintainer"]).headers["etag"]
                assert client.post("/v1/facts/review",json={"source_name":name,"cards":cards},
                    headers={**headers["maintainer"],"If-Match":tag}).status_code == 200
            def grant(name):
                tag=store.source_access(name)["access_etag"]
                assert client.post("/v1/library/access/update",json={"source_name":name,"readers":["synthetic-reader"]},
                    headers={**headers["maintainer"],"If-Match":tag}).status_code == 200
            def ask(items):
                response=client.post("/v1/facts/answer",json={"scope":SCOPE,"items":items},headers=headers["reader"])
                assert response.status_code == 200
                return response.json()
            marked("alpha.md","72小时","90分钟"); marked("beta.md","3天","1.5小时")
            grant("alpha.md"); grant("beta.md")
            literal=ask([WAIT]); assert literal["reason"] == "fact_conflict"
            request=[{**slot,"comparison":"fixed-duration"} for slot in (WAIT,SAMPLE)]
            supported=ask(request); assert supported["status"] == "supported"
            assert [a["normalized_value"]["numerator"] for a in supported["answers"]] == ["259200","5400"]
            raw=sorted({c["value"] for c in supported["answers"][0]["citations"]})
            assert raw == ["3天","72小时"]
            marked("uncomparable.md","1月","90分钟")
            hidden=ask(request); assert hidden["status"] == "supported"
            grant("uncomparable.md")
            invalid=ask(request); assert invalid["reason"] == "fact_value_not_comparable" and not invalid["answers"]
            return {"format":"fixed-duration-demo-v1","transport":"in-process-asgi+real-sqlite","real_llm":False,
                "annotation":"ai-assisted-synthetic-plan-not-independent-human-review",
                "literal_default":literal["reason"],"explicit_policy_status":supported["status"],
                "canonical_seconds":[a["normalized_value"] for a in supported["answers"]],
                "original_wait_values":raw,"hidden_calendar_value_ignored":True,
                "authorized_calendar_value":invalid["reason"],"partial_values_published":len(invalid["answers"]),
                "limits":"Explicit fixed 24-hour days only; no calendar/business time, conditions, NL mapping or independent semantic truth."}


if __name__ == "__main__":
    print(json.dumps(demonstrate(),ensure_ascii=False,indent=2))
