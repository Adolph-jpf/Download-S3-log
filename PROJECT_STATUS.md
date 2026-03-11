# DLlog 项目现状整理（2026-02-25）

## 一、当前项目已拆分为 2 个独立 item

### 1) Item A：下载 + Contact（已基本完成，进入小优化）
- 主入口：`items/download_contact/main.py`
- 定位：下载与 Contact 已合并，并提供 item 级独立入口与函数层封装。
- 已实现能力：
  - 单次下载；
  - Excel 批量下载；
  - 一键 Contact 解析（下载后目录）；
  - Contact 解析核心类复用（`contact_parser_core.py`）；
  - 进度日志与连接检测。
- 建议：继续作为后续唯一下载主线，避免多脚本并行维护。

### 2) Item B：Yield Query（半开状态，需继续收敛）
- 主入口：`items/yield_query/main.py`
- 相关入口：`main_gui.py`、`sql_browser.py`
- 相关模块：`core/`、`data/`、`analysis/`
- 当前状态：
  - `Agent + DBConnector + BaseFunction` 框架已搭好；
  - 仍存在实现不一致、明文默认密码、SQL 拼接风险与流程未闭环问题；
  - 可运行但不适合直接作为稳定生产版本。
- 建议：把该分支作为“下一阶段重点重构对象”。

## 二、主线建议（重启后的统一方向）
- Item A 继续迭代下载与解析体验，保持逻辑稳定。
- Item B 独立推进 Yield 重构，优先补安全性与一致性。

## 三、立即可做的小优化（按优先级）
1. 移除/归档遗留下载脚本，减少“多入口分叉”。
2. 把所有敏感信息改为环境变量，不保留默认口令。
3. 统一依赖管理入口（推荐 `pyproject.toml + uv`，`requirements.txt` 仅兼容保留）。
4. 增加最小冒烟脚本（下载/解析/查询三条线各 1 个）。
