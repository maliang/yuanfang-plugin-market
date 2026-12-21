#!/usr/bin/env python3
"""Post deterministic + AI review result, apply labels, optionally auto-merge approved PRs."""
import json, os, pathlib, subprocess

EVENT = os.environ.get("GITHUB_EVENT_NAME", "")
report = pathlib.Path("review_report.md").read_text(encoding="utf-8", errors="ignore") if pathlib.Path("review_report.md").exists() else "- 无确定性报告"
try:
    ai = json.loads(pathlib.Path("ai_review.json").read_text(encoding="utf-8"))
except Exception:
    ai = {"decision":"needs_changes","score":0,"summary":"AI 审核结果缺失","risks":[],"required_changes":["请重新触发审核"]}
decision = str(ai.get("decision", "needs_changes"))
if "❌" in report and decision == "approve":
    decision = "needs_changes"
    ai.setdefault("required_changes", []).append("确定性安全预检未通过，不能自动通过")
label = {"approve":"ai-approved","reject":"ai-rejected","needs_changes":"needs-changes"}.get(decision, "needs-changes")
body = [f"## 元芳市场 AI 自动审核结果：`{decision}`", "", f"**评分**：{ai.get('score', 0)}", "", f"**摘要**：{ai.get('summary','')}", "", "### 确定性安全预检", report, "", "### AI 风险与修改要求"]
for r in ai.get("risks") or []:
    body.append(f"- 风险：{r}")
for r in ai.get("required_changes") or []:
    body.append(f"- 需修改：{r}")
if decision == "approve":
    body.append("\n审核通过：维护者可直接合并（如已配置自动合并策略）。")
body.append("\n---\n由元芳市场自动审核工作流生成；所有自动通过仍可由维护者撤销。")
text = "\n".join(body)
pathlib.Path("review_comment.md").write_text(text, encoding="utf-8")
def run(args, check=False):
    return subprocess.run(args, capture_output=True, text=True, check=check)
for lbl, color in [("ai-approved","0e8a16"),("ai-rejected","b60205"),("needs-changes","d93f0b"),("submission","1d76db")]:
    run(["gh","label","create",lbl,"--color",color,"--force"])
if EVENT == "issues":
    num = str(json.loads(pathlib.Path(os.environ["GITHUB_EVENT_PATH"]).read_text()).get("issue",{}).get("number"))
    r=run(["gh","issue","comment",num,"--body-file","review_comment.md"]); print(r.stdout, r.stderr)
    r=run(["gh","issue","edit",num,"--add-label",label,"--remove-label","ai-approved","--remove-label","ai-rejected","--remove-label","needs-changes"]); print(r.stdout, r.stderr)
    if decision == "approve":
        # 评论需审批清单；维护者可把 issue 转为 catalog PR（人工最终合入）
        pass
elif EVENT in ("pull_request","pull_request_target"):
    num = str(json.loads(pathlib.Path(os.environ["GITHUB_EVENT_PATH"]).read_text()).get("pull_request",{}).get("number"))
    r=run(["gh","pr","comment",num,"--body-file","review_comment.md"]); print(r.stdout, r.stderr)
    r=run(["gh","pr","edit",num,"--add-label",label,"--remove-label","ai-approved","--remove-label","ai-rejected","--remove-label","needs-changes"]); print(r.stdout, r.stderr)
    if decision == "approve" and "❌" not in report:
        r=run(["gh","pr","merge",num,"--squash","--auto"]); print("auto-merge:", r.stdout, r.stderr)
