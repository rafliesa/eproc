"""U-11 and U-12: two simulated vendor portals behind the real crawler."""

from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import PortalSession, TenderVersion
from app.modules.jobs import enqueue_due, run_one
from app.modules.portal_access import open_access, parse_cookie
from app.scraping import runner
from app.scraping.http_types import Document, FetchError

LOGIN = '<form><input name="user"><input type="password"></form>'
LIST = """<table><tr><th>Kode Tender</th><th>Nama Paket</th></tr>
<tr><td>P1</td><td><a href="/publik">Papan nama</a></td></tr>
<tr><td>P2</td><td><a href="/privat">Pagar kantor</a></td></tr></table>"""


def detail(hps):
    return f"<table><tr><th>Nilai HPS</th><td>Rp {hps}</td></tr></table>"


class Portals:
    """Serve public pages to everyone and private pages to the matching cookie."""

    def __init__(self):
        self.pages = {}
        self.sessions = {}
        self.sent = []
        self.locked = LOGIN
        self.before = lambda url: None

    def add(self, name, cookie, hps, *, locked_list=False):
        origin = f"https://{name}.example.org"
        self.sessions[origin] = cookie
        self.pages |= {
            origin + "/": (LIST, locked_list),
            origin + "/publik": (detail(1000), False),
            origin + "/privat": (detail(hps), True),
        }
        return origin + "/"

    def fetcher(self, source):
        def fetch(url, cookie=None):
            self.before(url)
            self.sent.append((url, cookie))
            if url not in self.pages:
                raise FetchError("http_status")
            body, private = self.pages[url]
            origin = url[: url.index("/", 8)]
            if private and (cookie is None or cookie != self.sessions[origin]):
                body = self.locked
            return Document(url, body.encode(), "text/html")

        return fetch

    def cookies(self, origin):
        return [cookie for url, cookie in self.sent if url.startswith(origin)]


@pytest.fixture
def portals(monkeypatch):
    fake = Portals()
    monkeypatch.setenv("PORTAL_SESSION_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(runner, "SafeFetcher", fake.fetcher)
    monkeypatch.setattr(runner, "MIN_INTERVAL", 0)
    return fake


def register(client, url):
    return client.post("/api/sources", json={"url": url}).json()["id"]


def connect(client, source_id, cookie):
    return client.put(f"/api/sources/{source_id}/access", json={"cookie": cookie})


def run_all(database, at=None):
    at = at or datetime.now(UTC)
    enqueue_due(database, at)
    while run_one(database, runner.check_portal, lambda: at):
        pass


def source(client, source_id):
    [item] = [
        item
        for item in client.get("/api/sources").json()["items"]
        if item["id"] == source_id
    ]
    return item


def packages(client, source_id):
    response = client.get("/api/tenders", params={"source_id": source_id})
    return {item["code"]: item for item in response.json()["items"]}


def test_locked_detail_opens_after_connecting_and_survives_expiry(
    client, database, portals
):
    url = portals.add("satu", "sid=benar", 5000)
    source_id = register(client, url)
    run_all(database)
    item = source(client, source_id)
    assert item["access"] is None
    assert item["coverage"]["status"] == "partial"
    assert item["coverage"]["locked_count"] == 1
    found = packages(client, source_id)
    assert found["P1"]["hps"] == 1000
    assert found["P2"]["detail_status"] == "access_required"
    assert found["P2"]["hps"] is None

    response = connect(client, source_id, " Cookie: sid=benar; ")
    assert response.status_code == 200
    assert response.json()["status"] == "connected"
    assert "benar" not in response.text
    portals.sent.clear()
    run_all(database, datetime.now(UTC))
    # Public pages stay anonymous. The cookie is used for the locked page only.
    assert [entry for entry in portals.sent if entry[1]] == [
        (url + "privat", "sid=benar")
    ]
    item = source(client, source_id)
    assert item["coverage"]["status"] == "complete"
    assert item["coverage"]["locked_count"] == 0
    found = packages(client, source_id)
    assert found["P2"]["hps"] == 5000
    assert found["P2"]["restricted"] is True
    assert found["P1"]["restricted"] is False

    portals.sessions[url[:-1]] = "sid=baru"
    run_all(database, datetime.now(UTC) + timedelta(hours=7))
    item = source(client, source_id)
    assert item["access"]["status"] == "expired"
    assert item["coverage"]["locked_count"] == 1
    found = packages(client, source_id)
    assert found["P2"]["hps"] == 5000
    assert found["P2"]["restricted"] is True
    assert found["P2"]["detail_status"] == "access_required"
    with Session(database) as session:
        assert session.get(PortalSession, source_id).secret is None

    portals.sent.clear()
    run_all(database, datetime.now(UTC) + timedelta(hours=14))
    assert not any(cookie for _, cookie in portals.sent)
    assert connect(client, source_id, "sid=baru").json()["status"] == "connected"
    run_all(database, datetime.now(UTC) + timedelta(hours=15))
    assert source(client, source_id)["coverage"]["status"] == "complete"


def test_fully_locked_portal_and_isolated_disconnect(client, database, portals):
    first_url = portals.add("pertama", "sid=aaa", 7000, locked_list=True)
    second_url = portals.add("kedua", "sid=bbb", 8000, locked_list=True)
    first, second = register(client, first_url), register(client, second_url)
    run_all(database)
    assert source(client, first)["coverage"]["status"] == "access_required"
    assert packages(client, first) == {}

    connect(client, first, "sid=aaa")
    connect(client, second, "sid=bbb")
    portals.sent.clear()
    run_all(database)
    assert set(portals.cookies(first_url)) == {None, "sid=aaa"}
    assert set(portals.cookies(second_url)) == {None, "sid=bbb"}
    assert packages(client, first)["P2"]["hps"] == 7000
    assert packages(client, second)["P2"]["hps"] == 8000
    # A login-only list makes all of its packages private, including open details.
    assert packages(client, first)["P1"]["restricted"] is True

    assert client.delete(f"/api/sources/{first}/access").status_code == 204
    assert client.delete(f"/api/sources/{first}/access").status_code == 204
    portals.sent.clear()
    run_all(database, datetime.now(UTC) + timedelta(hours=7))
    assert set(portals.cookies(first_url)) == {None}
    assert "sid=bbb" in portals.cookies(second_url)
    assert source(client, first)["access"] is None
    assert source(client, second)["access"]["status"] == "connected"
    assert packages(client, first)["P2"]["hps"] == 7000


def test_disconnect_during_check_stops_further_use(client, database, portals):
    url = portals.add("jalan", "sid=aktif", 9000, locked_list=True)
    source_id = register(client, url)
    connect(client, source_id, "sid=aktif")

    def disconnect(target):
        if target.endswith("/publik"):
            client.delete(f"/api/sources/{source_id}/access")

    portals.before = disconnect
    run_all(database)
    used = [target for target, cookie in portals.sent if cookie]
    assert used == [url]
    assert packages(client, source_id)["P2"]["hps"] is None


def test_interactive_verification_stops_after_one_private_request(
    client, database, portals
):
    url = portals.add("otp", "sid=otp", 9000, locked_list=True)
    portals.sessions[url[:-1]] = "sid=lain"
    source_id = register(client, url)
    connect(client, source_id, "sid=otp")
    portals.locked = '<h1>Verifikasi</h1><form><input name="otp"></form>'
    run_all(database)
    assert len([cookie for _, cookie in portals.sent if cookie]) == 1
    item = source(client, source_id)
    assert item["access"]["status"] == "verification_required"
    assert item["coverage"]["status"] == "access_required"


def test_old_check_cannot_reject_or_read_a_reconnected_session(
    client, database, portals
):
    source_id = register(client, portals.add("ganti", "sid=2", 1))
    connect(client, source_id, "sid=1")
    old = open_access(database, source_id, lambda: datetime.now(UTC))
    assert old.cookie() == "sid=1"
    connect(client, source_id, "sid=2")
    assert old.cookie() is None
    old.reject("expired")
    current = open_access(database, source_id, lambda: datetime.now(UTC))
    assert current.cookie() == "sid=2"
    later = datetime.now(UTC) + timedelta(days=8)
    assert open_access(database, source_id, lambda: later) is None
    assert source(client, source_id)["access"]["status"] == "expired"


def test_secret_is_encrypted_and_bound_to_its_source(client, database, portals):
    first = register(client, portals.add("a", "x=1", 1))
    second = register(client, portals.add("b", "x=2", 1))
    connect(client, first, "x=rahasia")
    connect(client, second, "x=2")
    with Session(database) as session, session.begin():
        secret = session.get(PortalSession, first).secret
        assert "rahasia" not in secret
        session.execute(
            update(PortalSession)
            .where(PortalSession.source_id == second)
            .values(secret=secret)
        )
    access = open_access(database, second, lambda: datetime.now(UTC))
    assert access.cookie() is None


def test_rejected_connections(client, database, portals, monkeypatch):
    source_id = register(client, portals.add("a", "x=1", 1))
    for value in ("", "tanpa-nilai", "a=1\r\nHost: x", "a=" + "x" * 9000, "a=é"):
        response = connect(client, source_id, value)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "invalid_access"
    response = client.put(
        f"/api/sources/{source_id}/access", json={"cookies": "rahasia"}
    )
    assert response.status_code == 422
    assert "rahasia" not in response.text
    missing = connect(client, "7b5da3b3-b236-4310-976a-b385dd590ebf", "a=1")
    assert missing.status_code == 404
    plain = register(client, "http://tanpa-tls.example.org/")
    assert connect(client, plain, "a=1").status_code == 409
    monkeypatch.delenv("PORTAL_SESSION_KEY")
    assert connect(client, source_id, "a=1").status_code == 503
    with Session(database) as session:
        assert session.scalars(select(PortalSession)).all() == []
        assert session.scalars(select(TenderVersion)).all() == []


def test_cookie_header_is_normalized():
    assert parse_cookie("cookie:  a=1;b=x=y ; ") == "a=1; b=x=y"
