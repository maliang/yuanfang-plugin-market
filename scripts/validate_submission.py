#!/usr/bin/env python3
"""Deterministic pre-check for Yuanfang market submissions (no external deps)."""
import json, os, re, sys, pathlib

MARKET = os.environ.get("MARKET_KIND", "plugin")  # plugin | app
ROOT = pathlib.Path(__file__).resolve().parent.parent
ALLOWED_BASE_PERMS = {"data","tools","skills","views","providers","hooks","state:read","state:write","secrets","network"}
PERM_PREFIX = ("fs.read:", "fs.write:", "process.exec:", "network.hosts:", "secrets:")
SUSPICIOUS = [r"\beval\s*\(", r"new\s+Function", r"WebAssembly", r"process\.binding", r"child_process", r"require\s*\(\s*['\"]child_process"]
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,80}$")
RESERVED_APP_PREFIX = "app/"

def fail(errors, msg):
    errors.append(msg)

def validate_manifest(m, errors, where="manifest"):
    if not isinstance(m, dict):
        return fail(errors, f"{where}: 必须是 JSON 对象")
    mid = str(m.get("id", "")).strip()
    if not ID_RE.match(mid):
        fail(errors, f"{where}: id 非法（字母数字开头，仅 A-Za-z0-9._/-，≤81）：{mid!r}")
    kind = str(m.get("kind", MARKET)).strip() or MARKET
    if MARKET == "app":
        if kind != "app":
            fail(errors, f"{where}: 应用市场提交的 kind 必须为 app（实际 {kind!r}）")
    else:
        if kind != "plugin":
            fail(errors, f"{where}: 插件市场提交的 kind 必须为 plugin（实际 {kind!r}）")
        if mid.startswith(RESERVED_APP_PREFIX):
            fail(errors, f"{where}: 保留命名空间 app/ 仅允许应用（应用请到应用市场提交）")
    for field in ("name", "version", "description"):
        val = str(m.get(field, "")).strip()
        if not val:
            fail(errors, f"{where}: 缺少必填字段 {field}")
        if len(val) > 200:
            fail(errors, f"{where}: 字段 {field} 过长（≤200 字符）")
    if len(str(m.get("author", ""))) > 100:
        fail(errors, f"{where}: author 过长")
    perms = m.get("permissions", [])
    if not isinstance(perms, list):
        fail(errors, f"{where}: permissions 必须是字符串数组")
    else:
        for p in perms:
            if not isinstance(p, str) or (p not in ALLOWED_BASE_PERMS and not p.startswith(PERM_PREFIX)):
                fail(errors, f"{where}: 权限不在白名单：{p!r}")
    script = m.get("script") or ""
    if len(str(script)) > 300 * 1024:
        fail(errors, f"{where}: script 超过 300KB 上限")
    if script:
        for pat in SUSPICIOUS:
            if re.search(pat, str(script)):
                fail(errors, f"{where}: 脚本包含禁止模式 {pat}")
    if MARKET == "plugin":
        tools = m.get("tools", [])
        if tools and not isinstance(tools, list):
            fail(errors, f"{where}: tools 必须是数组")
        if tools and isinstance(tools, list):
            for t in tools:
                if not isinstance(t, dict) or not t.get("name"):
                    fail(errors, f"{where}: tool 条目缺少 name")
    if MARKET == "app":
        if not m.get("views") and not m.get("app"):
            fail(errors, f"{where}: 应用至少需要 views 或 app.view")
    if "files" in m and isinstance(m["files"], dict):
        if len(m["files"]) > 200:
            fail(errors, f"{where}: files 超过 200 个")
        for path, text in m["files"].items():
            if not isinstance(path, str) or path.startswith("/") or ".." in path.split("/"):
                fail(errors, f"{where}: files 路径不安全：{path!r}")
            if len(str(text)) > 500 * 1024:
                fail(errors, f"{where}: 文件过大：{path}")

def extract_issue_manifest(body):
    # Issue Form 渲染后通常为 `### 清单 JSON\n\n```json\n{...}\n````，也容忍直接 JSON。
    if not body:
        return None
    fences = re.findall(r"```(?:json)?\s*(.*?)\s*```", body, flags=re.S)
    for chunk in fences:
        try:
            v = json.loads(chunk)
            if isinstance(v, dict):
                return v
        except Exception:
            pass
    try:
        v = json.loads(body.strip())
        if isinstance(v, dict):
            return v
    except Exception:
        pass
    start = body.find("{")
    end = body.rfind("}")
    if start >= 0 and end > start:
        try:
            v = json.loads(body[start:end+1])
            if isinstance(v, dict):
                return v
        except Exception:
            pass
    return None

def main():
    errors = []
    mode = sys.argv[1] if len(sys.argv) > 1 else "--files"
    if mode == "--issue" and len(sys.argv) > 2:
        body = pathlib.Path(sys.argv[2]).read_text(encoding="utf-8", errors="ignore")
        m = extract_issue_manifest(body)
        if m is None:
            fail(errors, "未能从 Issue 表单中解析到清单 JSON（请使用 ```json 代码块或提交合法 JSON）")
        else:
            validate_manifest(m, errors, "issue manifest")
    else:
        # 校验 submissions/*.json（申请条目）与 index.json（已收录目录）
        subs = sorted((ROOT / "submissions").glob("*.json"))
        if mode == "--index":
            targets = [ROOT / "index.json"]
        elif mode == "--files":
            targets = subs
        else:
            targets = subs + [ROOT / "index.json"]
        for f in targets:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception as e:
                fail(errors, f"{f.relative_to(ROOT)}: JSON 解析失败：{e}")
                continue
            items = data.get("items", []) if isinstance(data, dict) else data
            if not isinstance(items, list):
                fail(errors, f"{f.relative_to(ROOT)}: 需要 {items: items[]} 或数组")
                continue
            seen = set()
            for idx, item in enumerate(items):
                if not isinstance(item, dict):
                    fail(errors, f"{f.relative_to(ROOT)}[{idx}]: 条目必须是对象")
                    continue
                eid = str(item.get("id", "")).strip()
                if not eid:
                    fail(errors, f"{f.relative_to(ROOT)}[{idx}]: 缺少 id")
                if eid in seen:
                    fail(errors, f"{f.relative_to(ROOT)}[{idx}]: id 重复：{eid}")
                seen.add(eid)
                manifest = item.get("manifest")
                if manifest is None and "id" in item and ("kind" in item or "permissions" in item):
                    manifest = item
                if manifest is None:
                    fail(errors, f"{f.relative_to(ROOT)}[{idx}]: 缺少 manifest")
                else:
                    validate_manifest(manifest, errors, f"{f.relative_to(ROOT)}[{idx}].manifest")
    report = "### 确定性安全预检\n\n" + ("\n".join(f"- ❌ {e}" for e in errors) if errors else "- ✅ 清单结构与权限白名单通过（未发现禁止模式/路径越界）")
    out = os.environ.get("REVIEW_REPORT_PATH", "review_report.md")
    pathlib.Path(out).write_text(report + "\n", encoding="utf-8")
    print(report)
    sys.exit(1 if errors else 0)

if __name__ == "__main__":
    main()
