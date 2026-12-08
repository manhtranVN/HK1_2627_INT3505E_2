import importlib

import pytest


@pytest.fixture
def mod():
    import app

    return importlib.reload(app)


def walk(client, path, key, **params):
    seen, cursor = [], None
    while True:
        q = dict(params)
        if cursor:
            q["cursor"] = cursor
        resp = client.get(path, query_string=q)
        assert resp.status_code == 200
        body = resp.get_json()
        seen += [r["id"] for r in body[key]]
        cursor = body["next_cursor"]
        if not cursor:
            return seen


def test_cursor_walk_covers_all_once(mod):
    client = mod.app.test_client()
    seen = walk(client, "/items", "items", limit=50)
    assert seen == list(range(1, 121))


def test_cursor_stable_when_data_inserted(mod):
    client = mod.app.test_client()
    first = client.get("/items", query_string={"limit": 50}).get_json()
    mod.ITEMS.insert(0, {"id": 0, "name": "item 0"})
    second = client.get(
        "/items", query_string={"limit": 50, "cursor": first["next_cursor"]}
    ).get_json()
    assert [r["id"] for r in second["items"]] == list(range(51, 101))


def test_offset_drifts_when_data_inserted(mod):
    client = mod.app.test_client()
    before = client.get("/items", query_string={"page": 2, "size": 50}).get_json()
    mod.ITEMS.insert(0, {"id": 0, "name": "item 0"})
    after = client.get("/items", query_string={"page": 2, "size": 50}).get_json()
    assert [r["id"] for r in before["items"]] != [r["id"] for r in after["items"]]


def test_filter_narrows_then_paginates(mod):
    client = mod.app.test_client()
    seen = walk(client, "/orders", "orders", status="paid",
                region="ap-southeast", limit=10)
    assert seen
    assert all(i % 2 == 1 and i % 3 == 0 for i in seen)


def test_unsupported_filter_rejected(mod):
    resp = mod.app.test_client().get("/orders", query_string={"secret": "x"})
    assert resp.status_code == 400


def test_invalid_cursor_rejected(mod):
    resp = mod.app.test_client().get("/items", query_string={"cursor": "!!!"})
    assert resp.status_code == 400


def test_batch_delete_atomic_success(mod):
    client = mod.app.test_client()
    resp = client.post("/users:batchDelete", json={"ids": ["1", "2", "3"]})
    assert resp.status_code == 200
    assert resp.get_json()["deleted"] == 3
    assert "1" not in mod.USERS and "3" not in mod.USERS


def test_batch_delete_atomic_rollback_on_missing(mod):
    client = mod.app.test_client()
    resp = client.post("/users:batchDelete", json={"ids": ["1", "999"]})
    assert resp.status_code == 404
    assert "1" in mod.USERS


def test_batch_delete_empty_rejected(mod):
    resp = mod.app.test_client().post("/users:batchDelete", json={"ids": []})
    assert resp.status_code == 400