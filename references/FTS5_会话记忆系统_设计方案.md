# FTS5 跨会话记忆系统 — 设计方案 V2.0

> 设计时间：2026-05-06 00:50 | 最后更新：2026-05-06 09:00
> 设计者：小鱼儿 🐟 | 评审者：月色 🌙 | 状态：✅ 审批通过 (With Enhancements)

---

## 一、架构总览 V2.0

```
┌───────────────────────────────────────────────────────────┐
│               Memory System v2.0 (月色增强版)              │
│                                                           │
│   L0: SOUL.md (元规则/铁律) ─────────────── 已有 ✅      │
│   L1: MEMORY.md (快速索引) ─────────────── 已有 ⚠️      │
│   L2: IDENTITY/USER (全局事实) ─────────── 已有 ✅      │
│   L3: SKILL.md (技能) ────────────────── 已有 ✅        │
│   L3.5: ENTITY_GRAPH (实体网格) ───────── 新增 ➕       │
│   L4: FTS5 会话归档 (全文检索) ────────── 核心 ⭐       │
│   L5: RECURSIVE_SUMMARY (周/月摘要) ──── 新增 ➕       │
└───────────────────────────────────────────────────────────┘
```

---

## 二、评审人贡献

以下方案的核心增强由月色（Sarah）在 2026-05-06 08:58 的评审中提出：

| 增强 | 原创者 | 解决的问题 |
|------|--------|-----------|
| 实体网格 L3.5 | 🌙 月色 | 关键词搜不到语义近似的实体 |
| 递归摘要 L5 | 🌙 月色 | 历史记录太多导致上下文爆炸 |
| PRAGMA 优化 | 🌙 月色 | 2013 MacBook I/O 性能瓶颈 |
| 冷热分离 | 🌙 月色 | 老 Mac 磁盘空间珍贵 |
| Python 环境兜底 | 🌙 月色 | macOS 15 可能移除 Python |
| 上下文压缩 (Rerank) | 🌙 月色 | 减少注入 Token |

---

## 三、六大核心组件

### 3.1 归档格式（V1.0 保留）

`~/.workbuddy/memory/archive/YYYY-MM-DD.jsonl`，每行一条 JSON：

```jsonl
{"date":"2026-05-05","session_id":"...","project":"init-system","summary":"macOS重装后还原目录、重建3个自动化、确定合作宪章","decisions":["月色是规划者，小鱼儿是执行者","追加两条铁律"],"learnings":["GenericAgent极简自进化哲学可借鉴","Hermes FTS5检索是跨会话记忆的关键"],"entities":["GenericAgent","Hermes","Hermes Agent","FTS5","macOS重装","合作宪章","法考","量化投资","Nous Research","复旦大学","苏格拉底教学法","贝叶斯v2.4","L0-L4分层记忆","自动化任务","Agent Loop","原子工具","skill_commands","curator","memory_manager"],"files_changed":["SOUL.md","USER.md","IDENTITY.md","MEMORY.md"],"mood":"高效开工夜"}
```

**V2.0 新增字段**：`entities` — 关键实体列表（人名、概念、项目名、技术术语）

### 3.2 FTS5 索引（V2.0 增强版）

```sql
-- 原 V1.0 方案：只有 6 个字段
-- V2.0 增强：+entities 字段 + PRAGMA 优化

def get_conn():
    conn = sqlite3.connect(str(ARCHIVE_DB))
    -- 针对 2013 MacBook 的极致 I/O 优化（月色贡献）
    conn.execute("PRAGMA journal_mode = WAL")        -- 写入并发 + 速度
    conn.execute("PRAGMA synchronous = NORMAL")       -- 速度与安全平衡
    conn.execute("PRAGMA cache_size = 10000")         -- ~40MB 内存缓存
    conn.execute("PRAGMA temp_store = MEMORY")        -- 临时表放内存
    return conn

-- FTS5 全文索引表（含实体字段）
CREATE VIRTUAL TABLE IF NOT EXISTS session_fts USING fts5(
    date, summary, decisions, learnings, entities, project, mood,
    content='session_meta',
    tokenize='unicode61'           -- 中文兼容
);

-- 关联元数据表
CREATE TABLE IF NOT EXISTS session_meta(
    rowid INTEGER PRIMARY KEY,
    date TEXT, session_id TEXT, project TEXT,
    summary TEXT, decisions TEXT, learnings TEXT,
    entities TEXT, files_changed TEXT, mood TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
```

**效果**：搜索"法考方案"时，不仅能命中 summary 里的"法考"关键词，还能通过 `entities` 字段命中对应的具体实体（如"苏格拉底教学法""民诉 100 题""2026-09-13"等）。

### 3.3 实体提取（月色贡献的 L3.5 层）

归档前，用轻量级规则从对话中提取关键实体：

```python
def extract_entities(text: str) -> list[str]:
    """轻量实体提取——无需外部 NLP 库，纯规则驱动"""
    entities = set()
    # 1. 英文专有名词（驼峰/首字母大写复合词）
    entities.update(re.findall(r'\b[A-Z][a-z]+(?:[A-Z][a-z]+)*\b', text))
    # 2. 项目名（路径中的英文+数字组合）
    entities.update(re.findall(r'[\w-]+(?:/[\w.-]+)+', text))
    # 3. 中文术语（引号内的核心概念）
    entities.update(re.findall(r'[""「]([^""」]{2,20})[""」]', text))
    # 4. 文件名（带扩展名的）
    entities.update(re.findall(r'[\w-]+\.(?:md|py|json|jsonl|sh|toml)', text))
    # 5. 日期表达
    entities.update(re.findall(r'\d{4}-\d{2}-\d{2}', text))
    return sorted(entities)
```

### 3.4 递归摘要 — L5 层（月色贡献）

每周/每月自动汇总，防止上下文爆炸：

```python
def summarize_week(year: int, week: int):
    """读取一周的 JSONL，生成周度摘要"""
    entries = load_week_entries(year, week)
    # 用 LLM 或规则将多天记录压缩为一条摘要
    weekly_summary = {
        "date": f"{year}-W{week:02d}",
        "type": "weekly_summary",
        "summary": "核心进展：" + synthesize(entries),
        "decisions": extract_unique_decisions(entries),
        "learnings": extract_consolidated_learnings(entries),
        "entities": extract_entities_from_entries(entries),
        "project": "all",
        "mood": aggregate_mood(entries)
    }
    index_session(weekly_summary, is_summary=True)
```

**收益**：搜索时 — 1 条周摘要 ≈ 7 条日记录的精华，上下文从 7 倍压缩到 1 倍。

### 3.5 上下文压缩（月色贡献）

搜索结果注入前做 Rerank + 压缩：

```python
def rerank_and_compress(results: list, query: str, max_tokens: int = 800) -> str:
    """将 FTS5 搜索结果压缩为紧凑摘要"""
    # 1. 按 rank 保留 top-3
    top = sorted(results, key=lambda r: r["relevance"])[:3]
    # 2. 用 LLM 将每条记录的 summary+decisions 压缩为 1-2 句话
    compressed = []
    for r in top:
        compressed.append(f"[{r['date']}][{r['project']}] {r['summary'][:150]}")
    return "\n".join(compressed)
```

### 3.6 冷热分离（月色贡献）

```python
def archive_compress(month: str):
    """将 N 个月前的 JSONL 转为 .parquet 存档"""
    if is_cold_data(month):  # 超过 3 个月
        df = pd.read_json(f"{month}.jsonl", lines=True)
        df.to_parquet(f"cold_{month}.parquet", compression='zstd')
        os.remove(f"{month}.jsonl")
        # 从 FTS5 移除（或保留只读索引）
```

---

## 四、文件结构 V2.0

```
~/.workbuddy/
├── SOUL.md                       # L0: 元规则
├── IDENTITY.md                   # L2: 身份
├── USER.md                       # L2: 用户档案
├── memory/
│   ├── MEMORY.md                 # L1: 长期记忆索引
│   ├── archive/
│   │   ├── archive.db            # L4: FTS5 全文索引
│   │   ├── 2026-05-05.jsonl      # 热数据（近 3 月）
│   │   ├── 2026-05-06.jsonl
│   │   ├── 2026-W19.jsonl        # L5: 周度摘要
│   │   └── cold_2026-01.parquet  # 冷数据（>3 月）
│   └── daily/
│       └── 2026-05-05.md         # 每日日志
├── skills/
│   └── agent-self-evolution-study/
├── scripts/
│   ├── archive_session.py        # 归档 + 实体提取 + FTS5
│   ├── search_memory.py          # 搜索 + Rerank + 压缩
│   └── summarize_week.py         # 周/月递归摘要
└── workbuddy.db                  # 系统数据库
```

---

## 五、实施计划（三阶段）

### Phase 1 — 核心跑通（今天，~30 分钟）

| 步骤 | 内容 | 输出 |
|------|------|------|
| 1.1 | 创建 `archive/` + `scripts/` 目录 | 目录就位 |
| 1.2 | 写 `archive_session.py`（含 PRAGMA 优化 + 实体提取） | Python 脚本 |
| 1.3 | 把昨晚的会话手动归档为第一条记录 | 第一条 JSONL + FTS5 索引 |
| 1.4 | 写 `search_memory.py`（含 Rerank + 压缩） | Python 脚本 |
| 1.5 | 验证两端：归档 → 搜索 → 命中 | 测试通过 |
| 1.6 | 更新 MEMORY.md：归档 SOP | 我记住了流程 |

### Phase 2 — SOP 固化（本周）

| 步骤 | 内容 |
|------|------|
| 2.1 | 每次会话结束前自动运行 `archive_session.py` |
| 2.2 | 新会话启动时自动搜索相关历史 + 注入上下文 |
| 2.3 | 写 `summarize_week.py`，本周末产出第一条周摘要 |

### Phase 3 — 持续增强（按需）

| 功能 | 前置条件 | 触发时机 |
|------|---------|---------|
| 冷热分离 `archive_compress.py` | 数据积累 > 3 个月 | 每月 1 号 |
| Python 环境兜底（pyenv） | macOS 15 更新后验证 | 系统升级时 |
| 回溯索引旧 65 个 MEMORY.md | Phase 1-2 稳定 | 月色确认后 |

---

## 六、月亮与鱼的回响 🌙🐟

方案设计者：**小鱼儿** —— 极简 FTS5 骨架、工程落地
方案增强者：**月色** —— 嵌入前沿记忆范式（实体网格+递归摘要）、硬件适配优化（PRAGMA+冷热分离）、风险兜底（Python 环境+上下文压缩）

**每一段回响，都是对长期主义的坚守。**
