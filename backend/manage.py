#!/usr/bin/env python3
"""Admin tool for the Kestrel license server (run on the server or locally).

  python manage.py init-db
  python manage.py list [--revoked] [--json]
  python manage.py stats
  python manage.py revoke <key id> [--note "reason"]
  python manage.py unrevoke <key id>
  python manage.py reset <key id>        # forget the bound headset, keep the key
  python manage.py verify <key>          # check a key line with the public key
  python manage.py events [--key <key id>] [--limit 50]
  python manage.py preflight [--catalog PATH]   # check tiers and vault packs before selling

The database file is KESTREL_DB or kestrel_license.sqlite3 next to app.py.
"""
import argparse
import json
import os
import sys
import time

import app as srv

def open_db():
    con = srv.connect()
    return con

def find(con, kid):
    k = srv.norm_key_id(kid)
    if not k:
        sys.exit("key id must be 16 hex digits like A1B2-C3D4-E5F6-0718")
    row = con.execute("SELECT * FROM activations WHERE key_id = ?", (k,)).fetchone()
    if row is None:
        sys.exit("no activation for key %s" % srv.pretty(k))
    return row

def cmd_init_db(_a):
    con = open_db()
    con.close()
    print("database ready:", srv.db_path())

def cmd_list(a):
    con = open_db()
    q = "SELECT * FROM activations"
    if a.revoked:
        q += " WHERE revoked = 1"
    q += " ORDER BY activated_at DESC"
    rows = con.execute(q).fetchall()
    if a.json:
        print(json.dumps([srv.public_row(r) for r in rows], indent=1))
        return
    if not rows:
        print("no activations")
        return
    print("%-19s  %-19s  %-19s  %-8s  %s" % ("KEY ID", "DEVICE", "ACTIVATED", "STATE", "NOTE"))
    for r in rows:
        print("%-19s  %-19s  %-19s  %-8s  %s" % (
            srv.pretty(r["key_id"]), srv.pretty(r["hwid"]),
            time.strftime("%Y-%m-%d %H:%M", time.gmtime(r["activated_at"])) + "Z",
            "REVOKED" if r["revoked"] else "active", r["note"] or "-"))

def cmd_stats(_a):
    con = open_db()
    total = con.execute("SELECT COUNT(*) FROM activations").fetchone()[0]
    rev = con.execute("SELECT COUNT(*) FROM activations WHERE revoked = 1").fetchone()[0]
    last = con.execute("SELECT MAX(ts) FROM events").fetchone()[0]
    print("database:", srv.db_path())
    print("activated keys:", total, " revoked:", rev, " active:", total - rev)
    print("last event:", (time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(last)) + "Z") if last else "never")

def cmd_revoke(a):
    con = open_db()
    r = find(con, a.key_id)
    if r["revoked"]:
        print("already revoked")
        return
    con.execute("UPDATE activations SET revoked = 1, revoked_at = ?, revoke_note = ? WHERE key_id = ?",
                (int(time.time()), " ".join(a.note.split()), r["key_id"]))
    srv.log_event(con, r["key_id"], r["hwid"], "revoke", " ".join(a.note.split()))
    con.commit()
    print("revoked:", srv.pretty(r["key_id"]), "device", srv.pretty(r["hwid"]))

def cmd_unrevoke(a):
    con = open_db()
    r = find(con, a.key_id)
    con.execute("UPDATE activations SET revoked = 0, revoked_at = NULL, revoke_note = '' WHERE key_id = ?",
                (r["key_id"],))
    srv.log_event(con, r["key_id"], r["hwid"], "unrevoke")
    con.commit()
    print("unrevoked:", srv.pretty(r["key_id"]))

def cmd_reset(a):
    con = open_db()
    r = find(con, a.key_id)
    con.execute("DELETE FROM activations WHERE key_id = ?", (r["key_id"],))
    srv.log_event(con, r["key_id"], r["hwid"], "reset", "activation removed")
    con.commit()
    print("activation removed for", srv.pretty(r["key_id"]), "- the key can be activated again")

def cmd_verify(a):
    info, err = srv.verify_key(a.key)
    if info is None:
        print("BAD:", err)
        sys.exit(1)
    print("signature: OK")
    print("key id:   ", srv.pretty(info["id"]))
    print("issued:   ", time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(info["iat"])))
    print("bound to: ", srv.pretty(info["hwid"]) or "(first headset that activates it)")
    print("note:     ", info["note"] or "-")

def cmd_events(a):
    con = open_db()
    if a.key:
        k = srv.norm_key_id(a.key)
        if not k:
            sys.exit("key id must be 16 hex digits")
        rows = con.execute("SELECT * FROM events WHERE key_id = ? ORDER BY id DESC LIMIT ?",
                           (k, a.limit)).fetchall()
    else:
        rows = con.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (a.limit,)).fetchall()
    for r in rows:
        print("%s  %-19s  %-19s  %-9s %s" % (
            time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(r["ts"])) + "Z",
            srv.pretty(r["key_id"]) or "-", srv.pretty(r["hwid"]) or "-", r["action"], r["detail"] or ""))

def cmd_preflight(a):
    import cloud
    import tiers
    import vault
    con = open_db()
    cloud.ensure_schema(con)
    path = a.catalog or cloud.catalog_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            cat = json.load(f)
    except Exception as e:
        sys.exit("cannot read catalog %s: %s" % (path, e))
    packs = cloud.packs_map(con)
    print("catalog:", path)
    print("vault:  ", vault.vault_dir())
    ok = True
    for t in tiers.TIER_ORDER:
        games = tiers.filter_catalog(cat, t, packs, "http://local")
        nver = sum(len(g.get("versions") or []) for g in games)
        ngames = len([g for g in games if g.get("versions")])
        print("%-8s games with packs: %-3d downloadable versions: %d" % (t, ngames, nver))
        if nver == 0:
            ok = False
    games = [g for g in cat.get("games") or [] if isinstance(g, dict) and g.get("id")]
    hidden = [str(g["id"]) for g in games if tiers.is_hidden(g)]
    prime_only = [str(g["id"]) for g in games if not tiers.is_hidden(g) and tiers.game_min_tier(g) == "prime"]
    standard = [str(g["id"]) for g in games if not tiers.is_hidden(g) and tiers.game_min_tier(g) == "standard"]
    print("standard games:", ", ".join(standard) or "none (add \"tier\": \"standard\" in games.json)")
    print("prime-only games:", ", ".join(prime_only) or "none")
    print("hidden/upcoming games (Prime only):", ", ".join(hidden) or "none")
    missing = []
    for g in games:
        for v in g.get("versions") or []:
            if isinstance(v, dict) and v.get("version") and (str(g["id"]), str(v["version"])) not in packs:
                missing.append("%s %s" % (g["id"], v["version"]))
    if missing:
        print("catalog versions without a vault pack (%d): %s%s" % (len(missing), ", ".join(missing[:12]), " ..." if len(missing) > 12 else ""))
    else:
        print("every catalog version has a vault pack")
    if not ok:
        print("PREFLIGHT FAILED: a plan has no downloadable games. Tag games in games.json and add packs with vault.py add.")
        sys.exit(1)
    print("PREFLIGHT OK")


def main():
    ap = argparse.ArgumentParser(description="Kestrel license server admin tool.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db", help="create the database tables").set_defaults(fn=cmd_init_db)
    p = sub.add_parser("list", help="list activated keys")
    p.add_argument("--revoked", action="store_true", help="only revoked keys")
    p.add_argument("--json", action="store_true", help="JSON output")
    p.set_defaults(fn=cmd_list)
    sub.add_parser("stats", help="counts").set_defaults(fn=cmd_stats)
    p = sub.add_parser("revoke", help="block a key")
    p.add_argument("key_id")
    p.add_argument("--note", default="")
    p.set_defaults(fn=cmd_revoke)
    p = sub.add_parser("unrevoke", help="allow a revoked key again")
    p.add_argument("key_id")
    p.set_defaults(fn=cmd_unrevoke)
    p = sub.add_parser("reset", help="remove the headset binding of a key")
    p.add_argument("key_id")
    p.set_defaults(fn=cmd_reset)
    p = sub.add_parser("verify", help="check a key line")
    p.add_argument("key")
    p.set_defaults(fn=cmd_verify)
    p = sub.add_parser("events", help="recent verify/activate events")
    p.add_argument("--key", default="")
    p.add_argument("--limit", type=int, default=50)
    p.set_defaults(fn=cmd_events)
    p = sub.add_parser("preflight", help="check that every plan has games and that vault packs exist")
    p.add_argument("--catalog", default="")
    p.set_defaults(fn=cmd_preflight)
    a = ap.parse_args()
    a.fn(a)

if __name__ == "__main__":
    main()
