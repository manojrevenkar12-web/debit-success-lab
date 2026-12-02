"""Vertex AI over REST: online prediction from an endpoint, and submitting the monthly retraining pipeline."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx


class Vertex:
    def __init__(self, project: str, region: str, token: Callable[[], str], *, transport: httpx.BaseTransport | None = None) -> None:
        self.project, self.region, self.token = project, region, token
        self.base = f"https://{region}-aiplatform.googleapis.com/v1/projects/{project}/locations/{region}"
        self.http = httpx.Client(transport=transport, timeout=30.0)

    def _h(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token()}"}

    def predict(self, endpoint_id: str, instances: list[list[float]]) -> list[float]:
        """Probabilities from a deployed classifier (positive class)."""
        r = self.http.post(f"{self.base}/endpoints/{endpoint_id}:predict", headers=self._h(), json={"instances": instances})
        r.raise_for_status()
        preds = r.json()["predictions"]
        return [float(p[-1]) if isinstance(p, list) else float(p) for p in preds]

    def run_pipeline(self, display_name: str, template_uri: str, params: dict[str, Any], service_account: str) -> str:
        body = {
            "displayName": display_name,
            "templateUri": template_uri,
            "serviceAccount": service_account,
            "runtimeConfig": {"parameterValues": params},
        }
        r = self.http.post(f"{self.base}/pipelineJobs", headers=self._h(), json=body)
        r.raise_for_status()
        return str(r.json()["name"])
