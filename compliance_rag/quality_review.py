"""Offline two-reviewer comparison for a draft quote evaluation suite."""
import argparse
import json
from pathlib import Path
import sys
from typing import Literal

from pydantic import Field, model_validator

from .__main__ import atomic_write, check_outputs
from .parser import canonical_json, sha
from .quality_eval import Fact, Record, load_suite, read_json, validate_anchors


class Judgment(Record):
    id: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    expect: Literal["answer", "refuse", "unsure"]
    rationale: str = Field(min_length=1, max_length=1000)
    facts: list[Fact] = Field(default_factory=list, max_length=8)

    @model_validator(mode="after")
    def coherent(self):
        if (bool(self.facts) != (self.expect == "answer")
                or len({fact.id for fact in self.facts}) != len(self.facts)
                or not self.rationale.strip()):
            raise ValueError("inconsistent review judgment")
        return self


class Review(Record):
    format: Literal["quote-review-v1"]
    packet_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    reviewer_id: str = Field(pattern=r"^[a-z0-9-]{1,32}$")
    origin: Literal["synthetic-exercise", "declared-human"]
    cases: list[Judgment] = Field(min_length=2, max_length=128)


def digest(record):
    return sha(canonical_json(record).encode("utf-8"))


def prepare(suite):
    """Expose questions and a verified source ledger while withholding draft labels."""
    packet = {
        "format": "quote-review-packet-v1",
        "suite_id": suite.spec.id,
        "standard_name": suite.spec.standard_name,
        "source_origin": suite.spec.authorship,
        "sources": [source.model_dump() for source in suite.spec.sources],
        "cases": [{"id": case.id, "question": case.question, "scope": case.scope.model_dump()}
                  for case in suite.spec.cases],
    }
    return {**packet, "packet_sha256": digest(packet)}


def checked_judgments(review, suite, packet_hash):
    if review.packet_sha256 != packet_hash:
        raise ValueError("review belongs to a different packet")
    judgments = {case.id: case for case in review.cases}
    if len(judgments) != len(review.cases) or set(judgments) != {case.id for case in suite.spec.cases}:
        raise ValueError("review must cover each packet case exactly once")
    sources = {source.file: source for source in suite.spec.sources}
    for draft in suite.spec.cases:
        validate_anchors(judgments[draft.id].facts, draft.scope, sources, suite.texts)
    return judgments


def anchor_groups(case):
    # Alternative anchors belong to one fact. Splitting them into two facts changes the contract.
    return sorted(sorted({(anchor.source, anchor.quote) for anchor in fact.any_of}) for fact in case.facts)


def decision(draft, left, right):
    if "unsure" in (left.expect, right.expect):
        return "needs_review"
    if left.expect != right.expect:
        return "answerability_disagreement"
    evidence = anchor_groups(left)
    if evidence != anchor_groups(right):
        return "anchor_disagreement"
    if left.expect != draft.expect or evidence != anchor_groups(draft):
        return "draft_mismatch"
    return "accepted"


def compare(suite, left, right):
    if left.reviewer_id == right.reviewer_id or left.origin != right.origin:
        raise ValueError("distinct reviewer IDs and matching origin required")
    packet_hash = prepare(suite)["packet_sha256"]
    left_cases = checked_judgments(left, suite, packet_hash)
    right_cases = checked_judgments(right, suite, packet_hash)
    counts = dict.fromkeys(("accepted", "needs_review", "answerability_disagreement",
                            "anchor_disagreement", "draft_mismatch"), 0)
    cases = []
    for draft in suite.spec.cases:
        outcome = decision(draft, left_cases[draft.id], right_cases[draft.id])
        counts[outcome] += 1
        cases.append({"id": draft.id, "decision": outcome})
    return {
        "format": "quote-review-report-v1",
        "packet_sha256": packet_hash,
        "draft_suite_sha256": suite.fingerprint,
        "review_sha256": sorted(digest(review.model_dump()) for review in (left, right)),
        "source_origin": suite.spec.authorship,
        "origin": left.origin,
        "counts": counts,
        "cases": cases,
        "gate": {"passed": counts["accepted"] == len(cases)},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="离线双人校对合规资料评测标注")
    commands = parser.add_subparsers(dest="command", required=True)
    packet = commands.add_parser("prepare", help="导出只含问题和来源清单的审阅包")
    packet.add_argument("--suite", type=Path, required=True)
    packet.add_argument("--out", type=Path, required=True)
    pairing = commands.add_parser("compare", help="校验双份标注，报告分歧与草稿匹配情况")
    pairing.add_argument("--suite", type=Path, required=True)
    pairing.add_argument("--left", type=Path, required=True)
    pairing.add_argument("--right", type=Path, required=True)
    pairing.add_argument("--out", type=Path)
    pairing.add_argument("--gate", action="store_true", help="存在待复核项时退出3")
    args = parser.parse_args(argv)
    try:
        suite = load_suite(args.suite)
        protected = {args.suite.resolve(), *((args.suite.parent / source.file).resolve()
                                             for source in suite.spec.sources)}
        if args.command == "prepare":
            check_outputs([args.out], protected, False)
            packet = prepare(suite)
            atomic_write(args.out, json.dumps(packet, ensure_ascii=False, indent=2) + "\n")
            print(json.dumps({"packet_sha256": packet["packet_sha256"], "cases": len(packet["cases"])}))
            return 0
        protected.update((args.left.resolve(), args.right.resolve()))
        check_outputs([args.out], protected, False)
        left = Review.model_validate(read_json(args.left, 262144))
        right = Review.model_validate(read_json(args.right, 262144))
        report = compare(suite, left, right)
        output = json.dumps(report, ensure_ascii=False, indent=2)
        if args.out:
            atomic_write(args.out, output + "\n")
        print(output)
        return 3 if args.gate and not report["gate"]["passed"] else 0
    except (OSError, ValueError, RecursionError):
        print(json.dumps({"error": "review input or output failed; no input content echoed"}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
