"""Mint KST1 licence keys with the private signing key (server side only)."""
import base64
import os
import secrets
import time

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

HERE = os.path.dirname(os.path.abspath(__file__))
TAG = "KST1"


class SigningUnavailable(Exception):
    pass


def b64u(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _key_file():
    env = (os.environ.get("KESTREL_PRIVATE_KEY_FILE") or "").strip()
    if env:
        return env
    if (os.environ.get("KESTREL_PRIVATE_KEY") or "").strip():
        return ""
    for p in (os.path.join(HERE, "kestrel-key.pem"),
              os.path.join(HERE, "..", "..", "kestrelapk", "keys", "kestrel-key.pem")):
        if os.path.isfile(p):
            return p
    return ""


_CACHE = {}


def load_private_key():
    pem_env = (os.environ.get("KESTREL_PRIVATE_KEY") or "").strip()
    path = _key_file()
    if pem_env:
        raw = pem_env.replace("\\n", "\n").encode("utf-8")
        cache_id = "env:%d:%d" % (len(pem_env), hash(pem_env))
    elif path and os.path.isfile(path):
        st = os.stat(path)
        cache_id = "file:%s:%d:%d" % (path, st.st_mtime_ns, st.st_size)
        if cache_id in _CACHE:
            return _CACHE[cache_id]
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except OSError as e:
            raise SigningUnavailable("the signing key file could not be read: %s" % e)
    else:
        raise SigningUnavailable("KESTREL_PRIVATE_KEY_FILE is not set on the server")
    if cache_id in _CACHE:
        return _CACHE[cache_id]
    try:
        key = serialization.load_pem_private_key(raw, password=None)
    except Exception as e:
        raise SigningUnavailable("the signing key could not be read: %s" % e)
    if not isinstance(key, ec.EllipticCurvePrivateKey):
        raise SigningUnavailable("the signing key is not an EC P-256 key")
    _CACHE[cache_id] = key
    return key


def sanitize_note(text, limit=120):
    s = " ".join(str(text or "").split())
    s = "".join(c if 32 <= ord(c) < 127 else "?" for c in s)
    return s[:limit].strip()


def mint(tier, note="", hwid="", key_id=None, issued=None, private_key=None):
    key = private_key or load_private_key()
    kid = key_id or secrets.token_hex(8)
    iat = int(issued if issued is not None else time.time())
    note_text = sanitize_note(note)
    payload = "\n".join(["ks1", kid, str(iat), hwid or "", note_text]).encode("utf-8")
    pb = b64u(payload)
    msg = (TAG + "." + pb).encode("ascii")
    try:
        sig = key.sign(msg, ec.ECDSA(hashes.SHA256()))
    except Exception as e:
        raise SigningUnavailable("the signing key could not sign: %s" % e)
    return "%s.%s.%s" % (TAG, pb, b64u(sig)), {"id": kid, "iat": iat, "hwid": hwid or "", "note": note_text}
