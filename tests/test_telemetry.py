from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_metrics_endpoint():

    response = client.get("/metrics")

    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]


def test_request_counter():

    client.get("/health")

    response = client.get("/metrics")

    assert "scoring_requests_total" in response.text
    assert 'endpoint="/health"' in response.text
    assert 'code="200"' in response.text


def test_request_duration():

    client.get("/health")

    response = client.get("/metrics")

    assert "scoring_duration_seconds_bucket" in response.text
    assert "scoring_duration_seconds_sum" in response.text
    assert "scoring_duration_seconds_count" in response.text


def test_metrics_exclusion():

    response = client.get("/metrics")

    assert 'endpoint="/metrics"' not in response.text


def test_metrics_unknown_endpoint():

    client.get("/unknown-test-endpoint")

    response = client.get("/metrics")

    assert 'endpoint="other"' in response.text
    assert 'code="404"' in response.text
    assert "unknown-test-endpoint" not in response.text
