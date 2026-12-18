"""Check the deployed policy assistant (Lab step 5).

    python check_deployed.py https://policy-assistant-....run.app
    python check_deployed.py https://policy-assistant-....run.app --as uk.grade4@alderfinch.example

First it calls the service with no credentials, which Cloud Run must refuse.
With --as, it then calls again with your own Google identity token, creates
a session carrying that verified e-mail, as the IAP front end would, and
asks one question.

In production only the front end may set user:verified_email, from the
identity IAP verified. Anyone who can call the API directly could put any
e-mail there, which is why the service must refuse every caller except the
front end.
"""
import argparse
import json
import subprocess
import urllib.error
import urllib.request


def call(url, token=None, body=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers=headers,
                                     method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.status, json.loads(response.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, None


parser = argparse.ArgumentParser()
parser.add_argument("url")
parser.add_argument("--as", dest="email")
parser.add_argument("--question", default="How many days of paid annual leave do I get each year?")
args = parser.parse_args()
base = args.url.rstrip("/")

status, _ = call(f"{base}/list-apps")
print(f"No credentials: HTTP {status} -> "
      + ("refused, as it should be" if status in (401, 403) else "WARNING: the service answered"))

if args.email:
    token = subprocess.run(["gcloud", "auth", "print-identity-token"], capture_output=True,
                           text=True, check=True).stdout.strip()
    user = args.email
    status, session = call(f"{base}/apps/app/users/{user}/sessions", token,
                           {"state": {"user:verified_email": args.email}})
    print(f"Create session as {args.email}: HTTP {status}")
    status, events = call(f"{base}/run", token, {
        "app_name": "app", "user_id": user, "session_id": session["id"],
        "new_message": {"role": "user", "parts": [{"text": args.question}]}})
    for event in events or []:
        for part in (event.get("content") or {}).get("parts", []):
            if part.get("text"):
                print(f"Answer: {part['text']}")
