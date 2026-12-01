"""Bounded offline contract checks using synthetic data only."""

import contextlib
import io
import itertools
import json
import logging
import socket
import unittest
from unittest.mock import patch

from django.conf import settings

settings.configure(
    USE_I18N=False,
    INSTALLED_APPS=[],
    DATABASES={},
    SECRET_KEY="synthetic-test-only",
    REST_FRAMEWORK={},
)

from django.db.backends.base.base import BaseDatabaseWrapper
from rest_framework import serializers

from envelope import RecordSerializer, preview


class EnvelopeTests(unittest.TestCase):
    def setUp(self):
        # Block network and DB entry points for every application call in tests.
        self.guards = [
            patch.object(socket, "socket", side_effect=AssertionError("network")),
            patch.object(socket, "create_connection", side_effect=AssertionError("network")),
            patch.object(socket, "getaddrinfo", side_effect=AssertionError("network")),
            patch.object(BaseDatabaseWrapper, "connect", side_effect=AssertionError("database")),
        ]
        for guard in self.guards:
            guard.start()
            self.addCleanup(guard.stop)

    def test_valid_and_bounds(self):
        for quantity in (1, 2, 9):
            row = {"id": "a", "quantity": quantity}
            self.assertEqual(preview([row]), {"accepted": [row], "errors": []})
        rows = [{"id": value, "quantity": 2} for value in ("a", "b", "abcdefgh")]
        self.assertEqual(preview(rows), {"accepted": rows, "errors": []})

    def test_invalid_batch(self):
        for value in (None, {}, "sentinel", (), 1, True, [], [{}] * 4):
            with self.subTest(kind=type(value).__name__):
                self.assertEqual(preview(value), {
                    "accepted": [], "errors": [{"code": "INVALID_BATCH"}]})

    def test_invalid_rows_and_strict_types(self):
        invalid = [None, [], "sentinel", {}, {"id": "a"},
                   {"quantity": 1}, {"id": "a", "quantity": 1, "extra": "sentinel"}]
        invalid += [{"id": "a", "quantity": q} for q in
                    (True, False, 1.0, 2.5, "1", "2", None, 0, 10, [], {})]
        invalid += [{"id": value, "quantity": 1} for value in
                    ("", "A", "a1", "é", "a\n", " a", "a ", "abcdefghi", 1, True, None)]
        for row in invalid:
            with self.subTest(kind=type(row).__name__):
                self.assertEqual(preview([row]), {
                    "accepted": [], "errors": [{"index": 0, "code": "INVALID_ROW"}]})

    def test_duplicate_and_no_partial_acceptance(self):
        rows = [{"id": name, "quantity": 2} for name in ("a", "b", "a")]
        self.assertEqual(preview(rows), {"accepted": [], "errors": [
            {"index": 0, "code": "DUPLICATE_ID"},
            {"index": 2, "code": "DUPLICATE_ID"}]})
        self.assertEqual(preview([rows[0], {}]), {"accepted": [], "errors": [
            {"index": 1, "code": "INVALID_ROW"}]})

    def test_row_errors_precede_duplicates(self):
        self.assertEqual(preview([
            {"id": "a", "quantity": 1}, {"id": "a", "quantity": 1}, {}]),
            {"accepted": [], "errors": [{"index": 2, "code": "INVALID_ROW"}]})

    def test_permutation_diagnostics(self):
        # With index-only diagnostics, compare permutations sharing the same
        # invalid/duplicate positions; indexes necessarily change when moved.
        invalid = [{}, None, {"id": "a", "quantity": True}]
        expected = {"accepted": [], "errors": [
            {"index": i, "code": "INVALID_ROW"} for i in range(3)]}
        for rows in itertools.permutations(invalid):
            self.assertEqual(preview(list(rows)), expected)
        rows = [{"id": "a", "quantity": q} for q in (1, 2, 3)]
        expected["errors"] = [{"index": i, "code": "DUPLICATE_ID"} for i in range(3)]
        for permuted in itertools.permutations(rows):
            self.assertEqual(preview(list(permuted)), expected)

    def test_sentinel_has_no_observable_error_leak(self):
        sentinel = "sentinel"  # valid ASCII ID, so duplicate path is exercised
        output, errors, logs = io.StringIO(), io.StringIO(), io.StringIO()
        handler = logging.StreamHandler(logs)
        logging.getLogger().addHandler(handler)
        self.addCleanup(logging.getLogger().removeHandler, handler)
        cases = [
            [{"id": sentinel, "quantity": 1}] * 2,
            [{"id": sentinel, "quantity": "private-sentinel"}],
            [{"id": "a", "quantity": 1, "private-sentinel": sentinel}],
            "private-sentinel",
        ]
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            for value in cases:
                try:
                    result = preview(value)
                except Exception as exc:
                    self.fail("preview raised an exception (chain withheld)")
                self.assertEqual(result["accepted"], [])
                self.assertNotIn(sentinel, json.dumps(result))
        for stream in (output, errors, logs):
            self.assertNotIn(sentinel, stream.getvalue())

    def test_drf_field_validation_is_exercised(self):
        self.assertTrue(issubclass(RecordSerializer, serializers.Serializer))
        original = serializers.IntegerField.run_validation
        calls = []

        def traced(field, value=serializers.empty):
            calls.append(value)
            return original(field, value)

        with patch.object(serializers.IntegerField, "run_validation", traced):
            self.assertEqual(preview([{"id": "a", "quantity": 2}])["errors"], [])
        self.assertEqual(calls, [2])


if __name__ == "__main__":
    unittest.main()
