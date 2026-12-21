import urllib.parse

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core.config import Settings


def make_app(tmp_path):
    settings = Settings(
        data_dir=tmp_path / "data",
        api_token="secret-token",
        crawler_simulate=True,
        analysis_in_api=False,
        auth_secret="test-auth-secret",
        farazsms_api_key="sms-key",
        farazsms_pattern_code="pattern",
        google_client_id="client-id",
        google_client_secret="client-secret",
        google_redirect_uri="https://nimkaat.com/auth/google/callback",
    )
    app = create_app(settings, start_workers=False)
    sent: list[tuple[str, str]] = []
    app.state.auth.sms_sender = lambda phone, code: sent.append((phone, code))
    return app, sent


def test_phone_otp_login_and_session(tmp_path):
    app, sent = make_app(tmp_path)
    client = TestClient(app)

    cfg = client.get("/auth/config").json()
    assert cfg["phone_enabled"] is True
    assert cfg["google_enabled"] is True
    assert cfg["user"] is None

    bad = client.post("/auth/otp/request", json={"phone": "12345"}).json()
    assert "detail" in bad
    assert client.post("/auth/otp/request", json={"phone": "12345"}).status_code == 422

    res = client.post("/auth/otp/request", json={"phone": "09123456789"})
    assert res.status_code == 200 and res.json()["ok"] is True
    assert sent and sent[0][0] == "09123456789"
    code = sent[0][1]

    wrong = f"{(int(code) + 1) % 1000000:06d}"
    assert client.post("/auth/otp/verify", json={"phone": "09123456789", "code": wrong}).status_code == 400
    verify = client.post("/auth/otp/verify", json={"phone": "+98 912 345 6789", "code": code})
    assert verify.status_code == 200
    token = verify.json()["access_token"]
    assert verify.json()["user"]["phone"] == "09123456789"

    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/assets", headers=headers).status_code == 200
    assert client.get("/auth/me", headers=headers).json()["phone"] == "09123456789"
    assert client.get("/auth/config", headers=headers).json()["user"]["phone"] == "09123456789"
    assert client.get("/assets", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get("/assets", headers={"Authorization": "Bearer secret-token"}).status_code == 200

    assert client.post("/auth/logout", headers=headers).status_code == 200
    assert client.get("/assets", headers=headers).status_code == 401


def test_google_oauth_flow(tmp_path):
    app, _ = make_app(tmp_path)
    client = TestClient(app)
    auth = app.state.auth
    auth._check_allowlist = lambda **_: None

    url = client.get("/auth/google/url", params={"next": "/signals"}).json()["url"]
    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    assert query["redirect_uri"] == ["https://nimkaat.com/auth/google/callback"]
    state = query["state"][0]
    assert state.startswith("tf.")

    auth._exchange_google_code = lambda code: f"access-{code}"
    auth._fetch_google_userinfo = lambda token: {
        "email": "owner@example.com",
        "email_verified": True,
        "name": "Owner",
        "picture": "https://example.com/a.png",
    }
    res = client.post("/auth/google/exchange", json={"code": "abc123", "state": state})
    assert res.status_code == 200
    data = res.json()
    assert data["next"] == "/signals"
    assert data["user"]["email"] == "owner@example.com"
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    assert client.get("/assets", headers=headers).status_code == 200

    replay = client.post("/auth/google/exchange", json={"code": "abc123", "state": state})
    assert replay.status_code == 400


def test_google_register_requires_redirect_uri(tmp_path):
    app, _ = make_app(tmp_path)
    client = TestClient(app)
    app.state.auth.settings = Settings(
        data_dir=tmp_path / "data2",
        google_client_id="client-id",
        google_client_secret="client-secret",
        google_redirect_uri="",
    )
    assert client.get("/auth/config").json()["google_enabled"] is False
    assert client.get("/auth/google/url").status_code == 503
