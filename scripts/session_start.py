#!/usr/bin/env python3
"""
会话启动检索助手 — 根据用户的首条消息或话题，搜索相关历史记录并生成上下文摘要。

用法（小鱼儿专用，由 AI 在新会话开始时调用）：
  python3 ~/.workbuddy/scripts/session_start.py --topics "法考,量化,FTS5"
  python3 ~/.workbuddy/scripts/session_start.py --message "继续推进记忆系统Phase2"
  python3 ~/.workbuddy/scripts/session_start.py --recent       # 最近3条记录
"""

import json, sys, os, subprocess, argparse
from pathlib import Path
from datetime import datetime, timedelta

SCRIPT_DIR = os.path.expanduser("~/.workbuddy/scripts")
ARCHIVE_SCRIPT = os.path.join(SCRIPT_DIR, "archive_session.py")

# ── 提取话题关键词 ──
# 常见话题到搜索词的映射
TOPIC_KEYWORDS = {
    "法考": ["法考", "法律", "民法", "刑法", "刑诉", "民诉", "商法", "行政法", "法理学", "国际法", "苏格拉底"],
    "量化": ["量化", "fish-stock", "股票", "A股", "贝叶斯", "ETF", "资金流向", "RSI", "MACD", "ATR"],
    "FTS5": ["FTS5", "记忆", "归档", "archive", "会话检索", "Phase"],
    "自进化": ["GenericAgent", "Hermes", "Agent", "自我进化", "Skill", "技能"],
    "合作": ["月色", "小鱼儿", "合作", "宪章", "铁律"],
    "自动化": ["自动化", "automation", "定时", "cron", "预测"],
    "AILearn": ["AI", "学习", "论文", "GitHub", "热榜"],
    "InvestLearn": ["投资", "金融", "股票", "基金"],
}

def search_archive(query: str, limit: int = 5) -> list:
    """调用 archive_session.py 搜索"""
    cmd = [sys.executable, ARCHIVE_SCRIPT, "search", query]
    result = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return json.loads(result.stdout)
    except:
        return []

def search_compact(query: str, limit: int = 3) -> str:
    """调用 compact 搜索"""
    cmd = [sys.executable, ARCHIVE_SCRIPT, "search-compact", query]
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.stdout.strip()

def get_recent(limit: int = 3) -> str:
    """获取最近的归档记录"""
    # 搜索最近日期
    recent = []
    archive_dir = Path.home() / ".workbuddy" / "memory" / "archive"
    jsonl_files = sorted(archive_dir.glob("*.jsonl"), reverse=True)
    entries = []
    for f in jsonl_files[:3]:
        with open(f, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        entries.append(json.loads(line))
                    except:
                        pass
    entries = entries[-limit:]
    for e in entries:
        summary = (e.get("summary") or "")[:100]
        recent.append(f"[{e.get('date','?')}][{e.get('project','?')}] {summary}")
    return "\n".join(recent) if recent else "(无归档记录)"

def extract_topics_from_message(msg: str) -> list[str]:
    """从用户消息中提取相关话题"""
    matched = []
    for topic, keywords in TOPIC_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in msg.lower():
                matched.append(topic)
                break
    if not matched:
        # 用消息中的单个词作为搜索词
        words = msg.replace(",", " ").replace("，", " ").split()
        for w in words[:3]:
            if len(w) >= 2:
                matched.append(w)
    return matched

def generate_context_summary(topics: list[str], recent_count: int = 2) -> str:
    """生成上下文摘要"""
    parts = []
    
    # 1. 最近记录
    recent = get_recent(recent_count)
    if recent and recent != "(无归档记录)":
        parts.append("📜 最近会话:")
        parts.append(recent)
        parts.append("")
    
    # 2. 按话题搜索
    for topic in topics[:3]:
        compact = search_compact(topic)
        if compact and compact != "(无相关历史记录)":
            parts.append(f"🔍 相关历史 (\"{topic}\"):")
            parts.append(compact)
            parts.append("")
    
    return "\n".join(parts)

def main():
    parser = argparse.ArgumentParser(description="会话启动检索助手")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--topics", type=str, help="逗号分隔的话题列表")
    group.add_argument("--message", type=str, help="用户的首条消息，自动提取话题")
    group.add_argument("--recent", action="store_true", help="只显示最近记录")
    parser.add_argument("--compact", action="store_true", help="输出紧凑格式（默认）")
    
    args = parser.parse_args()
    
    if args.recent:
        print(get_recent(5))
        return
    
    if args.message:
        topics = extract_topics_from_message(args.message)
    elif args.topics:
        topics = [t.strip() for t in args.topics.split(",")]
    else:
        topics = []
    
    context = generate_context_summary(topics)
    if context:
        print(context)
    else:
        print("(暂无相关历史记录)")

if __name__ == "__main__":
    main()
