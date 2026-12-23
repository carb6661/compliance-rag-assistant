"""Real ephemeral loopback HTTP: ingest, ask, trace, remove, refusal; no external LLM."""
import json
import hashlib
from pathlib import Path
import secrets
import socket
import tempfile
import threading
import time

import httpx
import uvicorn


def main():
    from .api import create_app
    from .access import AccessPolicy, AccessSettings
    from .evaluation import DATA, sample_config
    from .generation import RagService
    from .knowledge import KnowledgeStore
    with tempfile.TemporaryDirectory(prefix="compliance-rag-http-") as directory:
        tokens = {role: secrets.token_urlsafe(32) for role in ("reader", "maintainer")}
        app = create_app(AccessPolicy(AccessSettings(principals=[{"id": role, "role": role,
            "token_sha256": hashlib.sha256(token.encode()).hexdigest()} for role, token in tokens.items()])))
        app.state.rag_service = RagService(KnowledgeStore(Path(directory)/"knowledge.sqlite3"))
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
        thread = threading.Thread(target=lambda: server.run(sockets=[listener]), daemon=True)
        thread.start()
        try:
            deadline = time.monotonic()+10
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(0.01)
            if not server.started:
                raise RuntimeError("local HTTP server did not start")
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=10) as client:
                unauthorized = client.get("/v1/library")
                reader_headers = {"Authorization": "Bearer " + tokens["reader"]}
                denied = client.post("/v1/library/ingest", json={}, headers=reader_headers)
                client.headers["Authorization"] = "Bearer " + tokens["maintainer"]
                indexed = client.post("/v1/library/ingest", json={"text":(DATA/"v2.md").read_bytes().decode(),
                    "source_name":"knowledge/v2.md", "config":sample_config("v2").model_dump()},
                    headers={"If-None-Match":"*"})
                assert indexed.status_code == 200 and indexed.json()["chunks"] == 6
                from .facts_demo import card_input
                reviewed = card_input(app.state.rag_service.store,"knowledge/v2.md","entry-record","retention",
                                      "虚构实验室的进入记录保留180天。","180天")
                fact_tag = client.post("/v1/facts/source",json={"source_name":"knowledge/v2.md"}).headers["etag"]
                marked = client.post("/v1/facts/review",json={"source_name":"knowledge/v2.md","cards":[reviewed]},
                                     headers={"If-Match":fact_tag})
                assert marked.status_code == 200
                payload = {"question":"进入记录保留多久？","scope":{"standard_code":"TRAINING-POLICY",
                    "edition":"v2","security_level":"第三级","security_class":"安全物理环境"}}
                response = client.post("/v1/ask", json=payload)
                assert response.status_code == 200 and "180天" in response.json()["answer"]
                initial_reader = client.post("/v1/ask", json=payload, headers=reader_headers)
                fact_query = {"scope":payload["scope"],"items":[{"subject":"entry-record","property":"retention"}]}
                assert client.post("/v1/facts/answer",json=fact_query,headers=reader_headers).json()["reason"] == "fact_not_available"
                assert initial_reader.json()["reason"] == "no_evidence" and not initial_reader.json()["retrieval"]["hits"]
                acl = client.post("/v1/library/access", json={"source_name": "knowledge/v2.md"})
                granted = client.post("/v1/library/access/update", json={"source_name": "knowledge/v2.md", "readers": ["reader"]},
                                      headers={"If-Match": acl.headers["etag"]})
                assert granted.status_code == 200
                fact_answer = client.post("/v1/facts/answer",json=fact_query,headers=reader_headers)
                assert fact_answer.json()["answers"][0]["value"] == "180天"
                duration_query={"scope":payload["scope"],"items":[{"subject":"entry-record","property":"retention","comparison":"fixed-duration"}]}
                duration_answer=client.post("/v1/facts/answer",json=duration_query,headers=reader_headers)
                assert duration_answer.json()["answers"][0]["normalized_value"] == {
                    "schema":"fixed-duration-v1","unit":"second","numerator":"15552000","denominator":"1"}
                reader_ask = client.post("/v1/ask", json=payload, headers=reader_headers)
                from .evidence_demo import locator
                reference = locator(reader_ask.json()["citations"][0], payload["scope"])
                replayed = client.post("/v1/evidence", json=reference, headers=reader_headers)
                assert replayed.status_code == 200
                assert replayed.json()["selection"]["text"] == reader_ask.json()["citations"][0]["quote"]
                reader_llm = client.post("/v1/ask", json={**payload, "generation": "llm"}, headers=reader_headers)
                assert [unauthorized.status_code,denied.status_code,reader_ask.status_code,reader_llm.status_code] == [401,403,200,403]
                trace = client.get("/v1/traces/"+response.json()["trace_id"])
                assert trace.status_code == 200 and "question" not in trace.json()
                edited = {"text":(DATA/"v2.md").read_bytes().decode().replace("180天","181天"),
                    "source_name":"knowledge/v2.md", "config":sample_config("v2").model_dump()}
                missing = client.post("/v1/library/ingest",json=edited)
                updated = client.post("/v1/library/ingest",json=edited,headers={"If-Match":indexed.headers["etag"]})
                stale = client.post("/v1/library/ingest",json=edited,headers={"If-Match":indexed.headers["etag"]})
                stale_delete = client.post("/v1/library/remove",json={"source_name":"knowledge/v2.md"},headers={"If-Match":indexed.headers["etag"]})
                assert [missing.status_code,updated.status_code,stale.status_code,stale_delete.status_code] == [428,200,412,412]
                latest = client.post("/v1/library/source",json={"source_name":"knowledge/v2.md"})
                assert "181天" in latest.json()["normalized_text"]
                assert latest.headers["etag"] == updated.headers["etag"] != indexed.headers["etag"]
                reset_reader = client.post("/v1/ask", json=payload, headers=reader_headers)
                assert reset_reader.json()["reason"] == "no_evidence"
                stale_evidence = client.post("/v1/evidence", json=reference, headers=reader_headers)
                assert stale_evidence.status_code == 404 and "180天" not in stale_evidence.text
                removed = client.post("/v1/library/remove",json={"source_name":"knowledge/v2.md"},
                                      headers={"If-Match": updated.headers["etag"]})
                empty = client.post("/v1/ask",json=payload)
                assert empty.json()["status"] == "refused" and not empty.json()["citations"]
                from .audit_export import collect
                history = collect(client)
                assert len(history["events"]) == 5
                assert [e["action"] for e in history["events"]] == [
                    "source_created", "source_facts_replaced", "source_access_replaced", "source_replaced", "source_deleted"]
                assert all(e["actor_kind"] == "api" and e["actor_id"] == "maintainer" for e in history["events"])
                print(json.dumps({"transport":"real-loopback-http", "real_llm":False,
                    "statuses":[indexed.status_code,response.status_code,trace.status_code,removed.status_code,empty.status_code],
                    "indexed_chunks":6,"answer_contains":"180天", "after_delete":"no_evidence",
                    "conditional_statuses":[missing.status_code,updated.status_code,stale.status_code,stale_delete.status_code],
                    "access_statuses":[unauthorized.status_code,denied.status_code,reader_ask.status_code,reader_llm.status_code],
                    "source_acl":{"before_grant":"no_evidence","after_grant":"evidence","after_replacement":"no_evidence"},
                    "evidence_replay_statuses":[replayed.status_code,stale_evidence.status_code],
                    "maintenance_audit":{"events_after_deletion":5,"actor_from_server":True,"exporter_real_http":True},
                    "structured_fact":{"before_grant":"fact_not_available","after_grant":"180天","replacement_cards_cleared":updated.json()["facts_cleared"],
                        "explicit_fixed_duration_seconds":"15552000"},
                    "latest_source_contains":"181天", "etag_changed":True}, ensure_ascii=False))
        finally:
            server.should_exit = True
            thread.join(10)
            listener.close()
            if thread.is_alive():
                raise RuntimeError("local HTTP server did not stop")


if __name__ == "__main__":
    main()
