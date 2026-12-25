# AI Code Diet Kit — 用 3 条最小硬约束治好 AI「过度防御屎山」与「改 A 坏 B」

> B 站第 2 期实战演示配套开源仓库：《AI写代码只会越写越多？实战倒删70%屎山，治好改A坏B》  
> 零第三方重依赖，直接兼容 **Antigravity / Trae / Cursor / DeepSeek Harness (DSH) / OpenCode / Codex** 及任意 Git 项目。

## 你能从这个仓库直接复现与抄走什么？

1. **真实 Before vs After 分支对照**：
   - `before-bloated` 分支：AI 迭代 3 轮后写出的 **397 行过度防御屎山**（含 16 处静默 `except` 吞异常、8 处未经请求的 `legacy/compat/fallback` 兼容兜底与无用 SHA256 哈希，且隐藏“改优惠券 A 把部分退款 B 算崩”的真实回归 Bug）；
   - `main` 分支：挂上 3 条最小硬约束并执行「减法重构」后的 **118 行清爽版本**（真实 `git diff --stat`: **`+63 / -342`**，净减 279 行、**倒删 70.3% 代码**，8 项黑盒契约测试全部 `OK`，AST 门禁 `0 violations`）。
2. **可直接抄进自己项目的 3 条最小硬约束**：
   - `tests/test_contract.py` — **约束 1：极简黑盒契约测试**（不 Mock 内部实现，只锁核心不变量，专抓“改 A 坏 B”与静默吞错）；
   - `guardrails/check_ai_bloat.py` + `.githooks/pre-commit` — **约束 2：零依赖 Python AST 防膨胀门禁**（物理拦截宽泛静默 `except`、未经授权的 `legacy/compat/fallback` 兼容兜底、单文件膨胀超限）；
   - `guardrails/SUBTRACT_REFACTOR_PROMPT.md` — **约束 3：「减法重构」两步法 Prompt**（先出可删清单让人 30 秒打勾，再锁死门禁执行净删）。

## 10 秒本地复现命令

```bash
# 1. 切到屎山现场，亲眼看门禁抓出 25 处违规 + 契约测试抓出 3 个 FAIL（含改 A 坏 B）
git checkout before-bloated
python guardrails/check_ai_bloat.py src/order_settlement.py
python -m unittest discover -s tests -p "test_*.py" -v

# 2. 切回瘦身定稿，看 0 违规 + 8/8 PASS + 真实净删 Diff
git checkout main
python guardrails/check_ai_bloat.py src/order_settlement.py
python -m unittest discover -s tests -p "test_*.py" -v
git diff --stat before-bloated..main -- src/order_settlement.py

# 3. 把最小硬门禁挂载到你自己的 Git 仓库（一次配置永久拦截）
git config core.hooksPath .githooks
```

## 裁剪开关（什么时候别用？）
- **别用**：一次性 50 行本地小脚本、临时验证 Demo——直接爽快写完就扔，别搞仪式感；
- **必用**：项目开始超过 200 行且需要持续迭代、动真钱/真业务数据、或者你已经开始觉得“每次让 AI 修一个 Bug 都会崩另一个地方”。
