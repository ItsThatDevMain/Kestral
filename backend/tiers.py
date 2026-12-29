"""Plan rules and tier-filtered catalog filtering for Kestrel subscriptions."""
import time
from urllib.parse import quote

TIER_ORDER = ("standard", "premium", "prime")
TIERS = {
    "standard": {
        "label": "Standard", "price_cents": 250, "days": 30,
        "games": "Selected games", "mods": "Selected mods", "hidden": False,
        "blurb": "Certain games and certain mods.",
    },
    "premium": {
        "label": "Premium", "price_cents": 500, "days": 30,
        "games": "Almost every game", "mods": "Almost every mod", "hidden": False,
        "blurb": "Almost every game and almost every mod.",
    },
    "prime": {
        "label": "Prime", "price_cents": 800, "days": 30,
        "games": "Every game", "mods": "Every mod", "hidden": True,
        "blurb": "Every game and every mod, plus games hidden until release.",
    },
}
DEFAULT_GAME_TIER = "premium"
PACK_TIERS = ("any", "standard", "premium", "prime")


def norm_tier(value):
    t = str(value or "").strip().lower()
    return t if t in TIERS else None


def rank(tier):
    return TIER_ORDER.index(tier) if tier in TIER_ORDER else -1


def tier_from_amount(cents, currency="usd"):
    if str(currency or "").lower() != "usd":
        return None
    try:
        cents = int(cents)
    except (TypeError, ValueError):
        return None
    for t in TIER_ORDER:
        if TIERS[t]["price_cents"] == cents:
            return t
    return None


def plan_list(pay_links=None):
    pay_links = pay_links or {}
    out = []
    for t in TIER_ORDER:
        info = TIERS[t]
        out.append({
            "id": t, "label": info["label"], "priceCents": info["price_cents"],
            "price": "$%.2f" % (info["price_cents"] / 100.0), "periodDays": info["days"],
            "games": info["games"], "mods": info["mods"], "hidden": info["hidden"],
            "blurb": info["blurb"], "payUrl": pay_links.get(t, ""),
        })
    return out


def _parse_date(value):
    s = str(value or "").strip()
    if len(s) < 10:
        return None
    d = s[:10]
    if d[4] != "-" or d[7] != "-" or not (d[:4] + d[5:7] + d[8:]).isdigit():
        return None
    return d


def is_hidden(game, now=None):
    now = time.time() if now is None else now
    if game.get("hidden") is True:
        return True
    rel = _parse_date(game.get("releaseAt"))
    if rel:
        today = time.strftime("%Y-%m-%d", time.gmtime(now))
        return rel > today
    return False


def game_min_tier(game, now=None):
    if is_hidden(game, now):
        return "prime"
    t = norm_tier(game.get("tier") or game.get("minTier"))
    return t or DEFAULT_GAME_TIER


def version_min_tier(game, version, now=None):
    a = game_min_tier(game, now)
    b = norm_tier(version.get("tier") or version.get("minTier"))
    if b and rank(b) > rank(a):
        return b
    return a


def pack_tier_for(user_tier, available_tiers):
    available = set(available_tiers or ())
    if user_tier in available:
        return user_tier
    if "any" in available:
        return "any"
    lower = [t for t in available if t in TIER_ORDER and rank(t) <= rank(user_tier)]
    if lower:
        return max(lower, key=rank)
    return None


def filter_catalog(catalog, tier, packs, base_url, now=None):
    now = time.time() if now is None else now
    ur = rank(tier)
    base = (base_url or "").rstrip("/")
    games_out = []
    for game in catalog.get("games") or []:
        if not isinstance(game, dict) or not game.get("id"):
            continue
        if ur < rank(game_min_tier(game, now)):
            continue
        gid = str(game["id"])
        g = {k: v for k, v in game.items() if k not in ("versions", "tier", "minTier", "hidden", "releaseAt")}
        g["minTier"] = game_min_tier(game, now)
        versions_out = []
        for v in game.get("versions") or []:
            if not isinstance(v, dict) or not v.get("version"):
                continue
            if ur < rank(version_min_tier(game, v, now)):
                continue
            ver = str(v["version"])
            rows = (packs or {}).get((gid, ver)) or {}
            pt = pack_tier_for(tier, set(rows))
            if not pt:
                continue
            row = rows[pt]
            out = {k: val for k, val in v.items() if k not in ("zip", "files", "sha256", "size", "tier", "entry")}
            out["version"] = ver
            out["size"] = row["size"]
            out["sha256"] = row["sha256"]
            out["tier"] = pt
            out["entry"] = row.get("entry") or v.get("entry") or ""
            out["files"] = row.get("files") or v.get("files") or []
            out["mods"] = row.get("mods") or []
            out["zip"] = "%s/api/pack/%s/%s" % (base, quote(gid), quote(ver))
            versions_out.append(out)
        if not versions_out and not game.get("comingSoon"):
            continue
        g["versions"] = versions_out
        games_out.append(g)
    return games_out
