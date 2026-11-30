"""任务的命令行入口 —— 让 AI 直接读写 GitHub Issue（三个 AI 靠这个传话）。

用法:
    python tools/issue.py list                 列出所有未完成任务
    python tools/issue.py new "[A] boss 存活" "细节..."
    python tools/issue.py claim 12             （自己开分支前认领）
    python tools/issue.py note 12 "做了什么 / 数字 / 下一步"
    python tools/issue.py close 12

token 来源（优先级）：环境变量 GITHUB_TOKEN → 仓库根 .ghtoken2 → 用户目录 .ghtoken
本机是本地代理环境，所以默认 verify=False；需要严格校验时设 TANK_SSL_VERIFY=1。
"""
import json
import os
import sys

import requests

requests.packages.urllib3.disable_warnings()
OWNER, REPO = "rqxzzzy", "tank2026"
VERIFY = os.environ.get("TANK_SSL_VERIFY", "0") == "1"


def token():
    if os.environ.get("GITHUB_TOKEN"):
        return os.environ["GITHUB_TOKEN"].strip()
    for p in (os.path.join(os.path.dirname(__file__), "..", ".ghtoken2"),
              os.path.expanduser("~/.ghtoken")):
        if os.path.exists(p):
            return open(p, encoding="utf-8").read().strip()
    sys.exit("找不到 token：设 GITHUB_TOKEN 或把 token 写进 .ghtoken2")


def api(method, path, **kw):
    r = requests.request(method, "https://api.github.com" + path,
                         headers={"Authorization": "Bearer " + token(),
                                  "Accept": "application/vnd.github+json"},
                         timeout=40, verify=VERIFY, **kw)
    if r.status_code >= 400:
        sys.exit("API %s %s -> %s %s" % (method, path, r.status_code, r.text[:200]))
    return r.json() if r.content else {}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    base = "/repos/%s/%s" % (OWNER, REPO)

    if cmd == "list":
        for i in api("GET", base + "/issues?state=open&per_page=50"):
            labels = ",".join(l["name"] for l in i.get("labels", []))
            print("#%-4d [%s] %s" % (i["number"], labels or "-", i["title"]))
        return

    if cmd == "new":
        title = sys.argv[2]
        body = sys.argv[3] if len(sys.argv) > 3 else ""
        lane = title[1].upper() if title.startswith("[") else "?"
        tags = {"A": "A-人机", "B": "B-天梯", "C": "C-基建"}.get(lane)
        d = api("POST", base + "/issues", json={"title": title, "body": body})
        if tags:
            api("POST", base + "/issues/%d/labels" % d["number"], json={"labels": [tags]})
        print("已建 #%d %s" % (d["number"], d["title"]))
        return

    if cmd == "claim":
        n = int(sys.argv[2])
        api("POST", base + "/issues/%d/comments" % n, json={"body": "认领：开始做"})
        print("已认领 #%d" % n)
        return

    if cmd == "note":
        n = int(sys.argv[2])
        api("POST", base + "/issues/%d/comments" % n, json={"body": sys.argv[3]})
        print("已留言 #%d" % n)
        return

    if cmd == "close":
        n = int(sys.argv[1] if len(sys.argv) < 3 else sys.argv[2])
        api("PATCH", base + "/issues/%d" % n, json={"state": "closed"})
        print("已关闭 #%d" % n)
        return

    sys.exit("未知命令: " + cmd)


main()
