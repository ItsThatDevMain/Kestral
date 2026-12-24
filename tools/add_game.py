#!/usr/bin/env python3
"""Add a game, or a new mod version for an existing game, to games.json.

New game:
    python tools/add_game.py my-game --name "My Game" --version 1.0.0 --zip path/to/mods.zip
        --cover path/to/picture.png --package com.studio.mygame --desc "One line." --note "First release"

New game with no mod packs yet (listed as "No packs yet" until its first pack is added),
or a change to the name, package, description or cover of a game that is already listed:
    python tools/add_game.py my-game --name "My Game"
        --cover path/to/picture.png --package com.studio.mygame --desc "One line."

New version of a game that is already listed (only these are needed):
    python tools/add_game.py my-game --version 1.1.0 --zip path/to/mods.zip --note "What changed"

The zip stays out of this repository. Upload it to GitHub first as a release asset: release tag
"<id>-v<version>", asset "mods-<version>.zip" (or use the upload page). add_game.py reads the local
zip file for its size, sha256 and file list and writes the release download URL in "zip":

    https://github.com/<repo>/releases/download/<id>-v<version>/mods-<version>.zip

<repo> is the "repo" value in app/config.js (default ItsThatDevMain/Kestral); use --repo to set
another owner/name. Old versions stay listed, so Kestrel and the website can offer them.
Then commit and push.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, "games.json")
CONFIG = os.path.join(ROOT, "app", "config.js")
DEFAULT_REPO = "ItsThatDevMain/Kestral"
# Games whose release tags use a shorter prefix than the game id: Orion Drift releases are
# tagged "orion-v<version>" (for example orion-v1.0.0), so the catalog URL uses that tag.
TAG_PREFIX = {"orion-drift": "orion"}


def version_key(v):
    return [int(n) for n in re.findall(r"\d+", v)]


def repo_from_config():
    """Read the catalog repo (owner/name) from app/config.js; fall back to DEFAULT_REPO."""
    try:
        with open(CONFIG, encoding="utf-8") as f:
            m = re.search(r'^\s*repo:\s*"([^"]+)"', f.read(), re.M)
        if m and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", m.group(1)):
            return m.group(1)
    except OSError:
        pass
    return DEFAULT_REPO


def release_tag(game_id, version):
    """Release tag of one game version: "<id>-v<version>", or the TAG_PREFIX form."""
    return "%s-v%s" % (TAG_PREFIX.get(game_id, game_id), version)


def release_url(repo, game_id, version):
    """The GitHub release asset URL the upload page and games.json use."""
    return "https://github.com/%s/releases/download/%s/mods-%s.zip" % (repo, release_tag(game_id, version), version)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("id", help="short id, lowercase letters, digits and dashes")
    ap.add_argument("--version", help="mod pack version, like 1.2.0 (give it with --zip)")
    ap.add_argument("--zip", help="the mods .zip to publish (give it with --version); it is not copied into the repo")
    ap.add_argument("--repo", help="GitHub repository (owner/name) of the release (default: repo in app/config.js)")
    ap.add_argument("--name")
    ap.add_argument("--cover", help="picture for the game button (png, jpg, webp, svg)")
    ap.add_argument("--package", help="Android package name Kestrel starts")
    ap.add_argument("--desc", help="one-line description")
    ap.add_argument("--note", action="append", default=[], help="changelog line, repeatable")
    ap.add_argument("--restore", action="store_true", help="the pack's run.sh accepts --restore (the app shows a Restore stock files button for it)")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    a = ap.parse_args()

    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", a.id):
        sys.exit("id must be lowercase letters, digits and dashes")
    if bool(a.version) != bool(a.zip):
        sys.exit("--version and --zip go together: give both to add a mod pack, or neither to list a game with no packs yet")
    if a.version and not re.fullmatch(r"\d+(\.\d+)*", a.version):
        sys.exit("version must look like 1.2.0")
    if a.zip and not os.path.isfile(a.zip):
        sys.exit("zip not found: " + a.zip)
    repo = a.repo or repo_from_config()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        sys.exit("--repo must look like owner/name, for example ItsThatDevMain/Kestral")

    data = {"schema": 1, "games": []}
    if os.path.exists(MANIFEST):
        with open(MANIFEST, encoding="utf-8") as f:
            data = json.load(f)
    game = next((g for g in data["games"] if g["id"] == a.id), None)
    if game is None:
        if not a.name:
            sys.exit("new game: --name is required")
        game = {"id": a.id, "name": a.name, "package": "", "description": "", "cover": "", "versions": []}
        data["games"].append(game)
    if a.version and any(v["version"] == a.version for v in game["versions"]):
        sys.exit("%s already has version %s; published versions are never overwritten" % (a.id, a.version))
    if a.version and a.version in data.get("removed", {}).get(a.id, []):
        sys.exit("%s v%s was published before and deleted. Use a new number, or headsets with the old one will not get this one" % (a.id, a.version))

    folder = os.path.join(ROOT, "games", a.id)
    for key, value in (("name", a.name), ("package", a.package), ("description", a.desc)):
        if value:
            game[key] = value
    if a.cover:
        os.makedirs(folder, exist_ok=True)
        ext = os.path.splitext(a.cover)[1].lower() or ".png"
        shutil.copyfile(a.cover, os.path.join(folder, "cover" + ext))
        game["cover"] = "games/%s/cover%s" % (a.id, ext)

    url = ""
    if a.zip:
        # The zip is a release asset on GitHub, not a file in this repo: read it where it is.
        h = hashlib.sha256()
        with open(a.zip, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        digest = h.hexdigest()
        try:
            with zipfile.ZipFile(a.zip) as z:  # Kestrel lists these on the game's Mods tab
                files = [{"name": i.filename, "size": i.file_size} for i in z.infolist() if not i.is_dir()]
        except zipfile.BadZipFile:
            sys.exit("not a zip file: " + a.zip)
        runs = sorted((f["name"] for f in files if re.search(r"(^|/)run\.sh$", f["name"])), key=lambda n: n.count("/"))
        if not runs:
            print("warning: no run.sh in this zip, so Kestrel cannot start it")
        url = release_url(repo, a.id, a.version)
        entry = {"version": a.version, "date": a.date, "zip": url, "entry": runs[0] if runs else ""}
        if a.restore:
            entry["restore"] = True
        entry.update({"size": os.path.getsize(a.zip), "sha256": digest, "notes": a.note, "files": files})
        game["versions"].append(entry)
        game["versions"].sort(key=lambda v: version_key(v["version"]), reverse=True)

    with open(MANIFEST, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    if a.zip:
        print("%s v%s added (%d version%s listed)." % (game["name"], a.version, len(game["versions"]),
                                                     "" if len(game["versions"]) == 1 else "s"))
        print("zip URL: %s" % url)
        print("The zip is not copied into the repo. Make sure the same file is on GitHub as release asset\n"
              "  tag %s, asset mods-%s.zip, then commit and push." % (release_tag(a.id, a.version), a.version))
    else:
        print("%s listed with no mod packs yet (%d version%s listed). Add the first pack with --version and --zip. Commit and push to publish."
              % (game["name"], len(game["versions"]), "" if len(game["versions"]) == 1 else "s"))


if __name__ == "__main__":
    main()
