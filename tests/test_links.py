from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import db
from app.db import get_session
from app.main import app


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient]:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(test_engine)
    monkeypatch.setattr(db, "engine", test_engine)

    def override_get_session() -> Generator[Session]:
        with Session(test_engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app, follow_redirects=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_crud_and_redirect(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("BASE_URL", "https://example-app.up.railway.app")

    resp = client.get("/api/links")
    assert resp.status_code == 200
    assert resp.json() == []
    assert resp.headers["Content-Range"] == "links 0-0/0"

    create_resp = client.post(
        "/api/links",
        json={"original_url": "https://example.com/long-url", "short_name": "exmpl"},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    link_id = created["id"]
    assert created["original_url"] == "https://example.com/long-url"
    assert created["short_name"] == "exmpl"
    assert created["short_url"] == "https://example-app.up.railway.app/r/exmpl"

    dup_resp = client.post(
        "/api/links",
        json={"original_url": "https://example.com/other", "short_name": "exmpl"},
    )
    assert dup_resp.status_code == 409
    assert "detail" in dup_resp.json()

    get_resp = client.get(f"/api/links/{link_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == link_id

    list_resp = client.get("/api/links")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1
    assert list_resp.headers["Content-Range"] == "links 0-0/1"

    redir_resp = client.get("/r/exmpl")
    assert redir_resp.status_code == 302
    assert redir_resp.headers["location"] == "https://example.com/long-url"

    put_resp = client.put(
        f"/api/links/{link_id}",
        json={"original_url": "https://example.com/updated", "short_name": "exmpl-new"},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["short_name"] == "exmpl-new"
    assert (
        put_resp.json()["short_url"]
        == "https://example-app.up.railway.app/r/exmpl-new"
    )

    del_resp = client.delete(f"/api/links/{link_id}")
    assert del_resp.status_code == 204
    assert del_resp.content == b""

    assert client.get(f"/api/links/{link_id}").status_code == 404
    assert "detail" in client.get(f"/api/links/{link_id}").json()
    assert (
        client.put(
            f"/api/links/{link_id}",
            json={
                "original_url": "https://example.com/long-url",
                "short_name": "exmpl",
            },
        ).status_code
        == 404
    )
    assert client.delete(f"/api/links/{link_id}").status_code == 404
    assert client.get("/r/missing-slug").status_code == 404
    assert "detail" in client.get("/r/missing-slug").json()


def test_validation_422(client: TestClient):
    bad_post = client.post(
        "/api/links",
        json={"original_url": "not-a-url", "short_name": "x"},
    )
    assert bad_post.status_code == 422
    assert "detail" in bad_post.json()

    ok_post = client.post(
        "/api/links",
        json={"original_url": "https://example.com/a", "short_name": "first"},
    )
    link_id = ok_post.json()["id"]
    bad_put = client.put(
        f"/api/links/{link_id}",
        json={"original_url": "bad-url", "short_name": ""},
    )
    assert bad_put.status_code == 422
    assert "detail" in bad_put.json()


def test_list_links_pagination(client: TestClient):
    for i in range(1, 6):
        res = client.post(
            "/api/links",
            json={
                "original_url": f"https://example.com/{i}",
                "short_name": f"link-{i}",
            },
        )
        assert res.status_code == 201

    resp_all = client.get("/api/links")
    assert resp_all.status_code == 200
    assert len(resp_all.json()) == 5
    assert resp_all.headers["Content-Range"] == "links 0-4/5"

    resp_slice = client.get("/api/links", params={"range": "[1, 3]"})
    assert resp_slice.status_code == 200
    assert resp_slice.headers["Content-Range"] == "links 1-3/5"
    assert [item["short_name"] for item in resp_slice.json()] == [
        "link-2",
        "link-3",
        "link-4",
    ]

    resp_out = client.get("/api/links", params={"range": "[10, 12]"})
    assert resp_out.status_code == 200
    assert resp_out.headers["Content-Range"] == "links 10-12/5"
    assert resp_out.json() == []

    bad_range = client.get("/api/links", params={"range": "[3, 1]"})
    assert bad_range.status_code == 422
    assert "detail" in bad_range.json()