"""U-12: browser access to the internal workspace."""

import os

from playwright.sync_api import expect


def test_u12_masuk_dan_keluar(local_app):
    page, base_url = local_app
    page.context.clear_cookies()
    page.goto(f"{base_url}/tenders?q=papan")
    expect(page.get_by_role("heading", name="Masuk", level=1)).to_be_visible()
    expect(page.get_by_role("navigation")).to_have_count(0)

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
