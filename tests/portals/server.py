"""Synthetic portals for load tests. The Host header selects one of 54 behaviours."""

import json
import re
import time
from collections import Counter
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

import pymupdf

PER_PAGE = 10
# The public inventory found mostly readable pages, some dynamic ones and some failures.
KINDS = (
    ["static"] * 26
    + ["dynamic"] * 12
    + ["pdf"] * 5
    + ["news"] * 2
    + ["locked"] * 3
    + ["error"] * 3
    + ["slow"] * 2
    + ["large"]
)
visits = Counter()
lock = Lock()


def kind(number: int) -> str:
    return KINDS[number - 1]


def page_count(number: int) -> int:
    return 60 if kind(number) == "large" else 1 + number % 3


def make_pdf() -> bytes:
    document = pymupdf.open()
    for number in range(12):
        page = document.new_page()
        for line in range(45):
            page.insert_text(
                (40, 50 + line * 16), f"KAK {number}-{line} " + "uji " * 18
            )
    return document.tobytes()


PDF = make_pdf()


def packages(number: int, page: int, visit: int) -> list[dict]:
    """Every visit changes one deadline per page and publishes one new package."""
    count = PER_PAGE + (visit - 1 if page == 1 else 0)
    return [
        {
            "code": f"P{number:02}-{page:02}-{index:02}",
            "title": f"Pengadaan papan nama {number}-{page}-{index}",
            "path": f"/paket/{page}/{index}",
        }
        for index in range(1, count + 1)
    ]


class Portal(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        match = re.match(r"portal-(\d\d)\.", self.headers.get("Host", ""))
        if not match:
            return self.send(404, "")
        number = int(match[1])
        path = self.path
        with lock:
            if path == "/":
                visits[number] += 1
            visit = max(visits[number], 1)
        # A stable delay between 0.15 and 1.15 seconds for each address.
        digest = sha256(f"{number}{path}".encode()).digest()
        time.sleep(30 if kind(number) == "slow" else 0.15 + digest[0] / 255)
        self.reply(number, kind(number), path, visit)

    def reply(self, number: int, kind: str, path: str, visit: int) -> None:
        if kind == "error":
            return self.send(500, "galat")
        if kind == "locked":
            return self.send(200, "<form><input type='password'></form>")
        if path == "/kak.pdf":
            return self.send(200, PDF, "application/pdf")
        if path == "/data.json":
            return self.send(
                200, json.dumps(packages(number, 1, visit)), "application/json"
            )
        if path.startswith("/paket/"):
            return self.detail(number, kind, path, visit)
        if kind == "news" and path == "/":
            return self.send(200, "<h1>Berita</h1><a href='/daftar'>Daftar Lelang</a>")
        if kind == "dynamic":
            return self.send(200, DYNAMIC)
        page = int(path.partition("hal=")[2] or 1)
        rows = "".join(
            f"<tr><td>{item['code']}</td><td><a href='{item['path']}'>{item['title']}</a></td></tr>"
            for item in packages(number, page, visit)
        )
        following = (
            f"<a href='?hal={page + 1}'>Berikutnya</a>"
            if page < page_count(number)
            else ""
        )
        self.send(200, TABLE.format(rows=rows) + following + FILLER)

    def detail(self, number: int, kind: str, path: str, visit: int) -> None:
        page, index = map(int, path.split("/")[2:])
        day = 10 + (visit if index == 1 else 0)
        link = "<a href='/kak.pdf'>Kerangka Acuan Kerja</a>" if kind == "pdf" else ""
        self.send(
            200,
            f"<dl><dt>Kode Tender</dt><dd>P{number:02}-{page:02}-{index:02}</dd>"
            f"<dt>Nilai HPS</dt><dd>Rp {index * 1_000_000}</dd>"
            f"<dt>Batas Penawaran</dt><dd>{day} Januari 2027</dd></dl>{link}{FILLER}",
        )

    def send(self, status: int, body: str | bytes, content_type="text/html") -> None:
        data = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args) -> None:
        pass


TABLE = "<table><tr><th>Kode Tender</th><th>Nama Paket</th></tr>{rows}</table>"
# Real pages carry menus and markup around the useful part.
FILLER = "<footer>" + "<div class='menu'>Informasi layanan</div>" * 1500 + "</footer>"
DYNAMIC = (
    "<div id='isi'>Memuat data</div><script>"
    "fetch('/data.json').then(r=>r.json()).then(rows=>{"
    "document.getElementById('isi').innerHTML="
    "'<table><tr><th>Kode Tender</th><th>Nama Paket</th></tr>'+rows.map(p=>"
    "`<tr><td>${p.code}</td><td><a href='${p.path}'>${p.title}</a></td></tr>`"
    ").join('')+'</table>'})</script>"
)

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 80), Portal).serve_forever()
