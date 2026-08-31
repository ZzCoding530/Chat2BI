"""全局配置。

日期锚点 TODAY 用于时间范围解析与种子数据生成，二者保持一致，保证
评测与测试可复现（对应环境日期 2026-08-30）。
"""
from datetime import date

# 数据表白名单（安全闸门只允许查询这些表）
TABLE_WHITELIST = {"sales", "employees"}

# 敏感字段（查询需权限校验，无权限即拒绝）
SENSITIVE_FIELDS = {"salary", "phone"}

# 允许查询敏感字段的用户（简化权限模型）
SENSITIVE_ALLOWED_USERS = {"admin", "data_admin"}

# 强制 LIMIT：所有查询强制带上限，防止全表拖垮数据库
DEFAULT_LIMIT = 10
MAX_LIMIT = 100

# 报错自修复最大轮数（亮点三）
MAX_REPAIR_ROUNDS = 2

# 查询执行超时（秒）
QUERY_TIMEOUT_SECONDS = 5

# 缓存有效期（秒）
CACHE_TTL_SECONDS = 300

# 日期锚点（可被测试覆盖）
TODAY = date(2026, 8, 30)

# SQLite 数据库文件路径（None 表示用内存库）
DB_PATH = "chat2bi.db"
