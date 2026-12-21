# 元芳插件市场（yuanfang-plugin-market）

> 元芳插件/应用的统一申请入口：通过 GitHub Issue 表单或 Pull Request 提交，GitHub Actions 运行**确定性安全预检** + **AI 自动审核**，并自动评论与打标签（`ai-approved` / `needs-changes` / `ai-rejected`）。维护者保留最终否决权。

## 如何申请

1. **推荐：GitHub Issue 表单** → 新建 Issue → 选择「元芳插件市场收录申请」→ 填写名称/作者/清单 JSON/说明 → 提交后 AI 自动审核并评论。
2. **Pull Request** → 新增 `submissions/<id>.json`（结构见 `submissions/README.md`），提交 PR；AI 自动审核，`approve` 且预检通过时自动尝试 squash merge。
3. 审核规则：
   - 权限遵循最小必要；`fs.*`/`process.exec`/`network.hosts`/`secrets`/`hooks` 必须写清用途；
   - 禁止 `eval`/`Function`/`child_process`/WebAssembly/读取凭据/外发隐私等；
   - 必须是真实可用功能，**纯占位/模板/假输出**会被拒绝；
   - 应用必须有真实视图/交互（声明式或沙箱页面）；插件必须有真实工具逻辑（脚本/模板参数）。
4. AI 审核依赖仓库 Secrets/Variables（未配置时默认 `needs_changes`，不会自动通过）：
   - `AI_REVIEW_API_KEY`（Secret，OpenAI 兼容 API Key）
   - `AI_REVIEW_BASE_URL`（Variable，默认 `https://api.openai.com/v1`）
   - `AI_REVIEW_MODEL`（Variable，默认 `deepseek-chat`）

## 目录结构

- `index.json`：已收录条目（元数据 + 完整 `manifest`）；Yuanfang 可同步此索引。
- `submissions/`：PR 申请条目。
- `.github/ISSUE_TEMPLATE/submission.yml`：Issue 申请表单。
- `.github/workflows/ai-review.yml`：确定性预检 + AI 审核 + 评论/标签/自动合并。
- `scripts/`：`validate_submission.py`、`prepare_context.py`、`ai_review.py`、`post_review.py`。

## 提交清单示例

```json
{
  "id": "demo.echo",
  "name": "示例插件",
  "version": "0.1.0",
  "kind": "plugin",
  "description": "真实功能说明",
  "author": "your-id",
  "permissions": [
    "tools"
  ],
  "script": "ctx.registerTool({name:'demo.echo',description:'回声',parameters:[{name:'text',type:'string'}],execute(args){return {ok:true,output:String(args.text||'')};}});"
}
```
