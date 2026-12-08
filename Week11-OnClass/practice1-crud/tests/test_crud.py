import importlib

import pytest


@pytest.fixture
def mod():
    import app

    return importlib.reload(app)


def test_get_room(mod):
    resp = mod.app.test_client().get("/rooms/42")
    assert resp.status_code == 200
    assert resp.get_json()["id"] == "42"


def test_post_message_server_generates_id(mod):
    client = mod.app.test_client()
    resp = client.post("/rooms/42/messages", json={"body": "xin chào"})
    assert resp.status_code == 201
    msg = resp.get_json()
    assert msg["id"].startswith("m_")
    assert msg["body"] == "xin chào"
    assert msg["at"]


def test_list_messages(mod):
    client = mod.app.test_client()
    client.post("/rooms/42/messages", json={"body": "xin chào"})
    resp = client.get("/rooms/42/messages")
    assert resp.status_code == 200
    assert len(resp.get_json()["messages"]) == 1


def test_delete_message_repeat_is_safe(mod):
    client = mod.app.test_client()
    mid = client.post("/rooms/42/messages", json={"body": "hi"}).get_json()["id"]
    assert client.delete(f"/messages/{mid}").status_code == 204
    assert client.delete(f"/messages/{mid}").status_code == 404
    assert client.get("/rooms/42/messages").get_json()["messages"] == []


def test_field_mask_projects_only_requested(mod):
    resp = mod.app.test_client().get("/users/7?fields=name,email")
    assert resp.status_code == 200
    assert resp.get_json() == {"name": "An", "email": "an@example.org"}


def test_field_mask_unknown_field_rejected(mod):
    resp = mod.app.test_client().get("/users/7?fields=name,nope")
    assert resp.status_code == 400


def test_patch_keeps_unsent_fields(mod):
    client = mod.app.test_client()
    resp = client.patch("/users/7", json={"email": "new@example.org"})
    assert resp.status_code == 200
    user = resp.get_json()
    assert user["email"] == "new@example.org"
    assert user["phone"] == "0901234567"
    assert user["name"] == "An"


def test_put_overwrites_unsent_fields(mod):
    client = mod.app.test_client()
    resp = client.put("/users/7", json={"email": "new@example.org"})
    assert resp.status_code == 200
    user = resp.get_json()
    assert user["email"] == "new@example.org"
    assert user["phone"] is None
    assert user["name"] is None


def test_custom_method_export(mod):
    resp = mod.app.test_client().post("/reports/r_1:export")
    assert resp.status_code == 200
    assert resp.get_json()["report"] == "r_1"


def test_query_flag_action_not_routed(mod):
    resp = mod.app.test_client().post("/reports?do=export")
    assert resp.status_code == 404