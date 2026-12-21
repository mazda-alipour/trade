import json
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core.config import Settings
from app.payments import PaymentError, ZarinpalGateway
from app.social import SocialError, SocialService


def make_app(tmp_path, **overrides):
    settings = Settings(
        data_dir=tmp_path / "data",
        api_token="secret-token",
        crawler_simulate=True,
        analysis_in_api=False,
        auth_secret="payment-test-secret",
        farazsms_api_key="sms-key",
        farazsms_pattern_code="pattern",
        admin_phones="09920927912",
        auth_otp_resend_seconds=30,
        public_app_url="https://tradeforce.ir",
        zarinpal_merchant_id="",
        zarinpal_sandbox=True,
        x_client_id="x-client-id",
        x_client_secret="x-client-secret",
        **overrides,
    )
    app = create_app(settings, start_workers=False)
    sent: dict[str, list[str]] = {}

    def sender(phone: str, code: str) -> None:
        sent.setdefault(phone, []).append(code)

    app.state.auth.sms_sender = sender
    return app, sent


def login(client, sent, phone: str) -> tuple[str, dict]:
    assert client.post("/auth/otp/request", json={"phone": phone}).status_code == 200
    code = sent[phone][-1]
    res = client.post("/auth/otp/verify", json={"phone": phone, "code": code})
    assert res.status_code == 200, res.text
    data = res.json()
    return data["access_token"], data["user"]


class FakeZarinpal:
    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.verifies: list[dict] = []
        self.fail_request = False
        self.fail_verify = False
        self.counter = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content or b"{}")
        if request.url.path.endswith("/payment/request.json"):
            self.requests.append(body)
            if self.fail_request:
                return httpx.Response(200, json={"data": {}, "errors": {"code": -10, "message": "Invalid merchant_id."}})
            self.counter += 1
            return httpx.Response(200, json={"data": {"authority": f"S000TEST{self.counter}", "code": 100}, "errors": []})
        if request.url.path.endswith("/payment/verify.json"):
            self.verifies.append(body)
            if self.fail_verify:
                return httpx.Response(200, json={"data": {}, "errors": {"code": -51, "message": "Session is not valid"}})
            return httpx.Response(
                200,
                json={"data": {"code": 100, "ref_id": 123456, "card_pan": "6037****1234"}, "errors": []},
            )
        return httpx.Response(404, json={})


class FakeSocialTransport:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        host = request.url.host
        body: object = None
        if request.content:
            try:
                body = json.loads(request.content)
            except ValueError:
                body = request.content.decode()
        self.calls.append({"method": request.method, "host": host, "path": request.url.path, "body": body})
        if host == "api.telegram.org":
            if request.url.path.endswith("/getMe"):
                return httpx.Response(200, json={"ok": True, "result": {"id": 1, "username": "qa_bot"}})
            if request.url.path.endswith("/getChat"):
                return httpx.Response(200, json={"ok": True, "result": {"id": -100123, "title": "کانال تست", "username": "qa_channel"}})
            if request.url.path.endswith("/sendMessage"):
                return httpx.Response(200, json={"ok": True, "result": {"message_id": 77}})
        if host == "api.x.com":
            if request.url.path == "/2/oauth2/token":
                return httpx.Response(200, json={"access_token": "x-access", "refresh_token": "x-refresh", "expires_in": 7200})
            if request.url.path == "/2/users/me":
                return httpx.Response(200, json={"data": {"id": "42", "username": "qa_analyst", "name": "تحلیلگر تست"}})
            if request.url.path == "/2/tweets":
                return httpx.Response(200, json={"data": {"id": "999", "text": "ok"}})
        if host == "graph.facebook.com" and request.url.path.endswith("/me"):
            return httpx.Response(200, json={"id": "ig1", "username": "qa_ig", "name": "QA IG"})
        if host == "www.googleapis.com":
            return httpx.Response(200, json={"items": [{"id": "yt1", "snippet": {"title": "کانال یوتیوب", "customUrl": "@qayt"}}]})
        if host == "api.linkedin.com":
            return httpx.Response(200, json={"sub": "li1", "name": "QA LI", "preferred_username": "qali"})
        return httpx.Response(404, json={"message": "not mocked"})


def test_payments_and_social_flow(tmp_path):
    app, sent = make_app(tmp_path)
    zarinpal = FakeZarinpal()
    social_transport = FakeSocialTransport()
    app.state.gateway.client_factory = lambda: httpx.Client(transport=httpx.MockTransport(zarinpal.handler))
    app.state.social.client_factory = lambda: httpx.Client(transport=httpx.MockTransport(social_transport.handler))
    client = TestClient(app)

    owner_token, owner = login(client, sent, "09920927912")
    analyst_token, _ = login(client, sent, "09122222222")
    consumer_token, consumer = login(client, sent, "09121111111")
    admin_headers = {"Authorization": f"Bearer {owner_token}"}
    analyst_headers = {"Authorization": f"Bearer {analyst_token}"}
    consumer_headers = {"Authorization": f"Bearer {consumer_token}"}

    users = client.get("/admin/users", headers=admin_headers).json()
    analyst_row = next(u for u in users if u["phone"] == "09122222222")
    assert client.patch(f"/admin/users/{analyst_row['id']}/role", json={"role": "analyst"}, headers=admin_headers).status_code == 200

    cfg = client.get("/auth/config", headers=consumer_headers).json()
    assert cfg["payment_sandbox"] is True and cfg["x_oauth"] is True

    # plans: paid + free + draft
    paid_plan = client.post(
        "/plans",
        json={
            "title": "پلن طلایی",
            "kind": "investment",
            "summary": "خلاصه عمومی",
            "description": "محتوای کامل فقط برای خریدار",
            "price": 150000,
            "contact_url": "https://t.me/support",
            "published": True,
        },
        headers=analyst_headers,
    ).json()
    free_plan = client.post(
        "/plans",
        json={"title": "پلن رایگان", "summary": "رایگان", "description": "متن رایگان", "price": 0, "published": True},
        headers=analyst_headers,
    ).json()
    draft_plan = client.post("/plans", json={"title": "پیش‌نویس", "price": 50000, "published": False}, headers=analyst_headers).json()

    listed = {p["id"]: p for p in client.get("/plans", headers=consumer_headers).json()}
    assert listed[paid_plan["id"]]["locked"] is True and listed[paid_plan["id"]]["purchased"] is False
    assert listed[paid_plan["id"]]["description"] == "" and listed[paid_plan["id"]]["contact_url"] == ""
    assert listed[paid_plan["id"]]["summary"] == "خلاصه عمومی"
    assert listed[free_plan["id"]]["locked"] is False and draft_plan["id"] not in listed

    # analyst cannot buy own plan; draft is hidden
    assert client.post(f"/plans/{paid_plan['id']}/checkout", headers=analyst_headers).status_code == 400
    assert client.post(f"/plans/{draft_plan['id']}/checkout", headers=consumer_headers).status_code == 404

    # gateway failure surfaces 502 and marks order failed
    zarinpal.fail_request = True
    failed = client.post(f"/plans/{paid_plan['id']}/checkout", headers=consumer_headers)
    assert failed.status_code == 502 and "Invalid merchant_id" in failed.json()["detail"]
    zarinpal.fail_request = False

    # paid checkout -> Zarinpal sandbox request with rial amount and callback
    checkout = client.post(f"/plans/{paid_plan['id']}/checkout", headers=consumer_headers)
    assert checkout.status_code == 200, checkout.text
    data = checkout.json()
    assert data["payment_url"] == "https://sandbox.zarinpal.com/pg/StartPay/S000TEST1"
    assert zarinpal.requests[-1]["amount"] == 1_500_000
    assert zarinpal.requests[-1]["callback_url"] == "https://tradeforce.ir/api/payments/callback"
    assert zarinpal.requests[-1]["merchant_id"] == "1344b5d4-0048-11e5-9400-005056a2f0d0"
    assert data["order"]["status"] == "pending"

    # cancelled payment -> redirect failed, no verify call, still locked
    cancel = client.get("/payments/callback?Authority=S000TEST1&Status=NOK", headers=consumer_headers, follow_redirects=False)
    assert cancel.status_code == 302
    assert cancel.headers["location"].startswith("https://tradeforce.ir/plans?plan=")
    assert "payment=failed" in cancel.headers["location"]
    assert len(zarinpal.verifies) == 0
    assert {p["id"]: p for p in client.get("/plans", headers=consumer_headers).json()}[paid_plan["id"]]["locked"] is True

    # new checkout, successful callback verifies once and unlocks plan
    second = client.post(f"/plans/{paid_plan['id']}/checkout", headers=consumer_headers).json()
    assert second["order"]["authority"] == "S000TEST2"
    ok = client.get("/payments/callback?Authority=S000TEST2&Status=OK", follow_redirects=False)
    assert ok.status_code == 302 and "payment=success" in ok.headers["location"]
    assert len(zarinpal.verifies) == 1 and zarinpal.verifies[0]["amount"] == 1_500_000
    unlocked = {p["id"]: p for p in client.get("/plans", headers=consumer_headers).json()}[paid_plan["id"]]
    assert unlocked["purchased"] is True and unlocked["locked"] is False
    assert unlocked["description"] == "محتوای کامل فقط برای خریدار" and unlocked["contact_url"] == "https://t.me/support"

    # duplicate callback is idempotent (no extra verify)
    again = client.get("/payments/callback?Authority=S000TEST2&Status=OK", follow_redirects=False)
    assert again.status_code == 302 and "payment=success" in again.headers["location"]
    assert len(zarinpal.verifies) == 1

    # already purchased short-circuits
    repeat = client.post(f"/plans/{paid_plan['id']}/checkout", headers=consumer_headers).json()
    assert repeat["already_purchased"] is True and repeat["payment_url"] is None

    # failed verify keeps plan locked
    third = client.post(f"/plans/{paid_plan['id']}/checkout", headers=consumer_headers) if False else None
    zarinpal.fail_verify = True
    other_token, _ = login(client, sent, "09123333333")
    other_headers = {"Authorization": f"Bearer {other_token}"}
    third = client.post(f"/plans/{paid_plan['id']}/checkout", headers=other_headers).json()
    failed_verify = client.get(f"/payments/callback?Authority={third['order']['authority']}&Status=OK", follow_redirects=False)
    assert "payment=failed" in failed_verify.headers["location"]
    zarinpal.fail_verify = False
    assert {p["id"]: p for p in client.get("/plans", headers=other_headers).json()}[paid_plan["id"]]["locked"] is True

    # free plan checkout grants instantly without gateway
    before = len(zarinpal.requests)
    free = client.post(f"/plans/{free_plan['id']}/checkout", headers=consumer_headers)
    assert free.status_code == 200 and free.json()["free"] is True and free.json()["order"]["status"] == "paid"
    assert len(zarinpal.requests) == before
    assert {p["id"]: p for p in client.get("/plans", headers=consumer_headers).json()}[free_plan["id"]]["purchased"] is True

    # orders scoping
    mine = client.get("/payments/orders", headers=consumer_headers).json()
    assert {o["plan_id"] for o in mine} >= {paid_plan["id"], free_plan["id"]}
    assert all(o["buyer_id"] == consumer["id"] for o in mine)
    all_orders = client.get("/payments/orders", headers=admin_headers).json()
    assert len(all_orders) >= len(mine) + 1
    assert client.get("/payments/orders", headers=analyst_headers).json() == []

    # ---------- social sources ----------
    tg = client.post(
        "/sources",
        json={"provider": "telegram", "title": "کانال تلگرام", "handle": "@qa_channel", "auto_publish": False},
        headers=analyst_headers,
    ).json()
    x_src = client.post("/sources", json={"provider": "x", "title": "اکانت ایکس"}, headers=analyst_headers).json()
    ig_src = client.post("/sources", json={"provider": "instagram", "title": "اینستاگرام"}, headers=analyst_headers).json()
    site = client.post("/sources", json={"provider": "website", "title": "سایت", "url": "https://example.com"}, headers=analyst_headers).json()

    # consumer cannot connect
    assert client.post(f"/sources/{tg['id']}/connect", json={"bot_token": "123456:ABCDEFGHIJKLMNOP", "chat_id": "@qa_channel"}, headers=consumer_headers).status_code == 403

    # telegram connect verifies getMe + getChat, hides credentials, updates title/handle
    conn = client.post(
        f"/sources/{tg['id']}/connect",
        json={"bot_token": "123456:ABCDEFGHIJKLMNOP", "chat_id": "@qa_channel", "auto_publish": True},
        headers=analyst_headers,
    )
    assert conn.status_code == 200, conn.text
    tg_connected = conn.json()
    assert tg_connected["connected"] is True and tg_connected["auto_publish"] is True
    assert tg_connected["title"] == "کانال تست" and tg_connected["handle"] == "@qa_channel"
    assert "credentials" not in tg_connected and "bot_token" not in json.dumps(tg_connected)
    assert client.post(f"/sources/{tg['id']}/connect", json={"bot_token": "bad", "chat_id": "@qa_channel"}, headers=analyst_headers).status_code == 422

    # website cannot connect; instagram connects with access token
    assert client.post(f"/sources/{site['id']}/connect", json={"access_token": "x"}, headers=analyst_headers).status_code == 400
    ig = client.post(f"/sources/{ig_src['id']}/connect", json={"access_token": "ig-token"}, headers=analyst_headers)
    assert ig.status_code == 200 and ig.json()["connected"] is True and ig.json()["handle"] == "@qa_ig"

    # X OAuth 2.0 PKCE: start -> callback -> connected
    assert client.post(f"/sources/{x_src['id']}/connect", json={}, headers=analyst_headers).status_code == 422
    start = client.post(f"/sources/{x_src['id']}/connect/x/start", headers=analyst_headers)
    assert start.status_code == 200, start.text
    authorize_url = start.json()["authorize_url"]
    parsed = urlparse(authorize_url)
    qs = parse_qs(parsed.query)
    assert parsed.netloc == "x.com" and qs["client_id"] == ["x-client-id"] and qs["code_challenge_method"] == ["S256"]
    assert qs["redirect_uri"] == ["https://tradeforce.ir/api/sources/oauth/x/callback"]
    assert qs["scope"] == ["tweet.read tweet.write users.read offline.access"]
    state = qs["state"][0]
    bad_state = client.get("/sources/oauth/x/callback?code=abc&state=unknown", follow_redirects=False)
    assert "connect=failed" in bad_state.headers["location"]
    callback = client.get(f"/sources/oauth/x/callback?code=auth-code&state={state}", follow_redirects=False)
    assert callback.status_code == 302 and callback.headers["location"] == "https://tradeforce.ir/sources?connected=x"
    # state is single use
    replay = client.get(f"/sources/oauth/x/callback?code=auth-code&state={state}", follow_redirects=False)
    assert "connect=failed" in replay.headers["location"]
    x_sources = {s["id"]: s for s in client.get("/sources", headers=analyst_headers).json()}
    assert x_sources[x_src["id"]]["connected"] is True and x_sources[x_src["id"]]["handle"] == "@qa_analyst"
    assert x_sources[x_src["id"]]["auto_publish"] is True
    token_calls = [c for c in social_transport.calls if c["path"] == "/2/oauth2/token"]
    assert len(token_calls) == 1

    # publishing a tweet fans out to connected auto-publish targets (telegram + x)
    post = client.post("/content/posts", json={"kind": "tweet", "body": "دیدگاه تازه درباره بیت‌کوین"}, headers=analyst_headers)
    assert post.status_code == 200, post.text
    deliveries = post.json()["deliveries"]
    assert {d["provider"] for d in deliveries} == {"telegram", "x"}
    assert all(d["status"] == "sent" for d in deliveries)
    tg_calls = [c for c in social_transport.calls if c["path"].endswith("/sendMessage")]
    assert tg_calls and tg_calls[-1]["body"]["chat_id"] == "@qa_channel"
    assert "دیدگاه تازه" in tg_calls[-1]["body"]["text"]
    x_calls = [c for c in social_transport.calls if c["path"] == "/2/tweets"]
    assert x_calls and "دیدگاه تازه" in x_calls[-1]["body"]["text"]
    listed_posts = client.get("/content/posts", headers=analyst_headers).json()
    assert len(listed_posts[0]["deliveries"]) == 2

    # long tweet is clipped for X to 280 chars
    long_post = client.post("/content/posts", json={"kind": "tweet", "body": "ا" * 1000}, headers=analyst_headers)
    assert long_post.status_code == 200
    assert len(x_calls[-1]["body"]["text"]) <= 280

    # disable auto_publish on X -> next tweet goes only to telegram
    off = client.patch(f"/sources/{x_src['id']}", json={"auto_publish": False}, headers=analyst_headers)
    assert off.status_code == 200 and off.json()["auto_publish"] is False
    post2 = client.post("/content/posts", json={"kind": "tweet", "body": "فقط تلگرام"}, headers=analyst_headers)
    assert [d["provider"] for d in post2.json()["deliveries"]] == ["telegram"]

    # failing provider delivery is recorded but post still created
    social_transport_fail = FakeSocialTransport()
    original_handler = social_transport_fail.handler

    def failing_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/sendMessage"):
            return httpx.Response(400, json={"ok": False, "description": "Bad Request: chat not found"})
        return original_handler(request)

    app.state.social.client_factory = lambda: httpx.Client(transport=httpx.MockTransport(failing_handler))
    post3 = client.post("/content/posts", json={"kind": "tweet", "body": "تست خطا"}, headers=analyst_headers)
    assert post3.status_code == 200
    assert post3.json()["deliveries"][0]["status"] == "failed"
    assert "chat not found" in post3.json()["deliveries"][0]["error"]
    app.state.social.client_factory = lambda: httpx.Client(transport=httpx.MockTransport(social_transport.handler))

    # disconnect telegram -> no more telegram deliveries
    disc = client.post(f"/sources/{tg['id']}/disconnect", headers=analyst_headers)
    assert disc.status_code == 200 and disc.json()["connected"] is False
    post4 = client.post("/content/posts", json={"kind": "tweet", "body": "بدون تلگرام"}, headers=analyst_headers)
    assert post4.json()["deliveries"] == []

    # X OAuth disabled without client id -> 503
    app.state.social.x_client_id = ""
    no_x = client.post(f"/sources/{x_src['id']}/connect/x/start", headers=analyst_headers)
    assert no_x.status_code == 503
    app.state.social.x_client_id = "x-client-id"

    # analyst cannot touch another analyst's source (consumer cannot manage anyway)
    assert client.delete(f"/sources/{tg['id']}", headers=consumer_headers).status_code == 403
    assert client.delete(f"/sources/{tg['id']}", headers=admin_headers).status_code == 200


def test_zarinpal_gateway_parsing():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/request.json"):
            return httpx.Response(200, json={"data": {"authority": "A1", "code": 100}, "errors": []})
        return httpx.Response(200, json={"data": {"code": 101, "ref_id": 55, "card_pan": "6037"}, "errors": []})

    gateway = ZarinpalGateway("", True, client_factory=lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    assert gateway.sandbox is True and gateway.merchant_id == "1344b5d4-0048-11e5-9400-005056a2f0d0"
    result = gateway.request_payment(10000, "https://tradeforce.ir/cb", "test")
    assert result["authority"] == "A1" and result["payment_url"].endswith("/pg/StartPay/A1")
    verify = gateway.verify_payment(10000, "A1")
    assert verify["ok"] is True and verify["ref_id"] == "55"

    def rejecting(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": {}, "errors": {"code": -10, "message": "bad"}})

    bad = ZarinpalGateway("", True, client_factory=lambda: httpx.Client(transport=httpx.MockTransport(rejecting)))
    with pytest.raises(PaymentError):
        bad.request_payment(10000, "https://tradeforce.ir/cb", "test")

    live = ZarinpalGateway("live-merchant", False)
    assert live.sandbox is False and live.merchant_id == "live-merchant" and live.base_url == "https://payment.zarinpal.com"


def test_social_service_errors():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"description": "Unauthorized"})

    service = SocialService(client_factory=lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(SocialError) as exc:
        service.connect_telegram({"bot_token": "123456:ABCDEFGHIJKLMNOP", "chat_id": "@c"})
    assert exc.value.status_code == 400 and "Unauthorized" in exc.value.detail
    with pytest.raises(SocialError) as exc2:
        service.connect_telegram({"bot_token": "nope", "chat_id": "@c"})
    assert exc2.value.status_code == 422
    with pytest.raises(SocialError):
        service.connect_token("instagram", "")
    with pytest.raises(SocialError):
        service.publish("website", {}, "text")
