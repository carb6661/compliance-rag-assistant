from copy import deepcopy
import json
from pathlib import Path

import pytest

from compliance_rag import quality_review as review
from compliance_rag import quality_eval
from compliance_rag.quality_eval import Fact, LoadedSuite, load_suite, validate_anchors


DATA = Path(__file__).resolve().parents[1] / "examples" / "review"
SUITE = DATA / "draft-suite.json"


@pytest.fixture
def exercise():
    suite = load_suite(SUITE)
    reviews = [json.loads((DATA / f"{side}-synthetic.json").read_text(encoding="utf-8"))
               for side in ("left", "right")]
    return suite, reviews


def compare(suite, reviews):
    return review.compare(suite, *(review.Review.model_validate(item) for item in reviews))


def draft_review(suite, reviewer_id):
    return {"format": "quote-review-v1", "packet_sha256": review.prepare(suite)["packet_sha256"],
            "reviewer_id": reviewer_id, "origin": "synthetic-exercise",
            "cases": [case.model_dump(include={"id", "expect", "facts", "rationale"}) for case in suite.spec.cases]}


def test_packet_omits_draft_labels_and_commits_to_question_and_scope(exercise):
    suite, _ = exercise
    packet = review.prepare(suite)
    assert all(set(case) == {"id", "question", "scope"} for case in packet["cases"])
    original = suite.spec.cases[0]
    changed_labels = deepcopy(suite)
    changed_labels.spec.cases[0].rationale = "Changed private draft note"
    assert review.prepare(changed_labels) == packet
    changed_question = deepcopy(suite)
    changed_question.spec.cases[0].question = original.question + "请给出依据。"
    assert review.prepare(changed_question)["packet_sha256"] != packet["packet_sha256"]
    changed_scope = deepcopy(suite)
    changed_scope.spec.cases[0].scope.edition = "draft-v2"
    assert review.prepare(changed_scope)["packet_sha256"] != packet["packet_sha256"]
    assert packet["sources"][0]["sha256"] == suite.spec.sources[0].sha256


def test_exercise_reproduces_all_outcomes_without_echoing_review_material(exercise):
    suite, submissions = exercise
    report = compare(suite, submissions)
    expected = json.loads((DATA.parent / "evaluation" / "quote-review.json").read_text(encoding="utf-8"))
    assert report == expected and not report["gate"]["passed"]
    assert compare(suite, list(reversed(submissions))) == report
    encoded = json.dumps(report, ensure_ascii=False)
    for case in suite.spec.cases:
        assert case.question not in encoded and case.rationale not in encoded
    for submission in submissions:
        assert submission["reviewer_id"] not in encoded
        for item in submission["cases"]:
            assert item["rationale"] not in encoded
            for fact in item["facts"]:
                assert all(anchor["quote"] not in encoded for anchor in fact["any_of"])


def test_agreement_ignores_reviewer_fact_ids_and_list_order(exercise):
    suite, _ = exercise
    left, right = [draft_review(suite, f"synthetic-{side}") for side in ("left", "right")]
    right["cases"].reverse()
    for case in right["cases"]:
        case["facts"].reverse()
        case["rationale"] = "A separate wording for the same judgment"
        for fact in case["facts"]:
            fact["id"] += "-review"
    result = compare(suite, [left, right])
    assert result["gate"]["passed"] and result["counts"]["accepted"] == len(suite.spec.cases)


def test_alternatives_are_not_the_same_as_two_required_facts(exercise):
    suite, _ = exercise
    left, right = [draft_review(suite, f"synthetic-{side}") for side in ("left", "right")]
    groups = right["cases"][3]["facts"]
    right["cases"][3]["facts"] = [{"id":"both-as-alternatives", "any_of": groups[0]["any_of"] + groups[1]["any_of"]}]
    result = compare(suite, [left, right])
    assert result["cases"][3] == {"id": "seal-fields", "decision": "anchor_disagreement"}


@pytest.mark.parametrize("mutation", ["same-reviewer", "mixed-origin", "stale-packet", "missing-case",
    "duplicate-case", "unknown-case", "forged-quote", "unknown-source", "blank-rationale"])
def test_malformed_reviews_never_reach_the_gate(exercise,mutation):
    suite, submissions = exercise
    left, right = submissions
    if mutation == "same-reviewer": right["reviewer_id"] = left["reviewer_id"]
    if mutation == "mixed-origin": right["origin"] = "declared-human"
    if mutation == "stale-packet": right["packet_sha256"] = "f"*64
    if mutation == "missing-case": right["cases"].pop()
    if mutation == "duplicate-case": right["cases"][-1] = right["cases"][0]
    if mutation == "unknown-case": right["cases"][-1]["id"] = "unknown-case"
    if mutation == "forged-quote": right["cases"][0]["facts"][0]["any_of"][0]["quote"] = "禁止公开的占位文字"
    if mutation == "unknown-source": right["cases"][0]["facts"][0]["any_of"][0]["source"] = "unknown.md"
    if mutation == "blank-rationale": right["cases"][0]["rationale"] = "  "
    with pytest.raises(ValueError):
        compare(suite, submissions)


def test_review_source_outside_case_scope_is_rejected(exercise):
    suite, _ = exercise
    left, right = [draft_review(suite, f"synthetic-{side}") for side in ("left", "right")]
    suite.spec.cases[0].scope.edition = "draft-v2"
    for submission in (left, right):
        submission["packet_sha256"] = review.prepare(suite)["packet_sha256"]
    with pytest.raises(ValueError, match="in scope"):
        compare(suite, [left, right])


def test_overlapping_duplicate_anchor_is_ambiguous(exercise):
    suite, _ = exercise
    source = suite.spec.sources[0]
    facts = [Fact(id="duplicate", any_of=[{"source": source.file, "quote": "重复重复"}])]
    with pytest.raises(ValueError, match="unique"):
        validate_anchors(facts, source.scope, {source.file: source}, {source.file: "重复重复重复"})


def test_relabeling_draft_after_packet_does_not_hide_pair_consensus(exercise):
    suite, submissions = exercise
    corrected = deepcopy(suite.spec)
    corrected.cases[1].facts = review.Review.model_validate(submissions[0]).cases[1].facts
    corrected_suite = LoadedSuite(corrected, suite.texts, review.digest(corrected.model_dump()))
    assert review.prepare(corrected_suite) == review.prepare(suite)
    report = compare(corrected_suite, submissions)
    assert report["draft_suite_sha256"] != suite.fingerprint
    assert report["cases"][1]["decision"] == "accepted"
    assert not report["gate"]["passed"]


def test_cli_prepares_private_file_and_refuses_to_overwrite(tmp_path,capsys):
    out = tmp_path / "packet.json"
    args = ["prepare","--suite",str(SUITE),"--out",str(out)]
    assert review.main(args) == 0
    written = out.read_bytes()
    assert json.loads(written) == review.prepare(load_suite(SUITE))
    printed = json.loads(capsys.readouterr().out)
    assert set(printed) == {"packet_sha256", "cases"}
    assert review.main(args) == 2
    assert out.read_bytes() == written


def test_cli_saves_failed_report_and_redacts_bad_input(tmp_path,capsys):
    out = tmp_path / "report.json"
    right = tmp_path / "right.json"
    right.write_bytes((DATA/"right-synthetic.json").read_bytes())
    args = ["compare","--suite",str(SUITE),"--left",str(DATA/"left-synthetic.json"),"--right",str(right),"--gate"]
    assert review.main([*args,"--out",str(out)]) == 3
    assert json.loads(out.read_text(encoding="utf-8"))["gate"] == {"passed": False}
    capsys.readouterr()
    right.write_text('{"reviewer_id":"private-input","reviewer_id":"duplicate"}',encoding="utf-8")
    assert review.main(args) == 2
    assert "private-input" not in capsys.readouterr().out


def test_source_content_change_requires_a_fresh_review_basis(tmp_path):
    draft = tmp_path / "draft-suite.json"
    draft.write_bytes(SUITE.read_bytes())
    source = DATA / "tidepool-policy.md"
    (tmp_path / source.name).write_bytes(source.read_bytes() + b"\nRevised")
    assert review.main(["prepare","--suite",str(draft),"--out",str(tmp_path/"packet.json")]) == 2
    assert not (tmp_path/"packet.json").exists()


def test_operator_supplied_draft_keeps_review_and_evaluation_local(exercise,monkeypatch):
    suite, _ = exercise
    private = deepcopy(suite.spec)
    private.authorship = "operator-supplied-authorized-draft"
    local = LoadedSuite(private, suite.texts, review.digest(private.model_dump()))
    packet = review.prepare(local)
    assert packet["source_origin"] == private.authorship
    assert packet["packet_sha256"] != review.prepare(suite)["packet_sha256"]
    monkeypatch.setattr(quality_eval,"generator_from_env",lambda:pytest.fail("external config read for private draft"))
    with pytest.raises(ValueError, match="local extractive"):
        quality_eval.run_local(local,generation="llm")
    observations = quality_eval.run_local(local)
    report = quality_eval.score(local,observations)
    assert report["authorship"] == private.authorship
    assert "Operator-supplied draft" in report["limitations"][0]
    hits = [hit for case in observations["cases"] for hit in case["response"]["retrieval"]["hits"]]
    assert hits and all(hit["metadata"]["是否教学示例"] is False for hit in hits)
