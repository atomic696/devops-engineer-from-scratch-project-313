from collections.abc import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from db import get_session
from main import app


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    import db

    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    monkeypatch.setattr(db, "engine", test_engine)

    def override_get_session() -> Generator[Session, None, None]:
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

    redir_resp = client.get("/r/exmpl")
    assert redir_resp.status_code == 302
    assert redir_resp.headers["location"] == "https://example.com/long-url"

    put_resp = client.put(
        f"/api/links/{link_id}",
        json={"original_url": "https://example.com/updated", "short_name": "exmpl-new"},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["short_name"] == "exmpl-new"
    assert put_resp.json()["short_url"] == "https://example-app.up.railway.app/r/exmpl-new"

    del_resp = client.delete(f"/api/links/{link_id}")
    assert del_resp.status_code == 204
    assert del_resp.content == b""

    assert client.get(f"/api/links/{link_id}").status_code == 404
    assert "detail" in client.get(f"/api/links/{link_id}").json()
    assert (
        client.put(
            f"/api/links/{link_id}",
            json={"original_url": "https://example.com/long-url", "short_name": "exmpl"},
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