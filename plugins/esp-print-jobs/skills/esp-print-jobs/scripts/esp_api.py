#!/usr/bin/env python3
"""Minimal MXAPI client for AI assistants and scripts. Python 3.8+, standard library only.

Sign in once with your browser (recommended): `python esp_api.py login` opens MXAPI; check the code matches
and click Authorise. A key is created for this computer and saved in ~/.mxapi/credentials.json (MXAPI_CONFIG_DIR to move
it). Nothing secret is typed, pasted or printed.

Or set environment variables (they win over the saved login; use them in CI):
  MXAPI_CLIENT_ID     the key ID: a test key (sandbox) or a live key
  MXAPI_CLIENT_SECRET the key's secret, shown once in MXAPI
  MXAPI_BASE_URL      optional, default https://mxapi.ai

Usage (every call goes to https://mxapi.ai unless MXAPI_BASE_URL says otherwise):
  python esp_api.py login                        sign in with the browser (run it again if it says it is still waiting)
  python esp_api.py logout                       forget the saved key on this computer
  python esp_api.py whoami                       check the key works (prints the client id and token lifetime only)
  python esp_api.py get /api/external/v1/catalog GET any API path, e.g. the catalog or /api/external/v1/jobs/TEST-1001
  python esp_api.py price order.json             POST /api/external/v1/jobs as {"type": "PriceRequest"}: prices only,
                                                 kept 30 days, never sent to production (`quote` does the same)
  python esp_api.py price-request PR-1A2B3C4D    GET /api/external/v1/price-requests/PR-1A2B3C4D
  python esp_api.py validate order.json          POST /api/external/v1/jobs?validateOnly=true as an Order (creates nothing)
  python esp_api.py submit order.json            POST /api/external/v1/jobs as {"type": "Order"} (sandbox keys: held,
                                                 never printed; live keys: printed, shipped and charged)
  python esp_api.py update TEST-1001 order.json  PUT /api/external/v1/jobs/TEST-1001 as an Order (until production starts)
  python esp_api.py cancel TEST-1001             POST /api/external/v1/jobs/TEST-1001/cancel (until production starts)
  python esp_api.py upload artwork.pdf           POST /api/external/v1/files; prints the esp-file:// URL for artworkUrl
  python esp_api.py version                      print this copy's skill fingerprint

order.json is {"order": {...}} (a "type" in the file is kept for validate/submit/update; price always sends
"PriceRequest"). To order at the prices of a price request, put "priceRequestId": "PR-..." in the order; without
it the order is priced when it arrives and the answer says which price request was used. Never set
jobPricing.productionPrice: MXAPI sets it.

The secret and access token are never printed. Exit code 0 on a 2xx answer, 1 otherwise.
Once a day it checks whether a newer version of this skill is out and says so on stderr (MXAPI_SKIP_UPDATE_CHECK=1 to stop).
"""
import hashlib
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser

def setting(name):
    """MXAPI_<name>, or the older ESP_<name> so existing set-ups keep working."""
    return os.environ.get("MXAPI_" + name) or os.environ.get("ESP_" + name)


BASE = (setting("BASE_URL") or "https://mxapi.ai").rstrip("/")
# The API's previous address; a key saved against it still works here.
OLD_BASES = {"https://partner-api.printesp.co.uk"}
# Says what is calling. Cloudflare in front of the API turns away Python's default "Python-urllib/3.x" (error 1010).
USER_AGENT = f"mxapi-print-jobs/1 (Python {sys.version_info[0]}.{sys.version_info[1]})"


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def api_path(path):
    # Accepts "/api/...", "api/...", or a path Git Bash on Windows rewrote to "C:/Program Files/Git/api/...".
    path = path.replace("\\", "/")
    cut = path.find("/api/")
    if cut > 0:
        path = path[cut:]
    if not path.startswith("/"):
        path = "/" + path
    if any(ord(ch) < 33 for ch in path):
        fail(f"Not a valid API path: {path!r}")
    return path


def call(method, path, body=None, headers=None):
    if not path.startswith("/portal/api/"):  # the sign-in endpoints live under the portal
        path = api_path(path)
    request = urllib.request.Request(BASE + path, data=body, method=method, headers={"User-Agent": USER_AGENT, **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except urllib.error.URLError as error:
        fail(f"Could not reach {BASE}: {error.reason}")


def _config_dir():
    chosen = setting("CONFIG_DIR")
    if chosen:
        return chosen
    home = os.path.expanduser("~")
    new, old = os.path.join(home, ".mxapi"), os.path.join(home, ".esp")
    # Keep using a sign-in saved by an older version of this script.
    return old if os.path.isdir(old) and not os.path.isdir(new) else new


CONFIG_DIR = _config_dir()
CREDENTIALS = os.path.join(CONFIG_DIR, "credentials.json")
PENDING = os.path.join(CONFIG_DIR, "login-pending.json")


def read_json(file_name):
    try:
        with open(file_name, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def write_private(file_name, data):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    temp = file_name + ".tmp"
    descriptor = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
    os.replace(temp, file_name)


def remove(file_name):
    try:
        os.remove(file_name)
    except OSError:
        pass


def credentials():
    """(client_id, secret, source): environment variables first, then the key saved by `login`."""
    client_id, secret = setting("CLIENT_ID"), setting("CLIENT_SECRET")
    if client_id and secret:
        return client_id, secret, "environment"
    saved = read_json(CREDENTIALS) or {}
    if saved.get("clientId") and saved.get("clientSecret") and (saved.get("baseUrl", BASE) == BASE or (BASE == "https://mxapi.ai" and saved.get("baseUrl") in OLD_BASES)):
        return saved["clientId"], saved["clientSecret"], CREDENTIALS
    fail("Not signed in. Run: python esp_api.py login   (or set MXAPI_CLIENT_ID and MXAPI_CLIENT_SECRET)")


def login(wait_seconds=110):
    pending = read_json(PENDING)
    if not pending or pending.get("baseUrl") != BASE or pending.get("expires", 0) <= time.time():
        status, raw = call("POST", "/portal/api/cli/start", json.dumps({"name": socket.gethostname()}).encode(),
                           {"Content-Type": "application/json", "Accept": "application/json"})
        if status != 200:
            show(status, raw)
        start = json.loads(raw)
        pending = {"baseUrl": BASE, "deviceCode": start["deviceCode"], "userCode": start["userCode"],
                   "url": start["verificationUrl"], "interval": start.get("interval", 3),
                   "expires": time.time() + start.get("expiresIn", 600)}
        write_private(PENDING, pending)
        print(f"Your browser is opening MXAPI. Check it shows the code {pending['userCode']}, then click Authorise.")
        print(f"If it doesn't open, go to: {pending['url']}")
        try:
            webbrowser.open(pending["url"])
        except Exception:  # no browser here: the link above still works on any device
            pass
    else:
        print(f"Still waiting for you to authorise code {pending['userCode']} at {pending['url']}")
    sys.stdout.flush()

    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        status, raw = call("POST", "/portal/api/cli/poll", json.dumps({"deviceCode": pending["deviceCode"]}).encode(),
                           {"Content-Type": "application/json", "Accept": "application/json"})
        if status == 200:
            got = json.loads(raw)
            write_private(CREDENTIALS, {"baseUrl": BASE, "clientId": got["clientId"], "clientSecret": got["clientSecret"],
                                        "environment": got.get("environment"), "account": got.get("account"),
                                        "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
            remove(PENDING)
            print(json.dumps({"signedIn": True, "clientId": got["clientId"], "environment": got.get("environment"),
                              "savedTo": CREDENTIALS}, indent=2))
            sys.exit(0)
        if status in (403, 410):
            remove(PENDING)
            fail("The sign-in was refused in MXAPI." if status == 403 else "The sign-in expired. Run login again.")
        if status != 202:
            show(status, raw)
        time.sleep(pending.get("interval", 3))
    print("Not authorised yet. Click Authorise in the browser, then run: python esp_api.py login")
    sys.exit(2)


def logout():
    saved = read_json(CREDENTIALS) or {}
    remove(CREDENTIALS)
    remove(PENDING)
    if saved.get("clientId"):
        print(f"Forgot key {saved['clientId']} on this computer. To disable it everywhere, revoke it on the API keys page in MXAPI.")
    else:
        print("No saved key on this computer.")


def token():
    client_id, secret, _ = credentials()
    form = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": client_id, "client_secret": secret}).encode()
    status, raw = call("POST", "/api/external/auth/token", form, {"Content-Type": "application/x-www-form-urlencoded"})
    if status != 200:
        fail(f"Token request refused ({status}): check the key id and secret, and that the key is not revoked.")
    data = json.loads(raw)
    return data["access_token"], data.get("expires_in")


def show(status, raw):
    try:
        print(json.dumps(json.loads(raw), indent=2))
    except ValueError:
        print(raw.decode("utf-8", "replace"))
    print(f"HTTP {status}", file=sys.stderr)
    sys.exit(0 if 200 <= status < 300 else 1)


def authed(method, path, body=None, content_type=None):
    access, _ = token()
    headers = {"Authorization": "Bearer " + access, "Accept": "application/json"}
    if content_type:
        headers["Content-Type"] = content_type
    return call(method, path, body, headers)


def read_order(file_name, kind=None):
    """The file as JSON bytes, with a top-level "type": kind forced ("PriceRequest") or defaulted ("Order")."""
    with open(file_name, "rb") as handle:
        body = handle.read()
    try:
        data = json.loads(body)
    except ValueError as error:
        fail(f"{file_name} is not valid JSON: {error}")
    if not isinstance(data, dict):
        fail(f"{file_name} must be a JSON object: {{\"order\": {{ ... }}}}")
    if kind == "PriceRequest":
        data["type"] = kind
    elif kind and not data.get("type"):
        data = {"type": kind, **data}
    return json.dumps(data).encode("utf-8")


def upload(file_name):
    with open(file_name, "rb") as handle:
        content = handle.read()
    boundary = uuid.uuid4().hex
    name = os.path.basename(file_name).replace('"', "")
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
            f"Content-Type: application/pdf\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
    status, raw = authed("POST", "/api/external/v1/files", body, f"multipart/form-data; boundary={boundary}")
    if 200 <= status < 300:
        file_id = json.loads(raw).get("fileId")
        print(json.dumps({"fileId": file_id, "artworkUrl": f"esp-file://{file_id}"}, indent=2))
        sys.exit(0)
    show(status, raw)


SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPDATE_CHECK = os.path.join(CONFIG_DIR, "skill-update-check.json")
SKILL_ZIP = BASE + "/portal/esp-print-jobs.zip"


def skill_fingerprint(root=SKILL_DIR):
    """SHA-256 of this skill's .md and .py files, the same way the portal publishes it (skill-download.ts)."""
    digest = hashlib.sha256()

    def walk(folder):
        for name in sorted(os.listdir(folder)):
            if name.startswith(".") or name == "__pycache__":
                continue
            path = os.path.join(folder, name)
            if os.path.isdir(path):
                walk(path)
            elif name.lower().endswith((".md", ".py")):
                with open(path, encoding="utf-8", newline="") as f:
                    text = f.read().replace("\r\n", "\n")
                digest.update((os.path.relpath(path, root).replace("\\", "/") + "\0").encode("utf-8"))
                digest.update((text + "\0").encode("utf-8"))

    walk(root)
    return digest.hexdigest()


def check_for_update():
    """At most once a day: tell the user (on stderr) when PrintMX has published a newer skill. Never fails the command."""
    if setting("SKIP_UPDATE_CHECK"):
        return
    try:
        last = read_json(UPDATE_CHECK) or {}
        if time.time() - float(last.get("checked", 0)) < 24 * 3600:
            return
        request = urllib.request.Request(BASE + "/portal/esp-print-jobs.version", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=5) as response:
            latest = response.read().decode("utf-8").strip()
        write_private(UPDATE_CHECK, {"checked": time.time(), "latest": latest})
        if len(latest) == 64 and latest != skill_fingerprint():
            print("A newer version of the MXAPI print-jobs skill is available.\n"
                  "  Claude Code plugin: run /plugin marketplace update espcolour (or restart Claude Code).\n"
                  f"  Claude app: download {SKILL_ZIP} and upload it under Settings > Capabilities > Skills.\n"
                  "  Cursor / Grok Build: paste the MXAPI setup prompt again, or refresh the plugin in the app.\n"
                  "  Other assistants: get the latest SKILL.md from https://github.com/espcolour/esp-api-skills",
                  file=sys.stderr)
    except Exception:
        pass


def main(args):
    if args and args[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    if not args:
        fail(__doc__)
    if args[0] == "version":
        print(json.dumps({"skillFingerprint": skill_fingerprint(), "skillFolder": SKILL_DIR}, indent=2))
        return
    check_for_update()
    command = args[0]
    if command == "login" and len(args) == 1:
        login()
    elif command == "logout" and len(args) == 1:
        logout()
    elif command == "whoami":
        client_id, _, source = credentials()
        _, lifetime = token()
        print(json.dumps({"clientId": client_id, "baseUrl": BASE, "tokenSeconds": lifetime,
                          "sandbox": client_id.startswith("esp_test_"), "credentials": source}, indent=2))
    elif command == "get" and len(args) == 2:
        show(*authed("GET", args[1]))
    elif command in ("price", "quote") and len(args) == 2:
        show(*authed("POST", "/api/external/v1/jobs", read_order(args[1], "PriceRequest"), "application/json"))
    elif command == "price-request" and len(args) == 2:
        show(*authed("GET", "/api/external/v1/price-requests/" + urllib.parse.quote(args[1].strip(), safe="")))
    elif command in ("validate", "submit") and len(args) == 2:
        query = "?validateOnly=true" if command == "validate" else ""
        show(*authed("POST", "/api/external/v1/jobs" + query, read_order(args[1], "Order"), "application/json"))
    elif command == "upload" and len(args) == 2:
        upload(args[1])
    elif command == "update" and len(args) == 3:
        ref = urllib.parse.quote(args[1], safe="")
        show(*authed("PUT", "/api/external/v1/jobs/" + ref, read_order(args[2], "Order"), "application/json"))
    elif command == "cancel" and len(args) == 2:
        ref = urllib.parse.quote(args[1], safe="")
        show(*authed("POST", "/api/external/v1/jobs/" + ref + "/cancel", b"{}", "application/json"))
    else:
        fail(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
