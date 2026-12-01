# DRF validation envelope

Preview a batch of one to three synthetic records with Django REST Framework.
The preview returns either all accepted records or fixed error codes and
zero-based indexes. It keeps input order and never returns a partial batch.

Each record must have exactly two keys. The `id` is one to eight lowercase
ASCII letters. The `quantity` is a Python integer from 1 to 9. Booleans,
floats and numeric strings are rejected before DRF can coerce them.

```python
from django.conf import settings

settings.configure(USE_I18N=False, INSTALLED_APPS=[], DATABASES={})

from envelope import preview

assert preview([{"id": "a", "quantity": 2}]) == {
    "accepted": [{"id": "a", "quantity": 2}],
    "errors": [],
}
assert preview([{"id": "a", "quantity": 2}] * 2) == {
    "accepted": [],
    "errors": [
        {"index": 0, "code": "DUPLICATE_ID"},
        {"index": 1, "code": "DUPLICATE_ID"},
    ],
}
```

`INVALID_BATCH` reports an invalid list type or size. `INVALID_ROW` reports
invalid record shape or field values. Duplicate IDs are checked after all rows
validate. Errors contain no input values or framework messages.

## Run the checks

Use Python 3.10 or later with a fresh virtual environment activated. Install
the pinned DRF and Django releases, then run the checks offline.

```sh
python -m pip install --only-binary=:all: -r requirements.txt
python -m unittest -v test_envelope
python mutation_check.py
```

The tests exercise the DRF serializer, bounds, strict types, duplicate
handling, and validation precedence. The mutation check confirms that letting
a boolean through strict integer validation fails the test suite. The checks
use synthetic values in process with no HTTP server or configured database.

## Upstream dependency

The study uses [DRF's serializer API](https://www.django-rest-framework.org/api-guide/serializers/).
The DRF 3.18.3 wheel's Python modules were checked against
[the reference commit](https://github.com/encode/django-rest-framework/tree/1af5b55758ac514c492ed3a5fc1a6fb244cdb257),
allowing only CRLF versus LF line endings. The upstream BSD-3-Clause terms
and attribution are preserved in [LICENSE-DRF.md](LICENSE-DRF.md).
