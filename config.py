"""配置管理模块"""
import os
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


# 默认订单状态映射（包含系统消息）
DEFAULT_STATUS_MAPPING = {
    '交易成功': {'mapped': '已完成', 'system_msg': '交易成功'},
    '去评价': {'mapped': '已完成', 'system_msg': ''},  # 交易完成后显示"去评价"
    '交易关闭': {'mapped': '已关闭', 'system_msg': '交易关闭'},
    '交易取消': {'mapped': '已取消', 'system_msg': '订单已取消'},
    '等待买家收货': {'mapped': '已发货', 'system_msg': '已发货，等待买家确认'},
    '等待卖家发货': {'mapped': '已付款', 'system_msg': '我已付款，等待你发货'},
    '等待买家付款': {'mapped': '待付款', 'system_msg': '我已拍下，待付款'},
    '待付款': {'mapped': '待付款', 'system_msg': ''},
    '已付款': {'mapped': '已付款', 'system_msg': ''},
    '已发货': {'mapped': '已发货', 'system_msg': '你已发货'},
    '已收货': {'mapped': '已收货', 'system_msg': '买家已确认收货'},
    '等待见面交易': {'mapped': '已付款', 'system_msg': ''},
    '退款中': {'mapped': '退款中', 'system_msg': '申请退款'},
    '已退款': {'mapped': '已退款', 'system_msg': '退款成功'},
}

# 默认Coze变量配置
DEFAULT_COZE_VARS = {
    'user_id': {'name': 'user_id', 'desc': '买家闲鱼ID', 'enabled': True},
    'buyer_name': {'name': 'buyer_name', 'desc': '买家用户名', 'enabled': True},
    'item_id': {'name': 'item_id', 'desc': '商品ID', 'enabled': True},
    'product_title': {'name': 'product_title', 'desc': '商品标题', 'enabled': True},
    'product_price': {'name': 'product_price', 'desc': '商品价格', 'enabled': True},
    'listing_status': {'name': 'listing_status', 'desc': '在售状态', 'enabled': True},
    'order_status': {'name': 'order_status', 'desc': '订单状态', 'enabled': True},
    'product_info': {'name': 'product_info', 'desc': '商品信息', 'enabled': True},
}


def _load_vars_config():
    """加载变量配置文件"""
    config_path = Path(__file__).parent / "coze_vars_config.json"
    try:
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return {'vars': DEFAULT_COZE_VARS, 'status_mapping': DEFAULT_STATUS_MAPPING}


# ============================================================
# Coze 工作流变量配置
# 这些常量对应 Coze 工作流开始节点中定义的输入参数名称
# 现在支持从 GUI 配置文件动态读取
# ============================================================
class CozeVars:
    """Coze 工作流变量名称常量（与工作流开始节点参数名对应）"""

    # 默认变量名（可被配置文件覆盖）
    BUYER_NAME = "buyer_name"           # 买家用户名
    ORDER_STATUS = "order_status"       # 订单状态
    PRODUCT_INFO = "product_info"       # 商品信息

    @classmethod
    def _get_config(cls):
        """获取配置"""
        return _load_vars_config()

    @classmethod
    def get_var_name(cls, var_key: str) -> str:
        """获取变量名（从配置文件读取）"""
        config = cls._get_config()
        vars_config = config.get('vars', {})
        if var_key in vars_config:
            return vars_config[var_key].get('name', var_key)
        return var_key

    @classmethod
    def is_var_enabled(cls, var_key: str) -> bool:
        """检查变量是否启用"""
        config = cls._get_config()
        vars_config = config.get('vars', {})
        if var_key in vars_config:
            return vars_config[var_key].get('enabled', True)
        return True

    @classmethod
    def get_status_mapping(cls) -> dict:
        """获取订单状态映射表（完整结构）"""
        config = cls._get_config()
        return config.get('status_mapping', DEFAULT_STATUS_MAPPING)

    @classmethod
    def get_status_mapping_simple(cls) -> dict:
        """获取简化的订单状态映射表（仅原始状态 -> 映射值）"""
        full_mapping = cls.get_status_mapping()
        simple_mapping = {}
        for orig, value in full_mapping.items():
            if isinstance(value, dict):
                simple_mapping[orig] = value.get('mapped', '')
            else:
                # 兼容旧格式
                simple_mapping[orig] = value
        return simple_mapping

    @classmethod
    def get_prompt(cls) -> str:
        """获取系统提示词"""
        config = cls._get_config()
        return config.get('prompt', '')

    @staticmethod
    def infer_listing_status(order_status: str) -> str:
        """根据订单状态推断商品是否仍在售"""
        if not order_status:
            return "在售"
        if order_status in ('已关闭', '已完成', '已取消', '已退款'):
            return "已售出/已关闭"
        if order_status == '待付款':
            return "已拍下待付款"
        if order_status in ('已付款', '已发货', '已收货', '退款中'):
            return "交易中"
        return "在售"

    @staticmethod
    def _looks_like_price(text: str) -> bool:
        if not text:
            return False
        t = str(text).strip()
        import re
        return bool(re.match(r'^[¥￥]?\s*[\d,.]+$', t))

    @classmethod
    def _pick_title_from_info(cls, info_text: str, price: str = "") -> str:
        """从商品卡片全文里挑选最像标题的行（排除价格行）"""
        if not info_text:
            return ""
        import re
        skip_keywords = ('等待', '交易', '退款', '发货', '付款', '收货', '评价')
        best = ""
        for line in info_text.split('\n'):
            line = line.strip()
            if not line or cls._looks_like_price(line):
                continue
            if price and line.replace('¥', '').replace('￥', '') == str(price):
                continue
            if '含运费' in line or (line.startswith('包邮') and len(line) < 15):
                continue
            if any(kw in line for kw in skip_keywords) and len(line) < 20:
                continue
            if len(line) > len(best):
                best = line
        return best

    @classmethod
    def enrich_product_info(
        cls,
        product_info: dict,
        db_product: dict = None,
        order_status: str = "",
        item_id: str = "",
    ) -> dict:
        """合并页面抓取与数据库商品信息，生成完整 product_info（含 notes）"""
        pi = dict(product_info or {})
        db_product = db_product or {}

        title = db_product.get('title') or pi.get('title') or ''
        price = db_product.get('price') or pi.get('price') or ''
        if cls._looks_like_price(title):
            title = ''
        if not title:
            title = cls._pick_title_from_info(pi.get('info') or '', price)
        status = order_status or pi.get('order_status') or ''
        listing = cls.infer_listing_status(status)

        pi['title'] = title
        pi['price'] = price
        pi['order_status'] = status
        pi['listing_status'] = listing

        lines = ["[当前会话-商品信息]"]
        if title:
            lines.append(f"标题：{title}")
        if price:
            price_str = str(price)
            if not price_str.startswith('¥'):
                price_str = f"¥{price_str}"
            lines.append(f"价格：{price_str}")
        lines.append(f"在售状态：{listing}")
        if status:
            lines.append(f"订单状态：{status}")
        if item_id and item_id != 'unknown':
            lines.append(f"商品ID：{item_id}")
        if db_product.get('notes'):
            lines.append(f"备注：{db_product['notes']}")
        elif not title and not price and pi.get('info'):
            lines.append(pi['info'][:500])

        pi['notes'] = '\n'.join(lines)
        return pi

    @classmethod
    def build(
        cls,
        buyer_name: str = "",
        product_info: dict = None,
        order_status: str = "",
        user_id: str = "",
        item_id: str = "",
        customer_type: str = "",
    ) -> dict:
        """
        构建传递给 Coze 工作流的变量字典

        Args:
            buyer_name: 买家用户名
            product_info: 商品信息字典（建议先经 enrich_product_info 处理）
            order_status: 订单状态
            user_id: 买家闲鱼唯一ID
            item_id: 商品ID
            customer_type: 客户类型 new/returning

        Returns:
            dict: 可直接传递给 Coze API 的变量字典
        """
        variables = {}
        pi = product_info or {}
        status = order_status or pi.get('order_status') or ''

        if user_id and cls.is_var_enabled('user_id'):
            variables[cls.get_var_name('user_id')] = str(user_id)

        if buyer_name and cls.is_var_enabled('buyer_name'):
            variables[cls.get_var_name('buyer_name')] = buyer_name

        if item_id and item_id != 'unknown' and cls.is_var_enabled('item_id'):
            variables[cls.get_var_name('item_id')] = str(item_id)

        if status and cls.is_var_enabled('order_status'):
            variables[cls.get_var_name('order_status')] = status

        title = pi.get('title') or ''
        if title and cls.is_var_enabled('product_title'):
            variables[cls.get_var_name('product_title')] = title

        price = pi.get('price') or ''
        if price and cls.is_var_enabled('product_price'):
            price_str = str(price)
            if not price_str.startswith('¥'):
                price_str = f"¥{price_str}"
            variables[cls.get_var_name('product_price')] = price_str

        listing = pi.get('listing_status') or cls.infer_listing_status(status)
        if cls.is_var_enabled('listing_status'):
            variables[cls.get_var_name('listing_status')] = listing

        notes = pi.get('notes') or ''
        if notes and cls.is_var_enabled('product_info'):
            variables[cls.get_var_name('product_info')] = notes

        if customer_type:
            variables['customer_type'] = customer_type

        prompt = cls.get_prompt()
        if prompt:
            variables['prompt'] = prompt

        return variables

    @classmethod
    def wrap_user_input(cls, user_message: str, custom_variables: dict = None) -> str:
        """
        将系统上下文注入 USER_INPUT，确保工作流 LLM 能看见 user_id / 商品信息。
        Coze 工作流若未把 parameters 接入 LLM 节点，仅靠 parameters 传参 LLM 会看不到。
        """
        if not custom_variables:
            return user_message

        lines = [
            "[系统自动传入-内部信息，禁止向买家索要 user_id 或商品ID]",
        ]
        field_labels = {
            'user_id': '买家闲鱼ID',
            'buyer_name': '买家昵称',
            'item_id': '商品ID',
            'product_title': '商品标题',
            'product_price': '商品价格',
            'listing_status': '在售状态',
            'order_status': '订单状态',
            'customer_type': '客户类型',
        }
        for key, label in field_labels.items():
            val = custom_variables.get(key)
            if val:
                lines.append(f"{label}：{val}")

        product_info = custom_variables.get('product_info') or custom_variables.get(
            cls.get_var_name('product_info')
        )
        if product_info:
            lines.append(str(product_info))

        lines.append(f"[买家消息]\n{user_message}")
        return '\n'.join(lines)


class Config:
    """系统配置"""

    # Coze API 配置
    COZE_API_TOKEN: str = os.getenv("COZE_API_TOKEN", "")
    COZE_BOT_ID: str = os.getenv("COZE_BOT_ID", "")
    COZE_API_BASE: str = "https://api.coze.cn"  # 国内版使用 coze.cn，海外版使用 coze.com

    # 闲鱼配置
    XIANYU_CHECK_INTERVAL: int = int(os.getenv("XIANYU_CHECK_INTERVAL", "10"))

    # 重复消息过滤配置
    SKIP_DUPLICATE_MSG: bool = os.getenv("SKIP_DUPLICATE_MSG", "true").lower() == "true"
    MSG_EXPIRE_SECONDS: int = int(os.getenv("MSG_EXPIRE_SECONDS", "60"))

    XIANYU_URL: str = "https://www.goofish.com/im"  # 闲鱼网页版消息页面
    # 卖家个人主页（登录后访问即当前账号，用于同步在售商品）
    PERSONAL_PAGE_URL: str = os.getenv("PERSONAL_PAGE_URL", "https://www.goofish.com/personal")

    # Inactive 主动发消息配置
    INACTIVE_ENABLED: bool = os.getenv("INACTIVE_ENABLED", "true").lower() == "true"  # 是否启用主动发消息
    INACTIVE_TIMEOUT_MINUTES: int = int(os.getenv("INACTIVE_TIMEOUT_MINUTES", "3"))  # 超时时间（分钟）
    INACTIVE_MESSAGE: str = os.getenv("INACTIVE_MESSAGE", "[inactive]")  # 发送给Coze的触发消息
    INACTIVE_SKIP_RESPONSE: str = os.getenv("INACTIVE_SKIP_RESPONSE", "[inact_skip]")  # Coze跳过发送的回复

    # 新会话回忆配置（跨商品上下文传递）
    MEMORY_ENABLED: bool = os.getenv("MEMORY_ENABLED", "true").lower() == "true"  # 是否启用新会话回忆
    MEMORY_CONTEXT_ROUNDS: int = int(os.getenv("MEMORY_CONTEXT_ROUNDS", "5"))  # 获取历史对话轮数

    # 消息合并配置（防止用户分段发送导致AI回复混乱）
    MESSAGE_MERGE_ENABLED: bool = os.getenv("MESSAGE_MERGE_ENABLED", "true").lower() == "true"  # 是否启用消息合并
    MESSAGE_MERGE_WAIT_SECONDS: float = float(os.getenv("MESSAGE_MERGE_WAIT_SECONDS", "3"))  # 等待合并的时间窗口（秒）
    MESSAGE_MERGE_MIN_LENGTH: int = int(os.getenv("MESSAGE_MERGE_MIN_LENGTH", "5"))  # 低于此长度的消息触发等待

    # 会话切换延迟配置（防止页面切换过快导致元素找不到）
    CONVERSATION_ENTER_DELAY: float = float(os.getenv("CONVERSATION_ENTER_DELAY", "1.5"))  # 进入会话后等待时间（秒）

    # 浏览器配置
    HEADLESS: bool = os.getenv("HEADLESS", "false").lower() == "true"
    USER_DATA_DIR: str = str(Path(__file__).parent / "browser_data")  # 浏览器数据目录，用于保持登录状态
    BROWSER_WIDTH: int = int(os.getenv("BROWSER_WIDTH", "1280"))  # 浏览器窗口宽度
    BROWSER_HEIGHT: int = int(os.getenv("BROWSER_HEIGHT", "800"))  # 浏览器窗口高度

    # MySQL数据库配置
    db_host: str = os.getenv("DB_HOST", "localhost")
    db_port: str = os.getenv("DB_PORT", "3306")
    db_user: str = os.getenv("DB_USER", "root")
    db_password: str = os.getenv("DB_PASSWORD", "root")
    db_name: str = os.getenv("DB_NAME", "xianyu")

    @classmethod
    def validate(cls) -> bool:
        """验证必要配置是否完整"""
        if not cls.COZE_API_TOKEN:
            print("错误: 请设置 COZE_API_TOKEN")
            return False
        if not cls.COZE_BOT_ID:
            print("错误: 请设置 COZE_BOT_ID")
            return False
        return True
