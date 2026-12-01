"""Atomic synthetic import preview; callers configure Django before use."""

from collections import Counter

from rest_framework import serializers


class RecordSerializer(serializers.Serializer):
    id = serializers.RegexField(r"\A[a-z]{1,8}\Z", trim_whitespace=False)
    quantity = serializers.IntegerField(min_value=1, max_value=9)

    def to_internal_value(self, data):
        # Check the raw shape and types before DRF can coerce or discard fields.
        if (
            type(data) is not dict
            or set(data) != {"id", "quantity"}
            or type(data["id"]) is not str
            or type(data["quantity"]) is not int
        ):
            raise serializers.ValidationError("INVALID_ROW", code="invalid_row")
        return super().to_internal_value(data)


def preview(records):
    """Return accepted rows or fixed diagnostics, never a partial accepted batch.

    Input is JSON-like built-in Python data. Batch shape wins over row errors;
    row errors win over duplicate checks. Error indexes are zero-based positions.
    """
    if type(records) is not list or not 1 <= len(records) <= 3:
        return {"accepted": [], "errors": [{"code": "INVALID_BATCH"}]}

    rows, errors = [], []
    for index, record in enumerate(records):
        serializer = RecordSerializer(data=record)
        if serializer.is_valid():
            rows.append(dict(serializer.validated_data))
        else:
            # Do not expose DRF messages, initial_data, or any payload values.
            errors.append({"index": index, "code": "INVALID_ROW"})
    if errors:
        return {"accepted": [], "errors": errors}

    counts = Counter(row["id"] for row in rows)
    errors = [
        {"index": index, "code": "DUPLICATE_ID"}
        for index, row in enumerate(rows)
        if counts[row["id"]] > 1
    ]
    return {"accepted": [] if errors else rows, "errors": errors}
