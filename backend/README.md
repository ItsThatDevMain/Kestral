# Kestrel license backend (PythonAnywhere)

A small Flask API for the Kestrel license keys. It runs on
[PythonAnywhere](https://www.pythonanywhere.com) and does three things:

- checks `KST1...` keys with the **public** key of the Kestrel key pair
  (the private key in `kestrelapk/keys/` never leaves your computer);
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
| `requirements.txt` | `Flask`, `cryptography` |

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
Android WebView can call it. Requests are capped at 16 KB of body. Every
verify / activate / revoke is written to the `events` table.

## Put it on PythonAnywhere (about 5 minutes)

1. Sign in at pythonanywhere.com. Open **Files** (or a **Bash console**) and put
   this `backend` folder at `/home/YOURUSERNAME/kestrel/backend`. Easiest: in a
   Bash console run `git clone https://github.com/ItsThatDevMain/Kestral.git kestrel`
   (public repository), or upload the four files with the Files tab.
2. Open a **Bash console** and install the libraries for your Python version
   (3.10 on a free account, `python3 --version` tells you):

   ```
   cd ~/kestrel/backend
   pip3 install --user -r requirements.txt
   python3 manage.py init-db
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

### Day to day (Bash console on PythonAnywhere)

```
cd ~/kestrel/backend
python3 manage.py list                 # activated keys and headsets
python3 manage.py stats                # counts
python3 manage.py revoke A1B2-C3D4-E5F6-0718 --note "chargeback"
python3 manage.py unrevoke A1B2-C3D4-E5F6-0718
python3 manage.py reset A1B2-C3D4-E5F6-0718   # free the key for a new headset
python3 manage.py verify KST1...
python3 manage.py events --limit 30
```

Back up the database from the **Files** tab: download
`kestrel/backend/kestrel_license.sqlite3`.

## Notes

- Free PythonAnywhere apps can be slow to wake up after a long idle time. The
  app waits up to 4 s for the server and ignores a timeout, so a sleeping server
  never blocks a key activation; the offline key file still works.
- The server never sees the private signing key. It cannot make new keys.
  New keys are still made on your computer with `kestrelapk/tools/kestrel_key.py new`.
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
message). **The app was not uploaded to PythonAnywhere from this computer**:
that needs your PythonAnywhere account.
