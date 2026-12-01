"""Prove the strict-type contract kills a bool-as-integer mutant in memory."""

import io
import unittest
from unittest.mock import patch

import test_envelope
from envelope import RecordSerializer


original = RecordSerializer.to_internal_value


def permit_boolean(self, data):
    if type(data) is dict and type(data.get("quantity")) is bool:
        data = {**data, "quantity": int(data["quantity"])}
    return original(self, data)


suite = unittest.defaultTestLoader.loadTestsFromName(
    "EnvelopeTests.test_invalid_rows_and_strict_types", test_envelope
)
with patch.object(RecordSerializer, "to_internal_value", permit_boolean):
    result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
if result.errors or not result.failures:
    raise SystemExit("Mutation check failed: strict-type test did not kill mutant cleanly")
print("PASS: bool-as-integer mutant killed by strict-type contract test")
