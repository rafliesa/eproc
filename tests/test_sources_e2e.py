"""U-01 dan U-02 pada aplikasi lokal dengan basis data uji kosong."""

import json
from pathlib import Path
from urllib.parse import urlsplit

from openpyxl import load_workbook
from playwright.sync_api import Page, Response, expect

SOURCES_API = "/api/sources"
SOURCE_COUNT = 54
URL_CASES = (19, 23, 31, 40, 48)
MANUAL_URL = "https://pengadaan.example.invalid/daftar?tahun=2026#/tender"


def api_response(response: Response, method: str, path: str = SOURCES_API) -> bool:
    return response.request.method == method and urlsplit(response.url).path == path


def read_sources(page: Page, base_url: str | None = None) -> list[dict]:
    with page.expect_response(lambda response: api_response(response, "GET")) as result:
        if base_url is None:
            page.reload()
        else:
            page.goto(base_url)
    response = result.value
    assert response.status == 200
    return response.json()["items"]


def import_excel(page: Page, *, created: int, existing: int) -> None:
    with page.expect_response(
        lambda response: api_response(response, "POST", f"{SOURCES_API}/import")
    ) as result:
        page.get_by_role("button", name="Impor Excel", exact=True).click()
    response = result.value
    assert response.status == 200
    assert response.json() == {
        "created": created,
        "existing": existing,
        "errors": [{"cell": "B34", "source_number": 33, "code": "invalid_url"}],
    }
    expect(page.get_by_text("B34")).to_be_visible()


def workbook_urls() -> dict[int, str]:
    workbook_path = Path(__file__).resolve().parents[1] / "Data" / "Data.xlsx"
    workbook = load_workbook(workbook_path, read_only=True)
    try:
        return {
            int(number): url
            for number, url in workbook["List tender"].iter_rows(
                min_row=2, max_row=56, max_col=2, values_only=True
            )
            if number != 33
        }
    finally:
        workbook.close()


def expect_source_link(page: Page, url: str) -> None:
    page.get_by_role("searchbox", name="Cari sumber", exact=True).fill(
        urlsplit(url).hostname
    )
    expect(page.locator(f"a[href={json.dumps(url)}]")).to_be_visible()


def fill_source_form(page: Page, url: str):
    page.get_by_role("button", name="Tambah URL", exact=True).click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("URL portal", exact=True).fill(url)
    return dialog


def submit_source(page: Page, url: str, *, status: int) -> dict:
    dialog = fill_source_form(page, url)
    with page.expect_response(
        lambda response: api_response(response, "POST")
    ) as result:
        dialog.get_by_role("button", name="Simpan sumber", exact=True).click()
    response = result.value
    assert response.status == status
    expect(dialog).to_be_hidden()
    return response.json()


def test_u01_u02_import_dan_tambah_sumber(local_app):
    page, base_url = local_app
    assert read_sources(page, base_url) == [], "Gunakan basis data uji kosong."
    expect(page.get_by_text("Belum ada sumber", exact=True)).to_be_visible()

    import_excel(page, created=SOURCE_COUNT, existing=0)
    sources = read_sources(page)
    by_number = {source["source_number"]: source for source in sources}
    by_id = {source["id"]: source for source in sources}
    assert len(sources) == len(by_id) == len(by_number) == SOURCE_COUNT
    assert all(isinstance(source_id, str) and source_id for source_id in by_id)
    expected_urls = workbook_urls()
    assert {
        number: source["url"] for number, source in by_number.items()
    } == expected_urls
    assert all(s["coverage"]["status"] == "queued" for s in sources)
    page.get_by_text("Dalam antrean", exact=True).first.click()
    details = page.get_by_role("dialog", name="Pemeriksaan sumber")
    expect(details.get_by_text("Belum diperiksa", exact=True)).to_be_visible()
    expect(details.get_by_role("link", name="Buka portal resmi")).to_have_attribute(
        "href", sources[0]["url"]
    )
    page.keyboard.press("Escape")
    expect(details).to_be_hidden()

    import_excel(page, created=0, existing=SOURCE_COUNT)
    assert {source["id"]: source for source in read_sources(page)} == by_id
    for number in URL_CASES:
        expect_source_link(page, expected_urls[number])

    duplicate_url = expected_urls[19]
    assert submit_source(page, duplicate_url, status=200) == {
        key: by_number[19][key] for key in ("id", "source_number", "url")
    }
    expect(page.get_by_text("sudah terdaftar")).to_be_visible()
    expect_source_link(page, duplicate_url)

    manual = submit_source(page, MANUAL_URL, status=201)
    assert isinstance(manual["id"], str) and manual["id"] and manual["id"] not in by_id
    assert manual["source_number"] is None
    assert manual["url"] == MANUAL_URL
    expect_source_link(page, MANUAL_URL)

    dialog = fill_source_form(page, "ftp://pengadaan.example.invalid/daftar")
    dialog.get_by_role("button", name="Simpan sumber", exact=True).click()
    expect(dialog.get_by_role("alert")).to_be_visible()
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()

    stored = {source["id"]: source for source in read_sources(page)}
    added = stored.pop(manual["id"])
    assert added.pop("coverage")["status"] == "queued"
    assert added.pop("access") is None
    assert added == manual
    assert stored == by_id
