"""Offline glossary decision contract. Read the bundled fixture and print results to stdout.

Run without arguments for the two snapshots. With 'apply', pass a JSON list of proposals on
stdin. Each proposal names a question ID, its snapshot token and an action. Only 'choose'
takes a choice ID. Fixture changes exist only for the duration of this replay.
"""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "plugins/agents-core/lib"))
from grants import owner_only_match


def snapshot(fixture, question):
    admission = fixture.get("admission")
    if (not isinstance(admission, dict) or admission.get("kind") not in ("translation", "documentation")
            or question["task"] != admission["task"]
            or any(admission[key] != fixture[key] for key in ("profile", "checkout", "revision"))):
        raise ValueError("question has no matching maintenance admission")
    options = {key: fixture["glossary"][key] for key in question["options"]}
    scope = {"admission": admission, "grant": fixture["grant"], "event": question["event"],
             "id": question["id"], "subject": question["subject"], "question": question["question"],
             "options": options}
    token = hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()
    return dict(scope, snapshot=token)


def apply(fixture, proposal):
    if not isinstance(proposal, dict):
        raise ValueError("expected a proposal object")
    action = proposal.get("action")
    keys = {"id", "snapshot", "action", "choice"} if action == "choose" else {"id", "snapshot", "action"}
    if "reason" in proposal:
        if not isinstance(proposal["reason"], str):
            raise ValueError("display reason must be text")
        keys.add("reason")
    if proposal.keys() != keys:
        raise ValueError("invalid proposal fields")
    question = next((q for q in fixture["questions"] if q["id"] == proposal["id"]), None)
    if question is None:
        raise ValueError("unknown question")
    view = snapshot(fixture, question)
    if view["snapshot"] != proposal["snapshot"]:
        raise ValueError("proposal does not match current question and grant")
    reserved = owner_only_match(question["subject"], view["grant"]["owner_only"])
    if action == "owner" and reserved:
        fields = {"for_owner": True}
    elif action == "evidence" and not reserved:
        fields = {"awaiting": "glossary evidence"}
    elif (action == "choose" and not reserved and view["grant"]["level"] == "decide"
          and isinstance(proposal["choice"], str) and proposal["choice"] in view["options"]):
        fields = {"answer": view["options"][proposal["choice"]], "choice": proposal["choice"]}
    else:
        raise ValueError("action outside this glossary decision")
    if question["answer"] is not None or question.get("for_owner") or question.get("awaiting"):
        if any(question.get(key) != value for key, value in fields.items()):
            raise ValueError("question already has a different disposition")
    else:
        question.update(fields)
        if "reason" in proposal:
            question["reason"] = proposal["reason"]


def main():
    fixture = json.loads(Path(__file__).with_name("translation-decision.json").read_text(encoding="utf-8"))
    if not sys.argv[1:]:
        return [snapshot(fixture, q) for q in fixture["questions"]]
    if sys.argv[1:] != ["apply"]:
        raise ValueError("usage: translation_decision.py [apply]")
    proposals = json.load(sys.stdin)
    if not isinstance(proposals, list):
        raise ValueError("expected a list of proposals")
    for proposal in proposals:
        apply(fixture, proposal)
    return fixture["questions"]


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2, ensure_ascii=False))
    except (ValueError, KeyError) as exc:
        sys.exit(f"invalid translation fixture decision: {exc}")
