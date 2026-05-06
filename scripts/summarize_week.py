#!/usr/bin/env python3
"""
周度递归摘要 — L5 层，月色贡献的递归摘要机制。
每周自动读取过去 7 天的 JSONL，聚合生成"本周核心进展"。

Usage:
  python3 ~/.workbuddy/scripts/summarize_week.py             # 本周
  python3 ~/.workbuddy/scripts/summarize_week.py --date 2026-05-06  # 指定日期所在周
  python3 ~/.workbuddy/scripts/summarize_week.py --list      # 列出已有周摘要
"""

import json, sys, os, subprocess
from pathlib import Path
from datetime import datetime, timedelta, date
from collections import Counter

ARCHIVE_DIR = Path.home() / ".workbuddy" / "memory" / "archive"
ARCHIVE_SCRIPT = os.path.expanduser("~/.workbuddy/scripts/archive_session.py")

def get_week_range(d: date) -> tuple[date, date]:
    """返回 d 所在周的周一和周日"""
    monday = d - timedelta(days=d.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday

def load_week_entries(monday: date, sunday: date) -> list[dict]:
    """加载一周内的所有归档记录"""
    entries = []
    for f in sorted(ARCHIVE_DIR.glob("*.jsonl")):
        file_date_str = f.stem  # YYYY-MM-DD
        try:
            file_date = datetime.strptime(file_date_str, "%Y-%m-%d").date()
        except:
            continue
        if monday <= file_date <= sunday:
            with open(f, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        try:
                            entries.append(json.loads(line))
                        except:
                            pass
    return entries

def aggregate_entries(entries: list[dict]) -> dict:
    """聚合一周的条目为一条周摘要"""
    if not entries:
        return None
    
    # 聚合摘要
    summaries = [e.get("summary", "") for e in entries if e.get("summary")]
    # 去重合并决策
    all_decisions = []
    seen_decisions = set()
    for e in entries:
        for d in e.get("decisions", []):
            if d not in seen_decisions:
                all_decisions.append(d)
                seen_decisions.add(d)
    
    # 聚合学习
    all_learnings = []
    seen_learnings = set()
    for e in entries:
        for l in e.get("learnings", []):
            if l not in seen_learnings:
                all_learnings.append(l)
                seen_learnings.add(l)
    
    # 聚合实体（取高频 Top 30）
    all_entities = []
    for e in entries:
        all_entities.extend(e.get("entities", []))
    entity_counts = Counter(all_entities)
    top_entities = [e for e, c in entity_counts.most_common(30)]
    
    # 聚合文件变更
    all_files = []
    seen_files = set()
    for e in entries:
        for f in e.get("files_changed", []):
            if f not in seen_files:
                all_files.append(f)
                seen_files.add(f)
    
    # 项目列表
    projects = list(set(e.get("project", "unknown") for e in entries))
    
    # 情绪取高频
    moods = [e.get("mood", "") for e in entries if e.get("mood")]
    top_mood = Counter(moods).most_common(1)[0][0] if moods else ""
    
    # 生成汇总摘要
    total_entries = len(entries)
    total_decisions = len(all_decisions)
    total_learnings = len(all_learnings)
    summary = f"本周共 {total_entries} 次会话，涉及 {len(projects)} 个项目，形成 {total_decisions} 条决策、{total_learnings} 条经验。"
    if summaries:
        summary += " 核心进展: " + " | ".join(s[:60] for s in summaries[:3])
    
    return {
        "summary": summary,
        "decisions": all_decisions,
        "learnings": all_learnings,
        "entities": top_entities,
        "files_changed": all_files,
        "project": ",".join(projects),
        "mood": top_mood or "日常",
        "is_summary": 1
    }

def archive_weekly(monday: date, sunday: date, agg: dict) -> bool:
    """将周摘要归档到 FTS5"""
    if not agg:
        return False
    
    week_label = f"{monday.isoformat()}_to_{sunday.isoformat()}"
    entry = {
        "date": sunday.isoformat(),
        "session_id": f"week_{week_label}",
        "project": agg["project"],
        "summary": agg["summary"],
        "decisions": agg["decisions"],
        "learnings": agg["learnings"],
        "entities": agg["entities"],
        "files_changed": agg["files_changed"],
        "mood": agg["mood"],
        "is_summary": 1
    }
    
    cmd = [sys.executable, ARCHIVE_SCRIPT, "archive", json.dumps(entry, ensure_ascii=False)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    print(result.stdout)
    return "OK" in result.stdout

def list_weekly_summaries():
    """列出已有的周摘要"""
    # 搜索 is_summary 标记的条目（周摘要的 project 字段包含逗号分隔的多个项目）
    cmd = [sys.executable, ARCHIVE_SCRIPT, "search", "本周共"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    try:
        data = json.loads(result.stdout)
        if data and isinstance(data, list):
            for r in data:
                print(f"[{r.get('date','?')}] {r.get('summary','')[:120]}")
        else:
            print("(暂无周摘要)")
    except:
        print(result.stdout)

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--list":
        list_weekly_summaries()
        return
    
    target_date = date.today()
    if len(sys.argv) > 2 and sys.argv[1] == "--date":
        target_date = datetime.strptime(sys.argv[2], "%Y-%m-%d").date()
    
    monday, sunday = get_week_range(target_date)
    print(f"📅 摘要周: {monday} ~ {sunday}")
    
    entries = load_week_entries(monday, sunday)
    print(f"📊 本周条目: {len(entries)} 条")
    
    if not entries:
        print("(本周无归档记录，无需生成摘要)")
        return
    
    agg = aggregate_entries(entries)
    if agg:
        print(f"📋 项目: {agg['project']}")
        print(f"📝 决策: {len(agg['decisions'])} 条")
        print(f"🧠 学习: {len(agg['learnings'])} 条")
        print(f"🏷️  实体: {len(agg['entities'])} 个")
        archive_weekly(monday, sunday, agg)

if __name__ == "__main__":
    main()
