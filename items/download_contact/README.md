# Download + Contact Item

## 目标
- 独立承载下载与 Contact 解析能力。
- 保持现有业务逻辑不变，只做调用与结构分层。

## 入口
```powershell
uv run python items/download_contact/main.py
```

## 函数层
- `items/download_contact/functions.py`
  - `run_single_download(...)`
  - `read_batch_download_tasks(...)`
  - `normalize_tester_id(...)`
  - `run_contact_parse(...)`
