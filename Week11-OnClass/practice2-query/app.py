import base64

from flask import Flask, request

app = Flask(__name__)

ITEMS = [{"id": i, "name": f"item {i}"} for i in range(1, 121)]
ORDERS = [
    {"id": i, "status": "paid" if i % 2 else "pending",
     "region": "ap-southeast" if i % 3 == 0 else "us-east"}
    for i in range(1, 91)
]
USERS = {str(i): {"id": str(i), "name": f"user {i}"} for i in range(1, 51)}

ORDER_FILTERS = {"status", "region"}
DEFAULT_LIMIT = 50


def encode_cursor(last_id):
    return base64.urlsafe_b64encode(str(last_id).encode()).decode()


def decode_cursor(cursor):
    try:
        return int(base64.urlsafe_b64decode(cursor.encode()).decode())
    except Exception:
        return None


def cursor_page(rows, cursor, limit):
    if cursor:
        last = decode_cursor(cursor)
        if last is None:
            return None, None, 400
        rows = [r for r in rows if r["id"] > last]
    page = rows[:limit]
    next_cursor = encode_cursor(page[-1]["id"]) if len(rows) > limit else None
    return page, next_cursor, 200


@app.get("/items")
def list_items():
    limit = request.args.get("limit", DEFAULT_LIMIT, type=int)
    if limit < 1:
        return {"error": "limit must be >= 1"}, 400
    if "page" in request.args:
        page = request.args.get("page", 1, type=int)
        size = request.args.get("size", DEFAULT_LIMIT, type=int)
        start = (page - 1) * size
        return {"items": ITEMS[start:start + size], "page": page,
                "size": size, "total": len(ITEMS)}
    page, next_cursor, status = cursor_page(ITEMS, request.args.get("cursor"), limit)
    if status != 200:
        return {"error": "invalid cursor"}, 400
    return {"items": page, "next_cursor": next_cursor}


@app.get("/orders")
def list_orders():
    rows = ORDERS
    for key, value in request.args.items():
        if key in {"cursor", "limit"}:
            continue
        if key not in ORDER_FILTERS:
            return {"error": f"unsupported filter: {key}"}, 400
        rows = [r for r in rows if str(r[key]) == value]
    limit = request.args.get("limit", DEFAULT_LIMIT, type=int)
    page, next_cursor, status = cursor_page(rows, request.args.get("cursor"), limit)
    if status != 200:
        return {"error": "invalid cursor"}, 400
    return {"orders": page, "next_cursor": next_cursor}


@app.post("/users:batchDelete")
def batch_delete_users():
    ids = (request.get_json(silent=True) or {}).get("ids")
    if not isinstance(ids, list) or not ids:
        return {"error": "ids must be a non-empty list"}, 400
    missing = [i for i in ids if i not in USERS]
    if missing:
        return {"error": "unknown ids", "missing": missing}, 404
    for i in ids:
        del USERS[i]
    return {"deleted": len(ids)}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)