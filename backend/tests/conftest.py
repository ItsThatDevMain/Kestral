import base64
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

_TMP = tempfile.mkdtemp(prefix="kestrel-cloud-test-")
_KEY = ec.generate_private_key(ec.SECP256R1())
os.environ["KESTREL_PRIVATE_KEY"] = _KEY.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode("ascii")
os.environ["KESTREL_BOT_TOKEN"] = "bot-secret"
os.environ["KESTREL_STRIPE_WEBHOOK_SECRET"] = "whsec_test"
os.environ["KESTREL_POLAR_WEBHOOK_SECRET"] = "whsec_" + base64.b64encode(b"p" * 32).decode("ascii")
os.environ["KESTREL_WEBHOOK_SECRET"] = "custom-secret"
os.environ["KESTREL_PAY_PROVIDER"] = "stripe"
for _name in ("KESTREL_PAY_LINK_STANDARD", "KESTREL_PAY_LINK_PREMIUM", "KESTREL_PAY_LINK_PRIME",
              "KESTREL_POLAR_PRODUCT_STANDARD", "KESTREL_POLAR_PRODUCT_PREMIUM", "KESTREL_POLAR_PRODUCT_PRIME"):
    os.environ.pop(_name, None)

import app as srv
import cloud
import keymint
import tiers
import vault

srv._PUBKEY = _KEY.public_key()


def sample_catalog():
    return {
        "schema": 1,
        "games": [
            {"id": "alpha", "name": "Alpha", "package": "com.alpha", "description": "A", "tier": "standard",
             "cover": "games/alpha/cover.webp",
             "versions": [{"version": "1.0.0", "date": "2026-12-01", "entry": "run.sh",
                           "zip": "https://github.com/ItsThatDevMain/Kestral/releases/download/a/mods.zip",
                           "size": 10, "sha256": "f" * 64, "notes": ["n"],
                           "files": [{"name": "run.sh", "size": 10}]}]},
            {"id": "beta", "name": "Beta", "package": "com.beta",
             "versions": [
                 {"version": "1.0.0", "date": "2026-12-02", "notes": ["b1"], "restore": True},
                 {"version": "0.9.0", "date": "2026-11-01", "tier": "prime", "notes": ["b0"]},
                 {"version": "2.0.0", "date": "2026-12-03", "notes": ["no vault pack"]},
             ]},
            {"id": "gamma", "name": "Gamma", "tier": "premium", "versions": [{"version": "1.0.0"}]},
            {"id": "hidden-game", "name": "Hidden", "hidden": True, "versions": [{"version": "1.0.0"}]},
            {"id": "future-game", "name": "Future", "releaseAt": "2099-01-01", "versions": [{"version": "1.0.0"}]},
            {"id": "released-game", "name": "Released", "tier": "standard", "releaseAt": "2020-01-01",
             "versions": [{"version": "1.0.0"}]},
            {"id": "prime-game", "name": "Prime Only", "tier": "prime", "versions": [{"version": "1.0.0"}]},
            {"id": "soon", "name": "Soon", "comingSoon": True, "hidden": True, "versions": []},
            {"id": "website-only", "name": "Web", "tier": "standard",
             "versions": [{"version": "1.0.0", "zip": "https://github.com/ItsThatDevMain/Kestral/releases/download/w/mods.zip"}]},
        ],
    }


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    db_path = str(tmp_path / "cloud.sqlite3")
    vault_path = tmp_path / "vault"
    cat_dir = tmp_path / "catalog"
    (cat_dir / "games" / "alpha").mkdir(parents=True)
    (cat_dir / "games" / "alpha" / "cover.webp").write_bytes(b"RIFF0000WEBP")
    (cat_dir / "games.json").write_text(json.dumps(sample_catalog()), encoding="utf-8")
    monkeypatch.setenv("KESTREL_DB", db_path)
    monkeypatch.setenv("KESTREL_VAULT_DIR", str(vault_path))
    monkeypatch.setenv("KESTREL_CATALOG", str(cat_dir / "games.json"))
    cloud._READY.discard(db_path)
    yield {"db": db_path, "vault": vault_path, "catalog_dir": cat_dir}
    con = srv.connect(db_path)
    con.close()
    cloud._READY.discard(db_path)


@pytest.fixture
def client():
    srv.app.config["TESTING"] = True
    return srv.app.test_client()
