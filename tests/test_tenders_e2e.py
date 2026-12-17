"""U-03–U-06, U-20, dan U-21 dengan paket dari `python -m app.demo`."""

import re
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Locator, Page, expect

OPEN_PACKAGE = "Pembuatan papan nama gedung kuliah"
MISSING_HPS_PACKAGE = "Pengadaan reagen laboratorium"
EVALUATION_PACKAGE = "Perbaikan jalan akses kampus"
UB = "https://silapetro.ub.ac.id/"
UPI = "https://sipbaja.upi.edu/umum"


def tender_search(page: Page) -> Locator:
    return page.get_by_role("searchbox", name="Cari tender", exact=True)


def search(page: Page, term: str) -> None:
    box = tender_search(page)
    box.fill(term)
    box.press("Enter")


def tender_links(page: Page) -> Locator:
    return page.get_by_role("table", name="Daftar tender").get_by_role("link")


def tender_row(page: Page, code: str) -> Locator:
    return page.get_by_role("row").filter(has=page.get_by_text(code, exact=True))


def open_tender(page: Page, code: str, title: str) -> None:
    tender_row(page, code).get_by_role("link", name=title, exact=True).click()
    expect(page.get_by_role("heading", name=title, level=1)).to_be_visible()


def expect_portal(page: Page, url: str) -> None:
    link = page.get_by_role("link", name="Buka portal resmi")
    expect(link).to_be_visible()
    expect(link).to_have_attribute("href", url)


def test_u03_u04_u06_data_dan_riwayat_tender(local_app):
    page, base_url = local_app
    page.goto(f"{base_url}/tenders")
    search(page, OPEN_PACKAGE)
    expect(tender_links(page)).to_have_text([OPEN_PACKAGE, OPEN_PACKAGE])
    ub = tender_row(page, "DEMO-UB-01")
    upi = tender_row(page, "DEMO-UPI-01")
    expect(ub.get_by_text("Universitas Brawijaya", exact=True)).to_be_visible()
    expect(
        upi.get_by_text("Universitas Pendidikan Indonesia", exact=True)
    ).to_be_visible()
    expect(upi.get_by_text("Pemeriksaan gagal", exact=True)).to_be_visible()

    open_tender(page, "DEMO-UPI-01", OPEN_PACKAGE)
    upi_path = urlsplit(page.url).path
    expect_portal(page, UPI)
    expect(page.get_by_text("Terbuka", exact=True)).to_be_visible()
    warning = page.get_by_role("status")
    expect(warning).to_contain_text("Pemeriksaan terakhir gagal")
    expect(warning).to_contain_text("Simulasi portal tidak merespons.")
    expect(warning).to_contain_text("Data terakhir yang tersedia tetap ditampilkan.")
    expect(page.get_by_text(re.compile(r"^Rp\s*285\.000\.000$"))).to_be_visible()
    expect(
        page.get_by_role("main").get_by_text(re.compile(r"WIB$")).first
    ).to_be_visible()

    page.get_by_role("link", name="Kembali ke semua tender").click()
    open_tender(page, "DEMO-UB-01", OPEN_PACKAGE)
    assert urlsplit(page.url).path != upi_path
    expect_portal(page, UB)
    expect(page.get_by_text("2 versi · 3 pemeriksaan", exact=True)).to_be_visible()
    expect(page.get_by_text("Versi 2", exact=True)).to_be_visible()
    expect(page.get_by_text("Versi 1", exact=True)).to_be_visible()
    expect(
        page.get_by_text(re.compile(r"^Batas pendaftaran · .+ WIB → .+ WIB$"))
    ).to_be_visible()

    search(page, MISSING_HPS_PACKAGE)
    expect(tender_links(page)).to_have_text([MISSING_HPS_PACKAGE, MISSING_HPS_PACKAGE])
    expect(
        tender_row(page, "DEMO-UB-02").get_by_text("Belum dinilai", exact=True)
    ).to_be_visible()
    open_tender(page, "DEMO-UB-02", MISSING_HPS_PACKAGE)
    hps = page.get_by_text("Harga perkiraan sendiri (HPS)", exact=True)
    expect(hps.locator("+ dd")).to_have_text("Belum diketahui")
    expect_portal(page, UB)


@pytest.mark.parametrize(
    ("code", "title", "stage", "reason"),
    [
        (
            "DEMO-UB-02",
            MISSING_HPS_PACKAGE,
            "Selesai",
            "Tahap resmi menunjukkan pendaftaran telah berakhir.",
        ),
        (
            "DEMO-UB-03",
            EVALUATION_PACKAGE,
            "Evaluasi penawaran",
            "Batas pendaftaran telah lewat.",
        ),
    ],
)
def test_u05_status_pendaftaran_mengikuti_detail(local_app, code, title, stage, reason):
    page, base_url = local_app
    page.goto(f"{base_url}/tenders")
    search(page, title)
    expect(tender_row(page, code).get_by_text("Tutup", exact=True)).to_be_visible()
    open_tender(page, code, title)
    expect(page.get_by_text("Tutup", exact=True)).to_be_visible()
    expect(
        page.get_by_text("Tahap di daftar", exact=True).locator("+ dd")
    ).to_have_text("Dalam proses")
    expect(
        page.get_by_text("Tahap di detail", exact=True).locator("+ dd")
    ).to_have_text(stage)
    expect(page.get_by_text(reason, exact=True)).to_be_visible()


def test_u20_pencarian_global_memulihkan_daftar_dari_detail(local_app):
    page, base_url = local_app
    page.goto(base_url)
    expect(
        page.get_by_role("heading", name="Sumber pengadaan", level=1)
    ).to_be_visible()
    search(page, "Universitas")
    expect(page.get_by_text("18 tender", exact=True)).to_be_visible()
    expect(page).to_have_url(f"{base_url}/tenders?q=Universitas")

    page.get_by_label("Lokasi", exact=True).fill("Malang")
    page.get_by_role("button", name="Terapkan filter").click()
    expect(page.get_by_text("16 tender", exact=True)).to_be_visible()
    page.get_by_role("combobox", name="Urutkan", exact=True).select_option(
        label="Judul A–Z"
    )
    expect(tender_links(page).first).to_have_text("Jasa kebersihan gedung perkuliahan")

    page.get_by_role("link", name="Halaman berikutnya").click()
    expect(page.get_by_text("11–16 dari 16 tender", exact=True)).to_be_visible()
    expect(tender_links(page).first).to_have_text("Pengawasan pembangunan laboratorium")
    listing = page.url
    assert parse_qs(urlsplit(listing).query) == {
        "q": ["Universitas"],
        "location": ["Malang"],
        "sort": ["title"],
        "page": ["2"],
    }

    title = "Pengawasan pembangunan laboratorium"
    tender_links(page).first.click()
    expect(page.get_by_role("heading", name=title, level=1)).to_be_visible()
    assert re.fullmatch(r"/tenders/[^/]+", urlsplit(page.url).path)
    expect_portal(page, UB)
    page.reload()
    expect(page.get_by_role("heading", name=title, level=1)).to_be_visible()

    page.get_by_role("link", name="Kembali ke semua tender").click()
    expect(page).to_have_url(listing)
    expect(tender_search(page)).to_have_value("Universitas")
    expect(page.get_by_label("Lokasi", exact=True)).to_have_value("Malang")
    expect(page.get_by_role("combobox", name="Urutkan", exact=True)).to_have_value(
        "title"
    )
    expect(page.get_by_text("11–16 dari 16 tender", exact=True)).to_be_visible()
    expect(tender_links(page).first).to_have_text(title)


def expect_within_width(page: Page, locator: Locator) -> None:
    expect(locator).to_be_visible()
    assert locator.evaluate(
        """element => {
            const box = element.getBoundingClientRect();
            return box.left >= 0 && box.right <= document.documentElement.clientWidth;
        }"""
    )
    assert page.evaluate("document.documentElement.scrollWidth") == page.evaluate(
        "document.documentElement.clientWidth"
    )


@pytest.mark.parametrize("width", [1280, 375], ids=["desktop", "ponsel"])
@pytest.mark.parametrize("theme", ["light", "dark"], ids=["terang", "gelap"])
def test_u21_tampilan_responsif_dan_fokus(local_app, width, theme):
    page, base_url = local_app
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(f"{base_url}/tenders")
    expect(page.get_by_role("heading", name="Semua tender", level=1)).to_be_visible()

    if theme == "dark":
        page.get_by_role("button", name="Gunakan tema gelap").click()
    theme_label = "Gunakan tema terang" if theme == "dark" else "Gunakan tema gelap"
    expect(page.get_by_role("button", name=theme_label)).to_be_visible()
    expect(page.locator("[data-theme]")).to_have_attribute("data-theme", theme)

    if width == 375:
        nav_toggle = page.get_by_role("button", name="Buka navigasi")
    else:
        nav_toggle = page.get_by_role("button", name="Ciutkan navigasi")
    nav_toggle.focus()
    page.keyboard.press("Tab")
    page.keyboard.press("Shift+Tab")
    expect(nav_toggle).to_be_focused()
    expect(nav_toggle).to_have_css("outline-style", "solid")
    page.keyboard.press("Enter")
    if width == 375:
        drawer = page.get_by_role("dialog", name="Navigasi")
        expect(drawer.get_by_role("link", name="Semua tender")).to_be_visible()
        page.keyboard.press("Escape")
        expect(drawer).to_be_hidden()
        expect(nav_toggle).to_be_focused()
    else:
        expect(page.get_by_role("button", name="Perluas navigasi")).to_be_focused()
        expect(page.get_by_role("link", name="Semua tender")).to_be_visible()

    search(page, OPEN_PACKAGE)
    ub = tender_row(page, "DEMO-UB-01")
    upi = tender_row(page, "DEMO-UPI-01")
    expect_within_width(page, ub.get_by_text("Terbuka", exact=True))
    expect_within_width(page, ub.get_by_role("link", name=OPEN_PACKAGE))
    expect_within_width(page, ub.get_by_text(re.compile(r"WIB$")))
    expect_within_width(page, ub.get_by_text("Belum dinilai", exact=True))
    expect_within_width(page, upi.get_by_text("Pemeriksaan gagal", exact=True))
    expect_within_width(page, page.get_by_role("button", name="Terapkan filter"))

    search(page, MISSING_HPS_PACKAGE)
    expect_within_width(
        page, tender_row(page, "DEMO-UB-02").get_by_text("Tutup", exact=True)
    )
    open_tender(page, "DEMO-UB-02", MISSING_HPS_PACKAGE)
    expect_within_width(
        page, page.get_by_role("heading", name=MISSING_HPS_PACKAGE, level=1)
    )
    expect_within_width(page, page.get_by_role("link", name="Buka portal resmi"))
    expect(page.locator("[data-theme]")).to_have_attribute("data-theme", theme)
