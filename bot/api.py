"""HTTP client for the Kestrel backend bot API."""
import json
import urllib.error
import urllib.parse
import urllib.request


class ApiError(Exception):
    def __init__(self, code, detail, status=0):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status = status


class Api:
    def __init__(self, base_url, token, timeout=25):
        self.base = str(base_url or "").rstrip("/")
        self.token = str(token or "")
        self.timeout = timeout

    def _call(self, method, path, body=None, params=None):
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
        data = None
        headers = {"Accept": "application/json", "X-Kestrel-Bot": self.token, "User-Agent": "KestrelBot/1.0"}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                raw = r.read()
                status = r.status
        except urllib.error.HTTPError as e:
            raw = e.read()
            status = e.code
        except Exception as e:
            raise ApiError("network", "The Kestrel server could not be reached: %s" % (getattr(e, "reason", e),), 0)
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception:
            raise ApiError("bad_response", "The Kestrel server sent an unexpected answer (HTTP %s)." % status, status)
        if not isinstance(parsed, dict):
            raise ApiError("bad_response", "The Kestrel server sent an unexpected answer.", status)
        if status >= 400 or parsed.get("ok") is False:
            raise ApiError(str(parsed.get("error") or "error"), str(parsed.get("detail") or "The request failed."), status)
        return parsed

    def plans(self):
        return self._call("GET", "/api/plans")

    def status(self):
        return self._call("GET", "/api/bot/status")

    def claim(self, payment_id, discord_id, discord_name=""):
        return self._call("POST", "/api/bot/claim", {"payment_id": payment_id, "discord_id": str(discord_id), "discord_name": discord_name})

    def generate_key(self, body):
        return self._call("POST", "/api/bot/keys/generate", body)

    def disable_key(self, key_id, reason="", by=""):
        return self._call("POST", "/api/bot/keys/disable", {"key_id": key_id, "reason": reason, "by": by})

    def enable_key(self, key_id, days=None, by=""):
        body = {"key_id": key_id, "by": by}
        if days is not None:
            body["days"] = days
        return self._call("POST", "/api/bot/keys/enable", body)

    def key_info(self, key_id):
        return self._call("GET", "/api/bot/keys/" + urllib.parse.quote(str(key_id), safe=""))

    def list_keys(self, discord_id=""):
        return self._call("GET", "/api/bot/keys", params={"discord_id": discord_id})

    def record_payment(self, body):
        return self._call("POST", "/api/bot/payments/record", body)

    def refund_payment(self, payment_id, by=""):
        return self._call("POST", "/api/bot/payments/refund", {"payment_id": payment_id, "by": by})

    def unnotified(self):
        return self._call("GET", "/api/bot/payments/unnotified")

    def mark_notified(self, payment_ids):
        return self._call("POST", "/api/bot/payments/notified", {"payment_ids": list(payment_ids)})
