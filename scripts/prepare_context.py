#!/usr/bin/env python3
"""Build review_context.md (and issue_body.md for issues) from GitHub event payload."""
import json, os, pathlib, subprocess

EVENT = os.environ.get("GITHUB_EVENT_NAME", "")
PATH = os.environ["GITHUB_EVENT_PATH"]
data = json.loads(pathlib.Path(PATH).read_text(encoding="utf-8"))
out = pathlib.Path("review_context.md")
lines = []
if EVENT == "issues":
    issue = data.get("issue", {})
    body = issue.get("body") or ""
    pathlib.Path("issue_body.md").write_text(body, encoding="utf-8")
    lines += [f"# Issue 申请 #{issue.get('number')}", f"标题：{issue.get('title','')}", f"作者：{(issue.get('user') or {}).get('login','')}", "", body]
elif EVENT in ("pull_request", "pull_request_target"):
    pr = data.get("pull_request", {})
    num = pr.get("number") or data.get("number")
    meta = subprocess.run(["gh","pr","view",str(num),"--json","title,body,author,baseRefName,headRefName,files,commits"],capture_output=True,text=True).stdout
    diff = subprocess.run(["gh","pr","diff",str(num)],capture_output=True,text=True).stdout
    lines += [f"# Pull Request #{num}", meta, "", "```diff", diff[:60000], "```"]
else:
    lines.append("没有可用的申请内容")
out.write_text("\n".join(lines), encoding="utf-8")
print(out.read_text(encoding="utf-8")[:500])
