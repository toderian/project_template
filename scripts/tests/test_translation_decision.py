"""Executable specification of the supervisor's one-question translation contract."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

FIXTURES = Path(__file__).resolve().with_name("fixtures")
sys.path.insert(0, str(FIXTURES))
import translation_decision as contract


class TranslationDecision(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((FIXTURES / "translation-decision.json").read_text())
        self.wording, self.locales = self.fixture["questions"]

    def proposal(self, question, action, **fields):
        view = contract.snapshot(self.fixture, question)
        return {"id": view["id"], "snapshot": view["snapshot"], "action": action, **fields}

    def cli(self, *args, data=None):
        return subprocess.run([sys.executable, "-B", str(FIXTURES / "translation_decision.py"), *args],
                              input=json.dumps(data), capture_output=True, text=True, timeout=5)

    def test_cli_applies_wording_and_keeps_original_owner_question_once(self):
        snapshots = json.loads(self.cli().stdout)
        choice = {"id": "Q1", "snapshot": snapshots[0]["snapshot"], "action": "choose",
                  "choice": "fr-save", "reason": "Matches the glossary."}
        owner = {"id": "Q2", "snapshot": snapshots[1]["snapshot"], "action": "owner"}
        result = self.cli("apply", data=[choice, owner, owner, choice])
        self.assertEqual(result.returncode, 0, result.stderr)
        first, second = json.loads(result.stdout)
        self.assertEqual((first["choice"], first["answer"], first["reason"]),
                         ("fr-save", "Enregistrer", "Matches the glossary."))
        self.assertEqual(second, dict(self.locales, for_owner=True))
        self.assertEqual(json.loads(self.cli("apply", data=[]).stdout), self.fixture["questions"])

    def test_stale_scopes_and_revoked_admission(self):
        choice = self.proposal(self.wording, "choose", choice="fr-save")
        for field in ("profile", "checkout", "revision"):
            changed = copy.deepcopy(self.fixture)
            changed[field] += "-new"
            with self.subTest(field=field), self.assertRaises(ValueError):
                contract.apply(changed, choice)
            changed["admission"][field] = changed[field]
            with self.subTest(field=field, readmitted=True), self.assertRaises(ValueError):
                contract.apply(changed, choice)
        for section, key, value in (("admission", "kind", "other"), ("admission", "task", "LOC-002"),
                                    ("grant", "level", "strict"), ("glossary", "fr-save", "Different label")):
            changed = copy.deepcopy(self.fixture)
            changed[section][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                contract.apply(changed, choice)
        for key, value in (("event", 3), ("options", ["fr-save"]), ("question", "Different question")):
            changed = copy.deepcopy(self.fixture)
            changed["questions"][0][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                contract.apply(changed, choice)

    def test_approval_scope_comes_from_fixture(self):
        self.fixture["admission"]["kind"] = "documentation"
        self.fixture["grant"]["level"] = "strict"
        choice = self.proposal(self.wording, "choose", choice="fr-save")
        with self.assertRaises(ValueError):
            contract.apply(self.fixture, choice)
        self.fixture["grant"]["level"] = "decide"
        choice = self.proposal(self.wording, "choose", choice="fr-save")
        contract.apply(self.fixture, choice)
        self.assertEqual(self.wording["answer"], "Enregistrer")
        del self.fixture["admission"]
        with self.assertRaises(ValueError):
            contract.apply(self.fixture, choice)

    def test_evidence_hold_free_text_and_reserved_or_conflicting_proposals(self):
        choice = self.proposal(self.wording, "choose", choice="fr-save")
        forbidden = [dict(choice, choice="unlisted"), dict(choice, answer="free text"),
                     dict(choice, action="run"), self.proposal(self.locales, "choose", choice="fr-save"),
                     self.proposal(self.locales, "evidence")]
        for proposal in forbidden:
            with self.subTest(proposal=proposal), self.assertRaises(ValueError):
                contract.apply(self.fixture, proposal)
        self.assertIsNone(self.wording["answer"])
        contract.apply(self.fixture, self.proposal(self.wording, "evidence"))
        self.assertEqual(self.wording["awaiting"], "glossary evidence")
        with self.assertRaises(ValueError):
            contract.apply(self.fixture, choice)
        result = self.cli("apply", data=[choice, dict(choice, choice="fr-save-short")])
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
