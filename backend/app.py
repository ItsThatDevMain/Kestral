"""Kestrel license server: a small Flask API for license keys and headset activations.

Runs on PythonAnywhere (see README.md) or locally for tests:

    python app.py                      # http://127.0.0.1:5000, dev only
    flask --app app run                # same, Flask CLI

The server holds only the PUBLIC key of the key pair in kestrelapk/keys.
It checks KST1 keys offline-style (ECDSA P-256 / SHA-256, DER signature,
base64url, no padding), records the first headset that activates a key and
answers status / revocation questions. The data is kept in a SQLite file
(KESTREL_DB, default: kestrel_license.sqlite3 next to this file).

Key text:  KST1.<payload>.<signature>
  payload = base64url of 5 lines: ks1 / 16-hex key id / issued unix time /
            hwid (16 hex, empty when not pre-bound) / note
  signature = base64url of the DER ECDSA P-256 SHA-256 signature of "KST1.<payload>"

States used in every answer:  ok | none | locked | revoked | bad
"""
import base64
import json
import os
import sqlite3
import time

from flask import Flask, g, jsonify, request

try:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
except Exception:  # pragma: no cover - cryptography is in requirements.txt
    raise SystemExit("the 'cryptography' package is needed: pip install -r requirements.txt")

# Public half of the Kestrel signing key. Same constant as KeyCheck.java (PUBLIC_KEY_B64).
PUBLIC_KEY_B64 = (
    "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEhDm8aNxvh5euyFRGPqzZg1KIxFDB"
    "9EOEWLyjoxpSELmaTPz2w3ikc1iNWgwoH3H5iA/HmoCMvIC7WV59uB0T4g=="
)

TAG = "KST1"
SERVICE = "kestrel-license"
VERSION = "1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.path.join(HERE, "kestrel_license.sqlite3")
MAX_BODY = 16 * 1024
MAX_KEY = 4096
HEX = set("0123456789abcdef")

SCHEMA = """
CREATE TABLE IF NOT EXISTS activations (
    key_id       TEXT PRIMARY KEY,
    key          TEXT NOT NULL,
    hwid         TEXT NOT NULL,
    note         TEXT NOT NULL DEFAULT '',
    issued       INTEGER NOT NULL DEFAULT 0,
    activated_at INTEGER NOT NULL,
    last_seen_at INTEGER,
    revoked      INTEGER NOT NULL DEFAULT 0,
    revoked_at   INTEGER,
    revoke_note  TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS events (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    ts     INTEGER NOT NULL,
    key_id TEXT,
    hwid   TEXT,
    action TEXT NOT NULL,
    detail TEXT
);
CREATE INDEX IF NOT EXISTS events_key ON events (key_id, ts);
"""

_READY = set()
_PUBKEY = None


# --------------------------------------------------------------------------- helpers
def public_key():
    global _PUBKEY
    if _PUBKEY is None:
        der = base64.b64decode(PUBLIC_KEY_B64)
        _PUBKEY = serialization.load_der_public_key(der)
    return _PUBKEY


def b64u_dec(text):
    """Decode base64url without padding; ValueError on bad text."""
    if not text or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for c in text):
        raise ValueError("not base64url")
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def is_hex16(s):
    return isinstance(s, str) and len(s) == 16 and all(c in HEX for c in s)


def norm_hwid(value):
    """'A1B2-C3D4-E5F6-0718' -> 'a1b2c3d4e5f60718'. Returns None when not valid."""
    h = "".join(c for c in str(value or "").strip().lower() if c not in "- \t")
    if h == "":
        return ""
    return h if is_hex16(h) else None


def pretty(s):
    """16-hex -> A1B2-C3D4-E5F6-0718 (the Device code shown in the app)."""
    if not is_hex16(s):
        return ""
    u = s.upper()
    return "-".join(u[i:i + 4] for i in range(0, 16, 4))


def norm_key_id(value):
    k = "".join(c for c in str(value or "").strip().lower() if c not in "- \t")
    return k if is_hex16(k) else None


def verify_key(text):
    """Check one KST1 key. Returns (info dict, None) or (None, error text)."""
    key = str(text or "").strip()
    if len(key) > MAX_KEY:
        return None, "key text is too long"
    parts = key.split(".")
    if len(parts) != 3 or parts[0] != TAG or not parts[1] or not parts[2]:
        return None, "that is not a Kestrel key"
    try:
        sig = b64u_dec(parts[2])
        payload = b64u_dec(parts[1])
    except Exception:
        return None, "that is not a Kestrel key"
    try:
        public_key().verify(sig, (TAG + "." + parts[1]).encode("ascii"), ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, ValueError):
        return None, "the key signature is not valid"
    try:
        fields = payload.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        return None, "the key is not in the right format"
    if (len(fields) != 5 or fields[0] != "ks1" or not is_hex16(fields[1])
            or not fields[2].isdigit() or (fields[3] and not is_hex16(fields[3]))):
        return None, "the key is not in the right format"
    try:
        issued = int(fields[2])
    except ValueError:
        return None, "the key is not in the right format"
    return {"id": fields[1], "iat": issued, "hwid": fields[3], "note": fields[4]}, None


def public_row(row):
    return {
        "keyId": pretty(row["key_id"]),
        "hwid": pretty(row["hwid"]),
        "note": row["note"],
        "issued": row["issued"],
        "activatedAt": row["activated_at"],
        "lastSeenAt": row["last_seen_at"],
        "revoked": bool(row["revoked"]),
        "revokedAt": row["revoked_at"],
        "revokeNote": row["revoke_note"],
    }


def answer(state, info=None, hwid="", detail="", row=None, code=200):
    """One answer shape for every license endpoint."""
    device = norm_hwid(hwid)
    body = {
        "ok": state == "ok",
        "state": state,
        "detail": detail,
        "keyId": "",
        "issued": 0,
        "bound": "",
        "note": "",
        "hwid": pretty(device) if device else "",
        "revoked": state == "revoked",
        "serverTime": int(time.time()),
    }
    if info:
        body["keyId"] = pretty(info["id"])
        body["issued"] = info["iat"]
        body["bound"] = pretty(info["hwid"])
        body["note"] = info["note"]
    if row:
        body["keyId"] = pretty(row["key_id"])
        body["issued"] = row["issued"]
        body["bound"] = pretty(row["hwid"])
        body["note"] = row["note"]
    return jsonify(body), code


# --------------------------------------------------------------------------- database
def db_path():
    return os.environ.get("KESTREL_DB") or DEFAULT_DB


def connect(path=None):
    path = path or db_path()
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    if path not in _READY:
        con.executescript(SCHEMA)
        con.commit()
        _READY.add(path)
    return con


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


def log_event(con, key_id, hwid, action, detail=""):
    con.execute("INSERT INTO events (ts, key_id, hwid, action, detail) VALUES (?, ?, ?, ?, ?)",
                (int(time.time()), key_id or "", hwid or "", action, detail or ""))


def body_json():
    """Read the JSON body (size limited). Returns a dict, or None when it is not JSON."""
    raw = request.get_data(cache=False, as_text=False)
    if len(raw) > MAX_BODY:
        return None
    if not raw:
        return {}
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


# --------------------------------------------------------------------------- app
def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_BODY
    app.json.sort_keys = False

    @app.teardown_appcontext
    def _close(_exc):
        con = g.pop("db", None)
        if con is not None:
            con.close()

    @app.after_request
    def _cors(resp):
        # The Kestrel web app (GitHub Pages) and the Android WebView call this API.
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        resp.headers["Cache-Control"] = "no-store"
        if request.method == "OPTIONS":   # CORS preflight: no body, no work
            resp.status_code = 204
            resp.set_data(b"")
        return resp

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True, "service": SERVICE, "version": VERSION, "time": int(time.time())})

    @app.post("/api/license/verify")
    def license_verify():
        data = body_json()
        if data is None:
            return answer("bad", detail="body must be JSON", code=400)
        info, err = verify_key(data.get("key"))
        if info is None:
            return answer("bad", hwid=data.get("hwid", ""), detail=err, code=400)
        con = get_db()
        row = con.execute("SELECT * FROM activations WHERE key_id = ?", (info["id"],)).fetchone()
        log_event(con, info["id"], norm_hwid(data.get("hwid")) or "", "verify",
                  "revoked" if row and row["revoked"] else "valid")
        con.commit()
        if row and row["revoked"]:
            return answer("revoked", info, data.get("hwid", ""), "this key was revoked", row)
        return answer("ok", info, data.get("hwid", ""), "", row)

    @app.post("/api/license/activate")
    def license_activate():
        data = body_json()
        if data is None:
            return answer("bad", detail="body must be JSON", code=400)
        hwid = norm_hwid(data.get("hwid"))
        if not hwid:
            return answer("bad", detail="hwid must be 16 hex digits (A1B2-C3D4-E5F6-0718)", code=400)
        info, err = verify_key(data.get("key"))
        if info is None:
            return answer("bad", hwid=hwid, detail=err, code=400)
        if info["hwid"] and info["hwid"] != hwid:
            con = get_db()
            log_event(con, info["id"], hwid, "activate", "key is bound to another headset")
            con.commit()
            return answer("locked", info, hwid, "this key is bound to another headset", code=409)
        con = get_db()
        now = int(time.time())
        # INSERT OR IGNORE keeps two first activations racing on different headsets from
        # failing: the winner inserts the row, the other one re-reads it and gets 409 locked.
        cur = con.execute(
            "INSERT OR IGNORE INTO activations (key_id, key, hwid, note, issued, activated_at, last_seen_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (info["id"], str(data.get("key")).strip(), hwid, info["note"], info["iat"], now, now))
        inserted = cur.rowcount == 1
        row = con.execute("SELECT * FROM activations WHERE key_id = ?", (info["id"],)).fetchone()
        if row["revoked"]:
            log_event(con, info["id"], hwid, "activate", "revoked")
            con.commit()
            return answer("revoked", info, hwid, "this key was revoked", row, code=403)
        if row["hwid"] != hwid:
            log_event(con, info["id"], hwid, "activate", "already locked to another headset")
            con.commit()
            return answer("locked", info, hwid, "this key is already locked to another headset", row, code=409)
        if inserted:
            log_event(con, info["id"], hwid, "activate", "first headset")
            detail = "key locked to this headset"
        else:
            con.execute("UPDATE activations SET last_seen_at = ? WHERE key_id = ?", (now, info["id"]))
            log_event(con, info["id"], hwid, "activate", "same headset")
            detail = "key is active on this headset"
        con.commit()
        row = con.execute("SELECT * FROM activations WHERE key_id = ?", (info["id"],)).fetchone()
        return answer("ok", info, hwid, detail, row)

    @app.route("/api/license/status", methods=["GET", "POST"])
    def license_status():
        if request.method == "POST":
            data = body_json()
            if data is None:
                return answer("bad", detail="body must be JSON", code=400)
            info, err = verify_key(data.get("key"))
            if info is None:
                return answer("bad", detail=err, code=400)
            hwid = norm_hwid(data.get("hwid"))
            key_id = info["id"]
        else:
            hwid = norm_hwid(request.args.get("hwid"))
            key_id = norm_key_id(request.args.get("key_id") or request.args.get("keyId"))
            if key_id is None:
                return answer("bad", detail="key_id must be 16 hex digits", code=400)
            info = None
        if hwid is None:
            return answer("bad", detail="hwid must be 16 hex digits", code=400)
        con = get_db()
        row = con.execute("SELECT * FROM activations WHERE key_id = ?", (key_id,)).fetchone()
        if row is None:
            return answer("none", info, hwid, "this key is not active on any headset yet")
        if row["revoked"]:
            return answer("revoked", info, hwid, "this key was revoked", row)
        if hwid and row["hwid"] != hwid:
            return answer("locked", info, hwid, "this key is locked to another headset", row)
        return answer("ok", info, hwid, "", row)

    @app.errorhandler(404)
    def _404(_e):
        return jsonify({"ok": False, "state": "bad", "detail": "no such endpoint"}), 404

    @app.errorhandler(405)
    def _405(_e):
        return jsonify({"ok": False, "state": "bad", "detail": "method not allowed"}), 405

    @app.errorhandler(413)
    def _413(_e):
        return jsonify({"ok": False, "state": "bad", "detail": "body too large"}), 413

    @app.errorhandler(500)
    def _500(_e):
        return jsonify({"ok": False, "state": "bad", "detail": "server error"}), 500

    return app


app = create_app()


if __name__ == "__main__":
    # Local test only. On PythonAnywhere the WSGI file serves the app.
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False)
