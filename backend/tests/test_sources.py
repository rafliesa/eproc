import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from secrets import token_urlsafe

import pytest
from sqlalchemy import text

from app.api import sources as routes

BACKEND = Path(__file__).resolve().parents[1]
ROW_ERRORS = [{"cell": "B34", "source_number": 33, "code": "invalid_url"}]
EXPECTED_URLS = {
    19: "https://smart.gep.com/publicrfx/pertamina?oloc=215#/",
    23: "https://rapid.kai.id/kai/portal.promise#lelangTable",
    31: "https://eproc.valeindonesia.co.id/#/pengumuman-pengadaan-client",
    40: "https://civd.skkmigas.go.id/index.jwebs#proclist",
    48: "https://www.bankntbsyariah.co.id/posts?slug=lelang-pengadaan&page=Lelang%20Pengadaan",
}


def test_openapi_matches_export(client):
    assert client.get("/openapi.json").json() == json.loads(
        (BACKEND / "openapi.json").read_text(encoding="utf-8")
    )


def test_workbook_import_and_resubmission(client, database):
    assert client.get("/api/sources").json() == {"items": []}

    first = client.post("/api/sources/import")
    assert first.status_code == 200
    assert first.json() == {"created": 54, "existing": 0, "errors": ROW_ERRORS}
    sources = client.get("/api/sources").json()["items"]
    assert len(sources) == len({source["id"] for source in sources}) == 54
    assert [row["source_number"] for row in sources] == [
        n for n in range(1, 56) if n != 33
    ]

    second = client.post("/api/sources/import")
    assert second.status_code == 200
    assert second.json() == {"created": 0, "existing": 54, "errors": ROW_ERRORS}
    assert client.get("/api/sources").json()["items"] == sources

    by_number = {item["source_number"]: item for item in sources}
    for number, url in EXPECTED_URLS.items():
        assert by_number[number]["url"] == url
        response = client.post("/api/sources", json={"url": url})
        assert response.status_code == 200
        assert response.json() == {
            key: value
            for key, value in by_number[number].items()
            if key not in {"coverage", "access"}
        }


def test_import_preserves_existing_manual_id_and_url(client, database):
    original = "HTTPS://SMART.GEP.COM/publicrfx/pertamina?oloc=215#/"
    manual = client.post("/api/sources", json={"url": f" {original} "})
    assert manual.status_code == 201
    assert manual.json()["source_number"] is None

    imported = client.post("/api/sources/import")
    assert imported.json() == {"created": 53, "existing": 1, "errors": ROW_ERRORS}
    existing = client.post("/api/sources", json={"url": EXPECTED_URLS[19]})
    assert existing.json() == {
        "id": manual.json()["id"],
        "source_number": 19,
        "url": original,
    }


def test_unique_source_under_concurrent_requests_and_long_url(client, database):
    url = "https://example.org/" + token_urlsafe(3200) + "?k=1#/daftar"

    def submit():
        return client.post("/api/sources", json={"url": url})

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = [
            future.result() for future in (pool.submit(submit), pool.submit(submit))
        ]

    assert sorted([first.status_code, second.status_code]) == [200, 201]
    assert first.json() == second.json()
    assert first.json()["url"] == url
    [item] = client.get("/api/sources").json()["items"]
    assert item.pop("coverage")["status"] == "queued"
    assert item.pop("access") is None
    assert item == first.json()

    for distinct_url in (
        url.replace("k=1", "k=2"),
        url.replace("#/daftar", "#/detail"),
    ):
        response = client.post("/api/sources", json={"url": distinct_url})
        assert response.status_code == 201


def test_failed_import_rolls_back(client, database):
    with database.begin() as connection:
        connection.execute(
            text(
                "ALTER TABLE sources ADD CONSTRAINT fail_import CHECK (source_number <> 40)"
            )
        )
    response = client.post("/api/sources/import")
    assert response.status_code == 503
    assert response.json() == routes.STORAGE_UNAVAILABLE
    assert client.get("/api/sources").json() == {"items": []}


@pytest.mark.parametrize(
    "value",
    [
        "file:///tmp/example",
        "https://user:secret@example.org/",
        "https://localhost/",
        "https://metadata.google.internal/",
        "https://169.254.169.254/",
        "https://127.1/",
        "https://0x7f000001/",
        "https://[::ffff:127.0.0.1]/",
        "https://example.org/?session_id=secret",
        "https://example.org/#/daftar?access_token=secret",
        "https://example.org/\x00",
        1,
    ],
)
def test_invalid_url_response_never_echoes_input(client, value):
    response = client.post("/api/sources", json={"url": value})
    assert response.status_code == 422
    assert response.json() == routes.INVALID_URL
