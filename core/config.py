
# 数据库配置（从 xlsm/MySQLfunction.txt 提取）
# 注意：生产环境密码不应明文硬编码，建议使用环境变量
DB_CONFIG = {
    "testops_prod": {
        "driver": "{SQL Server}",  # 或 {ODBC Driver 17 for SQL Server}
        "server": "csj-dp-sql01.ad.shared",
        "database": "testops",
        "user": "testops_ro",
        "password_env": "DB_TESTOPS_PASSWORD",  # 对应 "Te5topsr0"
    },
    "testops_eng": {
        "driver": "{SQL Server}",
        "server": "csj-dp-sql02.ad.shared",
        "database": "testops_eng",
        "user": "testops_eng_ro",
        "password_env": "DB_TESTOPS_ENG_PASSWORD",  # 对应 "T3stop53ngr0"
    },
    "spas_prod": {
        "driver": "{SQL Server}",
        "server": "cvpsqlip15.sdcorp.global.sandisk.com",
        "database": "SPAS",
        "user": "spas4csj4oi_r",
        "password_env": "DB_SPAS_PASSWORD",  # 对应 "sPa540psintel"
    }
}

# 表映射关系（根据 Site 动态选择）
TABLE_MAPPINGS = {
    "SDSS": {
        "MTSum_Basic": "MTSUM_BASIC",
        "STSum_Basic": "STSUM_BASIC",
        "MTSum_TB": "MTSUM_TB",
        "STSUM_TB": "STSUM_TB",
        "R_Product": "MES_R_PRODUCT"
    },
    "SDSM": {
        "MTSum_Basic": "SDSM_MTSUM_BASIC",
        "STSum_Basic": "SDSM_STSUM_BASIC",
        "MTSum_TB": "SDSM_MTSUM_TB",
        "STSUM_TB": "SDSM_STSUM_TB",
        "R_Product": "SDSM_R_PRODUCT"
    }
}



