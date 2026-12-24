#!/usr/bin/env python3
"""Merge dist/meta.txt into debs/index.json (run inside GitHub Actions)."""
import base64
import json
import os
import subprocess
import time

repo = os.environ["GITHUB_REPOSITORY"]
run_no = int(os.environ.get("GITHUB_RUN_NUMBER", "0"))
path = "debs/index.json"
data = {"updated": "", "packages": {}}

r = subprocess.run(["gh", "api", f"repos/{repo}/contents/{path}"], capture_output=True, text=True)
if r.returncode == 0:
    try:
        old = json.loads(r.stdout)
        data = json.loads(base64.b64decode(old["content"]).decode())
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
    ent["run"] = run_no
    ent.setdefault("files", {})[scheme] = (
        f"https://github.com/{repo}/releases/download/factory-latest/{fname}"
    )

data["updated"] = now
os.makedirs("debs", exist_ok=True)
with open(path, "w", encoding="utf-8") as fp:
    json.dump(data, fp, ensure_ascii=False, indent=2)
print(json.dumps(data, ensure_ascii=False, indent=2))
