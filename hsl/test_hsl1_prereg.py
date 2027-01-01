# SPDX-License-Identifier: Apache-2.0
"""Offline tests for the fixed sample and the plan hash. MV2 of Munim, Inc.; made with AI agents
working in MV2's name. Apache-2.0."""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prereg  # noqa: E402


class TestSample(unittest.TestCase):
    def test_days(self):
        days = prereg.sample_days()
        self.assertEqual(len(days), 203)
        self.assertEqual(days[0], dt.date(2024, 1, 24))
        self.assertEqual(days[1], dt.date(2024, 1, 29))
        self.assertEqual(days[-1], dt.date(2026, 10, 30))

    def test_norm_and_hash(self):
        a = prereg.norm_text(b"line one  \r\nline two\r\n\r\n")
        b = prereg.norm_text(b"line one\nline two\n")
        self.assertEqual(a, "line one\nline two\n")
        self.assertEqual(a, b)
        self.assertEqual(prereg.sha256_text(a), prereg.sha256_text(b))
        self.assertEqual(len(prereg.sha256_text(a)), 64)


if __name__ == "__main__":
    unittest.main()
