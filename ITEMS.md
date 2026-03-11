# 项目 Items 划分

当前项目已按两个独立 item 组织：

## 1) Download + Contact
- 路径：`items/download_contact/`
- 入口：`items/download_contact/main.py`
- 函数封装：`items/download_contact/functions.py`
- 依赖的核心逻辑：`S3_Download_optimized.py`、`contact_parser_core.py`

## 2) Yield Query
- 路径：`items/yield_query/`
- 入口：`items/yield_query/main.py`
- 函数封装：`items/yield_query/functions.py`
- 依赖的核心逻辑：`main_gui.py`、`data/`、`analysis/`

## 设计原则
- UI 入口与函数封装分离。
- 两个 item 的启动命令互不影响。
- 先保证逻辑不变，再逐步向更彻底模块化演进。
