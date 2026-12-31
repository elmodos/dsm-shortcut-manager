#!/usr/bin/env python3
"""Backend of the Shortcut Manager window, for DSM administrators only.

  GET  state         the draft and the applied links
  GET  image=NAME    an uploaded logo
  POST draft         save the links being edited
  POST image         upload a logo, returns its name
  POST apply         make the links the ones to publish on the next start
"""
import base64
import binascii
import json
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bin"))
import links  # noqa: E402

AUTHENTICATE = "/usr/syno/synoman/webman/modules/authenticate.cgi"
MAX_BODY = 32 * 1024 * 1024


def reply(status, **data):
    print(f"Status: {status}\r\nContent-Type: application/json\r\n"
          "Cache-Control: no-store\r\n\r\n" + json.dumps(data), end="")
    sys.exit()


def current_user():
    """Return the DSM user of this request, or an empty string."""
    env = {k: v for k, v in os.environ.items() if k != "CONTENT_LENGTH"}
    env["REQUEST_METHOD"] = "GET"
    result = subprocess.run([AUTHENTICATE], env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20)
    return result.stdout.decode().strip()


def is_admin(user):
    result = subprocess.run(["id", "-Gn", "--", user], stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=20)
    return "administrators" in result.stdout.decode().split()


def body():
    length = int(os.environ.get("CONTENT_LENGTH") or 0)
    if not 0 < length <= MAX_BODY:
        raise links.Invalid("The request is empty or too large")
    data = json.loads(sys.stdin.buffer.read(length).decode())
    if not isinstance(data, dict):
        raise links.Invalid("Bad request")
    return data


def decode(value):
    return base64.b64decode(str(value), validate=True)


def main():
    # Browsers do not let other sites send this header without permission.
    if os.environ.get("HTTP_X_SHORTCUT_MANAGER") != "1":
        reply("400 Bad Request", error="Missing request header")
    user = current_user()
    if not user:
        reply("401 Unauthorized", error="Your DSM session has expired. Reload DSM and sign in again.")
    if not is_admin(user):
        reply("403 Forbidden", error="Only administrators can manage shortcuts.")

    method = os.environ.get("REQUEST_METHOD")
    action, _, value = os.environ.get("QUERY_STRING", "").partition("=")
    if (method, action) == ("GET", "state"):
        reply("200 OK", **links.load())
    if (method, action) == ("GET", "image"):
        reply("200 OK", data=base64.b64encode(links.read_source(value)).decode())
    if (method, action) == ("POST", "draft"):
        links.save_draft(body().get("links"))
        reply("200 OK")
    if (method, action) == ("POST", "image"):
        reply("200 OK", image=links.add_source(decode(body().get("data"))))
    if (method, action) == ("POST", "apply"):
        data = body()
        icons = {key: {int(size): decode(png) for size, png in images.items()}
                 for key, images in data.get("icons", {}).items()}
        links.apply(data.get("links"), icons)
        reply("200 OK")
    reply("400 Bad Request", error="Unknown action")


try:
    main()
except (links.Invalid, binascii.Error, json.JSONDecodeError, UnicodeDecodeError) as e:
    reply("400 Bad Request", error=str(e))
except Exception as e:  # only administrators get this far
    reply("500 Internal Server Error", error=f"{type(e).__name__}: {e}")
