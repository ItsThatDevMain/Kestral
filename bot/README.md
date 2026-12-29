# Kestrel Discord bot

The bot turns a paid order into a Kestrel key. A buyer runs `/claim <payment_id>`. The bot asks the Kestrel backend to check the payment and make the key. Then it opens a private text channel for that buyer only, posts the key there, and deletes the channel after 60 seconds (`KEY_CHANNEL_SECONDS`).

## Files

| File | What it is |
| --- | --- |
| `bot.py` | Discord client, slash commands, payment notification loop |
| `api.py` | HTTP client for the Kestrel backend bot API |
| `delivery.py` | Private channel overwrites, key embed, timed delete |
| `requirements.txt` | `discord.py` |
| `.env.example` | Every setting with a sample value |

## Commands

| Command | Who | What it does |
| --- | --- | --- |
| `/plans` | anyone | Shows Standard ($2.50), Premium ($5.00), Prime ($8.00) for 30 days and your personal payment links |
| `/claim <payment_id>` | buyer | Checks the payment, makes the key, opens your private key channel (deleted after 60 s) |
| `/key info <key_id>` | admin | Plan, owner, headset, expiry, status |
| `/key list [user]` | admin | Last 25 keys, or keys for one Discord user |
| `/key generate <tier> [user] [days] [note]` | admin | Makes a key. With `user` it posts the key in that user's private channel (or DM). `days 0` = never expires |
| `/key disable <key_id> [reason]` | admin | Disables the key now. Catalog and pack downloads stop, the headset shows the key as revoked |
| `/key enable <key_id> [days]` | admin | Turns a disabled key on again, optionally with a new length in days |
| `/payment record <payment_id> <tier> [user] [days] [amount]` | admin | Records a paid order (Cash App, cash, other). With the same ID as a webhook payment it binds that payment to a Discord user |
| `/payment refund <payment_id> [reason]` | admin | Marks the payment refunded and disables the key it gave |

"Admin" means: Discord `Administrator` or `Manage Server` permission, or the user ID is in `ADMIN_USER_IDS`, or a role is in `ADMIN_ROLE_IDS`.

## How a payment reaches the bot

1. The payment provider (Polar or Stripe) sends its webhook to the backend: `/api/payments/webhook/polar` or `/api/payments/webhook/stripe`. The backend checks the signature and stores the payment as `paid`.
2. The bot polls `GET /api/bot/payments/unnotified` every `NOTIFY_INTERVAL_SECONDS`. It posts each new payment in `PAYMENT_LOG_CHANNEL_ID`, and if the payment has a Discord ID it DMs the buyer the `payment_id`.
3. The buyer runs `/claim <payment_id>`. The backend checks the payment inside a database transaction (paid, not used, not refunded, same Discord user) and signs one `KST1` key. The payment is marked `claimed`, so the ID cannot be used again by anyone.
4. No payment ID that is unknown, unpaid, refunded or already claimed gets a key. Nobody, including the bot, can make a key without the private signing key on the backend.

Cash App: the buyer pays `$cashtag`, an admin runs `/payment record <id> <tier> @buyer`, the bot DMs the buyer (or tells the admin to), and the buyer runs `/claim <id>`.

## Setup

1. In the Discord Developer Portal make an application, add a Bot, copy the token to `DISCORD_TOKEN`.
2. Invite it with the `bot` and `applications.commands` scopes and permissions `View Channels`, `Manage Channels`, `Send Messages`, `Embed Links`, `Read Message History` (permissions number `85008`):
   `https://discord.com/api/oauth2/authorize?client_id=APP_ID&permissions=85008&scope=bot%20applications.commands`
3. Put the bot in your server. Copy the server ID to `DISCORD_GUILD_ID` (commands sync there at once), a channel ID to `PAYMENT_LOG_CHANNEL_ID`, and your Discord user ID to `ADMIN_USER_IDS`.
4. On the backend set the same `KESTREL_BOT_TOKEN` (long random string), the signing key, the payment webhook secret and payment links (see `backend/README.md`).
5. Install and run the bot on a machine that stays on (a VPS or a PythonAnywhere paid always-on task):

   ```
   python3.10 -m pip install --user -r requirements.txt
   export DISCORD_TOKEN=... KESTREL_API_URL=https://bu1q.pythonanywhere.com KESTREL_BOT_TOKEN=... DISCORD_GUILD_ID=... PAYMENT_LOG_CHANNEL_ID=... ADMIN_USER_IDS=...
   python3.10 bot.py
   ```

The bot needs no Message Content intent: it only uses slash commands and sends messages.

## Checks run

`python -m pytest tests -q` runs 12 tests with fake Discord objects (channel overwrites, 60 second delete, DM and ephemeral fallbacks, admin checks, command registration, notification loop, plans and links). `backend/tests/test_bot_api.py` runs the real `Api` client against a live Flask test server for the whole claim / disable / enable / refund flow. Nothing was tested against a real Discord server because no bot token is available here.
