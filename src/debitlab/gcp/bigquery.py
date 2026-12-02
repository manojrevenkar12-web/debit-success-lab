"""BigQuery over REST: parameterised queries (jobs.query), paging through results, rows as dicts."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import httpx

BASE = "https://bigquery.googleapis.com/bigquery/v2"


def _param(name: str, value: Any) -> dict[str, Any]:
    kind = (
        "INT64"
        if isinstance(value, int) and not isinstance(value, bool)
        else "FLOAT64"
        if isinstance(value, float)
        else "DATE"
        if hasattr(value, "isoformat")
        else "STRING"
    )
    v = value.isoformat() if hasattr(value, "isoformat") else str(value)
    return {"name": name, "parameterType": {"type": kind}, "parameterValue": {"value": v}}


def _convert(v: Any, kind: str) -> Any:
    if v is None:
        return None
    if kind in ("INTEGER", "INT64"):
        return int(v)
    if kind in ("FLOAT", "FLOAT64", "NUMERIC"):
        return float(v)
    if kind in ("BOOLEAN", "BOOL"):
        return v == "true"
    return v


class BigQuery:
    def __init__(
        self,
        project: str,
        token: Callable[[], str],
        *,
        location: str = "EU",
        transport: httpx.BaseTransport | None = None,
        timeout_ms: int = 60_000,
    ) -> None:
        self.project, self.token, self.location, self.timeout_ms = project, token, location, timeout_ms
        self.http = httpx.Client(transport=transport, timeout=timeout_ms / 1000 + 10)

    def _h(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token()}"}

    def query(self, sql: str, params: dict[str, Any] | None = None, page_size: int = 10_000) -> Iterator[dict[str, Any]]:
        body = {
            "query": sql,
            "useLegacySql": False,
            "location": self.location,
            "timeoutMs": self.timeout_ms,
            "maxResults": page_size,
            "parameterMode": "NAMED",
            "queryParameters": [_param(k, v) for k, v in (params or {}).items()],
        }
        r = self.http.post(f"{BASE}/projects/{self.project}/queries", headers=self._h(), json=body)
        r.raise_for_status()
        res = r.json()
        job = res["jobReference"]["jobId"]
        while not res.get("jobComplete", False):
            res = self._page(job, None, page_size)
        fields = [(f["name"], f["type"]) for f in res["schema"]["fields"]]
        while True:
            for row in res.get("rows", []):
                yield {name: _convert(cell.get("v"), kind) for (name, kind), cell in zip(fields, row["f"], strict=True)}
            token = res.get("pageToken")
            if not token:
                return
            res = self._page(job, token, page_size)

    def _page(self, job: str, token: str | None, page_size: int) -> dict[str, Any]:
        params: dict[str, Any] = {"location": self.location, "maxResults": page_size, "timeoutMs": self.timeout_ms}
        if token:
            params["pageToken"] = token
        r = self.http.get(f"{BASE}/projects/{self.project}/queries/{job}", headers=self._h(), params=params)
        r.raise_for_status()
        out: dict[str, Any] = r.json()
        return out
