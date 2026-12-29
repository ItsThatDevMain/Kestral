import sys
import threading

import pytest
from werkzeug.serving import make_server

from conftest import BACKEND

BOT_DIR = BACKEND.parent.parent / "kestrel-bot"
if str(BOT_DIR) not in sys.path:
    sys.path.insert(0, str(BOT_DIR))

from api import Api, ApiError

import app as srv


@pytest.fixture
def server(fresh):
    httpd = make_server("127.0.0.1", 0, srv.app, threaded=True)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield "http://127.0.0.1:%d" % httpd.server_port
    httpd.shutdown()
    httpd.server_close()
    thread.join(3)


def test_api_client_flow_against_live_flask(server):
    api = Api(server, "bot-secret")
    plans = api.plans()
    assert [t["id"] for t in plans["tiers"]] == ["standard", "premium", "prime"]
    st = api.status()
    assert st["signing"] is True and st["provider"] == "stripe"
    with pytest.raises(ApiError) as bad:
        Api(server, "wrong").status()
    assert bad.value.code == "unauthorized" and bad.value.status == 401 and "bot token" in bad.value.detail.lower()

    with pytest.raises(ApiError) as missing:
        api.claim("pay_missing", "77", "Buyer")
    assert missing.value.code == "payment_unknown" and missing.value.status == 404

    res = api.record_payment({"payment_id": "cash_9", "tier": "premium", "discord_id": "77", "discord_name": "Buyer", "by": "admin"})
    assert res["new"] is True and res["payment"]["status"] == "paid" and res["payment"]["amountCents"] == 500
    un = api.unnotified()
    assert [p["paymentId"] for p in un["payments"]] == ["cash_9"]
    assert api.mark_notified(["cash_9"])["marked"] == 1
    assert api.unnotified()["payments"] == []

    info = api.claim("cash_9", "77", "Buyer")
    assert info["key"].startswith("KST1.") and info["tier"] == "premium" and info["tierLabel"] == "Premium"
    with pytest.raises(ApiError) as used:
        api.claim("cash_9", "77", "Buyer")
    assert used.value.code == "payment_used" and used.value.status == 409
    with pytest.raises(ApiError) as wrong_user:
        api.claim("cash_9", "78", "Other")
    assert wrong_user.value.code == "payment_used" and wrong_user.value.status == 409

    got = api.key_info(info["keyId"])
    assert got["status"] == "active" and got["tier"] == "premium" and got["discordId"] == "77"
    assert got["expiresAtText"] == info["expiresAtText"]
    keys = api.list_keys("77")["keys"]
    assert len(keys) == 1 and keys[0]["keyId"] == info["keyId"]

    gen = api.generate_key({"tier": "prime", "discord_id": "78", "discord_name": "Friend", "days": 0, "note": "gift", "by": "admin"})
    assert gen["expiresAt"] is None and gen["key"].startswith("KST1.") and gen["tier"] == "prime"
    assert api.key_info(gen["keyId"])["status"] == "active"

    dis = api.disable_key(info["keyId"], "chargeback", "admin")
    assert dis["status"] == "disabled" and dis["already"] is False and dis["disabledReason"] == "chargeback"
    assert api.disable_key(info["keyId"], "", "admin")["already"] is True
    en = api.enable_key(info["keyId"], 5, "admin")
    assert en["status"] == "active" and en["disabledReason"] == ""
    import time
    assert abs(en["expiresAt"] - (time.time() + 5 * 86400)) < 120

    ref = api.refund_payment("cash_9", "admin")
    assert ref["payment"]["status"] == "refunded" and ref["payment"]["claimedKeyId"] == info["keyId"]
    assert api.key_info(info["keyId"])["status"] == "disabled"

    with pytest.raises(ApiError) as unknown_key:
        api.key_info("0000000000000000")
    assert unknown_key.value.code == "key_unknown"
    with pytest.raises(ApiError) as bad_tier:
        api.generate_key({"tier": "gold"})
    assert bad_tier.value.code == "tier_unknown" and bad_tier.value.status == 400


def test_api_client_network_error():
    api = Api("http://127.0.0.1:1", "bot-secret", timeout=1)
    with pytest.raises(ApiError) as err:
        api.plans()
    assert err.value.code == "network" and err.value.status == 0
