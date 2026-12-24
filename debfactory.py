#!/usr/bin/env python3
"""DebFactory —— 丢一个源码 zip，云端 (GitHub Actions) 编出 rootless + roothide 两个 deb。

用法:
  python3 debfactory.py build 源码.zip [--scheme both] [--out DIR]
  python3 debfactory.py build ./源码目录
  python3 debfactory.py build https://github.com/you/tweak
  python3 debfactory.py serve [--port 8787]

需要环境变量 GITHUB_TOKEN（fine-grained token，TweakDebFactory 仓库 Contents + Actions 读写）。
"""
import argparse
import base64
import json
import os
import sys
import calendar
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

OWNER = "ytj291148207-design"
REPO = "TweakDebFactory"
WF = "build-deb.yml"
BRANCH = "main"
API = "https://api.github.com"
RAW = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/{BRANCH}"
DEFAULT_OUT = "/var/minis/shared/workspace/debfactory/out"


def token():
    t = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not t:
        sys.exit("缺少 GITHUB_TOKEN 环境变量")
    return t


def api(method, path, body=None, raw=False):
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": "token " + token(),
            "Accept": "application/vnd.github+json",
            "User-Agent": "debfactory",
        },
    )
    try:
        with urllib.request.urlopen(req) as r:
            data = r.read()
            if raw:
                return r.status, data
            return r.status, (json.loads(data) if data else {})
    except urllib.error.HTTPError as e:
        data = e.read()
        try:
            return e.code, json.loads(data)
        except Exception:
            return e.code, {"message": data.decode(errors="replace")}


def zip_dir(path):
    tmp = f"/tmp/debfactory-{int(time.time())}.zip"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(path):
            dirs[:] = [d for d in dirs if d not in (".git", ".theos", "build", "packages")]
            for fn in files:
                full = os.path.join(root, fn)
                z.write(full, os.path.relpath(full, os.path.dirname(os.path.abspath(path))))
    return tmp


def upload_drop(zip_path):
    name = os.path.basename(zip_path).replace(" ", "_")
    remote = f"drop/{int(time.time())}-{name}"
    content = base64.b64encode(open(zip_path, "rb").read()).decode()
    st, d = api("PUT", f"/repos/{OWNER}/{REPO}/contents/{remote}",
                {"message": f"drop: {name}", "content": content, "branch": BRANCH})
    if st not in (200, 201):
        sys.exit(f"上传失败 {st}: {d.get('message')}")
    return remote, (d.get("commit") or {}).get("sha")


def dispatch(inputs):
    st, d = api("POST", f"/repos/{OWNER}/{REPO}/actions/workflows/{WF}/dispatches",
                {"ref": BRANCH, "inputs": inputs})
    if st != 204:
        sys.exit(f"触发失败 {st}: {d.get('message')}")


def find_run(since_ms, event="workflow_dispatch", head_sha=None):
    st, d = api("GET", f"/repos/{OWNER}/{REPO}/actions/runs?event={event}&per_page=15")
    for r in d.get("workflow_runs", []):
        ts = calendar.timegm(time.strptime(r["created_at"], "%Y-%m-%dT%H:%M:%SZ"))
        if ts * 1000 < since_ms - 60000 or WF not in r["path"]:
            continue
        if head_sha and r.get("head_sha") != head_sha:
            continue
        return r
    return None


def wait_run(since_ms, poll=5, timeout=1800, event="workflow_dispatch", head_sha=None):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        r = find_run(since_ms, event, head_sha)
        if r:
            if r["status"] == "completed":
                return r
            if r["status"] != last:
                print(f"… {r['status']} ({r['html_url']})", flush=True)
            last = r["status"]
        time.sleep(poll)
    return None


def fetch_index():
    req = urllib.request.Request(f"{RAW}/debs/index.json?t={int(time.time())}")
    try:
        return json.loads(urllib.request.urlopen(req).read())
    except Exception:
        return {"packages": {}}


def download(url, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, urllib.parse.unquote(url.split("/")[-1]))
    req = urllib.request.Request(url, headers={"User-Agent": "debfactory"})
    with urllib.request.urlopen(req) as r, open(dst, "wb") as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
    return dst


def build(source, scheme="both", out_dir=DEFAULT_OUT, no_wait=False):
    since = int(time.time() * 1000)
    event, head_sha = "workflow_dispatch", None
    if os.path.isdir(source) or os.path.isfile(source):
        zip_path = zip_dir(source) if os.path.isdir(source) else source
        drop_path, head_sha = upload_drop(zip_path)
        event = "push"  # 上传 zip 到 drop/ 会自动触发 push 构建，不需要再 dispatch
    else:
        dispatch({"source_url": source, "scheme": scheme, "drop_path": ""})
    print(f"已触发编译: {source}")
    if no_wait:
        return
    if event == "push":
        # 兜底：如果 30 秒后 push 触发的 run 还没出现，就用 dispatch 再点一次
        t0 = time.time()
        while time.time() - t0 < 30 and not find_run(since, "push", head_sha):
            time.sleep(3)
        if not find_run(since, "push", head_sha):
            dispatch({"drop_path": drop_path, "scheme": scheme, "source_url": ""})
            event, head_sha = "workflow_dispatch", None
    run = wait_run(since, event=event, head_sha=head_sha)
    if not run:
        sys.exit("等待超时，去 Actions 页面看看")
    if run["conclusion"] != "success":
        sys.exit(f"编译失败 ({run['conclusion']}): {run['html_url']}")
    print(f"✅ 编译成功: {run['html_url']}")
    idx = fetch_index()
    pkgs = [p for p in idx.get("packages", {}).values() if p.get("run") == run["run_number"]]
    if not pkgs:
        # 索引更新可能慢几秒
        time.sleep(4)
        idx = fetch_index()
        pkgs = [p for p in idx.get("packages", {}).values() if p.get("run") == run["run_number"]]
    for p in pkgs:
        print(f"\n📦 {p.get('name') or p['package']} {p.get('version', '')}  ({p['package']})")
        for scheme_name, url in p.get("files", {}).items():
            print(f"   {scheme_name}: {url}")
            try:
                local = download(url, out_dir)
                print(f"      → 已下载 {local} ({os.path.getsize(local)//1024} KB)")
            except Exception as e:
                print(f"      → 下载失败: {e}")


# ---------------- 本机网页版 ----------------
LOCAL_PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Deb 工厂（本机）</title>
<style>body{font-family:-apple-system,sans-serif;background:#0b0d14;color:#eef1f8;margin:0;padding:24px}
.w{max-width:640px;margin:auto}.d{border:2px dashed #6c8cff;border-radius:18px;padding:36px;text-align:center;background:#151a26;cursor:pointer}
pre{background:#151a26;padding:14px;border-radius:14px;white-space:pre-wrap;line-height:1.5;font-size:13px}
a{color:#6c8cff}button{padding:12px 18px;border-radius:12px;border:0;background:#6c8cff;color:#fff;font-size:15px;font-weight:600}</style>
<div class=w><h2>📦 Deb 工厂 · 本机版</h2>
<div class=d id=d><p style="font-size:18px;margin:0">点这里选源码 zip</p><small style="color:#8d97ad">或者把 zip 拖进来</small></div>
<input type=file id=f accept=.zip hidden><pre id=o>等源码…</pre></div>
<script>
const d=document.getElementById('d'),f=document.getElementById('f'),o=document.getElementById('o');
d.onclick=()=>f.click();
d.ondragover=e=>{e.preventDefault();d.style.background='#1d2434'};
d.ondragleave=()=>d.style.background='#151a26';
d.ondrop=e=>{e.preventDefault();d.style.background='#151a26';go(e.dataTransfer.files[0])};
f.onchange=()=>go(f.files[0]);
async function go(file){
  if(!file)return;
  o.textContent='上传 '+file.name+' …';
  const r=await fetch('/api/build',{method:'POST',headers:{'X-Filename':encodeURIComponent(file.name)},body:file});
  if(!r.body){o.textContent='no stream';return;}
  const rd=r.body.getReader(),dec=new TextDecoder();
  for(;;){const {done,value}=await rd.read();if(done)break;o.textContent+=dec.decode(value,{stream:true});}
}
</script>"""


def serve(port=8787, host="127.0.0.1"):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            body = LOCAL_PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def emit(self, s):
            try:
                self.wfile.write((s + "\n").encode())
                self.wfile.flush()
            except Exception:
                pass

        def do_POST(self):
            if self.path != "/api/build":
                self.send_response(404)
                self.end_headers()
                return
            n = int(self.headers.get("Content-Length", "0"))
            name = urllib.parse.unquote(self.headers.get("X-Filename", "source.zip")).replace(" ", "_")
            data = self.rfile.read(n)
            tmp = f"/tmp/debfactory-upload-{int(time.time())}-{name}"
            open(tmp, "wb").write(data)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            try:
                since = int(time.time() * 1000)
                self.emit("已上传源码，触发编译…")
                drop_path, head_sha = upload_drop(tmp)
                last = None
                run = None
                while True:
                    r = find_run(since, "push", head_sha)
                    if r:
                        if r["status"] == "completed":
                            run = r
                            break
                        if r["status"] != last:
                            last = r["status"]
                            self.emit(f"状态: {last} · {r['html_url']}")
                    time.sleep(5)
                if run["conclusion"] != "success":
                    self.emit(f"❌ 失败: {run['html_url']}")
                    return
                self.emit(f"✅ 成功: {run['html_url']}")
                time.sleep(3)
                idx = fetch_index()
                pkgs = [p for p in idx.get("packages", {}).values() if p.get("run") == run["run_number"]]
                if not pkgs:
                    self.emit("索引还没更新，稍后看发布页 / 用 debfactory.py build 的 --out")
                    return
                for p in pkgs:
                    self.emit(f"{p.get('name') or p['package']} {p.get('version','')}")
                    for k, u in p.get("files", {}).items():
                        self.emit(f"  {k}: {u}")
            except Exception as e:
                self.emit(f"错误: {e}")

    print(f"本机网页: http://{host}:{port}")
    ThreadingHTTPServer((host, port), H).serve_forever()


def main():
    ap = argparse.ArgumentParser(description="Deb 工厂 CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="上传源码并编译出 deb")
    b.add_argument("source", help="zip 文件 / 源码目录 / zip 直链 / git 仓库 URL")
    b.add_argument("--scheme", default="both", choices=["both", "rootless", "roothide"])
    b.add_argument("--out", default=DEFAULT_OUT)
    b.add_argument("--no-wait", action="store_true")
    s = sub.add_parser("serve", help="本机网页版")
    s.add_argument("--port", type=int, default=8787)
    s.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    if a.cmd == "build":
        build(a.source, a.scheme, a.out, a.no_wait)
    else:
        serve(a.port, a.host)


if __name__ == "__main__":
    main()
