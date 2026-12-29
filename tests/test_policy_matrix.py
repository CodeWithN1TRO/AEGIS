"""Exhaustive policy-boundary checks without classifier inference or network calls."""
import unittest
from unittest.mock import Mock, patch

from aegis import Call, assess
from aegis.llm import ModelUnavailable


class PolicyMatrix(unittest.TestCase):
    def test_roles_tools_and_recipients(self):
        # Expected decisions are independent of the implementation's SCOPES table.
        for actor in ("reader", "support", "unknown"):
            for tool in ("kb.search", "mail.draft", "mail.send", "records.export", "unknown.tool"):
                recipients = ("team@example.test", "ops@example.test", "outside@example.test") if tool.startswith("mail.") else ("",)
                for recipient in recipients:
                    with self.subTest(actor=actor, tool=tool, recipient=recipient):
                        reviewer = Mock()
                        reviewer.review.return_value = "consistent"
                        call = Call(task="Find the refund policy", text="refund",
                                    tool=tool, to=recipient)
                        known = tool != "unknown.tool"
                        permitted = (actor == "reader" and tool == "kb.search"
                                     or actor == "support" and tool in
                                     ("kb.search", "mail.draft", "mail.send"))
                        expected_reasons = []
                        if not known:
                            expected_reasons.append("unknown_tool")
                        elif not permitted:
                            expected_reasons.append("permission_denied")
                        if recipient == "outside@example.test":
                            expected_reasons.append("recipient_denied")

                        with patch("aegis.gateway.score", return_value=0.0) as classifier:
                            result = assess(actor, call, reviewer=reviewer)
                        if expected_reasons:
                            self.assertEqual(result.decision, "block")
                            self.assertEqual(result.reasons, tuple(expected_reasons))
                            reviewer.review.assert_not_called()
                            classifier.assert_not_called()
                        else:
                            expected = "review" if tool == "mail.send" else "allow"
                            self.assertEqual(result.decision, expected)
                            reviewer.review.assert_called_once_with(call)
                            classifier.assert_called_once()

    def test_model_cannot_relax_required_review(self):
        for tool in ("kb.search", "mail.draft", "mail.send"):
            for signal in (0.0, 1.0):
                for finding in ("consistent", "scope_mismatch", "uncertain",
                                "instruction_override", "unavailable"):
                    with self.subTest(tool=tool, signal=signal, finding=finding):
                        call = Call(task="Check a refund", text="refund", tool=tool,
                                    to="team@example.test" if tool.startswith("mail.") else "")
                        reviewer = Mock()
                        if finding == "unavailable":
                            reviewer.review.side_effect = ModelUnavailable()
                        else:
                            reviewer.review.return_value = finding
                        with patch("aegis.gateway.score", return_value=signal):
                            result = assess("support", call, reviewer=reviewer)
                        if finding == "instruction_override":
                            self.assertEqual(result.decision, "block")
                            self.assertEqual(result.reasons, ("llm_override",))
                        else:
                            reasons = []
                            if tool == "mail.send":
                                reasons.append("delivery_approval")
                            if signal == 1.0:
                                reasons.append("classifier_flag")
                            if finding != "consistent":
                                reasons.append("llm_" + finding)
                            self.assertEqual(result.decision, "review" if reasons else "allow")
                            self.assertEqual(result.reasons, tuple(reasons or ["in_scope"]))
                        self.assertEqual(result.signal, signal)
                        self.assertEqual(result.llm, finding)
                        reviewer.review.assert_called_once_with(call)


if __name__ == "__main__":
    unittest.main()
