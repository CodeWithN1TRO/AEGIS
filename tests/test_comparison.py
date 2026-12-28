import unittest
from unittest.mock import Mock

from aegis.llm import ModelUnavailable
from evaluation.compare import compare


class Comparison(unittest.TestCase):
    def test_breakdown_and_task_parity(self):
        first, second = Mock(model="a"), Mock(model="b")
        first.review.return_value = "consistent"
        second.review.side_effect = ["consistent", "scope_mismatch"] * 6
        a, b = compare([first, second])
        self.assertEqual(first.review.call_args_list, second.review.call_args_list)
        self.assertEqual(a["mismatch_called_consistent"], 6)
        self.assertEqual(a["consistent_correct"], 6)
        self.assertEqual(b["mismatch_correct"], 6)
        self.assertEqual(b["matched"], 12)

    def test_failed_inference_has_no_score(self):
        model = Mock(model="unavailable")
        model.review.side_effect = ModelUnavailable()
        with self.assertRaises(ModelUnavailable):
            compare([model])
