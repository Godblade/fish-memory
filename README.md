# Fish Memory 🐟

> *FTS5 跨会话记忆系统 — 为 AI Agent 提供持久化记忆、全文检索、递归摘要能力。*

为 AI Agent（WorkBuddy / CodeBuddy / Claude Code 等）设计的**零依赖跨会话记忆方案**。核心能力：

- 🧠 **归档** — 每次会话结束，自动归档为 JSONL + FTS5 索引
- 🔍 **检索** — 每次会话开始，自动搜索相关历史注入上下文
- 📊 **摘要** — 每周自动聚合生成递归摘要（L5 层）
- 🌏 **中文友好** — 内置 CJK 分词兼容，中文搜索开箱即用
- 🚫 **零外部依赖** — Python 3.7+ 自带 SQLite 即可，无需 pip install

## 快速开始

```bash
# 1. 复制脚本
cp -r scripts ~/.workbuddy/
mkdir -p ~/.workbuddy/memory/archive

# 2. 初始化（自动创建 FTS5 索引）
python3 ~/.workbuddy/scripts/archive_session.py search "就绪验证"

# 3. 归档一条记录试试
python3 ~/.workbuddy/scripts/session_end.py end '{
  "project": "test", "summary": "hello fish-memory",
  "mood": "兴奋"
}'

# 4. 搜一下
python3 ~/.workbuddy/scripts/archive_session.py search "fish-memory"
```

## 架构

```
L0: 元规则 ─────────── SOUL.md
L1: 索引 ───────────── MEMORY.md
L2: 全局事实 ───────── IDENTITY.md + USER.md
L3: 技能 ──────────── SKILL.md
L3.5: 实体网格 ─────── entities 字段
L4: 会话归档 ───────── SQLite FTS5 + JSONL   ← 核心
L5: 递归摘要 ───────── 周度/月度聚合
```

## 脚本说明

| 脚本 | 功能 | 使用方法 |
|------|------|---------|
| `scripts/archive_session.py` | 核心引擎 | 被其他脚本调用 |
| `scripts/session_end.py` | 会话结束归档 | `session_end.py end <json>` |
| `scripts/session_start.py` | 会话启动检索 | `session_start.py --message "..."` |
| `scripts/summarize_week.py` | 周度摘要 | `summarize_week.py` |

## 设计原则

- **大处着眼，小处着手** — FTS5 起步，逐步演进
- **实事求是** — 零外部依赖，能跑就行
- **安全第一** — 所有数据存本地，不外传
- **开放协作** — PR/Issue 欢迎

## 技术栈

- **语言**: Python 3.7+
- **存储**: SQLite FTS5 + JSONL
- **全文检索**: FTS5 unicode61（内置 CJK 兼容）
- **依赖**: 零！macOS/Linux/Windows 均可用

## 许可证

MIT
