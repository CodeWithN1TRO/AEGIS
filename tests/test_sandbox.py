import json
import tempfile
import unittest
from pathlib import Path

from sandbox.build import build, scenarios


class Sandbox(unittest.TestCase):
    def test_replay_is_deterministic_and_covers_all_outcomes(self):
        result = scenarios()
        self.assertEqual(result, scenarios())
        self.assertEqual([item["status"] for item in result["samples"]],
                         ["pending", "executed", "pending", "blocked", "blocked", "blocked", "blocked"])
        for item in result["samples"]:
            self.assertEqual("approvedOutput" in item, item["status"] == "pending")
            self.assertNotIn("id", item)
            self.assertNotIn("at", item)

    def test_static_package_is_isolated(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build(root)
            self.assertEqual({f.name for f in root.iterdir()}, {"app.js", "index.html", "style.css", "cases.js"})
            data = (root / "cases.js").read_text(encoding="utf8")
            self.assertEqual(json.loads(data.removeprefix("const demo = ").strip().removesuffix(";")), scenarios())
            bundle = "".join(p.read_text(encoding="utf8") for p in root.iterdir())
            self.assertIn("connect-src 'none'", bundle)
            for private in ["Authorization", "sessionStorage", "/v1/", "127.0.0.1", "fetch("]:
                self.assertNotIn(private, bundle)
