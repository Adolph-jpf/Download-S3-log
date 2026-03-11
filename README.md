# DLlog 项目说明

## 快速开始
```powershell
cd C:\Users\1000265829\Documents\My_Project\DLlog
uv venv
uv sync
```

如未使用 `uv sync`，可改用：
```powershell
uv pip install -r requirements.txt
```

## 当前分支结构
- Item A（下载 + Contact）：`items/download_contact/`
- Item B（Yield Query）：`items/yield_query/`
- Item 划分说明：`ITEMS.md`

## 运行方式

### 下载 + Contact 一体化入口（推荐）
```powershell
uv run python items/download_contact/main.py
```

界面内包含 3 个功能区：
1. 单次下载（Lot + Path）
2. Excel 批量下载（`LOTNUMBER | MONTH | TESTER`）
3. Contact 解析（基于下载后的 Lot 文件夹，导出 `contact_summary_*.xlsx`）

### Yield 查询入口（半开分支）
```powershell
uv run python items/yield_query/main.py
```

### Contact CLI（用于自动化）
```powershell
uv run python contact_parser_core.py --input-dir "C:\Logs\DLlog" --output-dir "C:\Logs\Report" --workers 4
```

## S3 环境变量（发布前必配）
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- 可选：`AWS_SESSION_TOKEN`
- 可选：`DLLOG_S3_BUCKET`（默认 `sdss-testdata-transfer-prod`）
- 可选：`DLLOG_S3_ENDPOINT`（默认 `https://s3.csj01.wdc.com`）

## 常见问题
- **S3 连接失败**：先点 `Test S3 Connection`；若证书报错，可选择忽略证书验证。
- **批量下载失败**：先确认 Excel 列名是否符合要求，尤其是 `LOTNUMBER`、`MONTH`、`TESTER`。
- **Contact 无结果**：确认输入目录下为按 lot 分组的子文件夹，且内部包含 zip/txt 日志文件。

