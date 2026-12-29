import asyncio
import sys
from pathlib import Path

BOT_DIR = Path(__file__).resolve().parent.parent
if str(BOT_DIR) not in sys.path:
    sys.path.insert(0, str(BOT_DIR))

import discord

import bot as botmod
import delivery
from api import ApiError


def make_settings(**over):
    base = {
        "DISCORD_TOKEN": "t", "KESTREL_API_URL": "http://127.0.0.1:1", "KESTREL_BOT_TOKEN": "b",
        "DISCORD_GUILD_ID": "", "PAYMENT_LOG_CHANNEL_ID": "", "KEY_CHANNEL_CATEGORY_ID": "",
        "KEY_CHANNEL_SECONDS": "60", "ADMIN_USER_IDS": "9001", "ADMIN_ROLE_IDS": "777",
        "NOTIFY_INTERVAL_SECONDS": "30",
    }
    base.update(over)
    return botmod.Settings(lambda name, default="": str(base.get(name, default) or ""))


def key_info(**over):
    info = {
        "ok": True, "key": "KST1.demo.key", "keyId": "A1B2-C3D4-E5F6-0718", "tier": "premium",
        "tierLabel": "Premium", "note": "premium | Buyer | until 2027-01-28", "paymentId": "pay_123",
        "discordId": "1001", "expiresAt": 1800000000, "expiresAtText": "2027-01-28", "periodDays": 30,
        "plan": {"games": "Almost every game", "mods": "Almost every mod", "hidden": False},
    }
    info.update(over)
    return info


class FakeRole:
    def __init__(self, rid):
        self.id = rid


class FakePerms:
    def __init__(self, admin=False, manage=False):
        self.administrator = admin
        self.manage_guild = manage


class FakeUser:
    def __init__(self, uid=1001, name="buyer", admin=False, manage=False, roles=()):
        self.id = uid
        self.name = name
        self.display_name = name.title()
        self.mention = "<@%d>" % uid
        self.guild_permissions = FakePerms(admin, manage)
        self.roles = list(roles)
        self.dms = []

    async def send(self, content=None, **kw):
        self.dms.append(content)


class FakeChannel:
    def __init__(self, cid=555, name="key-buyer"):
        self.id = cid
        self.name = name
        self.sent = []
        self.deleted = 0
        self.deleted_reason = None
        self.overwrites = None
        self.category = None

    async def send(self, content=None, embed=None, **kw):
        self.sent.append({"content": content, "embed": embed})

    async def delete(self, reason=None):
        self.deleted += 1
        self.deleted_reason = reason


class FakeGuild:
    def __init__(self, fail=False):
        self.id = 1
        self.default_role = FakeRole(1)
        self.me = FakeRole(2)
        self.created = []
        self.fail = fail

    async def create_text_channel(self, name=None, overwrites=None, category=None, reason=None):
        if self.fail:
            raise Exception("Missing Permissions")
        ch = FakeChannel(555 + len(self.created), name)
        ch.overwrites = overwrites
        ch.category = category
        self.created.append(ch)
        return ch

    def get_channel(self, cid):
        return None


class FakeResponse:
    def __init__(self):
        self.deferred = None
        self.sent = []

    async def defer(self, ephemeral=False, thinking=False):
        self.deferred = (ephemeral, thinking)

    async def send_message(self, content=None, embed=None, ephemeral=False, **kw):
        self.sent.append({"content": content, "embed": embed, "ephemeral": ephemeral})


class FakeFollowup:
    def __init__(self):
        self.sent = []

    async def send(self, content=None, embed=None, ephemeral=False, **kw):
        self.sent.append({"content": content, "embed": embed, "ephemeral": ephemeral})


class FakeInteraction:
    def __init__(self, user=None, guild="default"):
        self.user = user or FakeUser()
        self.guild = FakeGuild() if guild == "default" else guild
        self.response = FakeResponse()
        self.followup = FakeFollowup()


class FakeApi:
    def __init__(self, responses=None, errors=None):
        self.responses = responses or {}
        self.errors = errors or {}
        self.calls = []

    def _do(self, name, *args):
        self.calls.append((name, args))
        if name in self.errors:
            raise self.errors[name]
        return self.responses.get(name, {"ok": True})

    def claim(self, *a):
        return self._do("claim", *a)

    def plans(self):
        return self._do("plans")

    def generate_key(self, body):
        return self._do("generate_key", body)

    def disable_key(self, *a):
        return self._do("disable_key", *a)

    def enable_key(self, *a):
        return self._do("enable_key", *a)

    def key_info(self, *a):
        return self._do("key_info", *a)

    def list_keys(self, *a):
        return self._do("list_keys", *a)

    def record_payment(self, body):
        return self._do("record_payment", body)

    def refund_payment(self, *a):
        return self._do("refund_payment", *a)

    def unnotified(self):
        return self._do("unnotified")

    def mark_notified(self, ids):
        return self._do("mark_notified", list(ids))


def run(coro):
    return asyncio.run(coro)


def cancel_pending():
    async def _cancel():
        tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    return _cancel()


def test_channel_name_and_overwrites():
    assert delivery.channel_name("Buyer One!!") == "key-buyer-one"
    assert delivery.channel_name("") == "key-buyer"
    assert len(delivery.channel_name("x" * 300)) <= 96
    guild = FakeGuild()
    buyer = FakeUser()
    ow = delivery.key_overwrites(guild, buyer, guild.me)
    assert ow[guild.default_role].view_channel is False
    assert ow[guild.default_role].send_messages is False
    assert ow[buyer].view_channel is True and ow[buyer].send_messages is False
    assert ow[guild.me].view_channel is True and ow[guild.me].manage_channels is True
    assert ow[guild.me].send_messages is True


def test_deliver_key_sends_embed_and_deletes_after_seconds():
    slept = []

    async def fake_sleep(seconds):
        slept.append(seconds)

    async def main():
        guild = FakeGuild()
        buyer = FakeUser()
        ch, task = await delivery.deliver_key(guild, buyer, guild.me, key_info(), seconds=60, sleep=fake_sleep)
        await task
        return ch

    ch = run(main())
    assert slept == [60]
    assert ch.deleted == 1 and "expired" in ch.deleted_reason.lower()
    assert len(guild_channels_check := ch.sent) == 1
    embed = ch.sent[0]["embed"]
    assert "Premium" in embed.title and "60 seconds" in embed.description
    fields = {f.name: f.value for f in embed.fields}
    assert "KST1.demo.key" in fields["Key"]
    assert fields["Valid until"] == "2027-01-28"
    assert fields["Key ID"] == "A1B2-C3D4-E5F6-0718"


def test_claim_creates_private_channel_then_deletes_it():
    api = FakeApi(responses={"claim": key_info()})
    settings = make_settings()
    handler = botmod.make_claim(api, settings)
    inter = FakeInteraction(user=FakeUser(1001, "buyer"), guild=FakeGuild())

    async def main():
        await handler(inter, payment_id=" pay_123 ")
        await cancel_pending()

    run(main())
    assert api.calls == [("claim", ("pay_123", "1001", "Buyer"))]
    assert inter.response.deferred == (True, True)
    assert len(inter.guild.created) == 1
    ch = inter.guild.created[0]
    assert ch.name == "key-buyer"
    assert ch.overwrites[inter.guild.default_role].view_channel is False
    assert ch.overwrites[inter.user].view_channel is True
    assert ch.overwrites[inter.guild.me].manage_channels is True
    assert "KST1.demo.key" in {f.name: f.value for f in ch.sent[0]["embed"].fields}["Key"]
    reply = inter.followup.sent[0]
    assert reply["ephemeral"] is True
    assert "<#%d>" % ch.id in reply["content"] and "60 seconds" in reply["content"]


def test_claim_errors_show_only_to_buyer_and_make_no_channel():
    summaries = {}
    for code in ("payment_unknown", "payment_used", "payment_refunded", "payment_owner", "payment_unpaid"):
        api = FakeApi(errors={"claim": ApiError(code, "backend detail", 409)})
        inter = FakeInteraction(user=FakeUser(1001, "buyer"), guild=FakeGuild())
        run(botmod.make_claim(api, make_settings())(inter, "pid"))
        assert inter.guild.created == []
        assert inter.followup.sent[0]["ephemeral"] is True
        assert "backend detail" not in inter.followup.sent[0]["content"] or code == "bad_request"
        summaries[code] = inter.followup.sent[0]["content"]
    assert "No payment was found" in summaries["payment_unknown"]
    assert "already used" in summaries["payment_used"]
    assert "refunded" in summaries["payment_refunded"]
    assert "different Discord user" in summaries["payment_owner"]
    assert "not cleared" in summaries["payment_unpaid"]
    unknown = FakeApi(errors={"claim": ApiError("weird", "Unexpected backend detail", 500)})
    inter = FakeInteraction(user=FakeUser(1, "x"), guild=FakeGuild())
    run(botmod.make_claim(unknown, make_settings())(inter, "pid"))
    assert "Unexpected backend detail" in inter.followup.sent[0]["content"]


def test_claim_falls_back_to_ephemeral_when_dm_or_channel_fails():
    api = FakeApi(responses={"claim": key_info()})
    inter = FakeInteraction(user=FakeUser(1001, "buyer"), guild=None)
    run(botmod.make_claim(api, make_settings())(inter, "pay_123"))
    msg = inter.followup.sent[0]
    assert msg["ephemeral"] is True and "KST1.demo.key" in msg["content"]
    inter2 = FakeInteraction(user=FakeUser(1001, "buyer"), guild=FakeGuild(fail=True))
    run(botmod.make_claim(api, make_settings())(inter2, "pay_123"))
    msg2 = inter2.followup.sent[0]
    assert msg2["ephemeral"] is True and "could not make a private channel" in msg2["content"] and "KST1.demo.key" in msg2["content"]


def test_key_channel_seconds_setting_is_used():
    api = FakeApi(responses={"claim": key_info()})
    inter = FakeInteraction(user=FakeUser(1001, "buyer"), guild=FakeGuild())

    async def main():
        await botmod.make_claim(api, make_settings(KEY_CHANNEL_SECONDS="45"))(inter, "pay_123")
        await cancel_pending()

    run(main())
    assert "45 seconds" in inter.followup.sent[0]["content"]
    s = botmod.Settings(lambda name, default="": {"KEY_CHANNEL_SECONDS": "1"}.get(name, default))
    assert s.channel_seconds == 10
    assert botmod.Settings(lambda name, default="": "").channel_seconds == 60


def test_admin_checks_for_key_commands():
    settings = make_settings()
    cases = [
        (FakeUser(5, "plain"), False),
        (FakeUser(5, "admin", admin=True), True),
        (FakeUser(5, "mod", manage=True), True),
        (FakeUser(9001, "listed"), True),
        (FakeUser(5, "role", roles=[FakeRole(777)]), True),
        (FakeUser(5, "other", roles=[FakeRole(778)]), False),
    ]
    for user, allowed in cases:
        api = FakeApi(responses={"disable_key": key_info(status="disabled"), "key_info": key_info()})
        inter = FakeInteraction(user=user, guild=FakeGuild())
        run(botmod.make_key_disable(api, settings)(inter, key_id="A1B2-C3D4-E5F6-0718", reason="test"))
        if allowed:
            assert api.calls and api.calls[0][0] == "disable_key"
            assert inter.followup.sent[0]["ephemeral"] is True
            assert "disabled" in inter.followup.sent[0]["content"].lower()
        else:
            assert api.calls == []
            assert "Only admins" in inter.response.sent[0]["content"]
            assert inter.response.sent[0]["ephemeral"] is True
        inter2 = FakeInteraction(user=user, guild=FakeGuild())
        run(botmod.make_key_info(api, settings)(inter2, key_id="A1B2-C3D4-E5F6-0718"))
        assert bool(inter2.followup.sent) == allowed


def test_generate_key_private_channel_dm_and_admin_ephemeral():
    settings = make_settings()
    admin = FakeUser(9001, "admin")
    target = FakeUser(2002, "friend")
    guild = FakeGuild()
    api = FakeApi(responses={"generate_key": key_info(tier="prime", tierLabel="Prime", keyId="B1B2-C3D4-E5F6-0718", discordId="2002")})
    inter = FakeInteraction(user=admin, guild=guild)
    run(botmod.make_key_generate(api, settings)(inter, tier="prime", user=target, days=0, note="gift"))
    body = api.calls[0][1][0]
    assert body["tier"] == "prime" and body["days"] == 0 and body["discord_id"] == "2002" and body["note"] == "gift"
    assert body["by"] == "admin" and body["discord_name"] == "Friend"
    assert len(guild.created) == 1 and guild.created[0].overwrites[target].view_channel is True
    assert "<#%d>" % guild.created[0].id in inter.followup.sent[0]["content"]

    inter_dm = FakeInteraction(user=admin, guild=None)
    run(botmod.make_key_generate(api, settings)(inter_dm, tier="prime", user=target, days=None, note=None))
    assert "KST1.demo.key" in target.dms[0]
    assert "KST1.demo.key" in inter_dm.followup.sent[0]["content"]

    plain = FakeInteraction(user=admin, guild=FakeGuild())
    run(botmod.make_key_generate(FakeApi(responses={"generate_key": key_info()}), settings)(plain, tier="premium"))
    assert "KST1.demo.key" in plain.followup.sent[0]["content"]
    assert plain.followup.sent[0]["ephemeral"] is True

    denied = FakeInteraction(user=FakeUser(1, "x"), guild=FakeGuild())
    api2 = FakeApi(responses={"generate_key": key_info()})
    run(botmod.make_key_generate(api2, settings)(denied, tier="prime"))
    assert api2.calls == [] and "Only admins" in denied.response.sent[0]["content"]


def test_payment_record_and_refund_handlers():
    settings = make_settings()
    admin_ok = FakeUser(5, "admin", admin=True)
    pay = {"paymentId": "cash_1", "tier": "standard", "tierLabel": "Standard", "status": "paid",
           "amountCents": 250, "currency": "usd", "provider": "manual", "discordId": "3003",
           "buyerEmail": "", "periodDays": 30, "claimedKeyId": "", "claimedAt": 0, "subscriptionId": "",
           "paidAt": 1}
    api = FakeApi(responses={"record_payment": {"ok": True, "new": True, "payment": pay}})
    inter = FakeInteraction(user=admin_ok, guild=FakeGuild())
    buyer = FakeUser(3003, "buyer")
    run(botmod.make_payment_record(api, settings)(inter, payment_id="cash_1", tier="standard", user=buyer, days=30, amount=2.5))
    body = api.calls[0][1][0]
    assert body["payment_id"] == "cash_1" and body["tier"] == "standard" and body["discord_id"] == "3003"
    assert body["days"] == 30 and body["amount_cents"] == 250 and body["provider"] == "manual"
    reply = inter.followup.sent[0]["content"]
    assert "Recorded payment" in reply and "<@3003>" in reply and "/claim cash_1" in reply and "$2.50" in reply

    api2 = FakeApi(responses={"record_payment": {"ok": True, "new": False, "payment": dict(pay, status="claimed")}})
    inter2 = FakeInteraction(user=admin_ok, guild=FakeGuild())
    run(botmod.make_payment_record(api2, settings)(inter2, payment_id="cash_1", tier="standard"))
    assert "already exists (claimed)" in inter2.followup.sent[0]["content"]

    paid = dict(pay, claimedKeyId="A1B2-C3D4-E5F6-0718")
    api3 = FakeApi(responses={"refund_payment": {"ok": True, "payment": dict(paid, status="refunded")}})
    inter3 = FakeInteraction(user=admin_ok, guild=FakeGuild())
    run(botmod.make_payment_refund(api3, settings)(inter3, payment_id="cash_1", reason="chargeback"))
    reply3 = inter3.followup.sent[0]["content"]
    assert "refunded" in reply3 and "A1B2-C3D4-E5F6-0718" in reply3 and "disabled" in reply3

    denied = FakeUser(1, "x")
    api4 = FakeApi()
    for fn, args in ((botmod.make_payment_record, ("p", "standard")), (botmod.make_payment_refund, ("p",))):
        inter4 = FakeInteraction(user=denied, guild=FakeGuild())
        run(fn(api4, settings)(inter4, *args))
        assert "Only admins" in inter4.response.sent[0]["content"]
    assert api4.calls == []


def test_plans_embed_and_payment_links():
    body = {
        "ok": True, "provider": "stripe", "payParam": "client_reference_id", "periodDays": 30,
        "tiers": [
            {"id": "standard", "label": "Standard", "priceCents": 250, "price": "$2.50", "periodDays": 30,
             "games": "Selected games", "mods": "Selected mods", "hidden": False, "blurb": "Certain games and certain mods.",
             "payUrl": "https://buy.stripe.com/test_std"},
            {"id": "premium", "label": "Premium", "priceCents": 500, "price": "$5.00", "periodDays": 30,
             "games": "Almost every game", "mods": "Almost every mod", "hidden": False, "blurb": "Almost every game and almost every mod.",
             "payUrl": ""},
            {"id": "prime", "label": "Prime", "priceCents": 800, "price": "$8.00", "periodDays": 30,
             "games": "Every game", "mods": "Every mod", "hidden": True, "blurb": "Every game and every mod, plus games hidden until release.",
             "payUrl": "https://buy.stripe.com/test_prime?prefilled_email=x%40y.z"},
        ],
    }
    assert botmod.pay_link(body, "standard", 1001) == "https://buy.stripe.com/test_std?client_reference_id=standard%3A1001"
    assert botmod.pay_link(body, "prime", 1001) == "https://buy.stripe.com/test_prime?prefilled_email=x%40y.z&client_reference_id=prime%3A1001"
    assert botmod.pay_link(body, "premium", 1001) == ""
    polar = dict(body, provider="polar", payParam="reference_id")
    assert "reference_id=standard%3A1001" in botmod.pay_link(polar, "standard", 1001)
    embed = botmod.plans_embed(body, 1001)
    fields = {f.name: f.value for f in embed.fields}
    assert list(fields) == ["Standard", "Premium", "Prime"]
    assert "$2.50" in fields["Standard"] and "$5.00" in fields["Premium"] and "$8.00" in fields["Prime"]
    assert "Hidden games before release: yes" in fields["Prime"]
    assert "Hidden games before release" not in fields["Standard"]
    assert "https://buy.stripe.com/test_std?client_reference_id=standard%3A1001" in fields["Standard"]
    assert "Pay with" not in fields["Premium"]
    assert botmod.format_money(250, "usd") == "$2.50"
    assert botmod.format_money(800, "eur") == "8.00 EUR"


def test_build_client_registers_commands_without_network():
    client = botmod.build_client(make_settings(), api=FakeApi(), log=lambda *a: None)
    top = {c.name: c for c in client.kestrel_tree.get_commands()}
    assert {"claim", "plans", "key", "payment"} <= set(top)
    assert {c.name for c in top["key"].commands} == {"info", "list", "generate", "disable", "enable"}
    assert {c.name for c in top["payment"].commands} == {"record", "refund"}
    claim = top["claim"]
    params = {p.name: p for p in claim.parameters}
    assert "payment_id" in params and params["payment_id"].required


def test_notify_payments_sends_dm_and_log_channel():
    settings = make_settings(PAYMENT_LOG_CHANNEL_ID="888")
    api = FakeApi(responses={"unnotified": {"ok": True, "payments": [
        {"paymentId": "cs_1", "tier": "premium", "tierLabel": "Premium", "amountCents": 500, "currency": "usd",
         "provider": "stripe", "discordId": "1001", "buyerEmail": "b@example.com", "status": "paid"},
        {"paymentId": "cs_2", "tier": "standard", "tierLabel": "Standard", "amountCents": 250, "currency": "usd",
         "provider": "manual", "discordId": "", "buyerEmail": "", "status": "paid"},
    ]}})
    client = botmod.build_client(settings, api=api, log=lambda *a: None)
    log_ch = FakeChannel(888, "payments")
    buyer = FakeUser(1001, "buyer")
    client.get_channel = lambda cid: log_ch if int(cid) == 888 else None
    client.get_user = lambda uid: buyer if int(uid) == 1001 else None
    run(client.kestrel_notify())
    assert len(log_ch.sent) == 2
    assert "cs_1" in log_ch.sent[0]["content"] and "<@1001>" in log_ch.sent[0]["content"] and "/claim cs_1" in log_ch.sent[0]["content"]
    assert "cs_2" in log_ch.sent[1]["content"] and "/payment record cs_2 standard @user" in log_ch.sent[1]["content"]
    assert len(buyer.dms) == 1 and "cs_1" in buyer.dms[0] and "/claim cs_1" in buyer.dms[0] and "60 seconds" in buyer.dms[0]
    assert api.calls[-1] == ("mark_notified", (["cs_1", "cs_2"],))

    api_down = FakeApi(errors={"unnotified": ApiError("network", "down")})
    client2 = botmod.build_client(settings, api=api_down, log=lambda *a: None)
    run(client2.kestrel_notify())
    assert api_down.calls == [("unnotified", ())]
    api_empty = FakeApi(responses={"unnotified": {"ok": True, "payments": []}})
    client3 = botmod.build_client(settings, api=api_empty, log=lambda *a: None)
    run(client3.kestrel_notify())
    assert api_empty.calls == [("unnotified", ())]
