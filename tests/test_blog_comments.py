from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core.config import Settings


def make_client(tmp_path):
    settings = Settings(
        data_dir=tmp_path / "data",
        api_token="secret-token",
        crawler_simulate=True,
        analysis_in_api=False,
        auth_secret="comment-test-secret",
        farazsms_api_key="sms-key",
        farazsms_pattern_code="pattern",
        admin_phones="09920927912",
        auth_otp_resend_seconds=30,
        public_app_url="https://tradeforce.ir",
    )
    app = create_app(settings, start_workers=False)
    sent: dict[str, list[str]] = {}
    app.state.auth.sms_sender = lambda phone, code: sent.setdefault(phone, []).append(code)
    return TestClient(app), sent


def login(client, sent, phone):
    client.post("/auth/otp/request", json={"phone": phone})
    res = client.post("/auth/otp/verify", json={"phone": phone, "code": sent[phone][-1]})
    assert res.status_code == 200, res.text
    data = res.json()
    return data["access_token"], data["user"]


def test_blog_comments_flow(tmp_path):
    client, sent = make_client(tmp_path)
    admin_token, _ = login(client, sent, "09920927912")
    user_token, user = login(client, sent, "09121111111")
    other_token, _ = login(client, sent, "09122222222")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    user_headers = {"Authorization": f"Bearer {user_token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}

    slug = "evidence-based-market-signals"
    assert client.get(f"/content/blog/{slug}/comments").json() == []
    assert client.get("/content/blog-comments/counts").json() == {}

    # anonymous cannot post
    assert client.post(f"/content/blog/{slug}/comments", json={"body": "نظر مهمان"}).status_code == 401

    # validation
    assert client.post(f"/content/blog/{slug}/comments", json={"body": "x"}, headers=user_headers).status_code == 422
    assert client.post(f"/content/blog/{slug}/comments", json={"body": "a" * 2001}, headers=user_headers).status_code == 422
    assert client.post("/content/blog/BAD SLUG/comments", json={"body": "سلام"}, headers=user_headers).status_code == 404

    created = client.post(f"/content/blog/{slug}/comments", json={"body": "مقاله خیلی مفید بود."}, headers=user_headers)
    assert created.status_code == 200, created.text
    comment = created.json()
    assert comment["author_name"] == user["name"] or comment["author_name"] == "09121111111"
    assert comment["user_id"] == user["id"] and comment["author_role"] == "consumer"
    assert comment["body"] == "مقاله خیلی مفید بود."

    second = client.post(f"/content/blog/{slug}/comments", json={"body": "پاسخ دوم"}, headers=admin_headers).json()
    assert second["author_role"] == "admin"

    listed = client.get(f"/content/blog/{slug}/comments").json()
    assert [c["id"] for c in listed] == [comment["id"], second["id"]]
    assert client.get("/content/blog-comments/counts").json() == {slug: 2}

    # other user cannot delete someone else's comment; owner and admin can
    assert client.delete(f"/content/blog/comments/{comment['id']}", headers=other_headers).status_code == 403
    assert client.delete(f"/content/blog/comments/{comment['id']}", headers=user_headers).json() == {"deleted": True}
    assert client.delete(f"/content/blog/comments/{comment['id']}", headers=user_headers).status_code == 404
    assert client.delete(f"/content/blog/comments/{second['id']}", headers=admin_headers).json() == {"deleted": True}
    assert client.get(f"/content/blog/{slug}/comments").json() == []

    # dynamic blog post exposes comment count on public endpoints
    post = client.post(
        "/content/posts",
        json={"kind": "blog", "title": "مقاله آزمایشی", "slug": "qa-blog-post", "body": "متن کامل مقاله", "published": True},
        headers=admin_headers,
    )
    assert post.status_code == 200, post.text
    assert client.post("/content/blog/qa-blog-post/comments", json={"body": "دیدگاه روی مقاله داینامیک"}, headers=user_headers).status_code == 200
    public_post = client.get("/content/blog/qa-blog-post").json()
    assert public_post["comments"] == 1
    listed_posts = {p["slug"]: p for p in client.get("/content/blog").json()}
    assert listed_posts["qa-blog-post"]["comments"] == 1
    # cover image: validated, stored and exposed publicly
    bad_cover = client.post(
        "/content/posts",
        json={"kind": "blog", "title": "کاور بد", "slug": "bad-cover", "body": "متن", "cover_url": "javascript:alert(1)"},
        headers=admin_headers,
    )
    assert bad_cover.status_code == 422
    cover_post = client.post(
        "/content/posts",
        json={"kind": "blog", "title": "مقاله با کاور", "slug": "covered-post", "body": "متن", "cover_url": "/blog/risk-shield.svg"},
        headers=admin_headers,
    )
    assert cover_post.status_code == 200 and cover_post.json()["cover_url"] == "/blog/risk-shield.svg"
    assert client.get("/content/blog/covered-post").json()["cover_url"] == "/blog/risk-shield.svg"
    patched = client.patch(
        f"/content/posts/{cover_post.json()['id']}",
        json={"cover_url": "https://example.com/cover.jpg"},
        headers=admin_headers,
    )
    assert patched.status_code == 200 and patched.json()["cover_url"] == "https://example.com/cover.jpg"
    assert client.delete(f"/content/posts/{post.json()['id']}", headers=admin_headers).status_code == 200
    assert client.delete(f"/content/posts/{cover_post.json()['id']}", headers=admin_headers).status_code == 200


def test_google_user_avatar_persisted(tmp_path):
    client, sent = make_client(tmp_path)
    app = client.app
    auth = app.state.auth
    user = auth._get_or_create_user(
        email="google-user@example.com",
        name="کاربر گوگل",
        avatar=None,
        provider="google",
    )
    assert user["avatar"] is None
    # existing user without avatar gets the Google picture filled on next login
    updated = auth._get_or_create_user(
        email="google-user@example.com",
        name="کاربر گوگل",
        avatar="https://lh3.googleusercontent.com/a/avatar-test",
        provider="google",
    )
    assert updated["avatar"] == "https://lh3.googleusercontent.com/a/avatar-test"
    token = auth._create_session(user["id"])
    cfg = client.get("/auth/config", headers={"Authorization": f"Bearer {token}"}).json()
    assert cfg["user"]["avatar"] == "https://lh3.googleusercontent.com/a/avatar-test"
    assert cfg["user"]["name"] == "کاربر گوگل"
