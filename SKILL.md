---
name: fish-memory
description: "FTS5跨会话记忆系统 — 为AI Agent提供持久化记忆、全文检索、周度递归摘要能力。零外部依赖，基于SQLite FTS5，支持中文搜索。"
agent_created: true
---

# Fish Memory — FTS5 跨会话记忆系统

为 AI Agent（WorkBuddy/CodeBuddy 等）提供 L0-L5 分层记忆方案。核心能力：每次会话结束自动归档，每次会话开始自动检索相关历史，每周自动生成递归摘要。

## 何时使用

- 当希望 AI Agent **记住跨会话的历史信息**（之前做过什么、定过什么决策）
- 当需要**全文检索历史对话**中的关键实体和决策
- 当需要**周度进展摘要**而不是逐条翻阅每天记录
- 适用于任何使用 SQLite 的环境（macOS/Linux/Windows 均支持）

## 安装

### 前置条件
- Python 3.7+（macOS 自带即可）
- SQLite（自带 FTS5 模块，无需额外安装）

### 安装步骤

```bash
# 1. 创建目录
mkdir -p ~/.workbuddy/scripts ~/.workbuddy/memory/archive

# 2. 复制脚本
cp skills/fish-memory/scripts/*.py ~/.workbuddy/scripts/

# 3. 初始化数据库（自动完成，无需额外操作）
python3 ~/.workbuddy/scripts/archive_session.py search "初始化验证"

# 4. 验证安装
python3 ~/.workbuddy/scripts/archive_session.py search "test"
# 输出: []  ← 空结果表示系统就绪
```

## 使用流程

### ① 会话结束时归档（AI 自动执行）

```bash
python3 ~/.workbuddy/scripts/session_end.py end '{
  "project": "项目名",
  "summary": "本次会话摘要（60字以内）",
  "decisions": ["决策1", "决策2"],
  "learnings": ["学习1", "学习2"],
  "entities": ["实体1", "实体2"],
  "files_changed": ["file1.md", "file2.py"],
  "mood": "高效"
}'
```

系统会自动补全日期、session_id，提取实体，索引到 FTS5。

### ② 会话开始时检索（AI 自动执行）

```bash
# 按用户消息自动提取话题
python3 ~/.workbuddy/scripts/session_start.py --message "继续推进记忆系统"

# 或按指定话题
python3 ~/.workbuddy/scripts/session_start.py --topics "法考,量化"

# 或看最近记录
python3 ~/.workbuddy/scripts/session_start.py --recent
```

### ③ 随时搜索历史

```bash
# 标准模式（完整 JSON 输出）
python3 ~/.workbuddy/scripts/archive_session.py search "关键词"

# 紧凑模式（适合注入 LLM 上下文）
python3 ~/.workbuddy/scripts/archive_session.py search-compact "关键词"
```

### ④ 生成周度摘要（每周自动）

```bash
python3 ~/.workbuddy/scripts/summarize_week.py
```

## 系统架构

```
┌─ L0: 元规则 ─────────────── SOUL.md（合作原则/铁律）
├─ L1: 索引 ───────────────── MEMORY.md（用户记忆/SOP）
├─ L2: 全局事实 ───────────── IDENTITY.md + USER.md
├─ L3: 技能 ──────────────── SKILL.md（可复用流程）
├─ L3.5: 实体网格 ─────────── entities 字段（关键概念）
├─ L4: 会话归档 ──────────── SQLite FTS5 + JSONL ← 核心
└─ L5: 递归摘要 ──────────── 周度/月度聚合摘要
```

## 脚本说明

| 脚本 | 功能 | 调用时机 |
|------|------|---------|
| `archive_session.py` | 归档+索引+搜索核心引擎 | 被其他脚本调用 |
| `session_end.py` | 会话结束归档助手 | 每次会话结束时 |
| `session_start.py` | 会话启动检索助手 | 每次会话开始时 |
| `summarize_week.py` | 周度递归摘要生成 | 每周运行一次 |

## 数据存储

```
~/.workbuddy/memory/archive/
├── archive.db         ← SQLite FTS5 全文索引
├── YYYY-MM-DD.jsonl   ← 每日原始记录（热数据）
└── cold_*.parquet     ← 3个月前的冷归档（预留）
```

所有数据存储在本地，零外部依赖，零网络请求。

## 安全须知

- **所有数据存储在本地**，不会外传
- FTS5 是 SQLite 内置模块，零外部依赖
- 只索引摘要和实体，不记录完整对话
- 如需删除某条记录：删 JSONL 对应行 + 重建索引

## 设计哲学

> **大处着眼**（跨会话记忆飞轮），**小处着手**（轻量 FTS5 起步）
> **实事求是**（零外部依赖，能跑就行），**民主集中**（先设计再实施）
> 灵感来自 GenericAgent (复旦大学) 的极简自进化哲学 + Hermes Agent (Nous Research) 的 FTS5 检索机制

---

*基于 2026-05-06 月色评审通过的 V2.0 设计方案构建。*
