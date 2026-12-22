from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core.config import Settings


def make_settings(tmp_path, **overrides):
    return Settings(
        data_dir=tmp_path / "data",
        api_token="secret-token",
        crawler_simulate=True,
        analysis_in_api=False,
        auth_secret="settings-test-secret",
        farazsms_api_key="env-sms-key",
        farazsms_pattern_code="env-pattern",
        farazsms_line_number="5000",
        admin_phones="09920927912,09920927913",
        auth_otp_resend_seconds=30,
        public_app_url="https://tradeforce.ir",
        **overrides,
    )


def make_app(tmp_path, **overrides):
    app = create_app(make_settings(tmp_path, **overrides), start_workers=False)
    sent: dict[str, list[str]] = {}
    app.state.auth.sms_sender = lambda phone, code: sent.setdefault(phone, []).append(code)
    return app, sent


def login(client, sent, phone):
    assert client.post("/auth/otp/request", json={"phone": phone}).status_code == 200
    res = client.post("/auth/otp/verify", json={"phone": phone, "code": sent[phone][-1]})
    assert res.status_code == 200, res.text
    data = res.json()
    return data["access_token"], data["user"]


def test_settings_admin_only_and_runtime_apply(tmp_path):
    app, sent = make_app(tmp_path)
    client = TestClient(app)
    admin_token, _ = login(client, sent, "09920927912")
    user_token, _ = login(client, sent, "09121111111")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    user_headers = {"Authorization": f"Bearer {user_token}"}

    assert client.get("/settings").status_code == 401
    assert client.get("/settings", headers=user_headers).status_code == 403
    assert client.put("/settings", json={"values": {}}, headers=user_headers).status_code == 403

    cfg = client.get("/auth/config", headers=admin_headers).json()
    assert "settings" in cfg["sections"]
    assert cfg["x_oauth"] is False and cfg["payment_sandbox"] is True

    data = client.get("/settings", headers=admin_headers).json()
    assert data["can_edit"] is True
    fields = {f["key"]: f for f in data["fields"]}
    assert fields["farazsms_api_key"]["value"] == "" and fields["farazsms_api_key"]["configured"] is True
    assert fields["farazsms_api_key"]["masked"]
    assert fields["farazsms_pattern_code"]["value"] == "env-pattern"
    assert fields["farazsms_pattern_code"]["source"] == "env"
    assert fields["zarinpal_sandbox"]["value"] is True
    assert fields["x_client_id"]["value"] == "" and fields["x_client_id"]["configured"] is False

    # validation
    assert client.put("/settings", json={"values": {"nope": "1"}}, headers=admin_headers).status_code == 422
    assert client.put("/settings", json={"values": {"public_app_url": "ftp://bad"}}, headers=admin_headers).status_code == 422
    assert client.put("/settings", json={"values": {"zarinpal_sandbox": "maybe"}}, headers=admin_headers).status_code == 422

    # update values; blank secret must not overwrite existing key
    saved = client.put(
        "/settings",
        json={
            "values": {
                "public_app_url": "https://panel.tradeforce.ir/",
                "zarinpal_merchant_id": "live-merchant-123",
                "zarinpal_sandbox": False,
                "farazsms_api_key": "",
                "farazsms_pattern_code": "new-pattern",
                "farazsms_pattern_variable": "code",
                "x_client_id": "x-id",
                "x_client_secret": "x-secret",
            }
        },
        headers=admin_headers,
    )
    assert saved.status_code == 200, saved.text
    body = saved.json()
    fields = {f["key"]: f for f in body["fields"]}
    assert fields["public_app_url"]["value"] == "https://panel.tradeforce.ir"
    assert fields["public_app_url"]["source"] == "override"
    assert fields["farazsms_api_key"]["configured"] is True and fields["farazsms_api_key"]["value"] == ""
    assert "x-secret" not in saved.text and "live-merchant-123" not in saved.text
    assert set(body["updated"]) >= {"public_app_url", "zarinpal_merchant_id", "x_client_id"}

    # runtime effects without restart
    assert app.state.settings.public_app_url == "https://panel.tradeforce.ir"
    assert app.state.gateway.sandbox is False and app.state.gateway.merchant_id == "live-merchant-123"
    assert app.state.gateway.base_url == "https://payment.zarinpal.com"
    assert app.state.social.x_client_id == "x-id" and app.state.social.x_client_secret == "x-secret"
    assert app.state.auth.settings.farazsms_pattern_code == "new-pattern"
    assert app.state.auth.settings.farazsms_pattern_variable == "code"
    assert app.state.auth.settings.farazsms_api_key == "env-sms-key"
    assert app.state.auth.phone_enabled is True
    cfg = client.get("/auth/config", headers=admin_headers).json()
    assert cfg["x_oauth"] is True and cfg["payment_sandbox"] is False
    assert cfg["public_app_url"] == "https://panel.tradeforce.ir"

    # clear secret -> falls back to env (empty)
    cleared = client.put("/settings", json={"values": {}, "clear": ["x_client_secret"]}, headers=admin_headers)
    assert cleared.status_code == 200
    assert app.state.social.x_client_secret == ""
    fields = {f["key"]: f for f in cleared.json()["fields"]}
    assert fields["x_client_secret"]["configured"] is False and fields["x_client_secret"]["source"] == "env"

    # persisted across restart with fresh env settings
    app2, sent2 = make_app(tmp_path)
    client2 = TestClient(app2)
    assert app2.state.settings.public_app_url == "https://panel.tradeforce.ir"
    assert app2.state.gateway.sandbox is False and app2.state.gateway.merchant_id == "live-merchant-123"
    assert app2.state.social.x_client_id == "x-id" and app2.state.social.x_client_secret == ""
    admin2, _ = login(client2, sent2, "09920927913")
    data2 = client2.get("/settings", headers={"Authorization": f"Bearer {admin2}"}).json()
    assert {f["key"]: f for f in data2["fields"]}["farazsms_pattern_code"]["value"] == "new-pattern"


def test_settings_requires_admin_role_even_with_section(tmp_path):
    app, sent = make_app(tmp_path)
    client = TestClient(app)
    admin_token, _ = login(client, sent, "09920927912")
    user_token, _ = login(client, sent, "09121111111")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    user_headers = {"Authorization": f"Bearer {user_token}"}

    # grant settings section to consumer: can view but cannot edit
    matrix = client.get("/admin/permissions", headers=admin_headers).json()
    sections = [s for s, allowed in matrix["matrix"]["consumer"].items() if allowed] + ["settings"]
    assert client.put("/admin/permissions/consumer", json={"sections": sections}, headers=admin_headers).status_code == 200

    view = client.get("/settings", headers=user_headers)
    assert view.status_code == 200 and view.json()["can_edit"] is False
    assert client.put("/settings", json={"values": {"public_app_url": "https://x.example"}}, headers=user_headers).status_code == 403
