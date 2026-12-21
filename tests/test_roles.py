from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core.config import Settings


def make_app(tmp_path):
    settings = Settings(
        data_dir=tmp_path / "data",
        api_token="secret-token",
        crawler_simulate=True,
        analysis_in_api=False,
        auth_secret="role-test-secret",
        farazsms_api_key="sms-key",
        farazsms_pattern_code="pattern",
        admin_phones="09920927912",
        auth_otp_resend_seconds=30,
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


def test_role_based_access_and_content(tmp_path):
    app, sent = make_app(tmp_path)
    client = TestClient(app)

    owner_token, owner = login(client, sent, "09920927912")
    assert owner["role"] == "admin"
    admin_headers = {"Authorization": f"Bearer {owner_token}"}

    consumer_token, consumer = login(client, sent, "09121111111")
    assert consumer["role"] == "consumer"
    consumer_headers = {"Authorization": f"Bearer {consumer_token}"}

    analyst_token, analyst = login(client, sent, "09122222222")
    assert analyst["role"] == "consumer"
    analyst_headers = {"Authorization": f"Bearer {analyst_token}"}

    # config reports role + effective sections
    cfg = client.get("/auth/config", headers=consumer_headers).json()
    assert cfg["user"]["role"] == "consumer"
    assert "signals" in cfg["sections"] and "analysis" not in cfg["sections"]

    # consumer: read-only signals, no management sections
    assert client.get("/signals", headers=consumer_headers).status_code == 200
    assert client.get("/crawler/groups", headers=consumer_headers).status_code == 403
    assert client.get("/crawler/tasks", headers=consumer_headers).status_code == 403
    assert client.get("/admin/users", headers=consumer_headers).status_code == 403
    assert client.post("/plans", json={"title": "x"}, headers=consumer_headers).status_code == 403
    assert client.post("/sources", json={"title": "x"}, headers=consumer_headers).status_code == 403

    # admin assigns analyst role
    users = client.get("/admin/users", headers=admin_headers).json()
    analyst_row = next(u for u in users if u["phone"] == "09122222222")
    updated = client.patch(f"/admin/users/{analyst_row['id']}/role", json={"role": "analyst"}, headers=admin_headers)
    assert updated.status_code == 200 and updated.json()["role"] == "analyst"

    # analyst: datasets (manual CSV + link) and analysis tasks scoped to owner
    ds = client.post(
        "/analysis/datasets",
        json={"name": "کامنت‌ها", "kind": "manual", "content": "text,label\nسلام,pos\nبد,neg"},
        headers=analyst_headers,
    )
    assert ds.status_code == 200, ds.text
    dataset = ds.json()
    assert dataset["rows_count"] == 2 and dataset["format"] == "csv"
    tasks = client.post(
        "/crawler/tasks",
        json={"name": "تحلیل داده من", "kind": "sentiment", "dataset_id": dataset["id"], "unit": "کامنت"},
        headers=analyst_headers,
    )
    assert tasks.status_code == 200, tasks.text
    task = tasks.json()
    assert task["owner_id"] == analyst_row["id"] and task["total_items"] == 2 and task["dataset_id"] == dataset["id"]
    listed = client.get("/crawler/tasks", headers=analyst_headers).json()
    assert [t["id"] for t in listed] == [task["id"]]
    # other users cannot see or act on analyst's task/dataset
    assert client.get(f"/crawler/tasks/{task['id']}", headers=consumer_headers).status_code == 403
    admin_detail = client.get(f"/crawler/tasks/{task['id']}", headers=admin_headers).json()
    assert admin_detail["id"] == task["id"]

    # analyst: plans, tweets, blog posts, sources
    plan = client.post(
        "/plans",
        json={"title": "پلن سه ماهه", "kind": "investment", "price": 1500000, "summary": "s", "published": True},
        headers=analyst_headers,
    )
    assert plan.status_code == 200
    draft = client.post("/plans", json={"title": "پیش‌نویس", "published": False}, headers=analyst_headers).json()
    consumer_plans = client.get("/plans", headers=consumer_headers).json()
    assert [p["id"] for p in consumer_plans] == [plan.json()["id"]]

    tweet = client.post("/content/posts", json={"kind": "tweet", "body": "دیدگاه من درباره بیت‌کوین"}, headers=analyst_headers)
    assert tweet.status_code == 200
    blog = client.post(
        "/content/posts",
        json={"kind": "blog", "title": "مقاله تحلیلگر", "slug": "analyst-post", "body": "پاراگراف اول\n\nپاراگراف دوم", "published": True},
        headers=analyst_headers,
    )
    assert blog.status_code == 200, blog.text
    hidden = client.post(
        "/content/posts",
        json={"kind": "blog", "title": "پنهان", "slug": "hidden-post", "body": "متن", "published": False},
        headers=analyst_headers,
    )
    assert hidden.status_code == 200
    public = client.get("/content/blog").json()
    assert [p["slug"] for p in public] == ["analyst-post"]
    assert client.get("/content/blog/analyst-post").status_code == 200
    assert client.get("/content/blog/hidden-post").status_code == 404
    feed = client.get("/content/posts", headers=consumer_headers).json()
    assert any(p["kind"] == "tweet" for p in feed)

    source = client.post(
        "/sources",
        json={"provider": "telegram", "title": "کانال من", "handle": "@mychannel", "url": "https://t.me/mychannel"},
        headers=analyst_headers,
    )
    assert source.status_code == 200
    assert any(item["title"] == "کانال من" for item in client.get("/sources", headers=consumer_headers).json())

    # admin edits role permissions: revoke sources from analyst
    matrix = client.get("/admin/permissions", headers=admin_headers).json()
    reduced = [s for s in matrix["matrix"]["analyst"] if s != "sources" and matrix["matrix"]["analyst"][s]]
    res = client.put("/admin/permissions/analyst", json={"sections": reduced}, headers=admin_headers)
    assert res.status_code == 200 and res.json()["matrix"]["analyst"]["sources"] is False
    assert client.get("/sources", headers=analyst_headers).status_code == 403
    # admin cannot lose permissions / last admin cannot be demoted
    assert client.put("/admin/permissions/admin", json={"sections": []}, headers=admin_headers).status_code == 400
    assert client.patch(f"/admin/users/{owner['id']}/role", json={"role": "consumer"}, headers=admin_headers).status_code == 409

    # draft/plan deletion by admin also works
    assert client.delete(f"/plans/{draft['id']}", headers=admin_headers).json()["deleted"] is True
