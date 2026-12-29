"""All outbound HTTP goes through here. Logs time, host, what was sent."""
import datetime, urllib.parse, os, threading
import requests

LOG = os.path.join(os.path.dirname(__file__), "..", "logs", "outbound_requests.log")
_LOCK = threading.Lock()      # one line at a time when requests run in parallel threads
SECRET_KEYS = {"password", "client_secret", "client_id", "access_token", "refresh_token", "username"}   # client_id added 2026-11-21: it names the account

def _clean(d):
    if not d:
        return ""
    if isinstance(d, (bytes, str)):
        return "<body>"
    return "&".join(f"{k}={'<hidden>' if k.lower() in SECRET_KEYS else v}" for k, v in d.items())

def request(method, url, **kw):
    u = urllib.parse.urlsplit(url)
    sent = f"{method} {u.path}{'?' + u.query if u.query else ''} data[{_clean(kw.get('data'))}] json[{_clean(kw.get('json'))}]"
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with _LOCK, open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{stamp}\t{u.netloc}\t{sent}\n")
    return requests.request(method, url, timeout=kw.pop("timeout", 60), **kw)
