# Kestrel license backend (PythonAnywhere)

A Flask API for the Kestrel license keys, paid plans and pack downloads. It runs on
[PythonAnywhere](https://www.pythonanywhere.com) and does these things:

- checks `KST1...` keys with the **public** key of the Kestrel key pair
  (the server signs new keys only when you give it the private key with `KESTREL_PRIVATE_KEY_FILE`; see the plans section below);
- records the first headset (Device code) that activates a key, in a SQLite file;
- answers `status` / `verify` questions and lets you revoke a key.

The Kestrel app works fully offline without this server. Set `backendUrl` in
`kestrel/app/config.js` (and in the APK copy `kestrelapk/src/assets/app/config.js`)
to the server URL to link it.

## Files

| File | What it is |
| --- | --- |
| `app.py` | Flask app: `create_app()`, routes, key check, SQLite |
| `wsgi.py` | WSGI entry point for PythonAnywhere (`application`) |
| `manage.py` | Admin tool (list, revoke, reset, verify, events, stats) |
| `cloud.py` | Plans, payments, Discord bot API, gated catalog, pack downloads |
| `tiers.py` | Standard / Premium / Prime rules and catalog filtering |
| `keymint.py` | Signs new `KST1` keys with the private key (server side only) |
| `vault.py` | Encrypted pack vault and device-bound pack key wrapping; also a CLI |
| `tests/` | pytest checks with a temporary database and vault |
| `requirements.txt` | `Flask`, `cryptography` (pytest only for the tests) |

The database file is `kestrel_license.sqlite3` next to `app.py`, or the path in
the `KESTREL_DB` environment variable. It is in `.gitignore` and is made on the
first request, so no setup command is needed.

## API

All answers are JSON with `ok` (true only for `state: "ok"`), `state`
(`ok` / `none` / `locked` / `revoked` / `bad`), `detail`, `keyId`, `issued`,
`bound`, `note`, `hwid` (pretty Device code), `revoked`, `serverTime`.
`hwid` can be written as `A1B2-C3D4-E5F6-0718` or as 16 hex digits.

| Method and path | Body / query | Answers |
| --- | --- | --- |
| `GET /api/health` | - | `200 {ok:true, service:"kestrel-license", version, time}` |
| `POST /api/license/verify` | `{"key": "KST1...", "hwid": "..."}` | `200` state `ok` or `revoked`; `400` state `bad` (bad key or JSON) |
| `POST /api/license/activate` | `{"key": "KST1...", "hwid": "A1B2-C3D4-E5F6-0718"}` | `200` state `ok` (first headset, or the same headset again); `400` bad key / missing or bad `hwid`; `403` state `revoked`; `409` state `locked` (key pre-bound to another Device code, or already locked to another headset) |
| `POST /api/license/status` | `{"key": "KST1...", "hwid": "..."}` | `200` state `ok` / `none` (valid key, no headset yet) / `locked` / `revoked`; `400` state `bad` |
| `GET /api/license/status?key_id=...&hwid=...` | key id (16 hex, dashes allowed), optional `hwid` | `200` state `ok` / `none` / `locked` / `revoked`; `400` state `bad` |

CORS is open (`Access-Control-Allow-Origin: *`) so the GitHub Pages app and the
Android WebView can call it. JSON requests for the license endpoints are capped
at 16 KB of body; payment webhooks may be up to 64 KB. Every verify / activate /
revoke is written to the `events` table.

## Plans, payments, the Discord bot API and encrypted packs

### Plans

| Tier | Price | Games | Mods | Extra |
| --- | --- | --- | --- | --- |
| `standard` | $2.50 / 30 days | Selected games | Selected mods | - |
| `premium` | $5.00 / 30 days | Almost every game | Almost every mod | - |
| `prime` | $8.00 / 30 days | Every game | Every mod | Hidden games until release |

A key gives access for `period_days` (30). Subscription renewals extend the same key's `expires_at`. Disabled or expired keys get `403` on the catalog and on every pack download, and the old license API answers `revoked`.

### Tag games and mods in `games.json`

The backend reads `kestrel/games.json` (or `KESTREL_CATALOG`). Access fields:

- game `"tier": "standard"` shows the game to Standard, Premium and Prime. With no `tier` field a game needs **Premium** (or Prime). `"tier": "prime"` needs Prime.
- game `"hidden": true` or a future `"releaseAt": "2027-01-15"` shows the game only to Prime until you remove `hidden` or the date passes. Then the normal `tier` rule applies.
- version `"tier"` raises the need for that one version.
- Which mods are in a pack is set when you put the pack in the vault: one encrypted pack per tier (`--tier standard|premium|prime`) or one for all (`--tier any`). The app gets the build for the buyer's tier (Prime gets the prime build, Premium the premium build, Standard the standard build; a missing tier falls back to `any`, then to the highest lower build). Standard buyers never receive a premium or prime build. Each pack can also carry a mod list (`mods.json` in the zip with a JSON list, or `--mods "A, B"`), which the app shows in the pack files tab.

The public website still reads `games.json` as before (GitHub links are only for the public site). The Kestrel app no longer downloads from GitHub: it asks `POST /api/catalog` and `GET /api/pack/<game>/<version>` on this backend.

### Put a pack in the vault (not GitHub)

```
cd ~/kestrel/backend
python3.10 vault.py add animal-company 1.0.25 incoming/mods-1.0.25.zip --tier any --mods "Mod A, Mod B"
python3.10 vault.py add ug 1.2.20 incoming/ug-standard.zip --tier standard
python3.10 vault.py add ug 1.2.20 incoming/ug-premium.zip --tier premium
python3.10 vault.py add ug 1.2.20 incoming/ug-prime.zip --tier prime
python3.10 vault.py list
python3.10 vault.py remove ug 1.2.20 --tier standard
```

Upload the zips with the PythonAnywhere Files tab (or download the release asset on the server) into `backend/incoming/` first. The CLI stores the pack encrypted with AES-256-GCM in `KESTREL_VAULT_DIR` (default `backend/kestrel_vault/`, gitignored) and keeps the plaintext name, SHA-256, file list, entry and mod list in the `packs` table. Only versions with a vault pack show up in the app. `--entry` overrides the start script (default: first `run.sh`).

### How the app keeps packs hidden on the headset

- The app downloads `.kpack` ciphertext. The content key is wrapped with AES-256-GCM under a key derived from the buyer's license key text plus the headset Device code, so a copy on another headset or another key cannot be opened.
- Blobs live in app-private storage `/data/user/0/com.kestrel.loader/files/vault/<game>/mods-<version>.kpack` plus a small `.wrap` file; the key file moved from the public `Android/data` folder to `/data/user/0/com.kestrel.loader/files/kestrel.key` (an old key in `Android/data` is read once, moved and deleted).
- Plaintext is unpacked only into `/data/user/0/com.kestrel.loader/files/.stage/<game>/<version>/` with owner-only permissions, while `run.sh` runs. The app deletes the staging folder when the script exits, on Stop, on Uninstall, and on the next app start. Old plaintext `files/packs/` folders are removed at start.
- The APK is no longer `debuggable`, backup is off, and WebView debugging is off, so `adb shell run-as` and Chrome remote debugging cannot read app files or inject bridge calls.
- Limit to state honestly: a rooted headset can still read the memory of a running game or hook the app. Also the existing `run.sh` scripts copy their own runtime files into `/data/local/tmp` while a game runs. These measures stop casual copying and sharing of `.kpack` files; per-download logs (`downloads` table: key id, headset, game, version, tier, bytes, time) and instant key disabling let you trace and stop a leak. They are not a guarantee against a determined rooted attacker.

### Settings (environment variables)

Put these in the PythonAnywhere WSGI file before `from wsgi import application` with `os.environ.setdefault("NAME", "value")`, or export them where the code runs. Do not commit secrets. `backend/.env.example` lists all names.

| Variable | Needed for | Meaning |
| --- | --- | --- |
| `KESTREL_DB` | yes | SQLite path (same file as before; new tables are made on first request) |
| `KESTREL_VAULT_DIR` | yes | Encrypted pack folder |
| `KESTREL_CATALOG` | yes | Path to `games.json` (default `../games.json` next to the backend) |
| `KESTREL_PRIVATE_KEY_FILE` | yes for the bot | Path to `kestrel-key.pem` on the server (upload it; never commit it). `KESTREL_PRIVATE_KEY` (PEM text) also works |
| `KESTREL_BOT_TOKEN` | yes for the bot | Shared secret the bot sends as `X-Kestrel-Bot`; must match the bot's `KESTREL_BOT_TOKEN` |
| `KESTREL_PAY_PROVIDER` | links | `polar` or `stripe` (default `stripe`); sets which link parameter the bot adds (`reference_id` vs `client_reference_id`) |
| `KESTREL_PAY_LINK_STANDARD` / `_PREMIUM` / `_PRIME` | links | Payment link (or subscription link) for each plan; `/plans` shows it |
| `KESTREL_POLAR_WEBHOOK_SECRET` | Polar | Polar webhook secret (`whsec_...` or legacy `polar_whs_...`) |
| `KESTREL_POLAR_PRODUCT_STANDARD` / `_PREMIUM` / `_PRIME` | Polar | Polar product IDs for each plan (maps orders to plans; otherwise set `metadata.tier` or use the exact price) |
| `KESTREL_STRIPE_WEBHOOK_SECRET` | Stripe | Stripe webhook signing secret (`whsec_...`) |
| `KESTREL_WEBHOOK_SECRET` | other | Secret for the generic `X-Kestrel-Signature: sha256=<hex HMAC-SHA256(body)>` webhook |

Payment links: make one link per plan. For Stripe use the exact USD prices 2.50, 5.00 and 8.00 (one-time or monthly subscription). The backend takes the plan from trusted `metadata.tier` first, then from the amount in USD; the buyer-supplied `client_reference_id`/`reference_id` gives only the Discord ID, so a buyer cannot get Prime by editing the link (`tier:discord_id` works: the tier part is ignored). For Polar, set the three product ID variables (and for renewals keep the same product).

Webhook URLs to add in the provider dashboard:

- Polar: `https://bu1q.pythonanywhere.com/api/payments/webhook/polar` with events `order.paid`, `order.refunded`, `subscription.revoked` (subscribe to all order and subscription events to be safe).
- Stripe: `https://bu1q.pythonanywhere.com/api/payments/webhook/stripe` with `checkout.session.completed`, `invoice.paid`, `charge.refunded`, `charge.dispute.created`. A first `invoice.paid` with `billing_reason: subscription_create` is ignored (the checkout payment covers it); later renewal invoices extend the claimed key by 30 days automatically. Only a full refund (`refunded: true` or `amount_refunded >= amount`) disables the key.
- Other tools: `https://bu1q.pythonanywhere.com/api/payments/webhook/custom` with JSON `{"payment_id": "...", "tier": "premium", "amount_cents": 500, "discord_id": "123", "status": "paid"}` (`status: "refunded"` disables the key).

Full refunds and chargebacks disable the key that the payment gave, and a refunded payment ID cannot be claimed. A partial refund is only logged as a `refund_partial` event and the key stays active. A payment ID can be claimed once only (transactional check in `POST /api/bot/claim`). Old non-subscription keys from `kestrel_key.py` keep working with the license API but have no plan, so they get `no_license` on the catalog; use `/key generate` or new sales for subscription keys.

### New endpoints

| Method and path | Auth | What it does |
| --- | --- | --- |
| `GET /api/plans` | none | Plans, prices, pay links, provider, link parameter |
| `POST /api/catalog` | key + hwid in JSON | Tier-filtered catalog for the app (cover URLs point here) |
| `GET /api/pack/<game>/<version>` | headers `X-Kestrel-Key`, `X-Kestrel-Device` | Sends the encrypted `.kpack` for the key's tier; response header `X-Kestrel-Wrap` holds the wrapped content key, `X-Kestrel-Sha256` the plaintext SHA-256 |
| `GET /api/cover/<game>` | none | Cover image from `games/<game>/cover.webp` |
| `POST /api/payments/webhook/polar` | Polar signature headers | Polar orders, renewals, refunds |
| `POST /api/payments/webhook/stripe` | `Stripe-Signature` | Stripe checkout, subscription renewals, refunds and disputes |
| `POST /api/payments/webhook/custom` | `X-Kestrel-Signature` | Generic paid / refunded notification |
| `POST /api/bot/claim` | `X-Kestrel-Bot` | Buyer claims a payment ID; returns the new `KST1` key (once) |
| `POST /api/bot/keys/generate` | `X-Kestrel-Bot` | Admin key generation (`tier`, optional `discord_id`, `days`, `note`, `by`) |
| `POST /api/bot/keys/disable` / `enable` | `X-Kestrel-Bot` | Disable or enable a key by `key_id`, `payment_id` or `key` |
| `GET /api/bot/keys/<key_id>`, `GET /api/bot/keys?discord_id=` | `X-Kestrel-Bot` | Key info and recent key list |
| `POST /api/bot/payments/record` / `refund` | `X-Kestrel-Bot` | Manual payment record (Cash App, cash) / refund |
| `GET /api/bot/payments/unnotified`, `POST /api/bot/payments/notified` | `X-Kestrel-Bot` | Payments for the bot to announce or DM, and the mark-as-sent call |
| `GET /api/bot/status` | `X-Kestrel-Bot` | Signing key present, provider, plans |

Errors on these endpoints look like `{"ok": false, "error": "payment_used", "detail": "..."}` with HTTP 400, 401, 403, 404, 409 or 503.

### Before the first buyer (do this or every shelf is empty)

1. Tag the games in `games.json`: add `"tier": "standard"` to the games Standard should get, `"tier": "prime"` to Prime-only games, and `"hidden": true` (or a future `"releaseAt"`) to games Prime should see before release. Games without a `tier` need Premium. The app gets no content from GitHub, and only versions with a vault pack are shown.
2. Put the pack zips in the vault: `vault.py add` for each version and tier (one `any` pack, or separate `standard`, `premium` and `prime` builds when the mod list differs).
3. Stop free distribution from GitHub: after the vault has every pack, remove the release zip assets (or make the repository and releases private) and replace/remove the `zip` URLs in the public `games.json` so the app's paid packs are only on your backend. The website catalog can keep names, covers and notes without zip links.
4. Run `python3.10 manage.py preflight`. It must print `PREFLIGHT OK`: every plan has at least one downloadable game and it lists any catalog version without a pack.

### Deploying this update on PythonAnywhere

1. In a Bash console: `cd ~/kestrel && git pull` (after this code is pushed).
2. Upload `kestrel-key.pem` with the Files tab to `/home/bu1q/kestrel/backend/kestrel-key.pem` (keep it private), or put its path in `KESTREL_PRIVATE_KEY_FILE`.
3. In the WSGI file add the settings from the table above (at least `KESTREL_BOT_TOKEN`, `KESTREL_PRIVATE_KEY_FILE`, `KESTREL_CATALOG=/home/bu1q/kestrel/games.json`, `KESTREL_VAULT_DIR=/home/bu1q/kestrel/backend/kestrel_vault`, the provider webhook secret, the three pay links and the provider/product IDs).
4. Upload pack zips into `~/kestrel/backend/incoming/` and run `vault.py add` for each version and tier (and `vault.py list` to check).
5. Press **Reload** in the Web tab. Check `GET /api/plans` and run `python3.10 manage.py events --limit 5`. The bot runs on another always-on machine (not inside the free web app).

### Local tests

```
cd kestrel/backend
python -m pytest tests -q          # 23 tests: tiers, catalog, vault, webhooks, bot API, Java crypto cross-check
cd ../../kestrel-bot             # the bot lives in its own folder, outside the kestrel repo
python -m pytest tests -q          # 12 tests: claim channel flow, delete timing, admin checks, plans, notifications
```

## Put it on PythonAnywhere (about 5 minutes)

1. Sign in at pythonanywhere.com. Open **Files** (or a **Bash console**) and put
   this `backend` folder at `/home/YOURUSERNAME/kestrel/backend`. Easiest: in a
   Bash console run `git clone https://github.com/ItsThatDevMain/Kestral.git kestrel`
   (public repository), or upload the four files with the Files tab.
2. Open a **Bash console** and install the libraries with the **same Python
   version as the web app** (Python 3.10 on a free account; `python3.10 --version`
   tells you). Use `python3.10 -m pip`, not `pip3` or `python3`, so the libraries
   are found by the web app:

   ```
   cd ~/kestrel/backend
   python3.10 -m pip install --user -r requirements.txt
   python3.10 manage.py init-db
   ```

   `init-db` prints `database ready: /home/YOURUSERNAME/kestrel/backend/kestrel_license.sqlite3`.
3. Open the **Web** tab, press **Add a new web app**, choose **Manual
   configuration** (not Flask), pick your Python version, and finish.
4. In the Web tab press the WSGI configuration file link
   (`/var/www/YOURUSERNAME_pythonanywhere_com_wsgi.py`), remove its example code
   and put:

   ```python
   import sys
   path = "/home/YOURUSERNAME/kestrel/backend"
   if path not in sys.path:
       sys.path.append(path)
   from wsgi import application
   ```

   Save. (Change `YOURUSERNAME` twice.) If you keep the database somewhere else,
   add `import os; os.environ["KESTREL_DB"] = "/home/YOURUSERNAME/kestrel.sqlite3"`
   before the import.
5. Press the big green **Reload** button. Your API is at
   `https://YOURUSERNAME.pythonanywhere.com`.
6. Test it (any computer, or the PythonAnywhere console):

   ```
   curl https://YOURUSERNAME.pythonanywhere.com/api/health
   curl -X POST https://YOURUSERNAME.pythonanywhere.com/api/license/verify \
        -H "Content-Type: application/json" -d '{"key":"KST1..."}'
   ```

   A valid key answers `{"ok": true, "state": "ok", ...}`.
7. Link the app: in `kestrel/app/config.js` set
   `backendUrl: "https://YOURUSERNAME.pythonanywhere.com"` (and the same line in
   `kestrelapk/src/assets/app/config.js`). Rebuild the APK with
   `bash kestrelapk/build.sh` to get it into the app.
   The website needs no rebuild; it reads `kestrel/app/config.js` on GitHub Pages.

### This site: bu1q.pythonanywhere.com (user `bu1q`, live since 2026-12-24)

The web app is `bu1q.pythonanywhere.com`: Python 3.10, no virtualenv, WSGI file
`/var/www/bu1q_pythonanywhere_com_wsgi.py`. On 2026-12-24 it answered
`/api/health` with `{"ok": true, "service": "kestrel-license", ...}`, and the
verify, status, activate, locked and CORS checks below passed from this PC.
`backendUrl` in `kestrel/app/config.js` and in the APK config is set to it.
For a rebuild or a new account, the values for this site are:

- **Bash console** (fresh account; if `~/kestrel` is already there, run
  `git -C ~/kestrel pull` instead of the clone):

  ```
  git clone https://github.com/ItsThatDevMain/Kestral.git ~/kestrel
  cd ~/kestrel/backend
  python3.10 -m pip install --user -r requirements.txt
  python3.10 manage.py init-db
  ```

- **Web tab > Code:** Source code `/home/bu1q/kestrel/backend`; Working directory
  `/home/bu1q/kestrel/backend`; Virtualenv empty.
- **Web tab > WSGI configuration file:** delete the example code, put:

  ```python
  import sys
  path = "/home/bu1q/kestrel/backend"
  if path not in sys.path:
      sys.path.append(path)
  from wsgi import application
  ```

- Save, press **Reload** (or **Run until 1 month from today**), open
  `https://bu1q.pythonanywhere.com/api/health`: it must answer
  `{"ok": true, "service": "kestrel-license", ...}`. The default "Hello, World!"
  page or a 404 on `/api/health` means the WSGI file or the code path is wrong;
  errors go to `bu1q.pythonanywhere.com.error.log` on the Web tab.
- `backendUrl: "https://bu1q.pythonanywhere.com"` is already set in
  `kestrel/app/config.js` (website) and `kestrelapk/src/assets/app/config.js`
  (APK), and the APK was rebuilt with `bash kestrelapk/build.sh`.
- A connection test from 2026-12-24 made one activation row in the live database
  (key id `4EE0-142C-D32B-49AA`, note `kestrel-pc-selftest`, device
  `A1B2-C3D4-E5F6-0718`). Remove it with `python3.10 manage.py reset 4EE0-142C-D32B-49AA`
  in the PythonAnywhere Bash console, or leave it; it has no real key.

### Day to day (Bash console on PythonAnywhere)

```
cd ~/kestrel/backend
python3.10 manage.py list                 # activated keys and headsets
python3.10 manage.py stats                # counts
python3.10 manage.py revoke A1B2-C3D4-E5F6-0718 --note "chargeback"
python3.10 manage.py unrevoke A1B2-C3D4-E5F6-0718
python3.10 manage.py reset A1B2-C3D4-E5F6-0718   # free the key for a new headset
python3.10 manage.py verify KST1...
python3.10 manage.py events --limit 30
python3.10 manage.py preflight          # each plan: games and downloadable versions; lists versions without a vault pack
```

From your PC, in the project folder that holds `kestrel/` and `kestrelapk/`,
`python kestrelapk/tools/kestrel_key.py status` reads
`kestrelapk/keys/issued.tsv` and asks the server named by `backendUrl` in
`kestrel/app/config.js` (this server) about each key id. It prints
one table (`active`, `not active` or `revoked`, with headset and note) and only
reads, so it adds nothing to the database or the events list. Use
`--server URL` for another server; `KESTREL_SERVER` changes the default.

Back up the database from the **Files** tab: download
`kestrel/backend/kestrel_license.sqlite3`.

## Notes

- Free PythonAnywhere web apps need a sign-in and a click on **Run until 1 month
  from today** about once a month (the Web tab shows the "Best before date").
  If you forget, the site is disabled until you press it.
- Free PythonAnywhere apps can be slow to wake up after a long idle time. The
  app waits up to 4 s for the server and ignores a timeout, so a sleeping server
  never blocks a key activation; the offline key file still works.
- Without `KESTREL_PRIVATE_KEY_FILE` the server has no private signing key and cannot make keys. With the Discord bot enabled the server holds the private key (uploaded outside git) so `/claim` can sign keys; keep the server and that file private. Offline keys can still be made on your computer with `kestrelapk/tools/kestrel_key.py new`.
- Keys are not single use: one key = one headset (the first that activates it).
  To move a buyer to a new headset, run `reset` for that key id.
- Server-side revocation is recorded and shown in the app (System > License,
  "Server: Revoked"), but the offline key file check stays the one that blocks
  starting a pack. A revoked key is still accepted offline.
- The SQLite file is safe for light use (a few writes per minute); a busy site
  should move to MySQL, which PythonAnywhere also offers.

## Local test (what was run here)

```
KESTREL_DB=/tmp/kestrel_test.sqlite3 python app.py     # http://127.0.0.1:5000
```

The Flask test client was used against a temporary database with real keys
signed by `kestrelapk/keys/kestrel-key.pem` (see the checks in the hand-over
message). The user deployed it from their PythonAnywhere account on 2026-12-24;
from this PC the live site passed `/api/health`, `verify` (good key `ok`, bad key
`bad` 400), `status` (`none` before activation, `ok`, `locked`), `activate`
(first headset `ok`, same headset `ok`, other headset 409 `locked`), CORS
preflight 204 and the JSON 404.
