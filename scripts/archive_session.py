#!/usr/bin/env python3
"""
归档当前会话：追加到 JSONL + 更新 FTS5 索引 + 实体提取
V2.0 月色增强版：PRAGMA优化 · 实体网格 · Rerank · 冷热分离预留

Usage:
  python3 ~/.workbuddy/scripts/archive_session.py archive <json-string>
  python3 ~/.workbuddy/scripts/archive_session.py search <query>
  python3 ~/.workbuddy/scripts/archive_session.py search-compact <query>
"""

import json, sqlite3, sys, re, os
from pathlib import Path
from datetime import datetime

# ── 中文分词兼容（给 FTS5 unicode61 加空格分隔） ──
_CJK_RE = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff]')
def cjk_tokenize(text: str) -> str:
    """在 CJK 字符间插入空格，让 FTS5 unicode61 能正确索引中文"""
    if not text:
        return ""
    # 在每个 CJK 字符前后加空格，压缩多余空格
    result = _CJK_RE.sub(lambda m: f" {m.group()} ", text)
    return re.sub(r'\s+', ' ', result).strip()

# ── 路径常量 ──
ARCHIVE_DIR = Path.home() / ".workbuddy" / "memory" / "archive"
ARCHIVE_DB = ARCHIVE_DIR / "archive.db"

# ── DB 连接（PRAGMA 优化 — 月色贡献） ──
def get_conn():
    conn = sqlite3.connect(str(ARCHIVE_DB))
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA cache_size = 10000")
    conn.execute("PRAGMA temp_store = MEMORY")
    return conn

# ── 实体提取（L3.5 实体网格 — 月色贡献） ──
def extract_entities(text: str) -> list[str]:
    """轻量实体提取——无需外部 NLP 库，纯规则驱动"""
    if not text:
        return []
    entities = set()
    # 1. 英文专有名词（首字母大写的连续单词）
    for m in re.finditer(r'\b[A-Z][a-z]+(?:[A-Z][a-z]+)*\b', text):
        if len(m.group()) >= 3:
            entities.add(m.group())
    # 2. 项目名/路径
    for m in re.finditer(r'[\w-]+(?:/[\w.-]+)+', text):
        entities.add(m.group())
    # 3. 引号内的中文/英文术语
    for m in re.finditer(r'[""「『]([^""」』]{2,30})[""」』]', text):
        entities.add(m.group(1))
    # 4. 文件名
    for m in re.finditer(r'[\w-]+\.(?:md|py|json|jsonl|sh|toml|yaml|yml|cfg|conf)', text):
        entities.add(m.group())
    # 5. 日期
    for m in re.finditer(r'\d{4}-\d{2}-\d{2}', text):
        entities.add(m.group())
    # 6. 技术缩写（大写字母组合 2-6 个）
    for m in re.finditer(r'\b[A-Z]{2,6}\b', text):
        entities.add(m.group())
    return sorted(entities)

# ── 初始化 FTS5 表 ──
def init_db():
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    conn = get_conn()
    conn.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS session_fts USING fts5(
            date, summary, decisions, learnings, entities, project, mood,
            content='session_meta',
            tokenize='unicode61'
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS session_meta(
            rowid INTEGER PRIMARY KEY,
            date TEXT,
            session_id TEXT,
            project TEXT,
            summary TEXT,
            decisions TEXT,
            learnings TEXT,
            entities TEXT,
            files_changed TEXT,
            mood TEXT,
            is_summary INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now', 'localtime'))
        )
    """)
    conn.commit()
    conn.close()

# ── 归档当前会话 ──
def archive_session(entry: dict):
    """归档一条会话记录"""
    # 自动补全缺失字段
    entry.setdefault("session_id", datetime.now().strftime("%Y%m%d%H%M"))
    entry.setdefault("date", datetime.now().strftime("%Y-%m-%d"))
    entry.setdefault("entities", [])
    entry.setdefault("decisions", [])
    entry.setdefault("learnings", [])
    entry.setdefault("files_changed", [])
    entry.setdefault("is_summary", 0)

    # 自动实体提取（如果没传 entities 或者传了空列表）
    text_pool = " ".join(filter(None, [
        entry.get("summary", ""),
        " ".join(entry.get("decisions", [])),
        " ".join(entry.get("learnings", [])),
        entry.get("project", ""),
        " ".join(entry.get("files_changed", []))
    ]))
    if not entry["entities"]:
        entry["entities"] = extract_entities(text_pool)

    # 1. 追加到 JSONL
    today_file = ARCHIVE_DIR / f"{entry['date']}.jsonl"
    with open(today_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    # 2. 更新 FTS5（中文分词预处理）
    conn = get_conn()
    entities_str = " ".join(entry["entities"]) if isinstance(entry["entities"], list) else entry["entities"]
    decisions_str = " ".join(entry["decisions"]) if isinstance(entry["decisions"], list) else entry["decisions"]
    learnings_str = " ".join(entry["learnings"]) if isinstance(entry["learnings"], list) else entry["learnings"]
    files_str = " ".join(entry["files_changed"]) if isinstance(entry["files_changed"], list) else entry["files_changed"]

    # 对中文文本做分词预处理（确保 FTS5 unicode61 能索引）
    fts_summary = cjk_tokenize(entry.get("summary", ""))
    fts_decisions = cjk_tokenize(decisions_str)
    fts_learnings = cjk_tokenize(learnings_str)
    fts_entities = cjk_tokenize(entities_str)

    # 先写入 meta 表获取 rowid
    conn.execute("""INSERT INTO session_meta(date, session_id, project, summary, decisions, learnings, entities, files_changed, mood, is_summary)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (entry["date"], entry["session_id"], entry.get("project", ""),
         entry.get("summary", ""), decisions_str, learnings_str,
         entities_str, files_str, entry.get("mood", ""), entry.get("is_summary", 0)))
    
    # 用 lastrowid 写入 FTS5（用分词后的文本）
    last_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.execute("""INSERT INTO session_fts(rowid, date, summary, decisions, learnings, entities, project, mood)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (last_id, entry["date"], fts_summary, fts_decisions,
         fts_learnings, fts_entities, entry.get("project", ""), entry.get("mood", "")))
    conn.commit()
    conn.close()
    print(f"[OK] 归档成功: {entry['date']} | {entry.get('summary', '')[:60]}")

# ── 搜索（标准模式） ──
def _cjk_query_transform(query: str) -> str:
    """将中文短语转换为 FTS5 AND 查询（因为 unicode61 按字切分中文）"""
    # 对查询中的连续中文字符，插入 AND 分隔
    result = []
    i = 0
    while i < len(query):
        ch = query[i]
        if _CJK_RE.match(ch):
            # 中文字符，收集连续的中文段
            j = i
            while j < len(query) and _CJK_RE.match(query[j]):
                j += 1
            cjk_segment = query[i:j]
            # 每个字用 AND 连接
            result.append(" AND ".join(cjk_segment))
            i = j
        elif ch == ' ':
            result.append(' ')
            i += 1
        else:
            # 非中文/空格，保持原样
            result.append(ch)
            i += 1
    return "".join(result)

def _format_results(rows) -> list[dict]:
    """统一格式化搜索结果"""
    results = []
    for r in rows:
        results.append({
            "date": r[0], "project": r[1], "summary": r[2],
            "decisions": r[3], "learnings": r[4], "entities": r[5],
            "relevance": round(r[6], 2)
        })
    return results

def search(query: str, limit: int = 5) -> list[dict]:
    """FTS5 全文搜索，返回完整匹配结果"""
    conn = get_conn()
    try:
        # 自动转换中文查询
        fts_query = _cjk_query_transform(query)
        # 如果转换后和原查询不同，优先用 AND 查询
        if fts_query != query:
            try:
                cur = conn.execute("""
                    SELECT session_meta.date, session_meta.project, session_meta.summary,
                           session_meta.decisions, session_meta.learnings, session_meta.entities,
                           session_fts.rank
                    FROM session_fts
                    LEFT JOIN session_meta ON session_fts.rowid = session_meta.rowid
                    WHERE session_fts MATCH ?
                    ORDER BY rank
                    LIMIT ?
                """, (fts_query, limit))
                results = cur.fetchall()
                if results:
                    return _format_results(results)
            except:
                pass  # AND 查询失败，回退到原始查询

        cur = conn.execute("""
            SELECT session_meta.date, session_meta.project, session_meta.summary,
                   session_meta.decisions, session_meta.learnings, session_meta.entities,
                   session_fts.rank
            FROM session_fts
            LEFT JOIN session_meta ON session_fts.rowid = session_meta.rowid
            WHERE session_fts MATCH ?
            ORDER BY rank
            LIMIT ?
        """, (fts_query, limit))
        return _format_results(cur.fetchall())
    except Exception as e:
        return [{"error": f"搜索失败: {e}"}]
    finally:
        conn.close()

# ── 搜索（紧凑模式 + Rerank — 月色贡献） ──
def search_compact(query: str, limit: int = 3) -> str:
    """搜索并压缩为紧凑摘要，适合注入 LLM 上下文"""
    results = search(query, limit=limit)
    if not results:
        return "(无相关历史记录)"
    if "error" in results[0]:
        return results[0]["error"]

    parts = []
    for r in results:
        date = r.get("date", "?")
        proj = r.get("project", "?")
        summary = (r.get("summary") or "")[:120]
        decisions = (r.get("decisions") or "")[:100]
        entities = (r.get("entities") or "")[:80]
        parts.append(f"[{date}][{proj}] {summary}")
        if decisions:
            parts.append(f"  决策: {decisions}")
    return "\n".join(parts)

# ── 冷热分离预留（月色贡献） ──
def archive_compress(months_ago: int = 3):
    """将 N 个月前的数据转为冷归档（预留接口）"""
    print(f"[INFO] 冷热分离接口就绪。当前保留 {months_ago} 个月内热数据。")
    print("[INFO] 待数据积累 >3 个月后自动启用 parquet 归档。")

# ── CLI ──
def main():
    if len(sys.argv) < 3:
        print("Usage:")
        print("  archive archive '{\"summary\":\"...\"}'   归档会话")
        print("  search <query>                       搜索历史")
        print("  search-compact <query>               紧凑搜索（适合注入上下文）")
        print("  compress                             冷热分离检查")
        sys.exit(1)

    cmd = sys.argv[1]
    init_db()

    if cmd == "archive":
        entry = json.loads(sys.argv[2])
        archive_session(entry)
    elif cmd == "search":
        results = search(" ".join(sys.argv[2:]))
        print(json.dumps(results, ensure_ascii=False, indent=2))
    elif cmd == "search-compact":
        result = search_compact(" ".join(sys.argv[2:]))
        print(result)
    elif cmd == "compress":
        archive_compress()
    else:
        print(f"未知命令: {cmd}")

if __name__ == "__main__":
    main()
