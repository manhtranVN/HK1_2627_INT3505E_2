import uuid
from datetime import datetime, timezone

from flask import Flask, request

app = Flask(__name__)

ROOMS = {"42": {"id": "42", "name": "phong chung"}}
MESSAGES = {}
USERS = {
    "7": {
        "id": "7",
        "name": "An",
        "email": "an@example.org",
        "phone": "0901234567",
        "prefs": {"theme": "dark"},
    }
}
REPORTS = {"r_1": {"id": "r_1", "title": "doanh thu tuan", "rows": 3}}


def now():
    return datetime.now(timezone.utc).isoformat()


@app.get("/rooms/<rid>")
def get_room(rid):
    room = ROOMS.get(rid)
    if room is None:
        return {"error": "room not found"}, 404
    return room


@app.get("/rooms/<rid>/messages")
def list_messages(rid):
    if rid not in ROOMS:
        return {"error": "room not found"}, 404
    return {"messages": [m for m in MESSAGES.values() if m["room"] == rid]}


@app.post("/rooms/<rid>/messages")
def create_message(rid):
    if rid not in ROOMS:
        return {"error": "room not found"}, 404
    body = (request.get_json(silent=True) or {}).get("body")
    if not body:
        return {"error": "body is required"}, 400
    mid = "m_" + uuid.uuid4().hex[:4]
    message = {"id": mid, "room": rid, "body": body, "at": now()}
    MESSAGES[mid] = message
    return message, 201


@app.delete("/messages/<mid>")
def delete_message(mid):
    if MESSAGES.pop(mid, None) is None:
        return {"error": "message not found"}, 404
    return "", 204


@app.get("/users/<uid>")
def get_user(uid):
    user = USERS.get(uid)
    if user is None:
        return {"error": "user not found"}, 404
    fields = request.args.get("fields")
    if fields:
        wanted = [f.strip() for f in fields.split(",")]
        unknown = [f for f in wanted if f not in user]
        if unknown:
            return {"error": "unknown fields: " + ",".join(unknown)}, 400
        return {f: user[f] for f in wanted}
    return user


def merge_patch(target, patch):
    for key, value in patch.items():
        if value is None:
            target.pop(key, None)
        elif isinstance(value, dict) and isinstance(target.get(key), dict):
            merge_patch(target[key], value)
        else:
            target[key] = value
    return target


@app.patch("/users/<uid>")
def patch_user(uid):
    user = USERS.get(uid)
    if user is None:
        return {"error": "user not found"}, 404
    patch = request.get_json(silent=True)
    if not isinstance(patch, dict):
        return {"error": "patch must be a JSON object"}, 400
    return merge_patch(user, patch)


@app.put("/users/<uid>")
def put_user(uid):
    if uid not in USERS:
        return {"error": "user not found"}, 404
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return {"error": "body must be a JSON object"}, 400
    replaced = {"id": uid, "name": None, "email": None, "phone": None, "prefs": {}}
    replaced.update(body)
    replaced["id"] = uid
    USERS[uid] = replaced
    return replaced


@app.post("/reports/<rid>:export")
def export_report(rid):
    if rid not in REPORTS:
        return {"error": "report not found"}, 404
    return {"report": rid, "format": "csv", "url": f"https://example.org/exports/{rid}.csv"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)