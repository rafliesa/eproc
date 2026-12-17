"""U-11 and U-12: internal login and vendor account controls in the browser."""

import os
from uuid import uuid4

from playwright.sync_api import expect
from sqlalchemy import create_engine, text

LOCKED_HOST = "terkunci.example.org"


def locked_source() -> str:
    """Store the outcome of a check that found one locked package."""
    source_id = str(uuid4())
    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO sources (id, url, url_key) VALUES (:id, :url, :key)"),
            {"id": source_id, "url": f"https://{LOCKED_HOST}/", "key": source_id},
        )
        connection.execute(
            text(
                "INSERT INTO tender_checks"
                " (id, source_id, is_sample, checked_at, status, pages, locked_count)"
                " VALUES (:check, :id, false, now(), 'partial', 1, 1)"
            ),
            {"check": str(uuid4()), "id": source_id},
        )
    engine.dispose()
    return source_id


def test_u12_masuk_dan_keluar(local_app):
    page, base_url = local_app
    page.context.clear_cookies()
    page.goto(f"{base_url}/tenders?q=papan")
    expect(page.get_by_role("heading", name="Masuk", level=1)).to_be_visible()
    expect(page.get_by_role("navigation")).to_have_count(0)

    if folder := os.environ.get("E2E_SCREENSHOTS"):
        page.screenshot(path=f"{folder}/masuk.png")
    password = page.get_by_label("Kata sandi", exact=True)
    expect(password).to_be_focused()
    password.fill("bukan kata sandi")
    password.press("Enter")
    expect(page.get_by_role("alert")).to_have_text("Kata sandi tidak sesuai.")
    password.fill(os.environ["E2E_PASSWORD"])
    page.get_by_role("button", name="Masuk", exact=True).click()
    expect(page.get_by_role("heading", name="Semua tender", level=1)).to_be_visible()
    expect(page).to_have_url(f"{base_url}/tenders?q=papan")
    assert page.evaluate("document.cookie") == ""

    page.get_by_role("button", name="Keluar", exact=True).click()
    expect(page.get_by_role("heading", name="Masuk", level=1)).to_be_visible()
    page.reload()
    expect(page.get_by_role("heading", name="Masuk", level=1)).to_be_visible()
    assert page.request.get(f"{base_url}/api/tenders").status == 401


def test_u11_hubungkan_dan_putuskan_akun(local_app):
    page, base_url = local_app
    source_id = locked_source()
    page.set_viewport_size({"width": 375, "height": 720})
    page.goto(f"{base_url}/?q={LOCKED_HOST}")
    page.get_by_role("button", name=f"Sebagian · {LOCKED_HOST}").click()
    dialog = page.get_by_role("dialog", name="Pemeriksaan sumber")
    expect(dialog.get_by_text("1 detail paket memerlukan akun.")).to_be_visible()

    dialog.get_by_role("button", name="Hubungkan akun").click()
    dialog.get_by_label("Cookie sesi portal").fill("bukan cookie")
    dialog.get_by_role("button", name="Simpan sesi").click()
    expect(dialog.get_by_role("alert")).to_contain_text("tidak valid")
    dialog.get_by_label("Cookie sesi portal").fill("Cookie: sid=rahasia-uji")
    dialog.get_by_role("button", name="Simpan sesi").click()
    expect(dialog.get_by_text("Akun terhubung", exact=True)).to_be_visible()
    listing = page.request.get(f"{base_url}/api/sources")
    assert "rahasia-uji" not in listing.text()
    [stored] = [item for item in listing.json()["items"] if item["id"] == source_id]
    assert stored["access"]["status"] == "connected"
    assert dialog.evaluate("node => node.scrollWidth <= node.clientWidth")
    if folder := os.environ.get("E2E_SCREENSHOTS"):
        page.screenshot(path=f"{folder}/akun.png")

    dialog.get_by_role("button", name="Putuskan akun").click()
    expect(dialog.get_by_text("Akun vendor", exact=True)).to_be_visible()
