import re
import json
import os
import requests
from typing import Dict, Any

class Agent:
    def __init__(self, api_key: str = None, model: str = "deepseek-reasoner"):
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY")
        self.model = model
        self.api_url = os.getenv("DLLOG_LLM_BASE_URL", "https://api.deepseek.com").rstrip("/") + "/chat/completions"

    def parse_instruction(self, text: str) -> Dict[str, Any]:
        """
        解析用户自然语言指令，支持 Strategy A (Base Mode) 和 Strategy B (AI Mode)
        """
        # 1. 构造 Prompt，注入业务 Schema 信息
        table_schema = """
        [Database Context]
        Site: Fixed to SDSS.
        Tables:
        - STSUM_BASIC: Summary information (Lot, Device, Yield, etc.)
        - STSUM_TB: Detailed items (Softbins, Test Items, Configs). Linked by SUMFILE.

        [Strategy Guide]
        - Strategy A (Base Mode): DEFAULT choice for "Download", "Query Lot/Step", "Check Softbin", "Check Yield".
          It uses structured params to call robust Python templates.
        - Strategy B (AI Mode): Only for complex requests like "Monthly trend", "Correlation between A and B", or customized aggregations not possible via templates.

        [Table: STSUM_BASIC]
        Primary table. Columns: LOTNUMBER, DEVICE, STEPNAME, TESTER, YIELD, TOTAL, BIN1...BIN8, SUMFILE.

        [Table: STSUM_TB]
        Detailed table. Columns: SUMFILE, ITEM, VALUE.
        Softbins in Strategy A are items starting with 'CAT-' (converted to 'T-' in report).
        """

        system_prompt = f"""
        你是一个半导体制造数据专家(TestOps Expert)。
        请分析用户指令并选择策略。
        
        策略 A (Based Function / Base Mode): 
        提取参数: lot (list), step (list), product (list), tester (list), start_date, end_date, need_softbin (bool).
        当用户提到 "Softbin", "Failure distribution", "CAT-", "带softbin" 时，设置 `need_softbin: true`。

        策略 B (AI Mode): 
        编写动态 T-SQL。仅限复杂分析。

        {table_schema}
        
        输出格式(JSON):
        {{
            "strategy": "A" | "B",
            "reasoning": "为什么选择此策略...",
            "params": {{
                "lot": ["M2543T0D92"],
                "step": ["SK"],
                "need_softbin": true
            }},
            "sql_query": "SELECT ... (仅在策略 B 使用)",
            "visualization": {{
                "type": "bar" | "pie" | "table",
                "x_axis": "LOTNUMBER",
                "y_axis": "YIELD",
                "title": "标题"
            }}
        }}

        Constraints:
        1. 简单的 Lot/Step 查询务必使用策略 A。
        2. 仅输出 JSON。
        """

        # 2. 调用 LLM
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text}
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.1
            }
            
            resp = requests.post(self.api_url, headers=headers, json=payload, timeout=90)
            resp.raise_for_status()
            result = resp.json()["choices"][0]["message"]["content"]
            
            return json.loads(result)
            
        except Exception as e:
            print(f"LLM Parse Failed: {e}")
            return self._regex_fallback(text)

    def _regex_fallback(self, text: str) -> Dict[str, Any]:
        lot_match = re.search(r"\b[A-Z0-9]{9,}\.[0-9]{2}\b", text, re.IGNORECASE)
        if not lot_match:
            lot_match = re.search(r"\b[A-Z][0-9]{8}[A-Z0-9]?\b", text)
            
        step_match = re.search(r"\b(SK|QV|SU|SJ|FH)\b", text, re.IGNORECASE)
        
        return {
            "strategy": "A",
            "params": {
                "lot": [lot_match.group(0)] if lot_match else [],
                "step": [step_match.group(0).upper()] if step_match else [],
                "need_softbin": any(x in text.lower() for x in ["softbin", "cat-", "失败", "分布", "带"])
            }
        }
