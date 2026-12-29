import base64
import hashlib
import hmac
import json
import os
import shutil
import subprocess
import sys
import time
import uuid

from conftest import BACKEND

import app as srv
import cloud
import tiers
import vault

HWID = "a1b2c3d4e5f60718"
HWID2 = "1111222233334444"
BOT = {"X-Kestrel-Bot": "bot-secret"}


def make_pack(gid, version, tier, content, entry="run.sh", mods=("Mod One",)):
    ck = os.urandom(32)
    blob = vault.encrypt_bytes(content, ck)
    rel = "%s/%s/%s.kpack" % (gid, version, tier)
    path = vault.pack_path(rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(blob)
    con = srv.connect()
    cloud.ensure_schema(con)
    con.execute(
        "INSERT OR REPLACE INTO packs (game_id, version, tier, file_name, content_key, sha256, size, files, mods, entry, uploaded_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (gid, version, tier, rel, ck.hex(), hashlib.sha256(content).hexdigest(), len(content),
         json.dumps([{"name": entry, "size": len(content)}]), json.dumps(list(mods)), entry, int(time.time())))
    con.commit()
    con.close()
    return blob


def seed_packs():
    return {
        ("alpha", "1.0.0", "any"): make_pack("alpha", "1.0.0", "any", b"ALPHA-ANY-CONTENT", mods=("Alpha Mod",)),
        ("beta", "1.0.0", "standard"): make_pack("beta", "1.0.0", "standard", b"BETA-STD-CONTENT", mods=("Small Mod",)),
        ("beta", "1.0.0", "premium"): make_pack("beta", "1.0.0", "premium", b"BETA-PREM-CONTENT", mods=("Small Mod", "Mid Mod")),
        ("beta", "1.0.0", "prime"): make_pack("beta", "1.0.0", "prime", b"BETA-PRIME-CONTENT", mods=("Small Mod", "Mid Mod", "Big Mod")),
        ("beta", "0.9.0", "prime"): make_pack("beta", "0.9.0", "prime", b"BETA-OLD-CONTENT"),
        ("gamma", "1.0.0", "standard"): make_pack("gamma", "1.0.0", "standard", b"GAMMA-STD"),
        ("hidden-game", "1.0.0", "prime"): make_pack("hidden-game", "1.0.0", "prime", b"HIDDEN-CONTENT"),
        ("future-game", "1.0.0", "prime"): make_pack("future-game", "1.0.0", "prime", b"FUTURE-CONTENT"),
        ("released-game", "1.0.0", "any"): make_pack("released-game", "1.0.0", "any", b"RELEASED-CONTENT"),
        ("prime-game", "1.0.0", "prime"): make_pack("prime-game", "1.0.0", "prime", b"PRIME-CONTENT"),
    }


def stripe_event(etype, obj):
    return {"id": "evt_" + uuid.uuid4().hex[:10], "type": etype, "data": {"object": obj}}


def post_stripe(client, event, secret="whsec_test", ts=None, sig=None):
    raw = json.dumps(event).encode("utf-8")
    ts = int(time.time()) if ts is None else ts
    good = hmac.new(secret.encode(), ("%d." % ts).encode() + raw, hashlib.sha256).hexdigest()
    header = "t=%d,v1=%s" % (ts, sig if sig is not None else good)
    return client.post("/api/payments/webhook/stripe", data=raw, content_type="application/json",
                       headers={"Stripe-Signature": header})


def polar_secret_bytes(secret=None):
    secret = secret or os.environ["KESTREL_POLAR_WEBHOOK_SECRET"]
    body = secret[len("whsec_"):]
    return base64.b64decode(body + "=" * (-len(body) % 4))


def post_polar(client, event, secret=None, bad=False, legacy=False):
    secret = secret or os.environ["KESTREL_POLAR_WEBHOOK_SECRET"]
    raw = json.dumps(event).encode("utf-8")
    wid = "msg_" + uuid.uuid4().hex[:10]
    ts = str(int(time.time()))
    signed = wid.encode() + b"." + ts.encode() + b"." + raw
    key = secret.encode() if legacy else polar_secret_bytes(secret)
    sig = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode()
    if bad:
        sig = base64.b64encode(b"x" * 32).decode()
    headers = {"webhook-id": wid, "webhook-timestamp": ts, "webhook-signature": "v1," + sig}
    return client.post("/api/payments/webhook/polar", data=raw, content_type="application/json", headers=headers)


def post_custom(client, body, secret="custom-secret", bad=False):
    raw = json.dumps(body).encode("utf-8")
    sig = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    if bad:
        sig = "0" * 64
    return client.post("/api/payments/webhook/custom", data=raw, content_type="application/json",
                       headers={"X-Kestrel-Signature": "sha256=" + sig})


def record_payment(client, pid, tier, discord_id="", days=None, amount=None):
    body = {"payment_id": pid, "tier": tier, "discord_id": discord_id, "by": "tester"}
    if days is not None:
        body["days"] = days
    if amount is not None:
        body["amount_cents"] = amount
    r = client.post("/api/bot/payments/record", json=body, headers=BOT)
    assert r.status_code == 200, r.get_json()
    return r.get_json()["payment"]


def claim(client, pid, discord_id, name="buyer"):
    r = client.post("/api/bot/claim", json={"payment_id": pid, "discord_id": discord_id, "discord_name": name}, headers=BOT)
    return r


def checkout_obj(pid="cs_test_1", cents=500, cur="usd", ref=None, meta=None, sub=None, pi=None, status="paid", email="b@example.com"):
    obj = {"id": pid, "amount_total": cents, "currency": cur, "payment_status": status,
           "customer_details": {"email": email}, "metadata": meta or {}, "subscription": sub, "payment_intent": pi}
    if ref is not None:
        obj["client_reference_id"] = ref
    return obj


def catalog(client, key, hwid=HWID):
    r = client.post("/api/catalog", json={"key": key, "hwid": hwid})
    return r


def catalog_games(client, key, hwid=HWID):
    r = catalog(client, key, hwid)
    assert r.status_code == 200, r.get_json()
    return {g["id"]: g for g in r.get_json()["games"]}


def download(client, gid, version, key, hwid=HWID):
    return client.get("/api/pack/%s/%s" % (gid, version), headers={"X-Kestrel-Key": key, "X-Kestrel-Device": hwid})


def test_plans_and_bot_auth(client):
    r = client.get("/api/plans")
    body = r.get_json()
    assert r.status_code == 200 and body["ok"]
    plans = {t["id"]: t for t in body["tiers"]}
    assert plans["standard"]["priceCents"] == 250 and plans["premium"]["priceCents"] == 500 and plans["prime"]["priceCents"] == 800
    assert plans["standard"]["price"] == "$2.50" and plans["prime"]["price"] == "$8.00"
    assert plans["prime"]["hidden"] is True and plans["standard"]["hidden"] is False
    assert body["provider"] == "stripe" and body["payParam"] == "client_reference_id"
    assert client.get("/api/bot/status").status_code == 401
    r = client.get("/api/bot/status", headers=BOT)
    assert r.status_code == 200 and r.get_json()["signing"] is True
    assert client.post("/api/bot/claim", json={"payment_id": "x", "discord_id": "1"}).status_code == 401
    r = client.post("/api/bot/claim", json={"payment_id": "x", "discord_id": "1"}, headers={"X-Kestrel-Bot": "wrong"})
    assert r.status_code == 401 and r.get_json()["error"] == "unauthorized"
    assert client.get("/api/bot/keys").status_code == 401


def test_stripe_claim_catalog_download_disable_enable(client):
    seed_packs()
    ev = stripe_event("checkout.session.completed", checkout_obj(pid="cs_1", cents=500, ref="premium:111", pi="pi_1"))
    r = post_stripe(client, ev)
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["paymentId"] == "cs_1" and r.get_json()["plan"] == "premium" and r.get_json()["new"] is True
    assert post_stripe(client, ev).get_json()["new"] is False

    r = client.get("/api/bot/payments/unnotified", headers=BOT)
    items = r.get_json()["payments"]
    assert len(items) == 1 and items[0]["discordId"] == "111" and items[0]["paymentId"] == "cs_1"
    r = client.post("/api/bot/payments/notified", json={"payment_ids": ["cs_1"]}, headers=BOT)
    assert r.get_json()["marked"] == 1
    assert client.get("/api/bot/payments/unnotified", headers=BOT).get_json()["payments"] == []

    r = claim(client, "cs_1", "222")
    assert r.status_code == 403 and r.get_json()["error"] == "payment_owner"
    r = claim(client, "cs_999", "111")
    assert r.status_code == 404 and r.get_json()["error"] == "payment_unknown"
    r = claim(client, "cs_1", "111", "Buyer One")
    assert r.status_code == 200, r.get_json()
    key = r.get_json()["key"]
    kid = r.get_json()["keyId"]
    assert key.startswith("KST1.") and r.get_json()["tier"] == "premium" and r.get_json()["tierLabel"] == "Premium"
    assert abs(r.get_json()["expiresAt"] - (time.time() + 30 * 86400)) < 120
    info, err = srv.verify_key(key)
    assert info is not None and err is None and srv.pretty(info["id"]) == kid
    assert info["note"].startswith("premium | Buyer One | until ")
    r = claim(client, "cs_1", "111")
    assert r.status_code == 409 and r.get_json()["error"] == "payment_used"

    games = catalog_games(client, key)
    assert set(games) == {"alpha", "beta", "gamma", "released-game"}
    assert games["alpha"]["cover"] == "api/cover/alpha"
    assert games["beta"]["versions"][0]["version"] == "1.0.0"
    assert [v["version"] for v in games["beta"]["versions"]] == ["1.0.0"]
    bv = games["beta"]["versions"][0]
    assert bv["tier"] == "premium" and bv["mods"] == ["Small Mod", "Mid Mod"] and bv["restore"] is True
    assert bv["zip"].endswith("/api/pack/beta/1.0.0")
    assert bv["sha256"] == hashlib.sha256(b"BETA-PREM-CONTENT").hexdigest()
    assert games["gamma"]["versions"][0]["tier"] == "standard"
    assert "hidden-game" not in games and "future-game" not in games and "prime-game" not in games
    assert "soon" not in games and "website-only" not in games
    r = client.get("/api/cover/alpha")
    assert r.status_code == 200 and r.data.startswith(b"RIFF")
    assert client.get("/api/cover/beta").status_code == 404

    assert catalog(client, key, HWID2).status_code == 403
    assert catalog(client, key, HWID2).get_json()["error"] == "locked"
    assert catalog(client, key, "zzz").status_code == 400
    assert catalog(client, "not-a-key").status_code == 400

    r = download(client, "beta", "1.0.0", key)
    assert r.status_code == 200
    wrap = r.headers["X-Kestrel-Wrap"]
    assert r.headers["X-Kestrel-Pack-Tier"] == "premium"
    assert r.headers["X-Kestrel-Sha256"] == hashlib.sha256(b"BETA-PREM-CONTENT").hexdigest()
    ck = vault.unwrap_key(wrap, key, HWID)
    assert vault.decrypt_bytes(r.data, ck) == b"BETA-PREM-CONTENT"
    try:
        vault.unwrap_key(wrap, key, HWID2)
        raise AssertionError("wrap must be bound to the device")
    except Exception:
        pass
    assert download(client, "beta", "1.0.0", key, HWID2).status_code == 403
    assert download(client, "hidden-game", "1.0.0", key).status_code == 403
    assert download(client, "beta", "0.9.0", key).status_code == 403
    con = srv.connect()
    assert con.execute("SELECT COUNT(*) FROM downloads").fetchone()[0] == 1
    assert con.execute("SELECT COUNT(*) FROM activations").fetchone()[0] == 1
    con.close()

    r = client.post("/api/bot/keys/disable", json={"key_id": kid, "reason": "chargeback", "by": "admin"}, headers=BOT)
    assert r.status_code == 200 and r.get_json()["status"] == "disabled" and r.get_json()["already"] is False
    r = client.post("/api/bot/keys/disable", json={"payment_id": "cs_1"}, headers=BOT)
    assert r.get_json()["already"] is True
    r = catalog(client, key)
    assert r.status_code == 403 and r.get_json()["error"] == "key_disabled" and "chargeback" in r.get_json()["detail"]
    assert download(client, "beta", "1.0.0", key).status_code == 403
    r = client.post("/api/license/verify", json={"key": key, "hwid": HWID})
    assert r.get_json()["state"] == "revoked" and "chargeback" in r.get_json()["detail"]
    r = client.post("/api/license/status", json={"key": key, "hwid": HWID})
    assert r.get_json()["state"] == "revoked"
    r = client.get("/api/license/status?key_id=" + kid)
    assert r.get_json()["state"] == "revoked"
    r = client.post("/api/license/activate", json={"key": key, "hwid": HWID})
    assert r.status_code == 403 and r.get_json()["state"] == "revoked"
    r = client.get("/api/bot/keys/" + kid, headers=BOT)
    assert r.status_code == 200 and r.get_json()["status"] == "disabled" and r.get_json()["hwid"] == "A1B2-C3D4-E5F6-0718"

    r = client.post("/api/bot/keys/enable", json={"key_id": kid, "days": 10, "by": "admin"}, headers=BOT)
    assert r.status_code == 200 and r.get_json()["status"] == "active"
    assert abs(r.get_json()["expiresAt"] - (time.time() + 10 * 86400)) < 120
    games = catalog_games(client, key)
    assert "beta" in games
    r = client.post("/api/license/verify", json={"key": key, "hwid": HWID})
    assert r.get_json()["state"] == "ok"
    assert client.post("/api/bot/keys/disable", json={"key_id": "0000000000000000"}, headers=BOT).status_code == 404


def test_standard_tier_catalog(client):
    seed_packs()
    record_payment(client, "pay_std", "standard", "201")
    r = claim(client, "pay_std", "201")
    assert r.status_code == 200
    key = r.get_json()["key"]
    assert r.get_json()["tier"] == "standard"
    games = catalog_games(client, key)
    assert set(games) == {"alpha", "released-game"}
    assert games["alpha"]["versions"][0]["tier"] == "any"
    assert download(client, "alpha", "1.0.0", key).status_code == 200
    assert download(client, "released-game", "1.0.0", key).status_code == 200
    assert download(client, "beta", "1.0.0", key).status_code == 403
    r = download(client, "prime-game", "1.0.0", key)
    assert r.status_code == 403 and r.get_json()["error"] == "no_pack"


def test_premium_tier_gets_premium_and_lower_packs_only(client):
    seed_packs()
    record_payment(client, "pay_prem", "premium", "202")
    key = claim(client, "pay_prem", "202").get_json()["key"]
    games = catalog_games(client, key)
    assert set(games) == {"alpha", "beta", "gamma", "released-game"}
    assert games["beta"]["versions"][0]["tier"] == "premium"
    assert games["gamma"]["versions"][0]["tier"] == "standard"
    blob = b"GAMMA-STD"
    r = download(client, "gamma", "1.0.0", key)
    assert r.status_code == 200 and r.headers["X-Kestrel-Pack-Tier"] == "standard"
    assert vault.decrypt_bytes(r.data, vault.unwrap_key(r.headers["X-Kestrel-Wrap"], key, HWID)) == blob
    r = download(client, "beta", "1.0.0", key)
    assert vault.decrypt_bytes(r.data, vault.unwrap_key(r.headers["X-Kestrel-Wrap"], key, HWID)) == b"BETA-PREM-CONTENT"


def test_prime_tier_sees_everything_including_hidden(client):
    seed_packs()
    record_payment(client, "pay_prime", "prime", "203")
    r = claim(client, "pay_prime", "203")
    key = r.get_json()["key"]
    assert r.get_json()["plan"]["hidden"] is True
    games = catalog_games(client, key)
    assert {"alpha", "beta", "gamma", "hidden-game", "future-game", "released-game", "prime-game", "soon"} <= set(games)
    assert "website-only" not in games
    assert [v["version"] for v in games["beta"]["versions"]] == ["1.0.0", "0.9.0"]
    assert games["beta"]["versions"][0]["tier"] == "prime"
    assert games["beta"]["versions"][0]["mods"] == ["Small Mod", "Mid Mod", "Big Mod"]
    assert games["gamma"]["versions"][0]["tier"] == "standard"
    assert games["soon"]["versions"] == []
    for gid, content in (("hidden-game", b"HIDDEN-CONTENT"), ("future-game", b"FUTURE-CONTENT"),
                         ("prime-game", b"PRIME-CONTENT"), ("beta", b"BETA-PRIME-CONTENT")):
        r = download(client, gid, "1.0.0", key)
        assert r.status_code == 200, (gid, r.get_json())
        assert vault.decrypt_bytes(r.data, vault.unwrap_key(r.headers["X-Kestrel-Wrap"], key, HWID)) == content


def test_hidden_game_becomes_visible_after_release(client, fresh):
    seed_packs()
    make_pack("hidden-game", "1.0.0", "premium", b"HIDDEN-PREM-CONTENT")
    make_pack("future-game", "1.0.0", "premium", b"FUTURE-PREM-CONTENT")
    record_payment(client, "pay_p", "premium", "204")
    key = claim(client, "pay_p", "204").get_json()["key"]
    assert "hidden-game" not in catalog_games(client, key)
    assert "future-game" not in catalog_games(client, key)
    cat = json.loads((fresh["catalog_dir"] / "games.json").read_text())
    for g in cat["games"]:
        if g["id"] == "hidden-game":
            g["hidden"] = False
            g["tier"] = "premium"
        if g["id"] == "future-game":
            g["releaseAt"] = "2020-02-02"
            g["tier"] = "premium"
    (fresh["catalog_dir"] / "games.json").write_text(json.dumps(cat))
    games = catalog_games(client, key)
    assert "hidden-game" in games and "future-game" in games
    assert games["hidden-game"]["versions"][0]["tier"] == "premium"
    assert download(client, "hidden-game", "1.0.0", key).status_code == 200
    assert tiers.is_hidden({"hidden": True, "releaseAt": "2020-01-01"}) is True
    assert tiers.is_hidden({"releaseAt": "2099-01-01"}, now=time.time()) is True
    assert tiers.is_hidden({"releaseAt": "2020-01-01"}, now=time.time()) is False


def test_stripe_tier_comes_from_amount_or_trusted_metadata_not_buyer_ref(client):
    seed_packs()
    r = post_stripe(client, stripe_event("checkout.session.completed", checkout_obj(pid="cs_tamper", cents=250, ref="prime:301")))
    body = r.get_json()
    assert body["plan"] == "standard"
    r = claim(client, "cs_tamper", "301")
    assert r.get_json()["tier"] == "standard"
    r = post_stripe(client, stripe_event("checkout.session.completed", checkout_obj(pid="cs_unpaid", cents=500, status="unpaid")))
    assert r.status_code == 200 and "ignored" in r.get_json()
    assert catalog(client, "nope").status_code == 400
    r = post_stripe(client, stripe_event("checkout.session.completed", checkout_obj(pid="cs_bad", cents=999)))
    assert r.status_code == 200 and "unknown plan" in r.get_json()["ignored"]
    r = claim(client, "cs_bad", "302")
    assert r.status_code == 404
    r = post_stripe(client, stripe_event("checkout.session.completed", checkout_obj(pid="cs_meta", cents=400, meta={"tier": "prime"}, ref="301")))
    assert r.get_json()["plan"] == "prime"
    r = post_stripe(client, stripe_event("checkout.session.completed", checkout_obj(pid="cs_eur", cents=500, cur="eur")))
    assert "unknown plan" in r.get_json()["ignored"]


def test_stripe_signature_checks(client):
    ev = stripe_event("checkout.session.completed", checkout_obj(pid="cs_sig", cents=500))
    assert post_stripe(client, ev, bad := "whsec_wrong").status_code == 400
    assert post_stripe(client, ev, ts=int(time.time()) - 1000).status_code == 400
    raw = json.dumps(ev).encode()
    ts = int(time.time())
    sig = hmac.new(b"whsec_test", ("%d." % ts).encode() + raw, hashlib.sha256).hexdigest()
    assert cloud.verify_stripe(raw, "t=%d,v1=deadbeef,v1=%s" % (ts, sig), "whsec_test") is True
    assert cloud.verify_stripe(raw, "t=%d,v1=%s" % (ts, sig), "") is False
    assert cloud.verify_stripe(raw, "", "whsec_test") is False


def test_stripe_subscription_renewal_and_refund(client):
    seed_packs()
    r = post_stripe(client, stripe_event("checkout.session.completed", checkout_obj(pid="cs_sub", cents=500, sub="sub_1", pi="pi_sub")))
    assert r.status_code == 200
    r = claim(client, "cs_sub", "401")
    key = r.get_json()["key"]
    first_exp = r.get_json()["expiresAt"]
    assert abs(first_exp - (time.time() + 30 * 86400)) < 120
    inv = {"id": "in_1", "subscription": "sub_1", "amount_paid": 500, "currency": "usd", "billing_reason": "subscription_cycle"}
    r = post_stripe(client, stripe_event("invoice.paid", inv))
    assert r.status_code == 200 and r.get_json().get("renewed") == "sub_1"
    r = client.get("/api/bot/keys?discord_id=401", headers=BOT)
    after = r.get_json()["keys"][0]["expiresAt"]
    assert abs(after - (first_exp + 30 * 86400)) < 5
    r = post_stripe(client, stripe_event("invoice.paid", inv))
    r = client.get("/api/bot/keys?discord_id=401", headers=BOT)
    assert abs(r.get_json()["keys"][0]["expiresAt"] - after) < 5
    first = {"id": "in_0", "subscription": "sub_1", "amount_paid": 500, "currency": "usd", "billing_reason": "subscription_create"}
    r = post_stripe(client, stripe_event("invoice.paid", first))
    assert "ignored" in r.get_json() and "first invoice" in r.get_json()["ignored"]
    r = client.get("/api/bot/keys?discord_id=401", headers=BOT)
    assert abs(r.get_json()["keys"][0]["expiresAt"] - after) < 5
    r = post_stripe(client, stripe_event("checkout.session.completed", checkout_obj(pid="cs_other", cents=500, sub="sub_unknown")))
    assert r.get_json()["plan"] == "premium"
    r = post_stripe(client, stripe_event("invoice.paid", {"id": "in_x", "subscription": "sub_other", "amount_paid": 500, "currency": "usd"}))
    assert "ignored" in r.get_json()
    r = post_stripe(client, stripe_event("charge.refunded", {"id": "ch_1", "payment_intent": "pi_sub", "amount": 500, "amount_refunded": 500, "refunded": True}))
    assert r.status_code == 200 and r.get_json().get("refunded") == "cs_sub"
    r = catalog(client, key)
    assert r.status_code == 403 and r.get_json()["error"] == "key_disabled"
    r = claim(client, "cs_sub", "401")
    assert r.status_code == 409 and r.get_json()["error"] == "payment_refunded"
    r = post_stripe(client, stripe_event("charge.dispute.created", {"id": "dp_1", "payment_intent": "pi_unknown"}))
    assert "ignored" in r.get_json()


def test_polar_webhook_order_renewal_refund_and_signature(client, monkeypatch):
    seed_packs()
    monkeypatch.setenv("KESTREL_POLAR_PRODUCT_PREMIUM", "prod_prem")
    order = {"id": "ord_1", "status": "paid", "net_amount": 500, "total_amount": 540, "currency": "usd",
             "product_id": "prod_prem", "subscription_id": "sub_p1",
             "metadata": {"reference_id": "premium:501"},
             "customer": {"email": "p@example.com", "metadata": {}}}
    ev = {"type": "order.paid", "data": order}
    assert post_polar(client, ev, bad=True).status_code == 400
    r = post_polar(client, ev)
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["paymentId"] == "ord_1" and r.get_json()["plan"] == "premium"
    assert post_polar(client, ev).get_json()["new"] is False
    r = claim(client, "ord_1", "501")
    assert r.status_code == 200, r.get_json()
    key = r.get_json()["key"]
    exp1 = r.get_json()["expiresAt"]
    renewal = dict(order, id="ord_2", billing_reason="subscription_cycle")
    r = post_polar(client, {"type": "order.paid", "data": renewal})
    assert r.status_code == 200 and r.get_json().get("renewed") == "sub_p1"
    r = client.get("/api/bot/keys?discord_id=501", headers=BOT)
    assert abs(r.get_json()["keys"][0]["expiresAt"] - (exp1 + 30 * 86400)) < 5
    r = post_polar(client, {"type": "order.refunded", "data": dict(order, id="ord_1", status="refunded", refunded_amount=540)})
    assert r.get_json().get("refunded") == "ord_1"
    assert catalog(client, key).status_code == 403
    legacy_secret = "polar_whs_legacy_secret_value"
    monkeypatch.setenv("KESTREL_POLAR_WEBHOOK_SECRET", legacy_secret)
    order2 = {"id": "ord_3", "status": "paid", "net_amount": 250, "currency": "usd", "product_id": "prod_other",
              "metadata": {"tier": "standard", "discord_id": "502"}, "customer": {}}
    r = post_polar(client, {"type": "order.paid", "data": order2}, secret=legacy_secret, legacy=True)
    assert r.status_code == 200 and r.get_json()["plan"] == "standard", r.get_json()
    r = post_polar(client, {"type": "order.paid", "data": order2}, secret=legacy_secret, legacy=False)
    assert r.status_code == 400
    r = claim(client, "ord_3", "502")
    key2 = r.get_json()["key"]
    exp2 = r.get_json()["expiresAt"]
    r = post_polar(client, {"type": "subscription.revoked", "data": {"id": "none"}}, secret=legacy_secret, legacy=True)
    assert r.status_code == 200
    r = post_polar(client, {"type": "order.updated", "data": {"id": "ord_x", "status": "pending"}}, secret=legacy_secret, legacy=True)
    assert r.get_json().get("ignored") == "not a paid order"
    renew_sub = {"id": "ord_4", "status": "paid", "net_amount": 0, "currency": "usd", "subscription_id": "sub_two",
                 "product_id": "prod_other", "metadata": {"tier": "standard", "discord_id": "503"}, "customer": {}}
    r = post_polar(client, {"type": "order.paid", "data": renew_sub}, secret=legacy_secret, legacy=True)
    assert r.status_code == 200
    r = claim(client, "ord_4", "503")
    key3 = r.get_json()["key"]
    r = post_polar(client, {"type": "subscription.revoked", "data": {"id": "sub_two"}}, secret=legacy_secret, legacy=True)
    assert r.get_json().get("disabled") == "sub_two"
    assert catalog(client, key3).status_code == 403
    assert key2.startswith("KST1.") and exp2 > time.time()


def test_custom_webhook_and_manual_record(client):
    seed_packs()
    assert post_custom(client, {"payment_id": "cus_1", "tier": "premium", "discord_id": "601"}, bad=True).status_code == 400
    r = post_custom(client, {"payment_id": "cus_1", "tier": "premium", "discord_id": "601", "amount_cents": 500})
    assert r.status_code == 200 and r.get_json()["new"] is True and r.get_json()["plan"] == "premium"
    r = post_custom(client, {"payment_id": "cus_1", "tier": "prime"})
    assert r.get_json()["new"] is False
    r = post_custom(client, {"payment_id": "cus_amt", "amount_cents": 800, "currency": "usd", "discord_id": "602"})
    assert r.get_json()["plan"] == "prime"
    r = post_custom(client, {"payment_id": "cus_bad", "tier": "gold"})
    assert r.status_code == 400
    r = claim(client, "cus_1", "601")
    key = r.get_json()["key"]
    r = post_custom(client, {"payment_id": "cus_1", "status": "refunded"})
    assert r.status_code == 200 and r.get_json()["refunded"] == "cus_1"
    assert catalog(client, key).status_code == 403
    r = post_custom(client, {"payment_id": "nope", "status": "refunded"})
    assert r.status_code == 404
    pay = record_payment(client, "cash_1", "standard", "603")
    assert pay["status"] == "paid" and pay["amountCents"] == 250 and pay["provider"] == "manual"
    r = claim(client, "cash_1", "603")
    assert r.status_code == 200 and r.get_json()["tier"] == "standard"
    r = post_stripe(client, stripe_event("checkout.session.completed", checkout_obj(pid="cs_bind", cents=500)))
    client.post("/api/bot/payments/notified", json={"payment_ids": ["cs_bind"]}, headers=BOT)
    ids_before = [p["paymentId"] for p in client.get("/api/bot/payments/unnotified", headers=BOT).get_json()["payments"]]
    assert "cs_bind" not in ids_before
    pay = record_payment(client, "cs_bind", "premium", "604")
    assert pay["discordId"] == "604" and pay["status"] == "paid"
    un = {p["paymentId"]: p for p in client.get("/api/bot/payments/unnotified", headers=BOT).get_json()["payments"]}
    assert "cs_bind" in un and un["cs_bind"]["discordId"] == "604"
    assert claim(client, "cs_bind", "605").status_code == 403
    r = claim(client, "cs_bind", "604")
    assert r.status_code == 200
    r = client.post("/api/bot/payments/refund", json={"payment_id": "cs_bind", "by": "admin"}, headers=BOT)
    assert r.get_json()["payment"]["status"] == "refunded"
    r = catalog(client, claim_key(client, "cs_bind"), HWID)
    assert r.status_code == 403 and r.get_json()["error"] == "key_disabled"
    assert client.post("/api/bot/payments/refund", json={"payment_id": "missing"}, headers=BOT).status_code == 404
    keys = client.get("/api/bot/keys?discord_id=604", headers=BOT).get_json()["keys"]
    assert keys[0]["status"] == "disabled" and keys[0]["keyId"].count("-") == 3


def claim_key(client, pid):
    con = srv.connect()
    row = con.execute("SELECT key_text FROM licenses WHERE payment_id = ?", (pid,)).fetchone()
    con.close()
    return row["key_text"]


def test_generate_key_expiry_and_admin_validation(client):
    seed_packs()
    assert client.post("/api/bot/keys/generate", json={"tier": "gold"}, headers=BOT).status_code == 400
    assert client.post("/api/bot/keys/generate", json={"tier": "standard", "by": "admin", "note": "demo"}, headers=BOT).status_code == 200
    r = client.post("/api/bot/keys/generate", json={"tier": "standard", "by": "admin", "note": "demo", "days": 1, "discord_id": "701", "discord_name": "Tester"}, headers=BOT)
    body = r.get_json()
    key = body["key"]
    kid = body["keyId"]
    assert body["ok"] and body["keyId"].count("-") == 3 and body["periodDays"] == 1
    assert body["expiresAtText"] != "never"
    payload = base64.urlsafe_b64decode(key.split(".")[1] + "==").decode()
    assert "standard | demo" in payload and "Tester" in payload
    assert catalog(client, key).status_code == 200
    con = srv.connect()
    con.execute("UPDATE licenses SET expires_at = ? WHERE key_id = ?", (int(time.time()) - 5, srv.norm_key_id(kid)))
    con.commit()
    con.close()
    r = catalog(client, key)
    assert r.status_code == 403 and r.get_json()["error"] == "expired"
    r = client.post("/api/license/verify", json={"key": key})
    assert r.get_json()["state"] == "revoked" and "ended" in r.get_json()["detail"]
    r = client.get("/api/bot/keys/" + kid, headers=BOT)
    assert r.get_json()["status"] == "expired"
    r = client.post("/api/bot/keys/generate", json={"tier": "prime", "by": "admin", "days": 0, "discord_id": "702"}, headers=BOT)
    assert r.get_json()["expiresAt"] is None and r.get_json()["expiresAtText"] == "never"
    r = client.post("/api/bot/keys/generate", json={"tier": "prime", "days": 99999}, headers=BOT)
    assert r.status_code == 400
    r = client.get("/api/bot/keys?discord_id=701", headers=BOT)
    assert len(r.get_json()["keys"]) == 1 and r.get_json()["keys"][0]["discordName"] == "Tester"
    r = client.get("/api/bot/keys/not-a-key", headers=BOT)
    assert r.status_code == 400


def test_legacy_key_without_license_is_rejected_for_catalog_but_license_api_still_works(client):
    seed_packs()
    import keymint
    legacy, meta = keymint.mint("standard", "old buyer")
    r = catalog(client, legacy)
    assert r.status_code == 403 and r.get_json()["error"] == "no_license"
    r = client.post("/api/license/verify", json={"key": legacy, "hwid": HWID})
    assert r.get_json()["state"] == "ok"
    r = client.post("/api/license/activate", json={"key": legacy, "hwid": HWID})
    assert r.get_json()["state"] == "ok"


def test_vault_cli_add_list_remove(tmp_path, fresh):
    import zipfile
    zpath = tmp_path / "pack.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr("Pack/run.sh", "#!/bin/sh\necho ARMED\n")
        z.writestr("Pack/lib.so", b"\x7fELF" + b"0" * 64)
        z.writestr("mods.json", json.dumps(["Speed", "Jump"]))
    env = dict(os.environ)
    env["KESTREL_DB"] = fresh["db"]
    env["KESTREL_VAULT_DIR"] = str(fresh["vault"])
    run = lambda *a: subprocess.run([sys.executable, str(BACKEND / "vault.py"), *a], cwd=str(BACKEND), env=env, capture_output=True, text=True)
    r = run("add", "alpha", "1.0.0", str(zpath), "--tier", "standard")
    assert r.returncode == 0, r.stderr + r.stdout
    assert "Pack/run.sh" in r.stdout and "Speed, Jump" in r.stdout
    r = run("add", "alpha", "1.0.0", str(zpath), "--tier", "bogus")
    assert r.returncode != 0
    r = run("list")
    assert r.returncode == 0 and "alpha" in r.stdout and "standard" in r.stdout
    con = srv.connect(fresh["db"])
    row = con.execute("SELECT * FROM packs WHERE game_id='alpha' AND tier='standard'").fetchone()
    assert row["entry"] == "Pack/run.sh" and row["sha256"] == hashlib.sha256(zpath.read_bytes()).hexdigest()
    assert len(row["content_key"]) == 64
    con.close()
    blob = open(vault.pack_path("alpha/1.0.0/standard.kpack"), "rb").read()
    assert b"ELF" not in blob and not zpath.read_bytes() in blob
    r = run("remove", "alpha", "1.0.0", "--tier", "standard")
    assert r.returncode == 0 and not os.path.exists(vault.pack_path("alpha/1.0.0/standard.kpack"))
    r = run("remove", "alpha", "1.0.0")
    assert r.returncode != 0


def test_java_vault_crypto_matches_server(tmp_path, fresh):
    java_src = BACKEND.parent.parent / "kestrelapk" / "src" / "java" / "com" / "kestrel" / "loader" / "VaultCrypto.java"
    javac = shutil.which("javac")
    java = shutil.which("java")
    if not (java_src.is_file() and javac and java):
        import pytest
        pytest.skip("VaultCrypto.java or javac not available")
    src = tmp_path / "src" / "com" / "kestrel" / "loader"
    src.mkdir(parents=True)
    shutil.copy(java_src, src / "VaultCrypto.java")
    (src / "VaultCheck.java").write_text(
        "package com.kestrel.loader;\n"
        "import java.io.*;\n"
        "public final class VaultCheck {\n"
        "  public static void main(String[] a) throws Exception {\n"
        "    byte[] ck = VaultCrypto.cipherKey(VaultCrypto.b64(a[2]), a[3], a[4]);\n"
        "    try (InputStream in = VaultCrypto.decrypt(new File(a[0]), ck); OutputStream out = new FileOutputStream(a[1])) {\n"
        "      byte[] b = new byte[8192]; int r; while ((r = in.read(b)) > 0) out.write(b, 0, r);\n"
        "    }\n"
        "    System.out.println(VaultCrypto.sha256Hex(new File(a[1])));\n"
        "  }\n"
        "}\n")
    classes = tmp_path / "classes"
    classes.mkdir()
    files = [str(src / "VaultCrypto.java"), str(src / "VaultCheck.java")]
    r = subprocess.run([javac, "-d", str(classes), *files], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    content = os.urandom(50000) + b"tail"
    make_pack("alpha", "1.0.0", "any", content)
    key = "KST1.testkey.test"
    wrap = vault.wrap_key(bytes.fromhex(srv.connect(fresh["db"]).execute("SELECT content_key FROM packs").fetchone()[0]), key, HWID)
    blob = vault.pack_path("alpha/1.0.0/any.kpack")
    out = tmp_path / "out.bin"
    r = subprocess.run([java, "-cp", str(classes), "com.kestrel.loader.VaultCheck", blob, str(out), wrap, key, HWID],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert out.read_bytes() == content
    assert r.stdout.strip() == hashlib.sha256(content).hexdigest()
    r = subprocess.run([java, "-cp", str(classes), "com.kestrel.loader.VaultCheck", blob, str(tmp_path / "bad.bin"), wrap, key, HWID2],
                       capture_output=True, text=True)
    assert r.returncode != 0


def test_stripe_partial_refund_keeps_key_and_renewal_refund_disables(client):
    seed_packs()
    post_stripe(client, stripe_event("checkout.session.completed", checkout_obj(pid="cs_full", cents=500, sub="sub_r", pi="pi_r", ref="premium:801")))
    key = claim(client, "cs_full", "801").get_json()["key"]
    exp0 = client.get("/api/bot/keys?discord_id=801", headers=BOT).get_json()["keys"][0]["expiresAt"]
    r = post_stripe(client, stripe_event("charge.refunded", {"id": "ch_p", "payment_intent": "pi_r", "amount": 500, "amount_refunded": 100, "refunded": False}))
    assert r.status_code == 200 and "partial refund" in r.get_json()["ignored"]
    assert catalog(client, key).status_code == 200
    inv = {"id": "in_r", "subscription": "sub_r", "amount_paid": 500, "currency": "usd", "charge": "ch_renewal", "billing_reason": "subscription_cycle"}
    r = post_stripe(client, stripe_event("invoice.paid", inv))
    assert r.status_code == 200 and r.get_json().get("renewed") == "sub_r"
    exp1 = client.get("/api/bot/keys?discord_id=801", headers=BOT).get_json()["keys"][0]["expiresAt"]
    assert abs(exp1 - (exp0 + 30 * 86400)) < 5
    r = post_stripe(client, stripe_event("charge.refunded", {"id": "ch_partial", "charge": "ch_renewal", "payment_intent": "pi_new", "amount": 500, "amount_refunded": 200, "refunded": False}))
    assert "partial refund" in r.get_json()["ignored"]
    assert catalog(client, key).status_code == 200
    r = post_stripe(client, stripe_event("charge.refunded", {"id": "ch_renewal", "payment_intent": "pi_new", "amount": 500, "amount_refunded": 500, "refunded": True}))
    assert r.get_json().get("refunded") == "in_r"
    assert catalog(client, key).status_code == 403
    con = srv.connect()
    row = con.execute("SELECT status FROM payments WHERE payment_id = 'in_r'").fetchone()
    con.close()
    assert row["status"] == "refunded"


def test_polar_partial_refund_keeps_key_and_full_refund_disables(client, monkeypatch):
    seed_packs()
    monkeypatch.setenv("KESTREL_POLAR_PRODUCT_STANDARD", "prod_std")
    order = {"id": "ord_p", "status": "paid", "net_amount": 250, "total_amount": 250, "currency": "usd",
             "product_id": "prod_std", "metadata": {}, "customer": {}}
    r = post_polar(client, {"type": "order.paid", "data": order})
    assert r.status_code == 200 and r.get_json()["plan"] == "standard"
    key = claim(client, "ord_p", "811").get_json()["key"]
    r = post_polar(client, {"type": "order.refunded", "data": dict(order, status="partially_refunded", refunded_amount=100)})
    assert r.status_code == 200 and "partial refund" in r.get_json()["ignored"]
    assert catalog(client, key).status_code == 200
    r = post_polar(client, {"type": "order.refunded", "data": dict(order, status="partially_refunded", refunded_amount=250)})
    assert r.get_json().get("refunded") == "ord_p"
    assert catalog(client, key).status_code == 403


def test_enable_expired_key_without_days_starts_new_period(client):
    record_payment(client, "pay_e", "standard", "820")
    r = claim(client, "pay_e", "820")
    key, kid = r.get_json()["key"], r.get_json()["keyId"]
    con = srv.connect()
    con.execute("UPDATE licenses SET expires_at = ? WHERE key_id = ?", (int(time.time()) - 50, srv.norm_key_id(kid)))
    con.commit()
    con.close()
    assert catalog(client, key).get_json()["error"] == "expired"
    r = client.post("/api/bot/keys/enable", json={"key_id": kid, "by": "admin"}, headers=BOT)
    assert r.status_code == 200 and r.get_json()["status"] == "active"
    assert abs(r.get_json()["expiresAt"] - (time.time() + 30 * 86400)) < 120
    assert catalog(client, key).status_code == 200
    r = client.post("/api/bot/keys/generate", json={"tier": "standard", "days": 0, "by": "admin"}, headers=BOT)
    kid2 = r.get_json()["keyId"]
    r = client.post("/api/bot/keys/enable", json={"key_id": kid2, "by": "admin"}, headers=BOT)
    assert r.get_json()["expiresAt"] is None and r.get_json()["status"] == "active"
    record_payment(client, "pay_e2", "standard", "821")
    r = claim(client, "pay_e2", "821")
    kid3 = r.get_json()["keyId"]
    client.post("/api/bot/keys/disable", json={"key_id": kid3, "reason": "hold"}, headers=BOT)
    exp_before = client.get("/api/bot/keys/" + kid3, headers=BOT).get_json()["expiresAt"]
    r = client.post("/api/bot/keys/enable", json={"key_id": kid3, "by": "admin"}, headers=BOT)
    assert abs(r.get_json()["expiresAt"] - exp_before) < 2


def test_manage_style_activation_revoke_is_seen_by_keys_and_catalog(client):
    seed_packs()
    record_payment(client, "pay_mr", "premium", "830")
    r = claim(client, "pay_mr", "830")
    key, kid = r.get_json()["key"], r.get_json()["keyId"]
    assert catalog(client, key).status_code == 200
    con = srv.connect()
    con.execute("UPDATE activations SET revoked = 1, revoke_note = 'chargeback' WHERE key_id = ?", (srv.norm_key_id(kid),))
    con.commit()
    con.close()
    r = catalog(client, key)
    assert r.status_code == 403 and r.get_json()["error"] == "key_disabled" and "chargeback" in r.get_json()["detail"]
    info = client.get("/api/bot/keys/" + kid, headers=BOT).get_json()
    assert info["status"] == "disabled" and info["revoked"] is True and "chargeback" in info["disabledReason"]
    r = client.post("/api/license/status", json={"key": key, "hwid": HWID})
    assert r.get_json()["state"] == "revoked"
    r = client.post("/api/bot/keys/enable", json={"key_id": kid, "by": "admin"}, headers=BOT)
    assert r.get_json()["status"] == "active"
    assert catalog(client, key).status_code == 200


def _run_manage(fresh, *args):
    env = dict(os.environ)
    env["KESTREL_DB"] = fresh["db"]
    env["KESTREL_VAULT_DIR"] = str(fresh["vault"])
    env["KESTREL_CATALOG"] = str(fresh["catalog_dir"] / "games.json")
    return subprocess.run([sys.executable, str(BACKEND / "manage.py"), *args], cwd=str(BACKEND), env=env, capture_output=True, text=True)


def test_preflight_passes_with_packs_for_every_plan(client, fresh):
    seed_packs()
    r = _run_manage(fresh, "preflight")
    assert r.returncode == 0, r.stderr + r.stdout
    assert "PREFLIGHT OK" in r.stdout
    assert "standard games: alpha, released-game" in r.stdout
    assert "prime-only games: prime-game" in r.stdout
    assert "hidden/upcoming games (Prime only): hidden-game, future-game, soon" in r.stdout
    assert "website-only 1.0.0" in r.stdout and "beta 2.0.0" in r.stdout
    assert "every catalog version has a vault pack" not in r.stdout


def test_preflight_fails_when_plans_have_no_packs(client, fresh):
    r = _run_manage(fresh, "preflight")
    assert r.returncode == 1
    assert "PREFLIGHT FAILED" in r.stdout
    assert r.stdout.count("downloadable versions: 0") == 3
