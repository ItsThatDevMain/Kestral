"""Private key delivery: one private channel per buyer, deleted after a short time."""
import asyncio
import re

import discord


def channel_name(buyer_name):
    clean = re.sub(r"[^a-z0-9_-]+", "-", str(buyer_name or "buyer").lower()).strip("-")
    if not clean:
        clean = "buyer"
    return ("key-" + clean)[:95]


def key_overwrites(guild, buyer, bot_member):
    overwrites = {}
    everyone = getattr(guild, "default_role", None)
    if everyone is not None:
        overwrites[everyone] = discord.PermissionOverwrite(view_channel=False, send_messages=False)
    overwrites[buyer] = discord.PermissionOverwrite(
        view_channel=True, read_message_history=True, send_messages=False, add_reactions=False)
    if bot_member is not None:
        overwrites[bot_member] = discord.PermissionOverwrite(
            view_channel=True, send_messages=True, read_message_history=True,
            manage_channels=True, embed_links=True)
    return overwrites


def key_embed(key_info, seconds=60):
    tier = key_info.get("tierLabel") or key_info.get("tier") or "Kestrel"
    plan = key_info.get("plan") or {}
    embed = discord.Embed(
        title="Your %s key" % tier,
        description="Copy your key now. This private channel is deleted in %d seconds." % int(seconds),
        color=0xE0A84F)
    embed.add_field(name="Key", value="```\n%s\n```" % key_info.get("key", ""), inline=False)
    embed.add_field(name="Plan", value="%s\n%s\n%s" % (
        tier,
        plan.get("games") or "",
        plan.get("mods") or ""), inline=True)
    embed.add_field(name="Valid until", value=str(key_info.get("expiresAtText") or "never"), inline=True)
    embed.add_field(name="Key ID", value=str(key_info.get("keyId") or "-"), inline=True)
    if key_info.get("paymentId"):
        embed.add_field(name="Payment ID", value=str(key_info.get("paymentId")), inline=True)
    embed.set_footer(text="Kestrel: paste the key in System > License. One key works on one headset.")
    return embed


async def deliver_key(guild, buyer, bot_member, key_info, seconds=60, category=None,
                      create_task=asyncio.ensure_future, sleep=asyncio.sleep):
    overwrites = key_overwrites(guild, buyer, bot_member)
    name = channel_name(getattr(buyer, "display_name", None) or getattr(buyer, "name", "buyer"))
    channel = await guild.create_text_channel(
        name=name, overwrites=overwrites, category=category,
        reason="Private Kestrel key delivery (auto-deletes)")
    try:
        await channel.send(embed=key_embed(key_info, seconds))
    except Exception:
        try:
            await channel.delete(reason="Could not send the key")
        except Exception:
            pass
        raise

    async def _delete():
        await sleep(seconds)
        try:
            await channel.delete(reason="Private key channel expired")
        except Exception:
            pass

    task = create_task(_delete())
    return channel, task
