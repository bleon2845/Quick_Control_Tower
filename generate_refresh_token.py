"""Exchange a Zoho/Bigin OAuth grant code for tokens.

Never prints secrets to stdout (QCT-2026-12). Write JSON to --out (mode 0600)
or print only non-secret status fields.
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys

import requests


def main() -> int:
    parser = argparse.ArgumentParser(description="Exchange Bigin OAuth code for tokens.")
    parser.add_argument(
        "--out",
        required=True,
        help="Path to write the token JSON (file mode 0600). Required to avoid stdout secrets.",
    )
    args = parser.parse_args()

    try:
        client_id = os.environ["BIGIN_CLIENT_ID"].strip()
        client_secret = os.environ["BIGIN_CLIENT_SECRET"].strip()
        grant_token = os.environ["BIGIN_OAUTH_CODE"].strip()
    except KeyError as exc:
        print(f"Missing required env var: {exc.args[0]}", file=sys.stderr)
        return 1

    accounts_base = os.environ.get("ZOHO_ACCOUNTS_BASE", "https://accounts.zoho.com").rstrip("/")
    url = f"{accounts_base}/oauth/v2/token"

    form = {
        "grant_type": "authorization_code",
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": "http://localhost",
        "code": grant_token,
    }

    response = requests.post(
        url,
        data=form,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=60,
    )

    print(f"HTTP {response.status_code}", file=sys.stderr)
    try:
        body = response.json()
    except Exception:
        print("Non-JSON response from token endpoint", file=sys.stderr)
        return 1

    if "error" in body:
        print(f"OAuth error: {body.get('error')}", file=sys.stderr)
        return 1

    out_path = os.path.abspath(args.out)
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(body, fh, indent=2)
        fh.write("\n")

    try:
        os.chmod(out_path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        # Windows may ignore chmod; still avoid world-readable when possible.
        pass

    # Safe summary only — never dump access_token / refresh_token.
    keys = sorted(k for k in body.keys() if k not in ("access_token", "refresh_token", "id_token"))
    print(f"Wrote token response to {out_path} (keys: {', '.join(keys) or 'none'})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
