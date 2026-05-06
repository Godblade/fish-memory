# Contributing

欢迎贡献！一起让 Fish Memory 变得更好。

## 如何贡献

### 🐛 报告 Bug
- 开一个 Issue，描述：复现步骤、期望行为、实际行为
- 附上你的 Python 版本和操作系统

### 💡 提出新功能
- 先开 Issue 讨论，避免做重复工
- 特别是：新记忆层、新的检索策略、新的 LLM 集成

### 🔧 提交代码
1. Fork 本仓库
2. 创建分支：`git checkout -b feature/your-feature`
3. 提交修改
4. 推送到你的 Fork
5. 提交 Pull Request

## 开发指南

### 本地测试

```bash
# 运行测试
python3 scripts/archive_session.py search "测试"

# 归档测试记录
python3 scripts/session_end.py end '{"project":"test","summary":"测试用","mood":"测试"}'

# 生成周摘要
python3 scripts/summarize_week.py --list
```

### 代码风格
- Python: 尽量兼容 3.7+，避免 f-string 以外的现代语法
- 中文文档用中文写，代码注释用英文
- 保持零外部依赖原则

## 路线图

- [x] FTS5 全文检索
- [x] CJK 中文分词兼容
- [x] 实体提取（L3.5）
- [x] 递归摘要（L5）
- [x] 会话启动/结束 SOP
- [ ] 冷热分离（3 月后 parquet 归档）
- [ ] ClawHub 上架
- [ ] 更多 LLM 后端适配

## 行为准则

- 实事求是
- 对事不对人
- 代码审查是对代码负责，不是对人
