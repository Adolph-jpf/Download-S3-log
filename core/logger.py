
import logging
import os
from datetime import datetime

class AgentLogger:
    def __init__(self, log_dir="logs"):
        self.log_dir = log_dir
        os.makedirs(log_dir, exist_ok=True)
        self.log_file = os.path.join(log_dir, f"agent_{datetime.now().strftime('%Y%m%d')}.log")
        
        logging.basicConfig(
            filename=self.log_file,
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            encoding='utf-8'
        )

    def log_interaction(self, user_input, llm_response, parsed_sql=None, error=None):
        logging.info("-" * 50)
        logging.info(f"User Input: {user_input}")
        logging.info(f"LLM Response: {llm_response}")
        if parsed_sql:
            logging.info(f"Generated SQL: {parsed_sql}")
        if error:
            logging.error(f"Error: {error}")

    def save_debug_data(self, sql, df):
        """
        保存 SQL 查询结果到 CSV，方便 Debug
        """
        debug_dir = os.path.join(self.log_dir, "debug")
        os.makedirs(debug_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"query_result_{timestamp}.csv"
        filepath = os.path.join(debug_dir, filename)
        
        # 保存 CSV
        df.to_csv(filepath, index=False, encoding='utf-8-sig')
        
        # 同时保存 SQL 语句到同名文本文件
        with open(filepath.replace(".csv", ".sql"), "w", encoding="utf-8") as f:
            f.write(sql)
            
        logging.info(f"Debug data saved: {filepath}")
        return filepath

