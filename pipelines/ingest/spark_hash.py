"""Spark's `xxhash64` for the few types the fact keys use, in pure Python.

`fact_key = xxhash64(cik, tag, taxonomy, period_end, qtrs, uom)` and
`fact_id = xxhash64(fact_key, accession[, nine_month_accession])` are computed by Spark in the batch
job (`pipelines/spark/fiscal.py`). The incremental path must produce the SAME ids for the same
fact, or an upsert would add a second row instead of replacing the first. Spark hashes a column
with seed 42 and feeds each result in as the next column's seed; an int is the 4 little-endian
bytes, a long the 8, a string its UTF-8 bytes, a date its days since 1970-01-01 as an int, and a
NULL leaves the running hash unchanged. Each of those is standard XXH64, so one function covers all.
`tests/integration/test_xxhash_spark.py` checks it against Spark itself.
"""

from __future__ import annotations

import struct
from datetime import date

_M = (1 << 64) - 1
_P1, _P2, _P3, _P4, _P5 = (
    11400714785074694791,
    14029467366897019727,
    1609587929392839161,
    9650029242287828579,
    2870177450012600261,
)
SPARK_SEED = 42
_EPOCH = date(1970, 1, 1)


def _rotl(x: int, r: int) -> int:
    return ((x << r) | (x >> (64 - r))) & _M


def _round(acc: int, lane: int) -> int:
    return (_rotl((acc + lane * _P2) & _M, 31) * _P1) & _M


def _merge(acc: int, val: int) -> int:
    return ((acc ^ _round(0, val)) * _P1 + _P4) & _M


def xxh64(data: bytes, seed: int) -> int:
    """Standard XXH64 (unsigned)."""
    n, i = len(data), 0
    if n >= 32:
        v1 = (seed + _P1 + _P2) & _M
        v2 = (seed + _P2) & _M
        v3 = seed & _M
        v4 = (seed - _P1) & _M
        while i + 32 <= n:
            a, b, c, d = struct.unpack_from("<4Q", data, i)
            v1, v2, v3, v4 = _round(v1, a), _round(v2, b), _round(v3, c), _round(v4, d)
            i += 32
        h = (_rotl(v1, 1) + _rotl(v2, 7) + _rotl(v3, 12) + _rotl(v4, 18)) & _M
        for v in (v1, v2, v3, v4):
            h = _merge(h, v)
    else:
        h = (seed + _P5) & _M
    h = (h + n) & _M
    while i + 8 <= n:
        (lane,) = struct.unpack_from("<Q", data, i)
        h = (_rotl(h ^ _round(0, lane), 27) * _P1 + _P4) & _M
        i += 8
    if i + 4 <= n:
        (lane,) = struct.unpack_from("<I", data, i)
        h = (_rotl(h ^ ((lane * _P1) & _M), 23) * _P2 + _P3) & _M
        i += 4
    while i < n:
        h = (_rotl(h ^ ((data[i] * _P5) & _M), 11) * _P1) & _M
        i += 1
    h ^= h >> 33
    h = (h * _P2) & _M
    h ^= h >> 29
    h = (h * _P3) & _M
    h ^= h >> 32
    return h


def _signed(x: int) -> int:
    return x - (1 << 64) if x >= 1 << 63 else x


def spark_xxhash64(*columns: tuple[str, object]) -> int:
    """`F.xxhash64(*cols)` for typed columns: ("int"|"long"|"str"|"date", value or None)."""
    h = SPARK_SEED
    for kind, value in columns:
        if value is None:
            continue
        if kind == "int":
            data = struct.pack("<i", value)  # type: ignore[arg-type]
        elif kind == "long":
            data = struct.pack("<q", value)  # type: ignore[arg-type]
        elif kind == "str":
            data = str(value).encode("utf-8")
        elif kind == "date":
            data = struct.pack("<i", (value - _EPOCH).days)  # type: ignore[operator]
        else:
            raise ValueError(f"unsupported column kind {kind!r}")
        h = xxh64(data, h)
    return _signed(h)


def fact_key(cik: int, tag: str, taxonomy: str, period_end: date, qtrs: int, uom: str) -> int:
    return spark_xxhash64(
        ("int", cik),
        ("str", tag),
        ("str", taxonomy),
        ("date", period_end),
        ("int", qtrs),
        ("str", uom),
    )


def fact_id(key: int, accession: str, nine_month_accession: str | None = None) -> int:
    """A real fact: (key, accession). A derived Q4 also carries the 9M parent's accession."""
    return spark_xxhash64(("long", key), ("str", accession), ("str", nine_month_accession))
