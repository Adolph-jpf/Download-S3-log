# Yield Query Item

## 目标
- 独立承载 Yield 查询与分析相关功能。
- 与下载/解析主线解耦。

## 入口
```powershell
uv run python items/yield_query/main.py
```

## 函数层
- `items/yield_query/functions.py`
  - `create_db(...)`
  - `run_template_query(...)`
  - `calc_yield(...)`
