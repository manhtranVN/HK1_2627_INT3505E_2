import uuid
from datetime import datetime, timezone

from flask import Flask, request

app = Flask(__name__)

USERS = {"u_7": {"id": "u_7", "name": "An"}}
GROUPS = {"g_3": {"id": "g_3", "name": "nhom van dong"},
          "g_4": {"id": "g_4", "name": "nhom hoc tap"}}
ORDERS = {"o_9": {"id": "o_9", "user": "u_7", "total": 120000}}
MEMBERSHIPS = {}
GROUP_USERS = {gid: set() for gid in GROUPS}


def now():
    return datetime.now(timezone.utc).isoformat()


@app.get("/orders/<oid>")
def get_order(oid):
    order = ORDERS.get(oid)
    if order is None:
        return {"error": "order not found"}, 404
    expand = request.args.get("expand")
    if expand is None:
        return order
    if expand != "user":
        return {"error": f"unsupported expand: {expand}"}, 400
    return {**order, "user": USERS[order["user"]]}


@app.post("/groups/<gid>/memberships")
def create_membership(gid):
    if gid not in GROUPS:
        return {"error": "group not found"}, 404
    body = request.get_json(silent=True) or {}
    uid = body.get("user")
    if uid not in USERS:
        return {"error": "user not found"}, 404
    if any(m["group"] == gid and m["user"] == uid for m in MEMBERSHIPS.values()):
        return {"error": "already a member"}, 409
    mid = "m_" + uuid.uuid4().hex[:4]
    membership = {"id": mid, "group": gid, "user": uid,
                  "role": body.get("role", "member"), "since": now()}
    MEMBERSHIPS[mid] = membership
    return membership, 201


@app.get("/groups/<gid>/memberships")
def list_memberships(gid):
    if gid not in GROUPS:
        return {"error": "group not found"}, 404
    return {"memberships": [m for m in MEMBERSHIPS.values() if m["group"] == gid]}


@app.patch("/memberships/<mid>")
def patch_membership(mid):
    membership = MEMBERSHIPS.get(mid)
    if membership is None:
        return {"error": "membership not found"}, 404
    body = request.get_json(silent=True) or {}
    if "role" in body:
        membership["role"] = body["role"]
    return membership


@app.delete("/memberships/<mid>")
def delete_membership(mid):
    if MEMBERSHIPS.pop(mid, None) is None:
        return {"error": "membership not found"}, 404
    return "", 204


@app.post("/groups/<gid>/users:add")
def add_user(gid):
    if gid not in GROUPS:
        return {"error": "group not found"}, 404
    uid = (request.get_json(silent=True) or {}).get("user")
    if uid not in USERS:
        return {"error": "user not found"}, 404
    GROUP_USERS[gid].add(uid)
    return {"group": gid, "users": sorted(GROUP_USERS[gid])}


@app.post("/groups/<gid>/users:remove")
def remove_user(gid):
    if gid not in GROUPS:
        return {"error": "group not found"}, 404
    uid = (request.get_json(silent=True) or {}).get("user")
    GROUP_USERS[gid].discard(uid)
    return {"group": gid, "users": sorted(GROUP_USERS[gid])}


@app.get("/groups/<gid>/users")
def list_group_users(gid):
    if gid not in GROUPS:
        return {"error": "group not found"}, 404
    return {"users": sorted(GROUP_USERS[gid])}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)