#!/usr/bin/env python3
"""Kestrel Discord bot: paid buyers claim a key in a private 60 second channel; admins manage keys."""
import asyncio
import os
import sys
import urllib.parse

import discord
from discord import app_commands
from discord.ext import tasks

from api import Api, ApiError
from delivery import deliver_key, key_embed

ERROR_TEXT = {
    "payment_unknown": "No payment was found with that ID. Check the ID in your receipt or in the bot message.",
    "payment_used": "That payment ID was already used. Each payment gives one key.",
    "payment_refunded": "That payment was refunded, so it cannot be used.",
    "payment_unpaid": "That payment has not cleared yet. Try again in a minute.",
    "payment_owner": "That payment belongs to a different Discord user.",
    "tier_unknown": "That payment has an unknown plan. Ask an admin to fix it.",
    "no_signing_key": "The server cannot make keys yet. Ask an admin to check the signing key.",
    "network": "The Kestrel server could not be reached. Try again in a minute.",
    "unauthorized": "The bot token is not valid on the Kestrel server. Ask an admin.",
    "key_unknown": "No key was found with that ID.",
    "bad_request": "Some details are not valid. Check the values and try again.",
}


def env(name, default=""):
    return (os.environ.get(name) or default).strip()


class Settings:
    def __init__(self, env_get=env):
        self.token = env_get("DISCORD_TOKEN")
        self.api_url = env_get("KESTREL_API_URL", "https://bu1q.pythonanywhere.com")
        self.bot_token = env_get("KESTREL_BOT_TOKEN")
        self.guild_id = env_get("DISCORD_GUILD_ID")
        self.log_channel = env_get("PAYMENT_LOG_CHANNEL_ID")
        self.category = env_get("KEY_CHANNEL_CATEGORY_ID")
        try:
            self.channel_seconds = max(10, int(env_get("KEY_CHANNEL_SECONDS", "60") or "60"))
        except ValueError:
            self.channel_seconds = 60
        self.admin_users = {x.strip() for x in env_get("ADMIN_USER_IDS").replace(";", ",").split(",") if x.strip()}
        self.admin_roles = {x.strip() for x in env_get("ADMIN_ROLE_IDS").replace(";", ",").split(",") if x.strip()}
        try:
            self.notify_seconds = max(5, int(env_get("NOTIFY_INTERVAL_SECONDS", "30") or "30"))
        except ValueError:
            self.notify_seconds = 30


def is_admin(interaction, settings):
    user = interaction.user
    perms = getattr(user, "guild_permissions", None)
    if perms is not None and (getattr(perms, "administrator", False) or getattr(perms, "manage_guild", False)):
        return True
    if str(getattr(user, "id", "")) in settings.admin_users:
        return True
    for role in getattr(user, "roles", None) or []:
        if str(getattr(role, "id", "")) in settings.admin_roles:
            return True
    return False


def error_text(err, fallback="Something went wrong. Try again."):
    if isinstance(err, ApiError):
        return ERROR_TEXT.get(err.code) or err.detail or fallback
    return fallback


def format_money(cents, currency="usd"):
    try:
        cents = int(cents or 0)
    except (TypeError, ValueError):
        cents = 0
    cur = str(currency or "usd").lower()
    if cur == "usd":
        return "$%.2f" % (cents / 100.0)
    return "%.2f %s" % (cents / 100.0, cur.upper())


def pay_link(plans_body, tier, user_id):
    for t in plans_body.get("tiers") or []:
        if t.get("id") == tier and t.get("payUrl"):
            url = str(t["payUrl"])
            param = plans_body.get("payParam") or "client_reference_id"
            sep = "&" if "?" in url else "?"
            return url + sep + urllib.parse.urlencode({param: "%s:%s" % (tier, user_id)})
    return ""


def plans_embed(body, user_id):
    embed = discord.Embed(
        title="Kestrel plans",
        description="Pick a plan, pay with your link, then run `/claim <payment_id>`. The bot sends your payment ID here on Discord. Your key arrives in a private channel that is deleted after 1 minute.",
        color=0xE0A84F)
    for t in body.get("tiers") or []:
        link = pay_link(body, t["id"], user_id)
        lines = [t.get("blurb") or "", "Games: " + (t.get("games") or ""), "Mods: " + (t.get("mods") or "")]
        if t.get("hidden"):
            lines.append("Hidden games before release: yes")
        lines.append("Price: %s for %d days" % (t.get("price") or format_money(t.get("priceCents")), int(t.get("periodDays") or 30)))
        if link:
            lines.append("[Pay with %s](%s)" % (t["label"], link))
        embed.add_field(name=t["label"], value="\n".join(x for x in lines if x), inline=False)
    embed.set_footer(text="Paid with Cash App or another method? An admin records the payment, then you run /claim <payment_id>.")
    return embed


def license_text(info):
    lines = [
        "Key ID: %s" % info.get("keyId", "-"),
        "Plan: %s" % info.get("tierLabel", info.get("tier", "-")),
        "Status: %s" % info.get("status", "-"),
        "Owner: %s" % (("<@%s>" % info["discordId"]) if info.get("discordId") else "-"),
        "Valid until: %s" % info.get("expiresAtText", "never"),
        "Headset: %s" % (info.get("hwid") or "not used yet"),
        "Payment: %s" % (info.get("paymentId") or "-"),
    ]
    if info.get("disabledReason"):
        lines.append("Disabled: %s" % info["disabledReason"])
    if info.get("note"):
        lines.append("Note: %s" % info["note"])
    return "\n".join(lines)


def payment_text(p):
    lines = [
        "Payment ID: %s" % p.get("paymentId", "-"),
        "Plan: %s" % p.get("tierLabel", p.get("tier", "-")),
        "Status: %s" % p.get("status", "-"),
        "Amount: %s" % format_money(p.get("amountCents"), p.get("currency")),
        "Provider: %s" % p.get("provider", "-"),
        "Buyer: %s" % (("<@%s>" % p["discordId"]) if p.get("discordId") else (p.get("buyerEmail") or "not bound")),
    ]
    if p.get("claimedKeyId"):
        lines.append("Key: %s" % p["claimedKeyId"])
    return "\n".join(lines)


def make_claim(api, settings):
    async def handler(interaction: discord.Interaction, payment_id: str):
        await interaction.response.defer(ephemeral=True, thinking=True)
        uid = str(interaction.user.id)
        name = getattr(interaction.user, "display_name", None) or getattr(interaction.user, "name", "buyer")
        try:
            info = await asyncio.to_thread(api.claim, payment_id.strip(), uid, name)
        except ApiError as e:
            await interaction.followup.send(error_text(e), ephemeral=True)
            return
        except Exception:
            await interaction.followup.send("The claim failed. Try again in a minute.", ephemeral=True)
            return
        guild = getattr(interaction, "guild", None)
        if guild is None:
            await interaction.followup.send(
                "Your key (shown only to you). Run `/claim` in the server to get a private channel:\n```\n%s\n```" % info["key"],
                ephemeral=True)
            return
        category = None
        if settings.category:
            try:
                category = guild.get_channel(int(settings.category))
            except Exception:
                category = None
        bot_member = getattr(guild, "me", None)
        try:
            channel, _task = await deliver_key(guild, interaction.user, bot_member, info,
                                               seconds=settings.channel_seconds, category=category)
        except Exception as e:
            await interaction.followup.send(
                "I could not make a private channel here (%s). Your key, shown only to you:\n```\n%s\n```" % (e, info["key"]),
                ephemeral=True)
            return
        await interaction.followup.send(
            "Your %s key is in <#%s>. Copy it now: that channel is deleted in %d seconds." % (
                info.get("tierLabel", "Kestrel"), channel.id, settings.channel_seconds),
            ephemeral=True)
    return handler


def make_plans(api, settings):
    async def handler(interaction: discord.Interaction):
        try:
            body = await asyncio.to_thread(api.plans)
        except ApiError as e:
            await interaction.response.send_message(error_text(e), ephemeral=True)
            return
        await interaction.response.send_message(embed=plans_embed(body, interaction.user.id), ephemeral=True)
    return handler


def deny(interaction, settings):
    if is_admin(interaction, settings):
        return False
    return True


def make_key_info(api, settings):
    async def handler(interaction: discord.Interaction, key_id: str):
        if deny(interaction, settings):
            await interaction.response.send_message("Only admins can look up keys.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            info = await asyncio.to_thread(api.key_info, key_id.strip())
        except ApiError as e:
            await interaction.followup.send(error_text(e, "Could not look up that key."), ephemeral=True)
            return
        await interaction.followup.send(license_text(info), ephemeral=True)
    return handler


def make_key_list(api, settings):
    async def handler(interaction: discord.Interaction, user: discord.Member = None):
        if deny(interaction, settings):
            await interaction.response.send_message("Only admins can list keys.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            body = await asyncio.to_thread(api.list_keys, str(user.id) if user is not None else "")
        except ApiError as e:
            await interaction.followup.send(error_text(e, "Could not list keys."), ephemeral=True)
            return
        keys = body.get("keys") or []
        if not keys:
            await interaction.followup.send("No keys found.", ephemeral=True)
            return
        lines = ["`%s` %s %s %s" % (k.get("keyId"), k.get("tier"), k.get("status"),
                                    ("until " + k["expiresAtText"]) if k.get("expiresAtText") else "no expiry") for k in keys]
        await interaction.followup.send("\n".join(lines)[:1900], ephemeral=True)
    return handler


def make_key_disable(api, settings):
    async def handler(interaction: discord.Interaction, key_id: str, reason: str = None):
        if deny(interaction, settings):
            await interaction.response.send_message("Only admins can disable keys.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            info = await asyncio.to_thread(api.disable_key, key_id.strip(), reason or "", interaction.user.name)
        except ApiError as e:
            await interaction.followup.send(error_text(e, "Could not disable that key."), ephemeral=True)
            return
        text = "Key %s is disabled." % info.get("keyId")
        if info.get("already"):
            text = "Key %s was already disabled." % info.get("keyId")
        await interaction.followup.send(text + " The headset cannot download packs with it.", ephemeral=True)
    return handler


def make_key_enable(api, settings):
    async def handler(interaction: discord.Interaction, key_id: str, days: int = None):
        if deny(interaction, settings):
            await interaction.response.send_message("Only admins can enable keys.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            info = await asyncio.to_thread(api.enable_key, key_id.strip(), days, interaction.user.name)
        except ApiError as e:
            await interaction.followup.send(error_text(e, "Could not enable that key."), ephemeral=True)
            return
        await interaction.followup.send("Key %s is active again. Valid until %s." % (info.get("keyId"), info.get("expiresAtText", "never")), ephemeral=True)
    return handler


def make_key_generate(api, settings):
    async def handler(interaction: discord.Interaction, tier: str, user: discord.Member = None, days: int = None, note: str = None):
        if deny(interaction, settings):
            await interaction.response.send_message("Only admins can generate keys.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        body = {"tier": tier.strip().lower(), "by": interaction.user.name}
        if user is not None:
            body["discord_id"] = str(user.id)
            body["discord_name"] = getattr(user, "display_name", None) or getattr(user, "name", "buyer")
        if days is not None:
            body["days"] = int(days)
        if note:
            body["note"] = note
        try:
            info = await asyncio.to_thread(api.generate_key, body)
        except ApiError as e:
            await interaction.followup.send(error_text(e, "Could not make the key."), ephemeral=True)
            return
        guild = getattr(interaction, "guild", None)
        if user is not None and guild is not None:
            try:
                channel, _task = await deliver_key(guild, user, getattr(guild, "me", None), info,
                                                   seconds=settings.channel_seconds)
                await interaction.followup.send(
                    "Generated %s key %s for %s. It is in <#%s> for %d seconds." % (
                        info.get("tierLabel"), info.get("keyId"), getattr(user, "display_name", "the user"),
                        channel.id, settings.channel_seconds), ephemeral=True)
                return
            except Exception as e:
                await interaction.followup.send(
                    "Key %s for %s (private channel failed: %s):\n```\n%s\n```" % (
                        info.get("keyId"), getattr(user, "display_name", "the user"), e, info["key"]), ephemeral=True)
                return
        if user is not None:
            try:
                await user.send("Your %s Kestrel key (key ID %s):\n```\n%s\n```" % (
                    info.get("tierLabel"), info.get("keyId"), info["key"]))
            except Exception:
                pass
        await interaction.followup.send(
            "Generated %s key `%s`%s, valid until %s.\n```\n%s\n```" % (
                info.get("tierLabel"), info.get("keyId"),
                (" for " + getattr(user, "display_name", "user")) if user is not None else " (admin use)",
                info.get("expiresAtText", "never"), info["key"]),
            ephemeral=True)
    return handler


def make_payment_record(api, settings):
    async def handler(interaction: discord.Interaction, payment_id: str, tier: str,
                      user: discord.Member = None, days: int = None, amount: float = None):
        if deny(interaction, settings):
            await interaction.response.send_message("Only admins can record payments.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        body = {"payment_id": payment_id.strip(), "tier": tier.strip().lower(), "provider": "manual",
                "by": interaction.user.name}
        if user is not None:
            body["discord_id"] = str(user.id)
            body["discord_name"] = getattr(user, "display_name", None) or getattr(user, "name", "buyer")
        if days is not None:
            body["days"] = int(days)
        if amount is not None:
            body["amount_cents"] = int(round(float(amount) * 100))
        try:
            body_res = await asyncio.to_thread(api.record_payment, body)
        except ApiError as e:
            await interaction.followup.send(error_text(e, "Could not record that payment."), ephemeral=True)
            return
        p = body_res.get("payment") or {}
        head = "Recorded payment." if body_res.get("new") else "That payment ID already exists (%s)." % p.get("status")
        note = ""
        if p.get("status") == "paid":
            note = "\nThe buyer can now run `/claim %s`." % p.get("paymentId")
            if p.get("discordId"):
                note = "\nThe bot will DM <@%s> the payment ID; they run `/claim %s`." % (p["discordId"], p.get("paymentId"))
        await interaction.followup.send(head + "\n" + payment_text(p) + note, ephemeral=True)
    return handler


def make_payment_refund(api, settings):
    async def handler(interaction: discord.Interaction, payment_id: str, reason: str = None):
        if deny(interaction, settings):
            await interaction.response.send_message("Only admins can refund payments.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            body = await asyncio.to_thread(api.refund_payment, payment_id.strip(), interaction.user.name)
        except ApiError as e:
            await interaction.followup.send(error_text(e, "Could not refund that payment."), ephemeral=True)
            return
        p = body.get("payment") or {}
        extra = "\nIts key %s is now disabled." % p["claimedKeyId"] if p.get("claimedKeyId") else ""
        await interaction.followup.send("Payment marked refunded." + extra + "\n" + payment_text(p), ephemeral=True)
    return handler


def build_client(settings, api=None, log=print):
    intents = discord.Intents.default()
    client = discord.Client(intents=intents)
    tree = app_commands.CommandTree(client)
    api = api or Api(settings.api_url, settings.bot_token)

    tree.command(name="claim", description="Get your Kestrel key in a private channel that is deleted after 1 minute")(make_claim(api, settings))
    tree.command(name="plans", description="Show Kestrel plans, prices and payment links")(make_plans(api, settings))

    key_group = app_commands.Group(name="key", description="Manage Kestrel license keys (admins)")
    key_group.command(name="info", description="Show one key: plan, owner, headset, expiry, status")(make_key_info(api, settings))
    key_group.command(name="list", description="List recent keys, or keys for one Discord user")(make_key_list(api, settings))
    key_group.command(name="generate", description="Generate a new key for a plan (days 0 = never expires)")(make_key_generate(api, settings))
    key_group.command(name="disable", description="Disable a key now: no more catalog or pack downloads")(make_key_disable(api, settings))
    key_group.command(name="enable", description="Enable a disabled key again, with an optional new length in days")(make_key_enable(api, settings))
    tree.add_command(key_group)

    pay_group = app_commands.Group(name="payment", description="Record and refund Kestrel payments (admins)")
    pay_group.command(name="record", description="Record a paid order (Cash App, cash, other) so the buyer can claim it")(make_payment_record(api, settings))
    pay_group.command(name="refund", description="Mark a payment refunded and disable the key it gave")(make_payment_refund(api, settings))
    tree.add_command(pay_group)

    async def notify_payments():
        try:
            body = await asyncio.to_thread(api.unnotified)
        except Exception as e:
            log("payment poll failed: %s" % e)
            return
        items = body.get("payments") or []
        if not items:
            return
        marked = []
        for p in items:
            buyer = ("<@%s>" % p["discordId"]) if p.get("discordId") else (p.get("buyerEmail") or "unknown buyer")
            text = "New Kestrel payment `%s`: %s %s from %s via %s." % (
                p.get("paymentId"), p.get("tierLabel", p.get("tier")), format_money(p.get("amountCents"), p.get("currency")),
                buyer, p.get("provider"))
            if p.get("discordId"):
                text += "\nThe bot will DM them; they run `/claim %s`." % p.get("paymentId")
            else:
                text += "\nNo Discord ID on this payment. Use `/payment record %s %s @user` to bind it to a buyer." % (
                    p.get("paymentId"), p.get("tier"))
            if settings.log_channel.isdigit():
                ch = client.get_channel(int(settings.log_channel))
                if ch is not None:
                    try:
                        await ch.send(text[:1900])
                    except Exception as e:
                        log("payment log send failed: %s" % e)
            if p.get("discordId"):
                try:
                    user = client.get_user(int(p["discordId"])) or await client.fetch_user(int(p["discordId"]))
                    await user.send(
                        "Kestrel payment received: %s. Payment ID: `%s`\nRun `/claim %s` in the server to get your key in a private channel (deleted after %d seconds)." % (
                            p.get("tierLabel", p.get("tier")), p.get("paymentId"), p.get("paymentId"), settings.channel_seconds))
                except Exception as e:
                    log("payment DM failed for %s: %s" % (p.get("discordId"), e))
            marked.append(p.get("paymentId"))
        try:
            await asyncio.to_thread(api.mark_notified, [m for m in marked if m])
        except Exception as e:
            log("could not mark payments as notified: %s" % e)

    notify_loop = tasks.loop(seconds=settings.notify_seconds)(notify_payments)

    async def on_ready():
        log("Kestrel bot logged in as %s" % client.user)
        if not notify_loop.is_running():
            notify_loop.start()

    async def setup_hook():
        try:
            if settings.guild_id.isdigit():
                guild = discord.Object(id=int(settings.guild_id))
                tree.copy_global_to(guild=guild)
                await tree.sync(guild=guild)
            else:
                await tree.sync()
            log("slash commands synced")
        except Exception as e:
            log("slash command sync failed: %s" % e)

    client.on_ready = on_ready
    client.setup_hook = setup_hook
    client.kestrel_tree = tree
    client.kestrel_notify = notify_payments
    return client


def main():
    settings = Settings()
    missing = [name for name, val in (("DISCORD_TOKEN", settings.token), ("KESTREL_BOT_TOKEN", settings.bot_token)) if not val]
    if missing:
        print("Missing environment variables: " + ", ".join(missing))
        return 1
    client = build_client(settings)
    client.run(settings.token)
    return 0


if __name__ == "__main__":
    sys.exit(main())
