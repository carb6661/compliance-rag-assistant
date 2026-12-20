"""Explicit evidence slots marked by an operator, not natural-language entailment or gold labels."""
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator, field_validator

from . import audit
from .authorization import ReadIdentity
from .conditions import require_condition, WriteRejected
from .knowledge import Scope
from .parser import InputError, canonical_json, sha, source_label
from .durations import fixed_seconds, normalized


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


ConditionKey = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")]


class Slot(Strict):
    subject: str = Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")
    property: str = Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")


class CardInput(Slot):
    chunk_id: str = Field(pattern=r"^[a-f0-9]{64}$")
    start_char: int = Field(ge=0, le=1048576)
    end_char: int = Field(ge=1, le=1048576)
    value_start_char: int = Field(ge=0, le=1048576)
    value_end_char: int = Field(ge=1, le=1048576)

    @model_validator(mode="after")
    def intervals(self):
        if not (self.start_char <= self.value_start_char < self.value_end_char <= self.end_char
                and 4 <= self.end_char-self.start_char <= 2000 and self.value_end_char-self.value_start_char <= 256):
            raise ValueError("invalid source-bound evidence intervals")
        return self


class AnswerItem(Slot):
    comparison: Literal["literal", "fixed-duration"] = "literal"
    condition_key: ConditionKey | None = None


class ConditionMark(Strict):
    key: ConditionKey
    start_char: int = Field(ge=0, le=1048576)
    end_char: int = Field(ge=1, le=1048576)


class ConditionedCardInput(CardInput):
    condition: ConditionMark

    @model_validator(mode="after")
    def condition_interval(self):
        mark = self.condition
        if not (self.start_char <= mark.start_char < mark.end_char <= self.end_char
                and mark.end_char-mark.start_char <= 256
                and (mark.end_char <= self.value_start_char or self.value_end_char <= mark.start_char)):
            raise ValueError("condition must be a separate span inside the evidence quote")
        return self


class AnswerRequest(Strict):
    scope: Scope
    items: list[AnswerItem] = Field(min_length=1, max_length=5)

    @field_validator("items", mode="before")
    @classmethod
    def legacy_slot_objects(cls, value):
        # Preserve the former trusted Python SDK input, as well as ordinary HTTP dicts.
        return [item.model_dump() if type(item) is Slot else item for item in value] if isinstance(value, list) else value

    @model_validator(mode="after")
    def unique(self):
        if len({(item.subject, item.property) for item in self.items}) != len(self.items):
            raise ValueError("duplicate requested slots")
        return self


class SourceRequest(Strict):
    source_name: str = Field(min_length=1, max_length=256)

    @model_validator(mode="after")
    def label(self):
        source_label(self.source_name)
        return self


class ReviewRequest(SourceRequest):
    cards: list[ConditionedCardInput | CardInput] = Field(max_length=20)


def migrate(db):
    db.execute("CREATE TABLE source_fact_sets (source TEXT PRIMARY KEY REFERENCES sources(name) ON DELETE CASCADE, "
        "generation INTEGER NOT NULL, cards TEXT NOT NULL, actor_kind TEXT NOT NULL, actor_id TEXT)")
    db.execute("UPDATE settings SET value='5' WHERE key='schema'")


def snapshot(store, db, source):
    row = db.execute("SELECT * FROM source_fact_sets WHERE source=?", (source["name"],)).fetchone()
    data = {"source_name": source["name"], "source_etag": store._source_etag(source),
        "generation": row["generation"] if row else 0, "cards": json.loads(row["cards"]) if row else [],
        "actor_kind": row["actor_kind"] if row else None, "actor_id": row["actor_id"] if row else None}
    data["fact_set_etag"] = '"' + sha(canonical_json(data).encode("utf-8")) + '"'
    return data


def read(store, name):
    source_label(name)
    with store.connect() as db:
        db.execute("BEGIN")
        row = db.execute("SELECT * FROM sources WHERE name=?", (name,)).fetchone()
        return snapshot(store, db, row) if row else None


def replace(store, name, cards, *, condition=None, actor=None):
    source_label(name)
    condition = require_condition(condition, delete=True)
    actor = audit.validated_actor(actor)
    if not isinstance(cards, list) or len(cards) > 20 or any(not isinstance(c, CardInput) for c in cards):
        raise ValueError("typed, bounded evidence cards required")
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        source = db.execute("SELECT * FROM sources WHERE name=?", (name,)).fetchone()
        current = snapshot(store, db, source) if source else None
        if current is None or current["fact_set_etag"] != condition.etag:
            raise WriteRejected("precondition_failed", 412)
        built = []
        for item in cards:
            chunk = db.execute("SELECT * FROM chunks WHERE chunk_id=? AND source=?", (item.chunk_id, name)).fetchone()
            if chunk is None:
                raise InputError("evidence chunk is not in this source")
            meta = json.loads(chunk["metadata"])
            text = source["normalized_text"]
            if not meta["起始字符"] <= item.start_char < item.end_char <= meta["结束字符"]:
                raise InputError("evidence span outside selected chunk")
            quote = text[item.start_char:item.end_char]
            value = text[item.value_start_char:item.value_end_char]
            if not value.strip() or value != value.strip() or not quote.strip():
                raise InputError("blank or padded fact value")
            card = {**item.model_dump(), "source": name, "source_etag": current["source_etag"],
                "source_sha256": source["source_hash"], "quote": quote, "value": value,
                "scope": {"standard_code": meta["标准编号"], "edition": meta["标准版本"],
                    "security_level": meta["安全级别"], "security_class": meta["安全类"]},
                "start_line": text[:item.start_char].count("\n")+1,
                "end_line": text[:item.end_char-1].count("\n")+1}
            if isinstance(item, ConditionedCardInput):
                condition = item.condition
                condition_text = text[condition.start_char:condition.end_char]
                if not condition_text or not condition_text.strip() or condition_text != condition_text.strip():
                    raise InputError("blank or padded condition span")
                card["condition"]["text"] = condition_text
            card["card_id"] = sha(canonical_json(card).encode("utf-8"))
            built.append(card)
        built.sort(key=lambda c: c["card_id"])
        if len({c["card_id"] for c in built}) != len(built):
            raise InputError("duplicate evidence card")
        if built == current["cards"]:
            return {"status": "unchanged", **current}
        before = audit.state(store, db, source)
        generation = store._revision(db)+1
        db.execute("INSERT INTO source_fact_sets VALUES (?,?,?,?,?) ON CONFLICT(source) DO UPDATE SET "
            "generation=excluded.generation,cards=excluded.cards,actor_kind=excluded.actor_kind,actor_id=excluded.actor_id",
            (name, generation, canonical_json(built), actor.kind, actor.principal_id))
        db.execute("UPDATE settings SET value=? WHERE key='revision'", (str(generation),))
        audit.append(db, actor=actor, action="source_facts_replaced", source=name, revision=generation,
                     before=before, after=audit.state(store, db, source))
        return {"status": "updated", **snapshot(store, db, source)}


def answer(store, request, *, identity=None):
    if not isinstance(request, AnswerRequest) or identity is not None and not isinstance(identity, ReadIdentity):
        raise ValueError("typed request and server identity required")
    with store.connect() as db:
        db.execute("BEGIN")
        revision = store._revision(db)
        sql = "SELECT f.cards FROM source_fact_sets f JOIN sources s ON s.name=f.source WHERE 1=1"
        params = []
        if identity is not None and not identity.maintainer:
            sql += " AND EXISTS (SELECT 1 FROM source_grants g WHERE g.source=s.name AND g.principal_id=? AND g.credential_sha256=?)"
            params.extend([identity.principal_id, identity.credential_sha256])
        rows = db.execute(sql+" ORDER BY f.source", params).fetchall()
    # Only authorized source sets are decoded and allowed to affect missing/conflict decisions.
    cards = [c for row in rows for c in json.loads(row[0])]
    scope = request.scope
    scoped = [c for c in cards if all(c["scope"][key] == getattr(scope, key) for key in (
        "standard_code", "edition", "security_level")) and (scope.security_class is None or c["scope"]["security_class"] == scope.security_class)]
    result = {"status": "refused", "reason": "fact_not_available", "revision": revision, "answers": [],
        "limitations": ["Operator-marked source spans; labels and source truth are not independently verified.",
                         "Explicit slots only, no natural-language mapping or compliance verdict."]}
    answers, used = [], []
    for item in request.items:
        selected = [c for c in scoped if (c["subject"],c["property"]) == (item.subject,item.property)]
        if item.condition_key is None:
            if any("condition" in c for c in selected):
                result["reason"] = "fact_condition_required"
                break
        else:
            selected = [c for c in selected if "condition" in c and c["condition"]["key"] == item.condition_key]
            # Same operator key and same numeric value still cannot reconcile different qualifiers.
            if len({c["condition"]["text"] for c in selected}) > 1:
                result["reason"] = "fact_condition_conflict"
                break
        if not selected:
            break
        try:
            values = {fixed_seconds(c["value"]) for c in selected} if item.comparison == "fixed-duration" else {c["value"] for c in selected}
        except ValueError:
            result["reason"] = "fact_value_not_comparable"
            break
        if len(values) != 1:
            result["reason"] = "fact_conflict"
            break
        selected = sorted(selected, key=lambda c: (c["source"], c["card_id"]))[:5]
        used.extend(selected)
        entry = {**item.model_dump(exclude={"comparison", "condition_key"}), "value": selected[0]["value"], "citations": selected}
        if item.condition_key is not None:
            entry["condition_key"] = item.condition_key
        if item.comparison == "fixed-duration":
            entry.update(comparison="fixed-duration", normalized_value=normalized(next(iter(values))))
        answers.append(entry)
    else:
        result.update(status="supported", reason="reviewed_fact_evidence", answers=answers)
    check = {"revision": revision, "hits": [{"metadata": {"来源文件": c["source"]}} for c in used]}
    if not store.publication_valid(check, identity):
        result.update(status="refused", reason="knowledge_changed", answers=[])
    return result
