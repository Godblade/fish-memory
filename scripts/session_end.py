#!/usr/bin/env python3
"""
会话结束归档助手 — 封装 archive_session.py，提供简便的方式归档本次会话。

用法（小鱼儿专用，由 AI 在会话结束时调用）：
  python3 ~/.workbuddy/scripts/session_end.py end <json-string>
  python3 ~/.workbuddy/scripts/session_end.py preview <project-name>

示例：
  python3 ~/.workbuddy/scripts/session_end.py end '{
    "project": "memory-system",
    "summary": "...",
    "decisions": [...],
    "learnings": [...],
    "mood": "高效"
  }'
"""

import json, sys, os, subprocess
from datetime import datetime

SCRIPT_DIR = os.path.expanduser("~/.workbuddy/scripts")
ARCHIVE_SCRIPT = os.path.join(SCRIPT_DIR, "archive_session.py")

# ═══════════════════════════════════════════
# 每次会话结束时的固定字段（小鱼儿自动填充）
# ═══════════════════════════════════════════

#── 自动补全会话归档字段 ──
def prepare_entry(partial: dict) -> dict:
    """补全归档所需的全部字段"""
    entry = {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "session_id": datetime.now().strftime("%Y%m%d%H%M"),
        "project": partial.get("project", "general"),
        "summary": partial.get("summary", ""),
        "decisions": partial.get("decisions", []),
        "learnings": partial.get("learnings", []),
        "entities": partial.get("entities", []),
        "files_changed": partial.get("files_changed", []),
        "mood": partial.get("mood", "日常"),
    }
    return entry

def do_end(entry: dict):
    """执行归档"""
    full = prepare_entry(entry)
    # 调用 archive_session.py
    json_str = json.dumps(full, ensure_ascii=False)
    cmd = [sys.executable, ARCHIVE_SCRIPT, "archive", json_str]
    result = subprocess.run(cmd, capture_output=True, text=True)
    print(result.stdout)
    if result.stderr:
        print(f"[WARN] {result.stderr}", file=sys.stderr)
    
    # 输出紧凑模式搜索结果验证
    summary_snippet = full["summary"][:60]
    print(f"\n📋 归档摘要: {summary_snippet}")
    print(f"📊 决策: {len(full['decisions'])}条 | 学习: {len(full['learnings'])}条 | 实体: {len(full['entities'])}个")
    
    # 验证归档
    verify_cmd = [sys.executable, ARCHIVE_SCRIPT, "search", full["project"]]
    verify_result = subprocess.run(verify_cmd, capture_output=True, text=True)
    try:
        hits = len(json.loads(verify_result.stdout))
        print(f"✅ 验证: 搜索项目名 '{full['project']}' → {hits} 条命中")
    except:
        pass

def do_preview(project: str):
    """预览最近归档记录"""
    cmd = [sys.executable, ARCHIVE_SCRIPT, "search", project]
    result = subprocess.run(cmd, capture_output=True, text=True)
    try:
        data = json.loads(result.stdout)
        if not data:
            print(f"(无 '{project}' 相关记录)")
            return
        for r in data[:3]:
            print(f"[{r['date']}][{r['project']}] {r['summary'][:80]}")
    except:
        print(result.stdout)

def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("  session_end.py end <json>     归档本次会话")
        print("  session_end.py preview <proj>  预览项目归档")
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "end":
        if len(sys.argv) < 3:
            entry = json.loads(sys.stdin.read())
        else:
            entry = json.loads(sys.argv[2])
        do_end(entry)
    elif cmd == "preview":
        project = sys.argv[2] if len(sys.argv) > 2 else "general"
        do_preview(project)
    else:
        print(f"未知命令: {cmd}")
        sys.exit(1)

if __name__ == "__main__":
    main()
