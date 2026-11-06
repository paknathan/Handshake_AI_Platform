"""
The six services together expose exactly the documented API, and no endpoint lives in two of them.
That is what lets the gateway route every path to exactly one service.
"""
import importlib

import pytest
from test_api_contract import EXPECTED

SERVICES = ["student", "company", "job", "application", "event", "assistant"]


def _routes(app):
    return {(m.upper(), p) for p, ms in app.openapi()["paths"].items() for m in ms if p != "/health"}


@pytest.fixture(scope="module")
def service_apps():
    return {name: importlib.import_module(f"apps.{name}").app for name in SERVICES}


def test_the_services_together_expose_exactly_the_documented_api(service_apps):
    union = set().union(*(_routes(a) for a in service_apps.values()))
    assert union == EXPECTED - {("GET", "/health")}


def test_no_endpoint_is_owned_by_two_services(service_apps):
    seen = {}
    for name, app in service_apps.items():
        for route in _routes(app):
            assert route not in seen, f"{route} is in both {seen[route]} and {name}"
            seen[route] = name


@pytest.mark.parametrize("name", SERVICES)
def test_every_service_has_its_own_health_check(service_apps, name):
    from fastapi.testclient import TestClient
    r = TestClient(service_apps[name]).get("/health")
    body = r.json()
    assert r.status_code == 200 and {"status": "ok", "pair": "05", "service": name}.items() <= body.items()
    # the assistant also says whether it can reach the services it depends on (here: no URLs set, so it runs in-process)
    assert body.get("platform") == ({"mode": "direct"} if name == "assistant" else None)


def test_services_accept_the_gateways_api_prefix(service_apps):
    """Behind the gateway every path arrives as /api/<path>; direct calls use the bare path."""
    from fastapi.testclient import TestClient
    c = TestClient(service_apps["job"])
    assert c.get("/jobs").status_code == c.get("/api/jobs").status_code == 401   # same route, same answer (not logged in)
