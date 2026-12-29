#!/usr/bin/env python3
"""Encrypted pack vault: store pack zips encrypted, deliver them bound to one key and headset.

  python vault.py add <game> <version> <zip> [--tier any|standard|premium|prime]
                      [--mods "Mod A, Mod B"] [--entry path/run.sh]
  python vault.py list
  python vault.py remove <game> <version> [--tier any|standard|premium|prime]

The vault folder is KESTREL_VAULT_DIR or kestrel_vault next to this file.
The database is KESTREL_DB or kestrel_license.sqlite3 next to this file.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import secrets
import sys
import time
import zipfile

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

HERE = os.path.dirname(os.path.abspath(__file__))
NONCE = 12
KEY_LEN = 32
TIERS = ("any", "standard", "premium", "prime")
SAFE = re.compile(r"^[A-Za-z0-9._-]+$")
SAFE_GV = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def vault_dir():
    return os.environ.get("KESTREL_VAULT_DIR") or os.path.join(HERE, "kestrel_vault")


def device_key(key_text, hwid):
    msg = ("kestrel-vault-v1\n" + str(key_text or "").strip() + "\n" + str(hwid or "").strip().lower()).encode("utf-8")
    return hashlib.sha256(msg).digest()


def wrap_key(content_key, key_text, hwid):
    nonce = secrets.token_bytes(NONCE)
    ct = AESGCM(device_key(key_text, hwid)).encrypt(nonce, content_key, None)
    return base64.b64encode(nonce + ct).decode("ascii")


def unwrap_key(wrapped_b64, key_text, hwid):
    raw = base64.b64decode(wrapped_b64)
    if len(raw) < NONCE + 16:
        raise ValueError("wrapped key is too short")
    return AESGCM(device_key(key_text, hwid)).decrypt(raw[:NONCE], raw[NONCE:], None)


def encrypt_bytes(data, content_key):
    nonce = secrets.token_bytes(NONCE)
    return nonce + AESGCM(content_key).encrypt(nonce, data, None)


def decrypt_bytes(blob, content_key):
    if len(blob) < NONCE + 16:
        raise ValueError("pack file is too short")
    return AESGCM(content_key).decrypt(blob[:NONCE], blob[NONCE:], None)


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def pack_path(file_name):
    parts = str(file_name or "").split("/")
    if len(parts) != 3 or not all(SAFE.match(p) and p not in (".", "..") for p in parts):
        raise ValueError("bad pack file name")
    root = os.path.abspath(vault_dir())
    full = os.path.abspath(os.path.join(root, *parts))
    if not full.startswith(root + os.sep):
        raise ValueError("bad pack path")
    return full


def zip_info(zip_path):
    files = []
    runs = []
    mods = []
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            name = info.filename
            files.append({"name": name, "size": info.file_size})
            if name == "run.sh" or name.endswith("/run.sh"):
                runs.append(name)
        try:
            raw = z.read("mods.json")
            data = json.loads(raw.decode("utf-8"))
            if isinstance(data, dict):
                data = data.get("mods") or []
            if isinstance(data, list):
                mods = [str(m).strip() for m in data if str(m).strip()]
        except Exception:
            mods = []
    runs.sort(key=lambda n: (n.count("/"), len(n)))
    return files, (runs[0] if runs else ""), mods


def _open_db():
    import app as srv
    import cloud
    con = srv.connect()
    cloud.ensure_schema(con)
    return con


def cmd_add(a):
    tier = a.tier.lower()
    if tier not in TIERS:
        sys.exit("--tier must be one of: " + ", ".join(TIERS))
    if not SAFE_GV.match(a.game) or not SAFE_GV.match(a.version):
        sys.exit("game and version may use letters, numbers, dots, dashes and underscores only")
    if not os.path.isfile(a.zip):
        sys.exit("no such zip: " + a.zip)
    with open(a.zip, "rb") as f:
        data = f.read()
    files, entry, zmods = zip_info(a.zip)
    if a.entry:
        entry = a.entry
    mods = [m.strip() for m in (a.mods or "").split(",") if m.strip()] or zmods
    ck = secrets.token_bytes(KEY_LEN)
    blob = encrypt_bytes(data, ck)
    file_name = "%s/%s/%s.kpack" % (a.game, a.version, tier)
    dest = pack_path(file_name)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    with open(tmp, "wb") as f:
        f.write(blob)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, dest)
    con = _open_db()
    con.execute(
        "INSERT OR REPLACE INTO packs (game_id, version, tier, file_name, content_key, sha256, size, files, mods, entry, uploaded_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (a.game, a.version, tier, file_name, ck.hex(), sha256_hex(data), len(data),
         json.dumps(files), json.dumps(mods), entry, int(time.time())))
    con.commit()
    con.close()
    print("added %s %s [%s]" % (a.game, a.version, tier))
    print("  plain size:", len(data), "bytes  sha256:", sha256_hex(data))
    print("  encrypted:", dest)
    print("  entry:", entry or "(none)")
    print("  mods:", ", ".join(mods) if mods else "(none listed)")
    print("  files:", len(files))


def cmd_list(_a):
    con = _open_db()
    rows = con.execute("SELECT * FROM packs ORDER BY game_id, version, tier").fetchall()
    con.close()
    if not rows:
        print("vault is empty")
        return
    print("%-18s %-12s %-9s %-12s %-9s %s" % ("GAME", "VERSION", "TIER", "SIZE", "FILES", "MODS"))
    for r in rows:
        try:
            files = json.loads(r["files"] or "[]")
        except Exception:
            files = []
        try:
            mods = json.loads(r["mods"] or "[]")
        except Exception:
            mods = []
        print("%-18s %-12s %-9s %-12d %-9d %s" % (
            r["game_id"], r["version"], r["tier"], r["size"], len(files),
            ", ".join(mods)[:60] if mods else "-"))
    print("\nvault:", vault_dir())


def cmd_remove(a):
    tier = (a.tier or "").lower()
    con = _open_db()
    if tier:
        rows = con.execute("SELECT * FROM packs WHERE game_id = ? AND version = ? AND tier = ?", (a.game, a.version, tier)).fetchall()
    else:
        rows = con.execute("SELECT * FROM packs WHERE game_id = ? AND version = ?", (a.game, a.version)).fetchall()
    if not rows:
        sys.exit("no vault pack for that game and version")
    for r in rows:
        con.execute("DELETE FROM packs WHERE game_id = ? AND version = ? AND tier = ?", (r["game_id"], r["version"], r["tier"]))
        try:
            os.remove(pack_path(r["file_name"]))
        except OSError:
            pass
        print("removed", r["game_id"], r["version"], r["tier"])
    con.commit()
    con.close()


def main():
    ap = argparse.ArgumentParser(description="Kestrel encrypted pack vault.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add", help="encrypt and store one pack zip")
    p.add_argument("game")
    p.add_argument("version")
    p.add_argument("zip")
    p.add_argument("--tier", default="any", help="any, standard, premium or prime (default: any)")
    p.add_argument("--mods", default="", help="comma separated mod names for the app file list (mods.json in the zip is also read)")
    p.add_argument("--entry", default="", help="start script path in the zip (default: first run.sh)")
    p.set_defaults(fn=cmd_add)
    sub.add_parser("list", help="list vault packs").set_defaults(fn=cmd_list)
    p = sub.add_parser("remove", help="remove one pack from the vault")
    p.add_argument("game")
    p.add_argument("version")
    p.add_argument("--tier", default="")
    p.set_defaults(fn=cmd_remove)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
