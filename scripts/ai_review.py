#!/usr/bin/env python3
"""AI auto-review for Yuanfang market submissions.
Inputs: REVIEW_CONTEXT_FILE (submission text/diff), REVIEW_REPORT_PATH (deterministic report).
Uses OpenAI-compatible chat completions if AI_REVIEW_API_KEY is configured; otherwise fails closed to needs_changes
unless ALLOW_RULE_ONLY_APPROVAL=1.
"""
import json, os, pathlib, sys, urllib.request

MARKET = os.environ.get("MARKET_KIND", "plugin")
api_key = os.environ.get("AI_REVIEW_API_KEY", "").strip()
base = os.environ.get("AI_REVIEW_BASE_URL", "https://api.openai.com/v1").rstrip("/")
model = os.environ.get("AI_REVIEW_MODEL", "deepseek-chat").strip()
ctx_file = os.environ.get("REVIEW_CONTEXT_FILE", "review_context.md")
det_file = os.environ.get("REVIEW_REPORT_PATH", "review_report.md")
out_file = os.environ.get("AI_REVIEW_RESULT", "ai_review.json")
context = pathlib.Path(ctx_file).read_text(encoding="utf-8", errors="ignore") if pathlib.Path(ctx_file).exists() else ""
det = pathlib.Path(det_file).read_text(encoding="utf-8", errors="ignore") if pathlib.Path(det_file).exists() else ""

def fallback(reason):
    res = {"decision": "needs_changes", "score": 0, "summary": reason,
           "risks": ["AI 审核未执行或无法解析结果"], "required_changes": ["请维护者人工复核或配置 AI_REVIEW_API_KEY"]}
    pathlib.Path(out_file).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0

if not api_key:
    if os.environ.get("ALLOW_RULE_ONLY_APPROVAL", "0") == "1" and "❌" not in det:
        res = {"decision": "approve_needs_human_merge", "score": 60, "summary": "仅确定性预检通过（未配置 AI 审核密钥）", "risks": ["未执行 AI 语义审核"], "required_changes": []}
        pathlib.Path(out_file).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(res, ensure_ascii=False, indent=2)); return 0
    return fallback("未配置 AI_REVIEW_API_KEY，拒绝自动通过")
prompt = f"""你是元芳{MARKET}市场的自动审核员。请严格审查下面的提交材料，关注：
1) 权限是否最小必要（禁止无理由申请 fs.*/process.exec/network.hosts/secrets/hooks）；
2) 脚本是否含注入、绕过沙箱、读取凭据、外发数据、恶意网络/命令执行；
3) 清单是否与市场类型一致、id/version/权限/名称合法，应用是否有真实可用的视图/功能，插件是否有真实工具逻辑而非纯占位；
4) 是否有误导性描述、侵权/恶意内容、隐藏 URL 或数据收集。
只输出 JSON（不要 markdown 围栏）：{{"decision":"approve|reject|needs_changes","score":0-100,"summary":"...","risks":["..."],"required_changes":["..."]}}
决策规则：存在高安全风险或明显恶意/虚假功能 → reject；需要修改后方可收录 → needs_changes；安全且可用 → approve。

=== 确定性预检 ===
{det}

=== 提交材料 ===
{context[:60000]}
"""
body = json.dumps({"model": model, "temperature": 0, "messages": [
    {"role": "system", "content": "你是严格的软件供应链与插件安全审核员，只输出合法 JSON。"},
    {"role": "user", "content": prompt},
]}).encode("utf-8")
req = urllib.request.Request(base + "/chat/completions", data=body, method="POST", headers={"Content-Type": "application/json", "Authorization": "Bearer " + api_key})
try:
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
    text = data["choices"][0]["message"]["content"]
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"): text = text[4:]
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start: text = text[start:end+1]
    res = json.loads(text)
    if res.get("decision") not in ("approve", "reject", "needs_changes"):
        raise ValueError("invalid decision")
except Exception as e:
    return fallback(f"AI 审核调用/解析失败：{e}")
pathlib.Path(out_file).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=2))
