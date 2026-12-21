#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
一键把本实验仓库发布到 GitHub（无需 git push / 无需访问 github.com 网页）。

背景：本机 github.com 的 git smart-HTTP 端点不可达，但 api.github.com 完全可达。
因此改用 GitHub REST Git Data API 完成「创建仓库 + 一次提交上传全部文件」，
效果等同于 git init && git add -A && git commit && git push。

用法：
    set GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx        (Windows CMD)
    $env:GITHUB_TOKEN="ghp_xxxxxxxxxxxxxxxxxxxx"     (PowerShell)
    export GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx      (bash)

    python scripts/push_to_github.py

Token 要求：classic PAT 勾选 repo，或 fine-grained PAT 对该账号仓库有
"Contents: read and write" + "Administration: read and write"(用于建仓库)。
创建地址：https://github.com/settings/tokens

可选参数：
    --token TOKEN      直接传入 token（优先于环境变量）
    --repo NAME        仓库名，默认 cufe-blockchain-lab2
    --private          建为私有仓库（默认 public）
    --dry-run          只检查 token 并列出待上传文件，不做任何写操作
"""

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"
DEFAULT_REPO = "cufe-blockchain-lab2"
# 仓库根目录（本脚本位于 scripts/ 下）
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "__pycache__", ".idea", ".vscode", "node_modules"}
SKIP_FILES = {".DS_Store", "push_to_github.py"}


def request(method, path, token, body=None):
    """调用 GitHub REST API，返回 (status, dict/list)。"""
    url = path if path.startswith("http") else API + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "cufe-blockchain-lab2-publisher")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"message": raw[:500]}
    except Exception as e:
        return 0, {"message": "%s: %s" % (type(e).__name__, e)}


def collect_files():
    """遍历仓库，返回 [(相对路径(正斜杠), 绝对路径)]。"""
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if fn in SKIP_FILES:
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT).replace("\\", "/")
            out.append((rel, full))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("--private", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    token = args.token.strip()
    if not token:
        print("[ERROR] 未提供 GitHub Token。")
        print("       请设置环境变量 GITHUB_TOKEN，或用 --token 传入。")
        print("       Token 创建页: https://github.com/settings/tokens (勾选 repo)")
        return 2

    # 1) 校验 token 并取账号名
    st, user = request("GET", "/user", token)
    if st != 200:
        print("[ERROR] Token 无效或权限不足: HTTP %s %s" % (st, user.get("message")))
        return 3
    owner = user["login"]
    print("[OK] 已认证为 GitHub 用户: %s" % owner)

    files = collect_files()
    print("[INFO] 待上传文件 %d 个:" % len(files))
    for rel, _ in files:
        print("       - " + rel)

    if args.dry_run:
        print("[DRY-RUN] 未执行任何写操作。")
        return 0

    # 2) 创建仓库（已存在则复用）
    st, repo = request("POST", "/user/repos", token, {
        "name": args.repo,
        "description": "CUFE 区块链与数字货币 实验二：TuGraph 图算法与社交网络分析（PageRank on BitcoinOTC）",
        "private": args.private,
        "auto_init": False,
        "has_issues": True,
    })
    if st == 201:
        print("[OK] 已创建仓库: %s" % repo["html_url"])
    elif st == 422:
        print("[INFO] 仓库已存在，复用现有仓库。")
        st2, repo = request("GET", "/repos/%s/%s" % (owner, args.repo), token)
        if st2 != 200:
            print("[ERROR] 无法读取现有仓库: %s" % repo.get("message"))
            return 4
    else:
        print("[ERROR] 创建仓库失败: HTTP %s %s" % (st, repo.get("message")))
        return 4

    base = "/repos/%s/%s" % (owner, args.repo)

    # 3) 逐个文件创建 blob
    tree = []
    for i, (rel, full) in enumerate(files, 1):
        with open(full, "rb") as f:
            content = base64.b64encode(f.read()).decode("ascii")
        st, blob = request("POST", base + "/git/blobs", token,
                           {"content": content, "encoding": "base64"})
        if st != 201:
            print("[ERROR] blob 创建失败 %s: HTTP %s %s" % (rel, st, blob.get("message")))
            return 5
        tree.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        print("  [%2d/%d] blob %s" % (i, len(files), rel))

    # 4) 创建 tree
    st, tr = request("POST", base + "/git/trees", token, {"tree": tree})
    if st != 201:
        print("[ERROR] tree 创建失败: HTTP %s %s" % (st, tr.get("message")))
        return 6
    print("[OK] tree 创建完成 (%d 项)" % len(tree))

    # 5) 创建 commit
    st, cm = request("POST", base + "/git/commits", token, {
        "message": "feat: add TuGraph lab2 PageRank report, scripts and results",
        "tree": tr["sha"],
        "author": {"name": "杨乐涵", "email": "2140214181@qq.com"},
    })
    if st != 201:
        print("[ERROR] commit 创建失败: HTTP %s %s" % (st, cm.get("message")))
        return 7
    commit_sha = cm["sha"]
    print("[OK] commit 创建完成: %s" % commit_sha[:10])

    # 6) 指向 main 分支（空仓库用 POST 创建 ref；有内容的仓库用 PATCH 更新）
    st, ref = request("GET", base + "/git/ref/heads/main", token)
    if st == 200:
        st, ref = request("PATCH", base + "/git/refs/heads/main", token,
                          {"sha": commit_sha, "force": True})
        ok = st == 200
    else:
        st, ref = request("POST", base + "/git/refs", token,
                          {"ref": "refs/heads/main", "sha": commit_sha})
        ok = st == 201
    if not ok:
        print("[ERROR] 更新 main 引用失败: HTTP %s %s" % (st, ref.get("message")))
        return 8

    url = "https://github.com/%s/%s" % (owner, args.repo)
    print("\n===== 发布成功 =====")
    print("仓库地址: " + url)
    print("提交数量: 1 (包含全部 %d 个文件)" % len(files))
    print("\n下一步：把上面的链接填到学习通作业回答中。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
