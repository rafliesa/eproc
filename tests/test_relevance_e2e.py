"""U-13 and U-21: recommendations from the local simulation."""

import os

from playwright.sync_api import expect


def test_peluang_relevansi_dan_pengaturan(local_app):
    page, base_url = local_app
    page.set_viewport_size({"width": 375, "height": 800})
    page.goto(f"{base_url}/peluang")
    table = page.get_by_role("table", name="Pendaftaran terbuka")
    rank = {"Tinggi": 0, "Sedang": 1, "Belum dinilai": 2, "Rendah": 3}
    expect(table.get_by_text("Tinggi", exact=True).first).to_be_visible()
    levels = table.locator(".relevance, .tender-unrated").all_text_contents()
    assert [rank[level] for level in levels] == sorted(rank[level] for level in levels)
    expect(page.get_by_role("heading", name="Jadwal perlu diperiksa")).to_be_visible()
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )
    folder = os.environ.get("E2E_SCREENSHOTS")
    if folder:
        page.set_viewport_size({"width": 1280, "height": 900})
        page.screenshot(path=f"{folder}/peluang.png")

    table.get_by_role("link").first.click()
    expect(page.get_by_text("Simulasi", exact=True)).to_be_visible()
    expect(page.get_by_text("Dasar penilaian", exact=True)).to_be_visible()
    if folder:
        page.screenshot(path=f"{folder}/relevansi.png", full_page=True)

    page.goto(f"{base_url}/pengaturan")
    expect(page.get_by_text("Simulasi lokal tanpa biaya")).to_be_visible()
    expect(page.get_by_text("Identitas visual")).to_be_visible()
    if folder:
        page.screenshot(path=f"{folder}/pengaturan.png")
