from time import perf_counter

from fastapi import Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)


def install_metrics(app):

    registry = CollectorRegistry()

    requests_total = Counter(
        "scoring_requests",
        "Total number of HTTP requests",
        ["endpoint", "code"],
        registry=registry,
    )

    request_duration = Histogram(
        "scoring_duration_seconds",
        "HTTP request duration in seconds",
        ["endpoint"],
        buckets=(
            0.005, 0.01, 0.025, 0.05,
            0.1, 0.25, 0.5, 1, 2, 5
        ),
        registry=registry,
    )

    @app.middleware("http")
    async def collect_metrics(request, call_next):

        path = request.url.path

        if path == "/metrics":
            return await call_next(request)

        endpoint = (
            path if path in ("/health", "/predict")
            else "other"
        )

        start = perf_counter()
        status = 500

        try:
            response = await call_next(request)
            status = response.status_code
            return response

        finally:
            duration = perf_counter() - start

            requests_total.labels(
                endpoint=endpoint,
                code=str(status),
            ).inc()

            request_duration.labels(
                endpoint=endpoint,
            ).observe(duration)

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(
            content=generate_latest(registry),
            headers={"Content-Type": CONTENT_TYPE_LATEST},
        )
