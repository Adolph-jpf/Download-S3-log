# DLlog 重启指南（面向当前仓库）

## 1. 环境准备（uv）
```powershell
cd C:\Users\1000265829\Documents\My_Project\DLlog
uv venv
uv sync
```

如不使用 `uv sync`，也可：
```powershell
uv pip install -r requirements.txt
```

## 2. 必要环境变量
- `DEEPSEEK_API_KEY`
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- 可选：`AWS_SESSION_TOKEN`
- 可选：`DLLOG_LLM_MODEL`、`DLLOG_LLM_BASE_URL`、`DLLOG_S3_BUCKET`、`DLLOG_S3_ENDPOINT`

## 3. 两个 item 启动方式

### Item A：Download + Contact
```powershell
uv run python items/download_contact/main.py
```

说明：同一界面包含单次下载、Excel 批量下载、Contact 解析 3 个功能。

Contact 批处理 CLI（可选）：
```powershell
uv run python contact_parser_core.py --input-dir "C:\Logs\DLlog" --output-dir "C:\Logs\Report" --workers 4
```

### Item B：Yield Query
```powershell
uv run python items/yield_query/main.py
```

## 4. 重启后第一周任务建议
1. 固定“唯一下载入口”为 `items/download_contact/main.py`，避免再次分叉。
2. Yield 分支先做安全清理（移除默认口令、参数化 SQL、补连接失败提示）。
3. 补 2 个冒烟测试：
   - 下载 + Contact 联动流程（下载后直接解析）；
   - Yield 查询 1 条固定 SQL。
4. 完成后再做 UI 体验优化。
