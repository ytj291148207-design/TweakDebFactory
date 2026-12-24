#!/usr/bin/env python3
"""Merge dist/meta.txt into debs/index.json and PUT it back via the GitHub API."""
import base64
import json
import os
import time
import urllib.error
import urllib.request

REPO = os.environ["GITHUB_REPOSITORY"]
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
RUN_NO = int(os.environ.get("GITHUB_RUN_NUMBER", "0"))
PATH = "debs/index.json"


def api(method, path, body=None):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": "token " + TOKEN,
            "Accept": "application/vnd.github+json",
            "User-Agent": "deb-factory",
        },
    )
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"message": raw.decode(errors="replace")}


for attempt in range(3):
    data = {"updated": "", "packages": {}}
    st, d = api("GET", f"/repos/{REPO}/contents/{PATH}")
    sha = None
    if st == 200:
        sha = d.get("sha")
        try:
            data = json.loads(base64.b64decode(d["content"]).decode())
        except Exception:
            pass
    now = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    for line in open("dist/meta.txt", encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        pkg, ver, name, scheme, fname = line.split("|", 4)
        ent = data.setdefault("packages", {}).setdefault(pkg, {"package": pkg, "files": {}})
        ent["name"] = name
        ent["version"] = ver
        ent["updated"] = now
        ent["run"] = RUN_NO
        ent.setdefault("files", {})[scheme] = (
            f"https://github.com/{REPO}/releases/download/factory-latest/{fname}"
        )
    data["updated"] = now
    body = {
        "message": f"debs: update index (run {RUN_NO})",
        "content": base64.b64encode(json.dumps(data, ensure_ascii=False, indent=2).encode()).decode(),
        "branch": "main",
    }
    if sha:
        body["sha"] = sha
    st, d = api("PUT", f"/repos/{REPO}/contents/{PATH}", body)
    if st in (200, 201):
        os.makedirs("debs", exist_ok=True)
        with open(PATH, "w", encoding="utf-8") as fp:
            json.dump(data, fp, ensure_ascii=False, indent=2)
        print("index updated:", st)
        print(json.dumps(data, ensure_ascii=False, indent=2))
        break
    print("index update retry", attempt, st, d.get("message"))
    time.sleep(2)
else:
    raise SystemExit("failed to update debs/index.json")
