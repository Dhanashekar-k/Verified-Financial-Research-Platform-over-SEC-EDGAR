"""Object storage for the ingestion path: the M2 stores plus listing, optional reads and typed JSON.

`open_storage("s3://bucket")` (Lambda, loader) or `open_storage("/some/dir")` (tests, laptop). The
tests run both against moto S3 and a temp directory.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from pipelines.common.object_store import LocalStore, S3Store, check_key

M = TypeVar("M", bound=BaseModel)


class Storage:
    """Thin facade; subclasses supply `_store`, `list_keys`, `delete`."""

    def exists(self, key: str) -> bool:
        raise NotImplementedError

    def put(self, key: str, data: bytes) -> None:
        raise NotImplementedError

    def get(self, key: str) -> bytes:
        raise NotImplementedError

    def uri(self, key: str) -> str:
        raise NotImplementedError

    def list_keys(self, prefix: str) -> list[str]:
        raise NotImplementedError

    def delete(self, key: str) -> None:
        raise NotImplementedError

    # -- typed helpers

    def get_optional(self, key: str) -> bytes | None:
        try:
            return self.get(key)
        except KeyError:
            return None

    def put_model(self, key: str, model: BaseModel) -> None:
        self.put(key, (model.model_dump_json(indent=2) + "\n").encode("utf-8"))

    def get_model(self, key: str, model_type: type[M]) -> M | None:
        raw = self.get_optional(key)
        return None if raw is None else model_type.model_validate_json(raw)

    def put_json(self, key: str, obj: Any) -> None:
        self.put(key, (json.dumps(obj, indent=2, sort_keys=True, default=str) + "\n").encode())


class S3Storage(Storage):
    def __init__(self, bucket: str, client: Any = None) -> None:
        self.bucket = bucket
        self._s3 = S3Store(bucket, client=client)
        self._client = self._s3._client

    def exists(self, key: str) -> bool:
        return self._s3.exists(key)

    def put(self, key: str, data: bytes) -> None:
        self._s3.put(key, data)

    def get(self, key: str) -> bytes:
        return self._s3.get(key)

    def uri(self, key: str) -> str:
        return self._s3.uri(key)

    def list_keys(self, prefix: str) -> list[str]:
        keys: list[str] = []
        for page in self._client.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=prefix
        ):
            keys.extend(o["Key"] for o in page.get("Contents", []))
        return sorted(keys)

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self.bucket, Key=check_key(key))


class LocalStorage(Storage):
    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)
        self._local = LocalStore(self.root)

    def exists(self, key: str) -> bool:
        return self._local.exists(key)

    def put(self, key: str, data: bytes) -> None:
        self._local.put(key, data)

    def get(self, key: str) -> bytes:
        return self._local.get(key)

    def uri(self, key: str) -> str:
        return self._local.uri(key)

    def list_keys(self, prefix: str) -> list[str]:
        if not self.root.is_dir():
            return []
        found = (
            p.relative_to(self.root).as_posix()
            for p in self._walk(self.root)
            if p.relative_to(self.root).as_posix().startswith(prefix)
        )
        return sorted(found)

    @staticmethod
    def _walk(root: Path) -> Iterator[Path]:
        for p in root.rglob("*"):
            if p.is_file() and not p.name.startswith("."):
                yield p

    def delete(self, key: str) -> None:
        (self.root / check_key(key)).unlink(missing_ok=True)


def open_storage(location: str) -> Storage:
    """`s3://bucket` (no prefix: keys are absolute within the bucket) or a local directory."""
    if location.startswith("s3://"):
        bucket = location[len("s3://") :].strip("/")
        if not bucket or "/" in bucket:
            raise ValueError(f"expected s3://<bucket> with no prefix, got {location!r}")
        return S3Storage(bucket)
    return LocalStorage(location)


def split_uri(uri: str) -> tuple[str, str]:
    """`s3://bucket/key` -> (bucket, key)."""
    rest = uri.removeprefix("s3://")
    bucket, _, key = rest.partition("/")
    return bucket, key
