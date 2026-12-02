import datetime as dt
import json

import httpx
from fastapi.testclient import TestClient

from debitlab.api.app import app
from debitlab.core.settings import ROOT
from debitlab.gcp.bigquery import BigQuery
from debitlab.gcp.vertex import Vertex

api = TestClient(app)


def test_bigquery_parameters_paging_and_types() -> None:
    seen = []
    schema = {"fields": [{"name": "collection_id", "type": "STRING"}, {"name": "k", "type": "INTEGER"}, {"name": "p", "type": "FLOAT"}]}

    def h(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.method == "POST":
            body = json.loads(req.content)
            assert body["useLegacySql"] is False and body["parameterMode"] == "NAMED"
            assert {"name": "run_date", "parameterType": {"type": "DATE"}, "parameterValue": {"value": "2026-12-01"}} in body[
                "queryParameters"
            ]
            assert {"name": "window_days", "parameterType": {"type": "INT64"}, "parameterValue": {"value": "14"}} in body["queryParameters"]
            return httpx.Response(200, json={"jobReference": {"jobId": "j1"}, "jobComplete": False})
        if "pageToken" not in str(req.url):
            return httpx.Response(
                200,
                json={"jobComplete": True, "schema": schema, "rows": [{"f": [{"v": "c1"}, {"v": "3"}, {"v": "0.5"}]}], "pageToken": "t2"},
            )
        return httpx.Response(200, json={"jobComplete": True, "schema": schema, "rows": [{"f": [{"v": "c2"}, {"v": "5"}, {"v": None}]}]})

    bq = BigQuery("proj", lambda: "tok", transport=httpx.MockTransport(h))
    rows = list(bq.query("SELECT 1", {"run_date": dt.date(2026, 12, 1), "window_days": 14}))
    assert rows == [{"collection_id": "c1", "k": 3, "p": 0.5}, {"collection_id": "c2", "k": 5, "p": None}]
    assert seen[0].url.path == "/bigquery/v2/projects/proj/queries" and seen[0].headers["authorization"] == "Bearer tok"


def test_retry_sql_matches_model_features() -> None:
    from debitlab.world.history import RETRY_FEATURES

    sql = (ROOT / "sql" / "retry_features.sql").read_text()
    for f in RETRY_FEATURES:
        name = {"k": "c.k", "amount": "AS amount", "category": "AS category", "attempt": None}.get(f, f)
        if name:
            assert name in sql, f


def test_vertex_predict_and_pipeline() -> None:
    def h(req: httpx.Request) -> httpx.Response:
        assert req.url.host == "europe-west1-aiplatform.googleapis.com"
        if req.url.path.endswith(":predict"):
            assert json.loads(req.content) == {"instances": [[1.0, 2.0]]}
            return httpx.Response(200, json={"predictions": [[0.7, 0.3]]})
        return httpx.Response(200, json={"name": "projects/p/locations/europe-west1/pipelineJobs/123"})

    v = Vertex("p", "europe-west1", lambda: "t", transport=httpx.MockTransport(h))
    assert v.predict("ep1", [[1.0, 2.0]]) == [0.3]
    assert v.run_pipeline("retrain", "gs://b/p.json", {"month": "2026-12"}, "sa@p.iam.gserviceaccount.com").endswith("/123")


def test_api_retry_plan_waits_for_payday_and_stops_when_hopeless() -> None:
    r = api.post(
        "/v1/retry-plan",
        json={
            "amount_eur": 49,
            "category": "saas",
            "charge_day": 28,
            "open_banking": {"days_since_payday_at_charge": 26, "cycle_days": 30, "balance_eur": 12},
        },
    )
    j = r.json()
    assert j["decision"] == "retry" and j["days_after_charge"] >= 4
    r2 = api.post("/v1/retry-plan", json={"amount_eur": 49, "category": "saas", "charge_day": 28, "last_retry_day": 14})
    assert r2.json()["decision"] == "stop"
    assert api.post("/v1/retry-plan", json={"amount_eur": -1, "category": "saas", "charge_day": 28}).status_code == 422


def test_api_mandates_scorecard_health() -> None:
    risky = {
        "name_match": 0.2,
        "mandates_on_account": 4,
        "email_age_days": 1,
        "amount_ratio": 1.8,
        "signup_hour": 3,
        "device_payers": 4,
        "account_age_days": 10,
        "category": "gym",
    }
    safe = {
        **risky,
        "name_match": 0.97,
        "mandates_on_account": 1,
        "email_age_days": 1500,
        "amount_ratio": 1.0,
        "signup_hour": 14,
        "device_payers": 1,
        "account_age_days": 2000,
    }
    assert api.post("/v1/mandates/decision", json=risky).json()["decision"] in ("step_up", "block")
    assert api.post("/v1/mandates/decision", json=safe).json()["decision"] == "approve"
    assert api.get("/healthz").json() == {"status": "ok"}
    assert "debitlab_decisions_total" in api.get("/metrics").text
    sc = api.get("/v1/scorecard")
    assert sc.status_code in (200, 404)


def test_pubsub_push_event() -> None:
    import base64

    data = base64.b64encode(json.dumps({"amount_eur": 35, "category": "gym", "charge_day": 1}).encode()).decode()
    r = api.post("/v1/events/failed-collection", json={"message": {"data": data, "messageId": "1"}, "subscription": "s"})
    assert r.status_code == 200 and r.json()["decision"] in ("retry", "stop")
    assert api.post("/v1/events/failed-collection", json={"message": {"data": "bm90IGpzb24="}}).status_code == 400
