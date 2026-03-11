# 项目逻辑架构与流程设计 V1.0

## 1. 核心逻辑 (Core Logic)
我们的目标是构建一个“自然语言驱动的工程数据助手”，核心在于将非结构化指令转化为结构化的**数据查询**或**文件下载**任务。

### 交互流程
1. **输入**：用户通过 GUI/Web 输入自然语言（下载日志、查询良率、分析失效）。
2. **意图识别 (Intent Recognition)**：
   - 路由层（LLM）：判断是 `Download`（找文件）还是 `Analyze`（查数据）。
   - 参数提取（LLM）：提取 Lot、Step、Product、Tester、DateRange、BinType 等实体。
3. **任务分发 (Task Dispatch)**：
   - **下载任务**：调用 `DataFetcher` -> 查 MES/DB 获取元数据 -> 拼 S3 路径 -> 下载 -> (可选) 解压过滤。
   - **分析任务**：调用 `DataAnalyzer` -> 连接 DB (参考 xlsm) -> SQL/API 查询 -> Pandas 计算 -> 生成图表/报表。
4. **输出**：
   - 实时进度条（下载中/计算中）。
   - 结果展示（文件路径、ECharts/Matplotlib 图表、Top Failure 表格）。

## 2. 模块划分 (Module Breakdown)

### A. 核心层 (core/)
- `agent.py`: 封装 LLM 交互，负责意图识别与参数清洗（使用 DeepSeek）。
- `config.py`: 统一管理 AWS、MES、DB 连接串、环境变量。
- `logger.py`: 全局日志管理。

### B. 数据层 (data/)
- `s3_connector.py`: 复用并优化现有的 S3 下载逻辑（S3_Download_optimized.py）。
- `mes_connector.py`: 负责 MES 网页抓取（补充 Tester、Time）。
- `db_connector.py`: **新模块**，迁移 `xlsm` 中的逻辑，连接内部数据库查询 Yield/Bin/Failure 详情。
  - *需逆向 xlsm 中的连接字符串和 SQL 查询逻辑。*

### C. 分析层 (analysis/)
- `yield_calc.py`: 良率计算引擎（按周/按机台/按 Bin）。
- `failure_analysis.py`: 失效模式分析（Top N Failure 统计）。

### D. 界面层 (ui/)
- 建议升级为 **Streamlit** 或 **PyQt**（如果必须本地）。
- 鉴于“实时进度”和“图表交互”需求，Streamlit 是最快原型方案；若需深度集成到本地文件系统（拖拽、系统托盘），则保持 tkinter 或用 PySide6。
- *本阶段先沿用 tkinter 并引入 matplotlib 绘图，或转向 Web UI（推荐 Streamlit）。*

## 3. 分步实施计划

### 第一阶段：基础设施与数据打通
1. **逆向 xlsm**：解析 VBA 代码，提取数据库连接方式（ODBC/ADO）、表结构、关键查询 SQL。
2. **封装 Data Layer**：建立统一的 `DataService` 类，屏蔽 S3/MES/DB 细节。
3. **测试数据通路**：编写单元测试，确保能用 Python 查到 Lot 的 Yield 和 S3 的文件列表。

### 第二阶段：LLM 增强与指令路由
1. **Prompt Engineering**：设计能区分“下载”与“分析”的 Prompt，定义统一的 JSON 输出 Schema。
2. **开发 Agent**：实现 `parse_instruction(text) -> Task` 的转换函数。

### 第三阶段：分析功能与下载优化
1. **实现分析逻辑**：编写 Pandas 代码处理 DB 返回的数据，生成 Yield Trend 和 Pareto Chart。
2. **整合 S3 下载**：将 `S3_Download_optimized.py` 逻辑并入新架构，支持多 Lot 批量下载。

### 第四阶段：UI 集成
1. **构建主界面**：包含对话框、任务列表、图表展示区。
2. **联调**：用户输入 -> LLM -> 调度 -> 结果上屏。

---
**接下来的动作**：
请提供 `TestOps Lot Yield Tool 3.xlsm` 的核心 VBA 代码（如连接字符串、SQL 语句），以便我构建 `data/db_connector.py`。



