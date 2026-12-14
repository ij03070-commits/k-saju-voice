"""The old Render address hands every page view to ksajuvoice.com.

Search results, mailed links and old posts still point at
`k-saju-voice.onrender.com`. Those views must arrive at the registered domain
permanently, with the path and the query intact — while the health check and the
payment webhooks keep answering where they are watched.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

LEGACY = "https://k-saju-voice.onrender.com"
DOMAIN = "https://ksajuvoice.com"


def test_the_old_address_hands_the_front_page_to_the_domain(app_module):
    with TestClient(app_module.app, base_url=LEGACY, follow_redirects=False) as client:
        response = client.get("/")
    assert response.status_code == 301
    assert response.headers["location"] == f"{DOMAIN}/"


def test_the_path_and_the_query_travel_unchanged(app_module):
    with TestClient(app_module.app, base_url=LEGACY, follow_redirects=False) as client:
        response = client.get("/bazi-calculator?utm_source=test")
    assert response.status_code == 301
    assert response.headers["location"] == f"{DOMAIN}/bazi-calculator?utm_source=test"


def test_a_deeper_page_keeps_its_own_address(app_module):
    with TestClient(app_module.app, base_url=LEGACY, follow_redirects=False) as client:
        report = client.get("/report/abc123")
        sitemap = client.get("/sitemap.xml")
    assert report.status_code == 301
    assert report.headers["location"] == f"{DOMAIN}/report/abc123"
    assert sitemap.status_code == 301
    assert sitemap.headers["location"] == f"{DOMAIN}/sitemap.xml"


def test_head_moves_like_get(app_module):
    with TestClient(app_module.app, base_url=LEGACY, follow_redirects=False) as client:
        response = client.head("/")
    assert response.status_code == 301
    assert response.headers["location"] == f"{DOMAIN}/"


def test_the_health_check_stays_where_render_watches_it(app_module):
    with TestClient(app_module.app, base_url=LEGACY, follow_redirects=False) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "location" not in response.headers


def test_the_api_keeps_answering_on_the_host_the_processors_know(app_module):
    # A webhook posted at the old address must reach the handler, not a redirect:
    # a 301 on a POST body would lose the sale.
    with TestClient(app_module.app, base_url=LEGACY, follow_redirects=False) as client:
        response = client.post("/api/webhook/gumroad", json={})
    assert response.status_code != 301
    assert "location" not in response.headers


def test_the_registered_domain_serves_its_own_pages(app_module):
    with TestClient(app_module.app, base_url=DOMAIN, follow_redirects=False) as client:
        home = client.get("/")
        calculator = client.get("/bazi-calculator")
    assert home.status_code == 200
    assert calculator.status_code == 200


def test_the_test_client_host_and_localhost_are_left_alone(app_module):
    # pytest's own host, a developer's machine and a bare address: none of them
    # is the old public one, so none of them is moved.
    with TestClient(app_module.app, follow_redirects=False) as client:
        assert client.get("/").status_code == 200
    for base in ("http://localhost:8000", "http://127.0.0.1:8000", "http://testserver"):
        with TestClient(app_module.app, base_url=base, follow_redirects=False) as client:
            assert client.get("/").status_code == 200, base


def test_the_proxy_header_names_the_host_the_browser_asked_for(app_module):
    # Behind Render's TLS terminator the Host header is the internal one and the
    # browser's own name arrives in X-Forwarded-Host, port and case included.
    with TestClient(app_module.app, base_url="http://127.0.0.1:10000",
                    follow_redirects=False) as client:
        response = client.get("/bazi-compatibility",
                              headers={"X-Forwarded-Host": "K-Saju-Voice.onrender.com:443"})
    assert response.status_code == 301
    assert response.headers["location"] == f"{DOMAIN}/bazi-compatibility"
