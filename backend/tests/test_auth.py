"""U-12: anonymous visitors are rejected and sessions can be revoked."""

import io
import sys
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import set_password as command
from app.api import session as routes
from app.main import app
from app.models import AppAccount, AppSession
from app.modules import auth
from app.modules.tenders import utc_now

PASSWORD = "papan nama kantor cabang"


def save_password(engine, password=PASSWORD):
    with Session(engine) as session, session.begin():
        auth.set_password(session, password)


def sign_in(client, password=PASSWORD, **kwargs):
    return client.post("/api/session", json={"password": password}, **kwargs)


def test_every_route_except_login_and_logout_rejects_anonymous(anonymous):
    checked = set()
    for path, operations in app.openapi()["paths"].items():
        for method in operations:
            if (method, path) in {("post", "/api/session"), ("delete", "/api/session")}:
                continue
            url = path.replace("{id}", "7b5da3b3-b236-4310-976a-b385dd590ebf")
            response = anonymous.request(method, url)
            assert response.status_code == 401, (method, path)
            assert response.json()["error"]["code"] == "auth_required"
            checked.add((method, path))
    assert len(checked) >= 8


def test_login_cookie_logout_and_reuse(anonymous, database):
    assert sign_in(anonymous).status_code == 409
    save_password(database)
    rejected = sign_in(anonymous, "kata sandi yang salah")
    assert rejected.status_code == 401
    assert "set-cookie" not in rejected.headers

    accepted = sign_in(anonymous)
    assert accepted.status_code == 204
    flags = accepted.headers["set-cookie"].lower()
    for flag in ("httponly", "secure", "samesite=strict", "path=/api"):
        assert flag in flags
    token = anonymous.cookies[routes.COOKIE_NAME]
    with Session(database) as session:
        assert token not in session.scalars(select(AppSession.token_hash)).all()
        assert PASSWORD not in session.get(AppAccount, 1).password_hash
    assert anonymous.get("/api/sources").status_code == 200
    assert anonymous.get("/api/session").status_code == 204

    assert anonymous.delete("/api/session").status_code == 204
    assert routes.COOKIE_NAME not in anonymous.cookies
    anonymous.cookies.set(routes.COOKIE_NAME, token)
    assert anonymous.get("/api/sources").status_code == 401


def test_expiry_and_password_change_end_sessions(anonymous, database, monkeypatch):
    save_password(database)
    sign_in(anonymous)
    now = utc_now()
    monkeypatch.setattr(routes, "utc_now", lambda: now + auth.SESSION_LIFETIME)
    assert anonymous.get("/api/sources").status_code == 401
    monkeypatch.setattr(routes, "utc_now", lambda: now + timedelta(days=1))
    assert anonymous.get("/api/sources").status_code == 200
    save_password(database, "kata sandi pengganti")
    assert anonymous.get("/api/sources").status_code == 401


def test_attempts_are_limited_and_input_is_not_echoed(anonymous, database):
    save_password(database)
    for value in ({"password": ""}, {"password": "x" * 2000}, {"kata": "rahasia"}):
        response = anonymous.post("/api/session", json=value)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "invalid_credentials"
    for _ in range(5):
        assert sign_in(anonymous, "salah").status_code == 401
    assert sign_in(anonymous).status_code == 429


def test_cross_site_change_is_rejected(anonymous, database):
    save_password(database)
    sign_in(anonymous)
    for site in ("cross-site", "same-site"):
        headers = {"Sec-Fetch-Site": site}
        assert sign_in(anonymous, headers=headers).status_code == 403
        response = anonymous.post("/api/sources/import", headers=headers)
        assert response.status_code == 403
    assert anonymous.get("/api/sources").json() == {"items": []}


def test_password_command_reads_standard_input(database, monkeypatch, capsys):
    monkeypatch.setattr(command, "get_engine", lambda: database)
    monkeypatch.setattr(sys, "stdin", io.StringIO("pendek\n"))
    with pytest.raises(SystemExit, match="minimal 12"):
        command.main()
    monkeypatch.setattr(sys, "stdin", io.StringIO(PASSWORD + "\n"))
    command.main()
    assert PASSWORD not in capsys.readouterr().out
    with Session(database) as session:
        assert auth.verify_password(session, PASSWORD)
