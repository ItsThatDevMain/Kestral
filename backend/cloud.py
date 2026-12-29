"""Kestrel cloud layer: plans, payments, Discord bot API, gated catalog and pack downloads."""
import base64
import functools
import hashlib
import hmac
import json
import os
import re
import sqlite3
import time

from flask import Blueprint, jsonify, request, send_file

import keymint
import tiers
import vault

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = None
BLUEPRINT = Blueprint("cloud", __name__)
_READY = set()
MAX_WEBHOOK = 64 * 1024
COVER_NAMES = ("cover.webp", "cover.png", "cover.jpg", "cover.jpeg")

SCHEMA = """
CREATE TABLE IF NOT EXISTS licenses (
    key_id          TEXT PRIMARY KEY,
    key_text        TEXT NOT NULL,
    tier            TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'active',
    discord_id      TEXT NOT NULL DEFAULT '',
    discord_name    TEXT NOT NULL DEFAULT '',
    note            TEXT NOT NULL DEFAULT '',
    payment_id      TEXT NOT NULL DEFAULT '',
    created_at      INTEGER NOT NULL,
    expires_at      INTEGER,
    disabled_at     INTEGER,
    disabled_by     TEXT NOT NULL DEFAULT '',
    disabled_reason TEXT NOT NULL DEFAULT '',
    subscription_id TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS licenses_discord ON licenses (discord_id);
CREATE INDEX IF NOT EXISTS licenses_payment ON licenses (payment_id);
CREATE INDEX IF NOT EXISTS licenses_sub ON licenses (subscription_id);
CREATE TABLE IF NOT EXISTS payments (
    payment_id      TEXT PRIMARY KEY,
    provider        TEXT NOT NULL,
    tier            TEXT NOT NULL,
    amount_cents    INTEGER NOT NULL DEFAULT 0,
    currency        TEXT NOT NULL DEFAULT 'usd',
    status          TEXT NOT NULL DEFAULT 'paid',
    discord_id      TEXT NOT NULL DEFAULT '',
    buyer_email     TEXT NOT NULL DEFAULT '',
    period_days     INTEGER NOT NULL DEFAULT 30,
    created_at      INTEGER NOT NULL,
    paid_at         INTEGER,
    claimed_at      INTEGER,
    claimed_by      TEXT NOT NULL DEFAULT '',
    claimed_key_id  TEXT NOT NULL DEFAULT '',
    subscription_id TEXT NOT NULL DEFAULT '',
    provider_ref    TEXT NOT NULL DEFAULT '',
    notified        INTEGER NOT NULL DEFAULT 0,
    raw             TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS payments_status ON payments (status, notified);
CREATE INDEX IF NOT EXISTS payments_ref ON payments (provider_ref);
CREATE TABLE IF NOT EXISTS packs (
    game_id     TEXT NOT NULL,
    version     TEXT NOT NULL,
    tier        TEXT NOT NULL,
    file_name   TEXT NOT NULL,
    content_key TEXT NOT NULL,
    sha256      TEXT NOT NULL,
    size        INTEGER NOT NULL,
    files       TEXT NOT NULL DEFAULT '[]',
    mods        TEXT NOT NULL DEFAULT '[]',
    entry       TEXT NOT NULL DEFAULT '',
    uploaded_at INTEGER NOT NULL,
    PRIMARY KEY (game_id, version, tier)
);
CREATE TABLE IF NOT EXISTS downloads (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    ts        INTEGER NOT NULL,
    key_id    TEXT NOT NULL,
    hwid      TEXT NOT NULL,
    game_id   TEXT NOT NULL,
    version   TEXT NOT NULL,
    tier      TEXT NOT NULL,
    pack_tier TEXT NOT NULL,
    bytes     INTEGER NOT NULL,
    ip        TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS downloads_key ON downloads (key_id, ts);
"""


class Fail(Exception):
    def __init__(self, code, detail, status=400):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status = status


@BLUEPRINT.errorhandler(Fail)
def _fail(e):
    return jsonify({"ok": False, "error": e.code, "detail": e.detail}), e.status


def register(app, core):
    global CORE
    CORE = core
    app.config["MAX_CONTENT_LENGTH"] = MAX_WEBHOOK
    app.register_blueprint(BLUEPRINT)


def env(name, default=""):
    return (os.environ.get(name) or default).strip()


def bot_token():
    return env("KESTREL_BOT_TOKEN")


def stripe_secret():
    return env("KESTREL_STRIPE_WEBHOOK_SECRET")


def polar_secret():
    return env("KESTREL_POLAR_WEBHOOK_SECRET")


def custom_secret():
    return env("KESTREL_WEBHOOK_SECRET")


def catalog_path():
    return env("KESTREL_CATALOG") or os.path.join(HERE, "..", "games.json")


def pay_provider():
    return (env("KESTREL_PAY_PROVIDER") or "stripe").lower()


def pay_param():
    return "reference_id" if pay_provider() == "polar" else "client_reference_id"


def pay_links():
    return {
        "standard": env("KESTREL_PAY_LINK_STANDARD"),
        "premium": env("KESTREL_PAY_LINK_PREMIUM"),
        "prime": env("KESTREL_PAY_LINK_PRIME"),
    }


def polar_products():
    out = {}
    for tier in tiers.TIER_ORDER:
        pid = env("KESTREL_POLAR_PRODUCT_" + tier.upper())
        if pid:
            out[pid] = tier
    return out


def fmt_date(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(int(ts)))


def ensure_schema(con):
    row = con.execute("PRAGMA database_list").fetchone()
    path = row[2] if row is not None else ""
    if path and path in _READY:
        return con
    con.executescript(SCHEMA)
    con.commit()
    if path:
        _READY.add(path)
    return con


def db():
    return ensure_schema(CORE.get_db())


def require_bot(fn):
    @functools.wraps(fn)
    def wrap(*args, **kwargs):
        token = bot_token()
        if not token:
            raise Fail("bot_not_configured", "KESTREL_BOT_TOKEN is not set on the server.", 503)
        given = request.headers.get("X-Kestrel-Bot", "")
        if not hmac.compare_digest(given.encode("utf-8"), token.encode("utf-8")):
            raise Fail("unauthorized", "The bot token is not valid.", 401)
        return fn(*args, **kwargs)
    return wrap


def public_base():
    proto = (request.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
    host = (request.headers.get("X-Forwarded-Host") or "").split(",")[0].strip()
    if proto in ("http", "https") and host:
        return "%s://%s" % (proto, host)
    root = request.url_root.rstrip("/")
    hostname = (request.host or "").split(":")[0].lower()
    if root.startswith("http://") and hostname not in ("localhost", "127.0.0.1", "::1"):
        root = "https://" + root[len("http://"):]
    return root


def license_block(con, key_id, now=None):
    ensure_schema(con)
    now = int(time.time() if now is None else now)
    row = con.execute("SELECT status, expires_at, disabled_reason FROM licenses WHERE key_id = ?", (key_id,)).fetchone()
    if row is None:
        return None
    if row["status"] != "active":
        reason = (" " + row["disabled_reason"]) if row["disabled_reason"] else ""
        return "this key is disabled." + reason
    if row["expires_at"] is not None and int(row["expires_at"]) <= now:
        return "this subscription has ended"
    act = con.execute("SELECT revoked, revoke_note FROM activations WHERE key_id = ?", (key_id,)).fetchone()
    if act is not None and act["revoked"]:
        note = (" " + act["revoke_note"]) if act["revoke_note"] else ""
        return "this key was revoked." + note
    return None


def entitlement(con, key_text, hwid, now=None, bind=True):
    now = int(time.time() if now is None else now)
    info, err = CORE.verify_key(key_text)
    if info is None:
        raise Fail("bad_key", "That is not a valid Kestrel key: %s." % err, 400)
    hwid_n = CORE.norm_hwid(hwid)
    if not hwid_n:
        raise Fail("bad_request", "The device code is missing or not 16 hex digits.", 400)
    if info["hwid"] and info["hwid"] != hwid_n:
        raise Fail("locked", "This key is locked to another headset.", 403)
    lic = con.execute("SELECT * FROM licenses WHERE key_id = ?", (info["id"],)).fetchone()
    if lic is None:
        raise Fail("no_license", "This key has no subscription. Get a key from the Discord bot with /claim.", 403)
    if lic["status"] != "active":
        reason = (" " + lic["disabled_reason"]) if lic["disabled_reason"] else ""
        raise Fail("key_disabled", "This key is disabled." + reason, 403)
    if lic["expires_at"] is not None and int(lic["expires_at"]) <= now:
        raise Fail("expired", "This subscription has ended. Renew it to get a new key.", 403)
    if tiers.rank(lic["tier"]) < 0:
        raise Fail("no_license", "This key has no plan set. Ask an admin to fix it.", 403)
    act = con.execute("SELECT * FROM activations WHERE key_id = ?", (info["id"],)).fetchone()
    if act is not None:
        if act["revoked"]:
            note = (" " + act["revoke_note"]) if act["revoke_note"] else ""
            raise Fail("key_disabled", "This key was revoked." + note, 403)
        if act["hwid"] != hwid_n:
            raise Fail("locked", "This key is locked to another headset.", 403)
        if bind:
            con.execute("UPDATE activations SET last_seen_at = ? WHERE key_id = ?", (now, info["id"]))
    elif bind:
        con.execute(
            "INSERT INTO activations (key_id, key, hwid, note, issued, activated_at, last_seen_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (info["id"], str(key_text).strip(), hwid_n, info["note"], info["iat"], now, now))
        CORE.log_event(con, info["id"], hwid_n, "activate", "first headset (subscription)")
    return lic, info, hwid_n, str(key_text).strip()


def load_catalog():
    path = catalog_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        raise Fail("catalog_unavailable", "The server catalog could not be read.", 503)
    if not isinstance(data, dict) or not isinstance(data.get("games"), list):
        raise Fail("catalog_unavailable", "The server catalog is not valid.", 503)
    return data, os.path.dirname(os.path.abspath(path))


def packs_map(con):
    out = {}
    for r in con.execute("SELECT * FROM packs"):
        row = dict(r)
        for k in ("files", "mods"):
            try:
                row[k] = json.loads(row.get(k) or "[]")
            except Exception:
                row[k] = []
        out.setdefault((row["game_id"], row["version"]), {})[row["tier"]] = row
    return out


def find_cover(catalog_dir, gid):
    if not re.match(r"^[A-Za-z0-9_-]{1,60}$", str(gid or "")):
        return None
    root = os.path.abspath(catalog_dir)
    for name in COVER_NAMES:
        p = os.path.abspath(os.path.join(root, "games", gid, name))
        if p.startswith(root + os.sep) and os.path.isfile(p):
            return p
    return None


def parse_buyer_ref(ref):
    s = str(ref or "").strip()
    tier = ""
    discord_id = ""
    if not s:
        return tier, discord_id
    if ":" in s:
        a, b = s.split(":", 1)
        if tiers.norm_tier(a):
            tier = tiers.norm_tier(a)
        digits = re.sub(r"\D", "", b)
        if digits:
            discord_id = digits[:32]
    elif tiers.norm_tier(s):
        tier = tiers.norm_tier(s)
    elif s.isdigit():
        discord_id = s[:32]
    return tier, discord_id


def key_payload(kid, key_text, tier, expires, days, payment_id, note, discord_id=""):
    info = tiers.TIERS[tier]
    return {
        "ok": True, "key": key_text, "keyId": CORE.pretty(kid), "tier": tier,
        "tierLabel": info["label"], "note": note, "paymentId": payment_id,
        "discordId": discord_id, "expiresAt": expires,
        "expiresAtText": fmt_date(expires) if expires else "never",
        "periodDays": days,
        "plan": {"games": info["games"], "mods": info["mods"], "hidden": info["hidden"]},
    }


def license_json(con, row, now=None):
    now = int(time.time() if now is None else now)
    exp = row["expires_at"]
    act = con.execute("SELECT * FROM activations WHERE key_id = ?", (row["key_id"],)).fetchone()
    act_revoked = bool(act["revoked"]) if act is not None else False
    if row["status"] != "active" or act_revoked:
        status = "disabled"
    elif exp is not None and int(exp) <= now:
        status = "expired"
    else:
        status = "active"
    reason = row["disabled_reason"] or ((act["revoke_note"] or "revoked") if act_revoked else "")
    return {
        "keyId": CORE.pretty(row["key_id"]), "tier": row["tier"],
        "tierLabel": tiers.TIERS.get(row["tier"], {}).get("label", row["tier"]),
        "status": status, "discordId": row["discord_id"], "discordName": row["discord_name"],
        "note": row["note"], "paymentId": row["payment_id"], "createdAt": row["created_at"],
        "expiresAt": exp, "expiresAtText": fmt_date(exp) if exp else "never",
        "disabledAt": row["disabled_at"], "disabledReason": reason,
        "disabledBy": row["disabled_by"],
        "hwid": CORE.pretty(act["hwid"]) if act is not None and act["hwid"] else "",
        "revoked": act_revoked,
    }


def payment_json(p):
    return {
        "paymentId": p["payment_id"], "provider": p["provider"], "tier": p["tier"],
        "tierLabel": tiers.TIERS.get(p["tier"], {}).get("label", p["tier"]),
        "status": p["status"], "amountCents": p["amount_cents"], "currency": p["currency"],
        "discordId": p["discord_id"], "buyerEmail": p["buyer_email"],
        "periodDays": p["period_days"], "paidAt": p["paid_at"], "claimedAt": p["claimed_at"],
        "claimedKeyId": CORE.pretty(p["claimed_key_id"]) if p["claimed_key_id"] else "",
        "subscriptionId": p["subscription_id"],
    }


def find_license(con, data):
    kid = CORE.norm_key_id(data.get("key_id") or data.get("keyId"))
    row = None
    if kid:
        row = con.execute("SELECT * FROM licenses WHERE key_id = ?", (kid,)).fetchone()
    else:
        pid = str(data.get("payment_id") or "").strip()
        if pid:
            row = con.execute("SELECT * FROM licenses WHERE payment_id = ? ORDER BY created_at DESC LIMIT 1", (pid,)).fetchone()
        if row is None and data.get("key"):
            info, _err = CORE.verify_key(data.get("key"))
            if info is not None:
                row = con.execute("SELECT * FROM licenses WHERE key_id = ?", (info["id"],)).fetchone()
    if row is None:
        raise Fail("key_unknown", "No key was found with that ID.", 404)
    return row


def disable_license(con, lic, reason="", by=""):
    now = int(time.time())
    changed = lic["status"] != "disabled"
    if changed:
        con.execute(
            "UPDATE licenses SET status = 'disabled', disabled_at = ?, disabled_by = ?, disabled_reason = ? WHERE key_id = ?",
            (now, str(by or "")[:64], str(reason or "")[:200], lic["key_id"]))
    cur = con.execute(
        "UPDATE activations SET revoked = 1, revoked_at = ?, revoke_note = ? WHERE key_id = ? AND revoked = 0",
        (now, str(reason or "subscription disabled")[:200], lic["key_id"]))
    if changed or cur.rowcount:
        detail = str(reason or "")[:160] + ((" by " + str(by)) if by else "")
        CORE.log_event(con, lic["key_id"], "", "disable", detail.strip())


def enable_license(con, lic, days, by=""):
    now = int(time.time())
    exp = lic["expires_at"]
    renewed = False
    if days is not None:
        exp = None if days == 0 else now + days * 86400
    elif exp is not None and int(exp) <= now:
        tier = tiers.norm_tier(lic["tier"])
        span = tiers.TIERS[tier]["days"] if tier else 30
        exp = now + span * 86400
        renewed = True
    con.execute(
        "UPDATE licenses SET status = 'active', disabled_at = NULL, disabled_by = '', disabled_reason = '', expires_at = ? WHERE key_id = ?",
        (exp, lic["key_id"]))
    con.execute("UPDATE activations SET revoked = 0, revoked_at = NULL, revoke_note = '' WHERE key_id = ?", (lic["key_id"],))
    detail = "by " + str(by or "admin")[:64] + (" (expired key, new period)" if renewed else "")
    CORE.log_event(con, lic["key_id"], "", "enable", detail)


def record_payment(con, payment_id, provider, tier, amount_cents=0, currency="usd", discord_id="",
                   buyer_email="", period_days=None, provider_ref="", subscription_id="", raw=None, paid_at=None):
    pid = str(payment_id or "").strip()
    if not pid or len(pid) < 3 or len(pid) > 180:
        raise Fail("bad_request", "payment_id is missing or has a bad length.", 400)
    tier = tiers.norm_tier(tier)
    if not tier:
        raise Fail("tier_unknown", "Unknown plan. Use standard, premium or prime.", 400)
    now = int(time.time())
    paid = int(paid_at or now)
    days = int(period_days if period_days is not None else tiers.TIERS[tier]["days"])
    if days < 1 or days > 3660:
        raise Fail("bad_request", "days must be between 1 and 3660.", 400)
    amt = max(0, int(amount_cents or 0))
    did = re.sub(r"\D", "", str(discord_id or ""))[:32]
    existing = con.execute("SELECT * FROM payments WHERE payment_id = ?", (pid,)).fetchone()
    if existing is not None:
        if existing["status"] == "paid" and did and not existing["discord_id"]:
            con.execute("UPDATE payments SET discord_id = ?, notified = 0 WHERE payment_id = ?", (did, pid))
            con.commit()
            existing = con.execute("SELECT * FROM payments WHERE payment_id = ?", (pid,)).fetchone()
        return dict(existing), False
    con.execute(
        "INSERT INTO payments (payment_id, provider, tier, amount_cents, currency, status, discord_id, buyer_email, period_days, "
        "created_at, paid_at, subscription_id, provider_ref, notified, raw) VALUES (?, ?, ?, ?, ?, 'paid', ?, ?, ?, ?, ?, ?, ?, 0, ?)",
        (pid, str(provider or "manual")[:24], tier, amt, str(currency or "usd").lower()[:8], did,
         str(buyer_email or "")[:200], days, now, paid, str(subscription_id or "")[:180],
         str(provider_ref or "")[:180], json.dumps(raw or {})[:4000]))
    CORE.log_event(con, "", "", "payment", "%s %s %s %d cents" % (provider, pid, tier, amt))
    return dict(con.execute("SELECT * FROM payments WHERE payment_id = ?", (pid,)).fetchone()), True


def refund_payment(con, payment_id, reason="payment refunded", by=""):
    pid = str(payment_id or "").strip()
    pay = con.execute("SELECT * FROM payments WHERE payment_id = ?", (pid,)).fetchone()
    if pay is None:
        raise Fail("payment_unknown", "No payment was found with that ID.", 404)
    if pay["status"] != "refunded":
        con.execute("UPDATE payments SET status = 'refunded', notified = 1 WHERE payment_id = ?", (pay["payment_id"],))
        CORE.log_event(con, pay["claimed_key_id"] or "", "", "refund", "%s %s" % (pay["payment_id"], reason))
    if pay["claimed_key_id"]:
        lic = con.execute("SELECT * FROM licenses WHERE key_id = ?", (pay["claimed_key_id"],)).fetchone()
        if lic is not None:
            disable_license(con, lic, reason, by or "payment")
    return dict(con.execute("SELECT * FROM payments WHERE payment_id = ?", (pay["payment_id"],)).fetchone())


def disable_subscription(con, sub_id, reason="", by=""):
    sid = str(sub_id or "").strip()
    if not sid:
        return 0
    rows = con.execute("SELECT * FROM licenses WHERE subscription_id = ? AND status = 'active'", (sid,)).fetchall()
    for lic in rows:
        disable_license(con, lic, reason, by)
    return len(rows)


def record_subscription_renewal(con, subscription_id, payment_id, provider, amount_cents, currency, raw, provider_ref=""):
    sid = str(subscription_id or "").strip()
    if not sid:
        return False
    pid = str(payment_id or "").strip()
    if pid and con.execute("SELECT 1 FROM payments WHERE payment_id = ?", (pid,)).fetchone():
        return True
    lic = con.execute("SELECT * FROM licenses WHERE subscription_id = ? ORDER BY created_at DESC LIMIT 1", (sid,)).fetchone()
    if lic is None or lic["status"] != "active":
        return False
    tier = tiers.norm_tier(lic["tier"])
    if not tier:
        return False
    days = tiers.TIERS[tier]["days"]
    now = int(time.time())
    base_ts = int(lic["expires_at"]) if lic["expires_at"] is not None else now
    new_exp = max(now, base_ts) + days * 86400
    con.execute("UPDATE licenses SET expires_at = ? WHERE key_id = ?", (new_exp, lic["key_id"]))
    if not pid:
        pid = "renewal-%s-%d" % (sid[:60], now)
    con.execute(
        "INSERT OR IGNORE INTO payments (payment_id, provider, tier, amount_cents, currency, status, discord_id, buyer_email, "
        "period_days, created_at, paid_at, claimed_at, claimed_by, claimed_key_id, subscription_id, provider_ref, notified, raw) "
        "VALUES (?, ?, ?, ?, ?, 'claimed', ?, '', ?, ?, ?, ?, 'renewal', ?, ?, ?, 1, ?)",
        (pid, (provider + "_renewal")[:24], tier, max(0, int(amount_cents or 0)), str(currency or "usd").lower()[:8],
         lic["discord_id"], days, now, now, now, lic["key_id"], sid, str(provider_ref or "")[:180], json.dumps(raw or {})[:4000]))
    CORE.log_event(con, lic["key_id"], "", "renew", "extended to %s" % fmt_date(new_exp))
    return True


def verify_stripe(raw, header, secret, now=None, tolerance=300):
    if not secret or not header:
        return False
    now = time.time() if now is None else now
    ts = ""
    sigs = []
    for part in header.split(","):
        k, _, v = part.strip().partition("=")
        if k == "t":
            ts = v
        elif k == "v1":
            sigs.append(v)
    if not ts or not sigs:
        return False
    try:
        if abs(now - int(ts)) > tolerance:
            return False
    except ValueError:
        return False
    expected = hmac.new(secret.encode("utf-8"), ts.encode("ascii") + b"." + raw, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, s) for s in sigs)


def verify_polar(raw, headers, secret, now=None, tolerance=300):
    if not secret:
        return False
    now = time.time() if now is None else now
    wid = headers.get("webhook-id", "")
    ts = headers.get("webhook-timestamp", "")
    sig = headers.get("webhook-signature", "")
    if not wid or not ts or not sig:
        return False
    try:
        if abs(now - int(ts)) > tolerance:
            return False
    except ValueError:
        return False
    signed = wid.encode("utf-8") + b"." + ts.encode("ascii") + b"." + raw
    keys = [secret.encode("utf-8")]
    if secret.startswith("whsec_"):
        body = secret[len("whsec_"):]
        try:
            keys.append(base64.b64decode(body + "=" * (-len(body) % 4), validate=True))
        except Exception:
            pass
    expected = [hmac.new(k, signed, hashlib.sha256).digest() for k in keys]
    for part in sig.split():
        ver, _, s = part.partition(",")
        if ver != "v1":
            continue
        try:
            got = base64.b64decode(s, validate=True)
        except Exception:
            continue
        if any(hmac.compare_digest(got, e) for e in expected):
            return True
    return False


def verify_custom(raw, header, secret):
    if not secret or not header:
        return False
    given = header.strip()
    if given.lower().startswith("sha256="):
        given = given[7:]
    expected = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, given.lower())


def webhook_body():
    raw = request.get_data(cache=False, as_text=False)
    if len(raw) > MAX_WEBHOOK:
        raise Fail("bad_request", "webhook body is too large.", 413)
    return raw


@BLUEPRINT.get("/api/plans")
def plans():
    return jsonify({"ok": True, "tiers": tiers.plan_list(pay_links()), "periodDays": 30,
                    "provider": pay_provider(), "payParam": pay_param()})


@BLUEPRINT.post("/api/catalog")
def catalog():
    data = CORE.body_json()
    if data is None:
        raise Fail("bad_request", "body must be JSON")
    con = db()
    lic, _info, hwid, _key = entitlement(con, data.get("key"), data.get("hwid"))
    base = public_base()
    cat, cdir = load_catalog()
    games = tiers.filter_catalog(cat, lic["tier"], packs_map(con), base)
    for g in games:
        if g.get("cover"):
            if find_cover(cdir, g["id"]):
                g["cover"] = "api/cover/" + g["id"]
            else:
                g.pop("cover", None)
    CORE.log_event(con, lic["key_id"], hwid, "catalog", lic["tier"])
    con.commit()
    return jsonify({
        "ok": True, "tier": lic["tier"], "tierLabel": tiers.TIERS[lic["tier"]]["label"],
        "expiresAt": lic["expires_at"], "keyId": CORE.pretty(lic["key_id"]),
        "base": base + "/", "games": games,
    })


@BLUEPRINT.get("/api/pack/<gid>/<version>")
def pack_download(gid, version):
    key = request.headers.get("X-Kestrel-Key", "")
    con = db()
    lic, _info, hwid, key_text = entitlement(con, key, request.headers.get("X-Kestrel-Device", ""))
    now = time.time()
    cat, _cdir = load_catalog()
    game = next((g for g in cat["games"] if isinstance(g, dict) and g.get("id") == gid), None)
    if game is None:
        con.rollback()
        raise Fail("no_pack", "This pack is not in the catalog.", 404)
    if tiers.rank(lic["tier"]) < tiers.rank(tiers.game_min_tier(game, now)):
        con.rollback()
        raise Fail("no_pack", "This game is not in your plan.", 403)
    ver = next((v for v in game.get("versions") or [] if isinstance(v, dict) and v.get("version") == version), None)
    if ver is None:
        con.rollback()
        raise Fail("no_pack", "This pack version is not in the catalog.", 404)
    if tiers.rank(lic["tier"]) < tiers.rank(tiers.version_min_tier(game, ver, now)):
        con.rollback()
        raise Fail("no_pack", "This pack is not in your plan.", 403)
    rows = packs_map(con).get((gid, version)) or {}
    pt = tiers.pack_tier_for(lic["tier"], set(rows))
    if not pt:
        con.rollback()
        raise Fail("no_pack", "This pack is not in your plan.", 403)
    row = rows[pt]
    try:
        path = vault.pack_path(row["file_name"])
    except ValueError:
        con.rollback()
        raise Fail("pack_missing", "The pack file name is not valid.", 500)
    if not os.path.isfile(path):
        con.rollback()
        raise Fail("pack_missing", "The pack file is missing on the server.", 500)
    ck = bytes.fromhex(row["content_key"])
    wrap = vault.wrap_key(ck, key_text, hwid)
    size = os.path.getsize(path)
    con.execute(
        "INSERT INTO downloads (ts, key_id, hwid, game_id, version, tier, pack_tier, bytes, ip) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (int(time.time()), lic["key_id"], hwid, gid, version, lic["tier"], pt, size, (request.remote_addr or "")[:64]))
    CORE.log_event(con, lic["key_id"], hwid, "download", "%s %s (%s pack)" % (gid, version, pt))
    con.commit()
    resp = send_file(path, mimetype="application/octet-stream", as_attachment=False,
                     download_name="%s-%s.kpack" % (gid, version), conditional=False, etag=False, max_age=0)
    resp.headers["X-Kestrel-Wrap"] = wrap
    resp.headers["X-Kestrel-Sha256"] = row["sha256"]
    resp.headers["X-Kestrel-Size"] = str(row["size"])
    resp.headers["X-Kestrel-Pack-Tier"] = pt
    resp.headers["Cache-Control"] = "no-store"
    return resp


@BLUEPRINT.get("/api/cover/<gid>")
def cover(gid):
    _cat, cdir = load_catalog()
    path = find_cover(cdir, gid)
    if not path:
        raise Fail("not_found", "no cover for this game", 404)
    return send_file(path, max_age=3600)


@BLUEPRINT.post("/api/payments/webhook/stripe")
def stripe_webhook():
    secret = stripe_secret()
    if not secret:
        raise Fail("webhook_not_configured", "KESTREL_STRIPE_WEBHOOK_SECRET is not set on the server.", 503)
    raw = webhook_body()
    if not verify_stripe(raw, request.headers.get("Stripe-Signature", ""), secret):
        raise Fail("bad_signature", "Stripe webhook signature check failed.", 400)
    try:
        event = json.loads(raw.decode("utf-8"))
        etype = str(event.get("type") or "")
        obj = ((event.get("data") or {}).get("object")) or {}
    except Exception:
        raise Fail("bad_request", "webhook body is not JSON.", 400)
    if not isinstance(obj, dict):
        obj = {}
    con = db()
    result = {"ok": True, "received": etype}
    if etype == "checkout.session.completed":
        if obj.get("payment_status") not in ("paid", "no_payment_required", None):
            return jsonify(dict(result, ignored="payment has not cleared yet"))
        meta = obj.get("metadata") if isinstance(obj.get("metadata"), dict) else {}
        cents = int(obj.get("amount_total") or 0)
        cur = str(obj.get("currency") or "usd").lower()
        tier = tiers.norm_tier(meta.get("tier")) or tiers.tier_from_amount(cents, cur)
        if not tier:
            CORE.log_event(con, "", "", "webhook", "stripe unknown plan " + str(obj.get("id")))
            con.commit()
            return jsonify(dict(result, ignored="unknown plan: use a 2.50, 5 or 8 USD price, or set metadata.tier on the payment link"))
        _rt, ref_discord = parse_buyer_ref(obj.get("client_reference_id"))
        did = re.sub(r"\D", "", str(meta.get("discord_id") or ref_discord or ""))[:32]
        details = obj.get("customer_details") if isinstance(obj.get("customer_details"), dict) else {}
        email = details.get("email") or obj.get("customer_email") or ""
        pid = str(obj.get("id") or "")
        pay, created = record_payment(con, pid, "stripe", tier, cents, cur, did, str(email)[:200], None,
                                      str(obj.get("payment_intent") or ""), str(obj.get("subscription") or ""), obj)
        result.update(paymentId=pay["payment_id"], plan=pay["tier"], new=created)
    elif etype in ("invoice.paid", "invoice.payment_succeeded"):
        sub_id = str(obj.get("subscription") or "")
        pid = str(obj.get("id") or "")
        cents = int(obj.get("amount_paid") or 0)
        cur = str(obj.get("currency") or "usd").lower()
        if obj.get("billing_reason") == "subscription_create":
            result["ignored"] = "the first invoice is covered by the checkout payment"
        elif sub_id and pid:
            lic = con.execute("SELECT 1 FROM licenses WHERE subscription_id = ? LIMIT 1", (sub_id,)).fetchone()
            if lic is None:
                result["ignored"] = "no key for this subscription yet"
            elif record_subscription_renewal(con, sub_id, pid, "stripe", cents, cur, obj,
                                             str(obj.get("charge") or obj.get("payment_intent") or "")):
                result["renewed"] = sub_id
            else:
                result["ignored"] = "subscription is not active"
    elif etype in ("charge.refunded", "charge.dispute.created"):
        if etype == "charge.refunded":
            total = int(obj.get("amount") or 0)
            back = int(obj.get("amount_refunded") or 0)
            full = bool(obj.get("refunded")) or (total > 0 and back >= total)
            if not full:
                CORE.log_event(con, "", "", "refund_partial", "stripe charge %s: %d of %d cents" % (obj.get("id"), back, total))
                con.commit()
                return jsonify(dict(result, ignored="partial refund; the key stays active"))
        refs = []
        for key_name in ("payment_intent", "charge", "id"):
            val = str(obj.get(key_name) or "")
            if val and val not in refs:
                refs.append(val)
        pay = None
        if refs:
            marks = ",".join("?" * len(refs))
            pay = con.execute(
                "SELECT * FROM payments WHERE provider_ref IN (%s) OR payment_id IN (%s) ORDER BY created_at DESC LIMIT 1" % (marks, marks),
                refs + refs).fetchone()
        if pay is not None:
            refund_payment(con, pay["payment_id"], "stripe " + etype, "stripe")
            result["refunded"] = pay["payment_id"]
        else:
            result["ignored"] = "no matching payment for this charge"
    con.commit()
    return jsonify(result)


@BLUEPRINT.post("/api/payments/webhook/polar")
def polar_webhook():
    secret = polar_secret()
    if not secret:
        raise Fail("webhook_not_configured", "KESTREL_POLAR_WEBHOOK_SECRET is not set on the server.", 503)
    raw = webhook_body()
    if not verify_polar(raw, request.headers, secret):
        raise Fail("bad_signature", "Polar webhook signature check failed.", 400)
    try:
        event = json.loads(raw.decode("utf-8"))
        etype = str(event.get("type") or "")
        obj = event.get("data") or {}
    except Exception:
        raise Fail("bad_request", "webhook body is not JSON.", 400)
    if not isinstance(obj, dict):
        obj = {}
    con = db()
    result = {"ok": True, "received": etype}
    if etype in ("order.paid", "order.updated", "order.refunded"):
        pid = str(obj.get("id") or "")
        status = str(obj.get("status") or "")
        sub_id = str(obj.get("subscription_id") or "")
        meta = obj.get("metadata") if isinstance(obj.get("metadata"), dict) else {}
        cust = obj.get("customer") if isinstance(obj.get("customer"), dict) else {}
        cust_meta = cust.get("metadata") if isinstance(cust.get("metadata"), dict) else {}
        total = int(obj.get("total_amount") or 0)
        back = int(obj.get("refunded_amount") or 0)
        full_refund = status == "refunded" or (total > 0 and back >= total)
        if etype == "order.refunded" or status in ("refunded", "partially_refunded"):
            if not full_refund:
                CORE.log_event(con, "", "", "refund_partial", "polar order %s: %s of %s cents" % (pid, back, total))
                con.commit()
                return jsonify(dict(result, ignored="partial refund; the key stays active"))
            pay = con.execute("SELECT * FROM payments WHERE payment_id = ?", (pid,)).fetchone()
            if pay is not None:
                refund_payment(con, pid, "polar refund", "polar")
                result["refunded"] = pid
            elif sub_id:
                n = disable_subscription(con, sub_id, "polar refund", "polar")
                result["refunded"] = sub_id if n else "no active key for this subscription"
            con.commit()
            return jsonify(result)
        if etype == "order.updated" and status in ("void",):
            pay = con.execute("SELECT * FROM payments WHERE payment_id = ?", (pid,)).fetchone()
            if pay is not None:
                refund_payment(con, pid, "polar void", "polar")
                result["refunded"] = pid
            con.commit()
            return jsonify(result)
        if not (etype == "order.paid" or (etype == "order.updated" and status == "paid")):
            return jsonify(dict(result, ignored="not a paid order"))
        cents = int(obj.get("net_amount") if obj.get("net_amount") is not None else (obj.get("total_amount") or 0))
        cur = str(obj.get("currency") or "usd").lower()
        ref = str(meta.get("reference_id") or cust_meta.get("reference_id") or "")
        _rt, ref_discord = parse_buyer_ref(ref)
        did = re.sub(r"\D", "", str(meta.get("discord_id") or cust_meta.get("discord_id") or ref_discord or ""))[:32]
        if sub_id:
            existing = con.execute("SELECT 1 FROM licenses WHERE subscription_id = ? LIMIT 1", (sub_id,)).fetchone()
            if existing is not None:
                if record_subscription_renewal(con, sub_id, pid, "polar", cents, cur, obj, pid):
                    result["renewed"] = sub_id
                else:
                    result["ignored"] = "subscription is not active"
                con.commit()
                return jsonify(result)
        tier = tiers.norm_tier(meta.get("tier")) or polar_products().get(str(obj.get("product_id") or "")) or tiers.tier_from_amount(cents, cur)
        if not tier:
            CORE.log_event(con, "", "", "webhook", "polar unknown plan " + pid)
            con.commit()
            return jsonify(dict(result, ignored="unknown plan: set KESTREL_POLAR_PRODUCT_STANDARD/PREMIUM/PRIME, add metadata.tier, or use a 2.50, 5 or 8 USD product"))
        if pid:
            pay, created = record_payment(con, pid, "polar", tier, cents, cur, did, str(cust.get("email") or "")[:200],
                                          None, "", sub_id, obj)
            result.update(paymentId=pay["payment_id"], plan=pay["tier"], new=created)
    elif etype in ("subscription.revoked", "subscription.canceled"):
        sub_id = str(obj.get("id") or "")
        n = disable_subscription(con, sub_id, "polar subscription ended", "polar")
        if n:
            result["disabled"] = sub_id
    con.commit()
    return jsonify(result)


@BLUEPRINT.post("/api/payments/webhook/custom")
def custom_webhook():
    secret = custom_secret()
    if not secret:
        raise Fail("webhook_not_configured", "KESTREL_WEBHOOK_SECRET is not set on the server.", 503)
    raw = webhook_body()
    if not verify_custom(raw, request.headers.get("X-Kestrel-Signature", ""), secret):
        raise Fail("bad_signature", "X-Kestrel-Signature check failed.", 400)
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception:
        raise Fail("bad_request", "webhook body is not JSON.", 400)
    if not isinstance(data, dict):
        raise Fail("bad_request", "webhook body must be a JSON object.", 400)
    con = db()
    pid = str(data.get("payment_id") or "").strip()
    status = str(data.get("status") or "paid").lower()
    if status in ("refunded", "chargeback", "void", "canceled"):
        pay = refund_payment(con, pid, "custom webhook " + status, "webhook")
        con.commit()
        return jsonify({"ok": True, "refunded": pay["payment_id"]})
    if status not in ("paid", "completed", "succeeded"):
        raise Fail("payment_unpaid", "status must be paid or refunded.", 400)
    cents = int(data.get("amount_cents") or 0)
    cur = str(data.get("currency") or "usd").lower()
    tier = tiers.norm_tier(data.get("tier")) or tiers.tier_from_amount(cents, cur)
    if not tier:
        raise Fail("tier_unknown", "Set tier to standard, premium or prime.", 400)
    sub_id = str(data.get("subscription_id") or "")
    if sub_id and pid:
        existing = con.execute("SELECT 1 FROM licenses WHERE subscription_id = ? LIMIT 1", (sub_id,)).fetchone()
        if existing is not None:
            renewed = record_subscription_renewal(con, sub_id, pid, "custom", cents, cur, data, pid)
            con.commit()
            if not renewed:
                raise Fail("subscription_inactive", "That subscription is not active.", 409)
            return jsonify({"ok": True, "renewed": sub_id, "paymentId": pid})
    pay, created = record_payment(con, pid, "custom", tier, cents, cur, data.get("discord_id"), data.get("email") or "",
                                  data.get("period_days"), "", sub_id, data)
    con.commit()
    return jsonify({"ok": True, "paymentId": pay["payment_id"], "plan": pay["tier"], "new": created})


@BLUEPRINT.post("/api/bot/claim")
@require_bot
def bot_claim():
    data = CORE.body_json()
    if data is None:
        raise Fail("bad_request", "body must be JSON")
    pid = str(data.get("payment_id") or "").strip()
    did = re.sub(r"\D", "", str(data.get("discord_id") or ""))[:32]
    dname = keymint.sanitize_note(data.get("discord_name") or "", 40)
    if not pid:
        raise Fail("payment_unknown", "Give the payment ID from your payment receipt or the bot message.", 400)
    if not did:
        raise Fail("bad_request", "discord_id is required.", 400)
    con = db()
    try:
        con.execute("BEGIN IMMEDIATE")
    except sqlite3.OperationalError:
        raise Fail("busy", "The server is busy. Try again in a moment.", 503)
    pay = con.execute("SELECT * FROM payments WHERE payment_id = ?", (pid,)).fetchone()
    if pay is None:
        con.rollback()
        raise Fail("payment_unknown", "No payment was found with that ID. Check the ID and try again.", 404)
    if pay["status"] == "claimed":
        con.rollback()
        raise Fail("payment_used", "That payment ID was already used. Each payment gives one key.", 409)
    if pay["status"] == "refunded":
        con.rollback()
        raise Fail("payment_refunded", "That payment was refunded, so it cannot be used.", 409)
    if pay["status"] != "paid":
        con.rollback()
        raise Fail("payment_unpaid", "That payment has not cleared yet. Try again in a minute.", 409)
    if pay["discord_id"] and pay["discord_id"] != did:
        con.rollback()
        raise Fail("payment_owner", "That payment belongs to a different Discord user.", 403)
    tier = tiers.norm_tier(pay["tier"])
    if not tier:
        con.rollback()
        raise Fail("tier_unknown", "That payment has an unknown plan. Ask an admin to fix it.", 409)
    now = int(time.time())
    days = int(pay["period_days"] or tiers.TIERS[tier]["days"])
    if days < 1 or days > 3660:
        days = tiers.TIERS[tier]["days"]
    expires = now + days * 86400
    who = dname or ("discord " + did[-4:])
    note = keymint.sanitize_note("%s | %s | until %s" % (tier, who, fmt_date(expires)), 120)
    try:
        key_text, meta = keymint.mint(tier, note)
    except keymint.SigningUnavailable as e:
        con.rollback()
        raise Fail("no_signing_key", "The server cannot make keys yet: %s." % e, 503)
    kid = meta["id"]
    con.execute(
        "INSERT INTO licenses (key_id, key_text, tier, status, discord_id, discord_name, note, payment_id, created_at, expires_at, subscription_id) "
        "VALUES (?, ?, ?, 'active', ?, ?, ?, ?, ?, ?, ?)",
        (kid, key_text, tier, did, dname, note, pid, now, expires, str(pay["subscription_id"] or "")))
    cur = con.execute(
        "UPDATE payments SET status = 'claimed', claimed_at = ?, claimed_by = ?, claimed_key_id = ?, discord_id = ?, notified = 1 "
        "WHERE payment_id = ? AND status = 'paid'", (now, did, kid, did, pid))
    if cur.rowcount != 1:
        con.rollback()
        raise Fail("payment_used", "That payment ID was already used. Each payment gives one key.", 409)
    CORE.log_event(con, kid, "", "claim", "%s %s payment %s" % (tier, did, pid))
    con.commit()
    return jsonify(key_payload(kid, key_text, tier, expires, days, pid, note, did))


@BLUEPRINT.post("/api/bot/keys/generate")
@require_bot
def bot_generate():
    data = CORE.body_json() or {}
    tier = tiers.norm_tier(data.get("tier"))
    if not tier:
        raise Fail("tier_unknown", "tier must be standard, premium or prime.", 400)
    did = re.sub(r"\D", "", str(data.get("discord_id") or ""))[:32]
    dname = keymint.sanitize_note(data.get("discord_name") or "", 40)
    by = keymint.sanitize_note(data.get("by") or "", 40)
    days_raw = data.get("days")
    if days_raw is None:
        days = tiers.TIERS[tier]["days"]
    else:
        try:
            days = int(days_raw)
        except (TypeError, ValueError):
            raise Fail("bad_request", "days must be a number (0 = never expires).", 400)
        if days < 0 or days > 3660:
            raise Fail("bad_request", "days must be between 0 and 3660.", 400)
    now = int(time.time())
    exp = None if days == 0 else now + days * 86400
    base_note = keymint.sanitize_note(data.get("note") or "", 60)
    parts = [tier, base_note or "generated"]
    if dname:
        parts.append(dname)
    parts.append(("discord " + did) if did else "admin key")
    if exp:
        parts.append("until " + fmt_date(exp))
    note = " | ".join(parts)
    try:
        key_text, meta = keymint.mint(tier, note)
    except keymint.SigningUnavailable as e:
        raise Fail("no_signing_key", "The server cannot make keys yet: %s." % e, 503)
    con = db()
    con.execute(
        "INSERT INTO licenses (key_id, key_text, tier, status, discord_id, discord_name, note, payment_id, created_at, expires_at) "
        "VALUES (?, ?, ?, 'active', ?, ?, ?, ?, ?, ?)",
        (meta["id"], key_text, tier, did, dname, note, "manual:" + (by or "bot"), now, exp))
    CORE.log_event(con, meta["id"], "", "generate", "%s by %s" % (tier, by or "bot"))
    con.commit()
    return jsonify(key_payload(meta["id"], key_text, tier, exp, days, "", note, did))


@BLUEPRINT.post("/api/bot/keys/disable")
@require_bot
def bot_disable():
    data = CORE.body_json() or {}
    con = db()
    lic = find_license(con, data)
    reason = keymint.sanitize_note(data.get("reason") or "", 160)
    by = keymint.sanitize_note(data.get("by") or "", 64)
    already = lic["status"] == "disabled"
    if not already:
        disable_license(con, lic, reason, by)
        con.commit()
    row = con.execute("SELECT * FROM licenses WHERE key_id = ?", (lic["key_id"],)).fetchone()
    out = license_json(con, row)
    out.update(ok=True, already=already)
    return jsonify(out)


@BLUEPRINT.post("/api/bot/keys/enable")
@require_bot
def bot_enable():
    data = CORE.body_json() or {}
    con = db()
    lic = find_license(con, data)
    days = data.get("days")
    if days is not None:
        try:
            days = int(days)
        except (TypeError, ValueError):
            raise Fail("bad_request", "days must be a number (0 = never expires).", 400)
        if days < 0 or days > 3660:
            raise Fail("bad_request", "days must be between 0 and 3660.", 400)
    by = keymint.sanitize_note(data.get("by") or "", 64)
    enable_license(con, lic, days, by)
    con.commit()
    row = con.execute("SELECT * FROM licenses WHERE key_id = ?", (lic["key_id"],)).fetchone()
    out = license_json(con, row)
    out["ok"] = True
    return jsonify(out)


@BLUEPRINT.get("/api/bot/keys/<key_id>")
@require_bot
def bot_key_info(key_id):
    kid = CORE.norm_key_id(key_id)
    if not kid:
        raise Fail("bad_request", "key_id must be 16 hex digits like A1B2-C3D4-E5F6-0718.", 400)
    con = db()
    row = con.execute("SELECT * FROM licenses WHERE key_id = ?", (kid,)).fetchone()
    if row is None:
        raise Fail("key_unknown", "No key was found with that ID.", 404)
    out = license_json(con, row)
    out["ok"] = True
    return jsonify(out)


@BLUEPRINT.get("/api/bot/keys")
@require_bot
def bot_keys():
    con = db()
    did = re.sub(r"\D", "", request.args.get("discord_id") or "")[:32]
    q = "SELECT * FROM licenses"
    args = []
    if did:
        q += " WHERE discord_id = ?"
        args.append(did)
    q += " ORDER BY created_at DESC LIMIT 25"
    rows = con.execute(q, args).fetchall()
    return jsonify({"ok": True, "keys": [license_json(con, r) for r in rows]})


@BLUEPRINT.post("/api/bot/payments/record")
@require_bot
def bot_record_payment():
    data = CORE.body_json() or {}
    tier = tiers.norm_tier(data.get("tier"))
    if not tier:
        raise Fail("tier_unknown", "tier must be standard, premium or prime.", 400)
    days_raw = data.get("days")
    if days_raw is None:
        days = tiers.TIERS[tier]["days"]
    else:
        try:
            days = int(days_raw)
        except (TypeError, ValueError):
            raise Fail("bad_request", "days must be a number.", 400)
        if days < 1 or days > 3660:
            raise Fail("bad_request", "days must be between 1 and 3660.", 400)
    cents = data.get("amount_cents")
    try:
        cents = int(cents) if cents is not None else tiers.TIERS[tier]["price_cents"]
    except (TypeError, ValueError):
        raise Fail("bad_request", "amount_cents must be a number.", 400)
    con = db()
    pid = str(data.get("payment_id") or "").strip()
    pay, created = record_payment(con, pid, str(data.get("provider") or "manual")[:24], tier, cents,
                                  str(data.get("currency") or "usd").lower(), data.get("discord_id"),
                                  data.get("email") or "", days, "", str(data.get("subscription_id") or ""), data)
    con.commit()
    return jsonify({"ok": True, "new": created, "payment": payment_json(pay)})


@BLUEPRINT.post("/api/bot/payments/refund")
@require_bot
def bot_refund_payment():
    data = CORE.body_json() or {}
    pid = str(data.get("payment_id") or "").strip()
    if not pid:
        raise Fail("payment_unknown", "Give a payment ID.", 400)
    by = keymint.sanitize_note(data.get("by") or "admin", 40)
    con = db()
    pay = refund_payment(con, pid, "refunded by " + by, by)
    con.commit()
    return jsonify({"ok": True, "payment": payment_json(pay)})


@BLUEPRINT.get("/api/bot/payments/unnotified")
@require_bot
def bot_unnotified():
    con = db()
    rows = con.execute(
        "SELECT * FROM payments WHERE status = 'paid' AND notified = 0 ORDER BY paid_at ASC, created_at ASC LIMIT 20").fetchall()
    return jsonify({"ok": True, "payments": [payment_json(r) for r in rows]})


@BLUEPRINT.post("/api/bot/payments/notified")
@require_bot
def bot_notified():
    data = CORE.body_json() or {}
    ids = data.get("payment_ids") if isinstance(data.get("payment_ids"), list) else []
    con = db()
    ids = [str(i) for i in ids[:100]]
    for pid in ids:
        con.execute("UPDATE payments SET notified = 1 WHERE payment_id = ?", (pid,))
    con.commit()
    return jsonify({"ok": True, "marked": len(ids)})


@BLUEPRINT.get("/api/bot/status")
@require_bot
def bot_status():
    try:
        keymint.load_private_key()
        signing = True
    except keymint.SigningUnavailable:
        signing = False
    return jsonify({"ok": True, "signing": signing, "provider": pay_provider(), "payParam": pay_param(),
                    "tiers": tiers.plan_list(pay_links()), "periodDays": 30})
