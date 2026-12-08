import importlib

import pytest


@pytest.fixture
def mod():
    import app

    return importlib.reload(app)


def test_order_reference_keeps_id_only(mod):
    resp = mod.app.test_client().get("/orders/o_9")
    assert resp.status_code == 200
    assert resp.get_json()["user"] == "u_7"


def test_order_expand_embeds_user(mod):
    resp = mod.app.test_client().get("/orders/o_9?expand=user")
    assert resp.status_code == 200
    assert resp.get_json()["user"] == {"id": "u_7", "name": "An"}


def test_order_unknown_expand_rejected(mod):
    resp = mod.app.test_client().get("/orders/o_9?expand=nope")
    assert resp.status_code == 400


def test_membership_create_carries_metadata(mod):
    resp = mod.app.test_client().post(
        "/groups/g_3/memberships", json={"user": "u_7", "role": "admin"}
    )
    assert resp.status_code == 201
    m = resp.get_json()
    assert m["role"] == "admin"
    assert m["since"]
    assert m["id"].startswith("m_")


def test_membership_list(mod):
    client = mod.app.test_client()
    client.post("/groups/g_3/memberships", json={"user": "u_7"})
    resp = client.get("/groups/g_3/memberships")
    assert len(resp.get_json()["memberships"]) == 1


def test_membership_patch_role_keeps_link(mod):
    client = mod.app.test_client()
    mid = client.post("/groups/g_3/memberships",
                      json={"user": "u_7", "role": "admin"}).get_json()["id"]
    resp = client.patch(f"/memberships/{mid}", json={"role": "member"})
    assert resp.status_code == 200
    m = resp.get_json()
    assert m["role"] == "member"
    assert m["user"] == "u_7" and m["group"] == "g_3"


def test_membership_delete_repeat_safe(mod):
    client = mod.app.test_client()
    mid = client.post("/groups/g_3/memberships", json={"user": "u_7"}).get_json()["id"]
    assert client.delete(f"/memberships/{mid}").status_code == 204
    assert client.delete(f"/memberships/{mid}").status_code == 404


def test_membership_duplicate_conflict(mod):
    client = mod.app.test_client()
    client.post("/groups/g_3/memberships", json={"user": "u_7"})
    resp = client.post("/groups/g_3/memberships", json={"user": "u_7"})
    assert resp.status_code == 409


def test_add_remove_idempotent(mod):
    client = mod.app.test_client()
    assert client.post("/groups/g_4/users:add", json={"user": "u_7"}).get_json()["users"] == ["u_7"]
    assert client.post("/groups/g_4/users:add", json={"user": "u_7"}).get_json()["users"] == ["u_7"]
    assert client.post("/groups/g_4/users:remove", json={"user": "u_7"}).get_json()["users"] == []
    assert client.post("/groups/g_4/users:remove", json={"user": "u_7"}).status_code == 200