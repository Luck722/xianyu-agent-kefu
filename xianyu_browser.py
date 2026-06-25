"""闲鱼浏览器自动化模块"""
import asyncio
import json
from typing import Optional, List, Dict
from dataclasses import dataclass, field
from playwright.async_api import async_playwright, Browser, Page, BrowserContext
from loguru import logger
from config import Config, CozeVars


@dataclass
class Message:
    """消息数据类"""
    sender: str  # "buyer" 或 "seller"
    content: str
    timestamp: str = ""
    is_system: bool = False  # 是否为系统消息（如下单通知等）
    image_urls: List[str] = field(default_factory=list)  # 图片URL列表


class XianyuBrowser:
    """闲鱼浏览器自动化类"""

    # 非买家会话，RPA 不应进入（会跳转到平台客服页）
    SYSTEM_CONVERSATION_NAMES = frozenset({
        '通知消息', '闲小蜜', '闲鱼小蜜', '系统消息', '闲鱼官方', '官方客服',
    })
    _SYSTEM_TEXT_KEYWORDS = ('小蜜', '通知消息', '系统消息', '闲鱼官方', '官方客服', 'alimebot')

    def __init__(self):
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.is_logged_in = False
        self._recovering_from_alimebot = False

    def _get_status_mapping_js(self) -> str:
        """获取订单状态映射的 JavaScript 对象字符串（仅映射值）"""
        status_mapping = CozeVars.get_status_mapping_simple()
        return json.dumps(status_mapping, ensure_ascii=False)

    async def start(self):
        """启动浏览器"""
        self.playwright = await async_playwright().start()

        # 使用持久化上下文保持登录状态
        self.context = await self.playwright.chromium.launch_persistent_context(
            user_data_dir=Config.USER_DATA_DIR,
            executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            headless=Config.HEADLESS,
            viewport={"width": Config.BROWSER_WIDTH, "height": Config.BROWSER_HEIGHT},
            locale="zh-CN",
        )
        # 获取或创建页面
        if self.context.pages:
            self.page = self.context.pages[0]
        else:
            self.page = await self.context.new_page()

        await self._setup_navigation_guard()
        logger.info("浏览器已启动")

    def _is_alimebot_url(self, url: str) -> bool:
        return bool(url and 'alimebot' in url)

    async def _setup_navigation_guard(self):
        """监听主框架导航，一旦进入闲小蜜客服域立即拉回 IM"""
        if not self.page:
            return

        def on_navigated(frame):
            if frame != self.page.main_frame:
                return
            url = frame.url or ''
            if self._is_alimebot_url(url):
                asyncio.create_task(self._recover_from_alimebot(url))

        self.page.on('framenavigated', on_navigated)

    async def _recover_from_alimebot(self, url: str = ""):
        """从闲小蜜客服页强制返回 IM"""
        if self._recovering_from_alimebot or not self.is_page_alive():
            return
        self._recovering_from_alimebot = True
        try:
            current = url or (self.page.url if self.page else '')
            logger.warning(f"检测到闲小蜜客服页，强制返回 IM: {current[:100]}")
            await self.page.goto(Config.XIANYU_URL, wait_until="domcontentloaded", timeout=20000)
            await asyncio.sleep(1.5)
        except Exception as e:
            logger.error(f"从闲小蜜返回 IM 失败: {e}")
        finally:
            self._recovering_from_alimebot = False

    def is_system_conversation(self, buyer_name: str) -> bool:
        """是否为平台系统会话（非真实买家）"""
        if not buyer_name:
            return True
        name = buyer_name.strip()
        if name in self.SYSTEM_CONVERSATION_NAMES:
            return True
        for kw in self._SYSTEM_TEXT_KEYWORDS:
            if kw in name:
                return True
        return False

    def _conversation_item_is_system(self, text: str) -> bool:
        if not text:
            return True
        for kw in self._SYSTEM_TEXT_KEYWORDS:
            if kw in text:
                return True
        return False

    def is_page_alive(self) -> bool:
        """检查浏览器页面是否仍可用"""
        try:
            return self.page is not None and not self.page.is_closed()
        except Exception:
            return False

    async def ensure_im_page(self) -> bool:
        """若被跳转到闲小蜜等平台客服页，强制回到 IM 列表"""
        try:
            if not self.is_page_alive():
                return False
            url = self.page.url or ''
            if 'goofish.com/im' in url and not self._is_alimebot_url(url):
                return True
            if self._is_alimebot_url(url):
                await self._recover_from_alimebot(url)
                return True
            if 'goofish.com' not in url:
                logger.warning(f"检测到非闲鱼 IM 页面，正在返回: {url[:80]}")
                await self.page.goto(Config.XIANYU_URL, wait_until="domcontentloaded", timeout=20000)
                await asyncio.sleep(1.5)
            return True
        except Exception as e:
            logger.error(f"返回 IM 页面失败: {e}")
            return False

    async def close(self):
        """关闭浏览器"""
        if self.context:
            await self.context.close()
        if self.playwright:
            await self.playwright.stop()
        logger.info("浏览器已关闭")

    async def navigate_to_messages(self):
        """导航到消息页面"""
        await self.page.goto(Config.XIANYU_URL, wait_until="networkidle")
        logger.info(f"已导航到: {Config.XIANYU_URL}")
        await asyncio.sleep(2)

    async def check_login_status(self) -> bool:
        """检查登录状态"""
        try:
            # 通过JavaScript检查是否有会话列表（已登录标志）
            result = await self.page.evaluate("""
                () => {
                    // 检查是否有会话列表
                    const convList = document.querySelector('[class*="conversation-item--"]');
                    // 检查是否有用户名显示
                    const header = document.querySelector('header, [class*="header"]');
                    const hasUserName = header && !header.innerText.includes('登录');
                    return !!(convList || hasUserName);
                }
            """)
            self.is_logged_in = result
            return result
        except Exception as e:
            logger.error(f"检查登录状态失败: {e}")
            return False

    async def wait_for_login(self, timeout: int = 300):
        """等待用户手动登录"""
        logger.info("请在浏览器中完成登录...")
        logger.info(f"等待登录，超时时间: {timeout}秒")

        start_time = asyncio.get_event_loop().time()
        while asyncio.get_event_loop().time() - start_time < timeout:
            if await self.check_login_status():
                logger.info("登录成功!")
                return True
            await asyncio.sleep(2)

        logger.error("登录超时")
        return False

    async def get_conversation_list(self) -> List[Dict]:
        """获取会话列表"""
        try:
            # 获取可配置的状态映射
            status_mapping_js = self._get_status_mapping_js()

            # 使用JavaScript获取会话列表
            conversations = await self.page.evaluate(f"""
                () => {{
                    const items = document.querySelectorAll('[class*="conversation-item--"]');
                    const result = [];

                    // 订单状态映射表：从配置文件动态加载
                    const statusMapping = {status_mapping_js};
                    const orderStatusKeywords = Object.keys(statusMapping);

                    for (let i = 0; i < items.length; i++) {{
                        const item = items[i];
                        const allText = item.innerText;
                        const lines = allText.split('\\n').filter(l => l.trim());

                        // 检查未读徽章（多种选择器兼容）
                        let unreadCount = 0;
                        const badge = item.querySelector(
                            '.ant-badge-count, [class*="badge-count"], [class*="unread"], [class*="Unread"]'
                        );
                        if (badge) {{
                            const num = parseInt(badge.innerText);
                            unreadCount = isNaN(num) ? 1 : num;
                        }}
                        // 兼容：列表项第一行是纯数字（未读数）
                        if (unreadCount === 0 && lines.length > 0 && /^\\d+$/.test(lines[0].trim())) {{
                            unreadCount = parseInt(lines[0].trim()) || 1;
                        }}

                        // 提取订单状态并转换为简化状态
                        let orderStatus = '';
                        for (const keyword of orderStatusKeywords) {{
                            if (allText.includes(keyword)) {{
                                orderStatus = statusMapping[keyword];
                                break;
                            }}
                        }}

                        // 解析文本行
                        // 格式: [未读数] 名称 [状态] 消息内容 时间
                        let buyerName = '';
                        let lastMessage = '';
                        let timeStr = '';

                        if (lines.length >= 2) {{
                            // 第一行可能是未读数或名称
                            let startIdx = 0;
                            if (/^\\d+$/.test(lines[0])) {{
                                startIdx = 1; // 跳过未读数
                            }}
                            buyerName = lines[startIdx] || '';

                            // 最后一行是时间
                            timeStr = lines[lines.length - 1] || '';

                            // 倒数第二行通常是消息内容
                            if (lines.length > startIdx + 1) {{
                                lastMessage = lines[lines.length - 2] || '';
                            }}
                        }}

                        // 跳过系统/平台会话（非真实买家，点击会跳转 alimebot 客服页）
                        const skipPatterns = ['小蜜', '通知消息', '系统消息', '闲鱼官方', '官方客服'];
                        let shouldSkip = false;
                        for (const pat of skipPatterns) {{
                            if (allText.includes(pat)) {{ shouldSkip = true; break; }}
                        }}
                        if (item.querySelector('a[href*="alimebot"]')) {{
                            shouldSkip = true;
                        }}
                        if (shouldSkip) {{
                            continue;
                        }}

                        result.push({{
                            index: i,
                            buyer_name: buyerName,
                            last_message: lastMessage,
                            time: timeStr,
                            unread_count: unreadCount,
                            order_status: orderStatus,
                        }});
                    }}

                    return result;
                }}
            """)

            # 使用 debug 级别，避免日志刷屏
            logger.debug(f"找到 {len(conversations)} 个会话")
            return conversations

        except Exception as e:
            logger.error(f"获取会话列表失败: {e}")
            return []

    async def get_unread_conversations(self) -> List[Dict]:
        """获取有未读消息的会话"""
        all_conversations = await self.get_conversation_list()
        unread = [c for c in all_conversations if c.get("unread_count", 0) > 0]
        # 只有当有未读会话时才输出日志，避免日志刷屏
        if unread:
            logger.info(f"找到 {len(unread)} 个未读会话")
        return unread

    _SYSTEM_PREVIEW_KEYWORDS = [
        '交易成功', '交易关闭', '订单已取消', '退款成功', '申请退款',
        '你已发货', '已发货，等待', '买家已确认', '我已付款', '我已拍下',
        '请包装好', '请双方沟通', '撤回了一条消息', '正在输入',
    ]

    # 对方（卖家）常见自动回复模板 — 不应触发我方自动回复
    _SELLER_TEMPLATE_KEYWORDS = [
        '不用问在不在', '标价及售价', '拍下即可发货', '标价就是', '不议价',
        '包邮', '先到先得', '爽快的来', '自行下单', '诚心要', '刀了',
        '直接拍', '所见即所得', '默认不退',
    ]

    def _is_seller_template(self, message: str) -> bool:
        if not message:
            return False
        for kw in self._SELLER_TEMPLATE_KEYWORDS:
            if kw in message:
                return True
        return False

    def _is_recent_time(self, time_str: str) -> bool:
        """判断会话列表时间是否为最近活跃"""
        if not time_str:
            return False
        t = time_str.strip()
        if t in ('刚刚', '现在'):
            return True
        if '分钟' in t or '秒' in t or '小时' in t:
            return True
        # 当天时间格式 HH:MM
        if len(t) <= 5 and ':' in t:
            return True
        return False

    def _is_very_recent_time(self, time_str: str) -> bool:
        """极短时间窗口（仅补偿当前打开会话无红点的情况）"""
        if not time_str:
            return False
        t = time_str.strip()
        if t in ('刚刚', '现在'):
            return True
        if '秒' in t:
            return True
        if '分钟' in t:
            # 仅 1-3 分钟内
            import re
            m = re.search(r'(\d+)\s*分钟', t)
            if m and int(m.group(1)) <= 3:
                return True
        return False

    def _looks_like_buyer_preview(self, last_message: str) -> bool:
        """列表预览是否像买家消息（非系统通知、非卖家模板）"""
        if not last_message or not last_message.strip():
            return False
        msg = last_message.strip()
        for kw in self._SYSTEM_PREVIEW_KEYWORDS:
            if kw in msg:
                return False
        if self._is_seller_template(msg):
            return False
        return True

    async def is_seller_conversation(self) -> tuple:
        """
        判断当前会话是否为「我是卖家、对方是买家」。

        Returns:
            (bool, str): (是否应自动回复, 原因)
        """
        try:
            result = await self.page.evaluate("""
                () => {
                    const main = document.querySelector('main');
                    if (!main) return { is_seller: false, reason: 'no_main' };

                    const text = main.innerText;

                    // 买家视角：我从对方处购买 → 跳过
                    const buyerSideKeywords = [
                        '再次购买', '我购买的', '联系卖家', '查看订单详情',
                    ];
                    for (const kw of buyerSideKeywords) {
                        if (text.includes(kw)) return { is_seller: false, reason: 'buyer_side:' + kw };
                    }

                    // 卖家视角订单状态
                    const sellerSideKeywords = [
                        '等待买家付款', '等待卖家发货', '立即发货', '去发货',
                        '同意退款', '拒绝退款', '等待买家收货',
                    ];
                    for (const kw of sellerSideKeywords) {
                        if (text.includes(kw)) return { is_seller: true, reason: 'seller_order:' + kw };
                    }

                    // 商品卡片：有商品链接且非「再次购买」→ 咨询我的商品
                    const itemLink = main.querySelector('a[href*="item?id="], a[href*="item.htm?id="]');
                    if (itemLink) {
                        const cardText = (itemLink.innerText || '') + (itemLink.closest('div')?.innerText || '');
                        if (cardText.includes('再次购买')) {
                            return { is_seller: false, reason: 'buy_again_card' };
                        }
                        return { is_seller: true, reason: 'my_listing' };
                    }

                    // 无法确认时保守跳过，避免给卖家/系统消息乱回
                    return { is_seller: false, reason: 'unknown_conservative' };
                }
            """)
            is_seller = bool(result.get('is_seller', False))
            reason = result.get('reason', '')
            return is_seller, reason
        except Exception as e:
            logger.error(f"判断会话角色失败: {e}")
            return False, 'error'

    async def get_pending_conversations(self) -> List[Dict]:
        """
        获取需要处理的会话（未读 + 当前已打开会话的新消息）

        闲鱼在会话已选中时不显示未读红点，需用「最近活跃 + 预览消息」补充检测。
        """
        all_conversations = await self.get_conversation_list()
        pending = []
        seen_indices = set()

        # 1. 未读徽章（原有逻辑）
        for conv in all_conversations:
            if self.is_system_conversation(conv.get("buyer_name", "")):
                continue
            if conv.get("unread_count", 0) > 0:
                pending.append(conv)
                seen_indices.add(conv.get("index"))

        # 2. 极最近活跃 + 预览像真实买家消息（仅补偿：会话已打开无红点）
        for conv in all_conversations:
            idx = conv.get("index")
            if idx in seen_indices:
                continue
            if self.is_system_conversation(conv.get("buyer_name", "")):
                continue
            time_str = conv.get("time", "")
            last_msg = conv.get("last_message", "")
            if self._is_very_recent_time(time_str) and self._looks_like_buyer_preview(last_msg):
                conv = dict(conv)
                conv["detect_reason"] = "recent_preview"
                pending.append(conv)
                seen_indices.add(idx)

        if pending:
            unread_cnt = sum(1 for c in pending if c.get("unread_count", 0) > 0)
            recent_cnt = len(pending) - unread_cnt
            names = [c.get("buyer_name", "?") for c in pending[:5]]
            msg = (
                f"待处理 {len(pending)} 个会话 (未读:{unread_cnt}, 最近:{recent_cnt}) "
                f"→ {', '.join(names)}{'...' if len(pending) > 5 else ''}"
            )
            if unread_cnt > 0:
                logger.info(msg)
            else:
                logger.debug(msg)
        return pending

    async def enter_conversation(self, conversation: Dict) -> bool:
        """进入指定会话（按昵称匹配点击，避免 index 误点闲小蜜）"""
        buyer_name = conversation.get("buyer_name", "")
        if self.is_system_conversation(buyer_name):
            logger.info(f"跳过系统会话，不进入: {buyer_name}")
            return False
        try:
            await self.ensure_im_page()
            if not self.is_page_alive():
                return False

            # 优先按买家昵称精确匹配列表项，避免 index 偏移误点闲小蜜
            result = await self.page.evaluate("""
                (targetName) => {
                    const skipPatterns = ['小蜜', '通知消息', '系统消息', '闲鱼官方', '官方客服'];
                    const items = document.querySelectorAll('[class*="conversation-item--"]');
                    for (const item of items) {
                        const text = item.innerText || '';
                        let isSystem = false;
                        for (const pat of skipPatterns) {
                            if (text.includes(pat)) { isSystem = true; break; }
                        }
                        if (isSystem || item.querySelector('a[href*="alimebot"]')) continue;
                        if (!text.includes(targetName)) continue;
                        item.click();
                        return { ok: true, method: 'name' };
                    }
                    return { ok: false, reason: 'name_not_found' };
                }
            """, buyer_name)

            if not result.get('ok'):
                index = conversation.get("index", 0)
                result = await self.page.evaluate("""
                    (idx) => {
                        const skipPatterns = ['小蜜', '通知消息', '系统消息', '闲鱼官方', '官方客服'];
                        const items = document.querySelectorAll('[class*="conversation-item--"]');
                        const item = items[idx];
                        if (!item) return { ok: false, reason: 'index_out_of_range' };
                        const text = item.innerText || '';
                        for (const pat of skipPatterns) {
                            if (text.includes(pat)) return { ok: false, reason: 'system_at_index' };
                        }
                        if (item.querySelector('a[href*="alimebot"]')) {
                            return { ok: false, reason: 'alimebot_link' };
                        }
                        item.click();
                        return { ok: true, method: 'index' };
                    }
                """, index)

            if not result.get('ok'):
                logger.warning(f"无法安全进入会话 {buyer_name}: {result.get('reason')}")
                await self.ensure_im_page()
                return False

            enter_delay = Config.CONVERSATION_ENTER_DELAY
            await asyncio.sleep(enter_delay)

            url = self.page.url or ''
            if self._is_alimebot_url(url):
                logger.warning(f"进入 {buyer_name} 后跳转到客服页，已拦截")
                await self._recover_from_alimebot(url)
                return False

            try:
                await self.page.wait_for_selector('textarea, [contenteditable="true"]', timeout=3000)
            except Exception:
                url = self.page.url or ''
                if self._is_alimebot_url(url):
                    logger.warning(f"等待输入框时发现客服页: {buyer_name}")
                    await self._recover_from_alimebot(url)
                    return False
                logger.warning(f"等待输入框超时，但仍继续: {buyer_name}")

            logger.info(f"进入会话: {buyer_name}")
            return True
        except Exception as e:
            if not self.is_page_alive() or 'closed' in str(e).lower():
                logger.warning("浏览器已关闭，无法进入会话")
                return False
            logger.error(f"进入会话失败: {e}")
            await self.ensure_im_page()
            return False

    async def get_current_conversation_messages(self) -> List[Message]:
        """获取当前会话的消息列表（包括图片）"""
        try:
            await self.page.evaluate("""
                () => {
                    const main = document.querySelector('main');
                    if (main) main.scrollTop = main.scrollHeight;
                    window.scrollTo(0, document.body.scrollHeight);
                }
            """)
            await asyncio.sleep(0.8)

            # 使用JavaScript获取消息（包括图片）
            messages_data = await self.page.evaluate("""
                () => {
                    const messages = [];
                    const main = document.querySelector('main');
                    if (!main) return messages;

                    // 闲鱼系统消息关键词（下单、付款、发货等系统通知）
                    const systemMessageKeywords = [
                        '我已拍下，待付款',
                        '我已付款，等待你发货',
                        '请双方沟通及时确认价格',
                        '请包装好商品',
                        '你已发货',
                        '已发货，等待买家确认',
                        '买家已确认收货',
                        '交易成功',
                        '交易关闭',
                        '订单已取消',
                        '退款成功',
                        '申请退款',
                        '你撤回了一条消息',
                        '对方撤回了一条消息',
                        '对方正在输入',
                    ];

                    // 闲鱼消息结构: 使用 message-row 作为消息容器
                    // 通过头像位置区分买家/卖家: 头像在右边是卖家消息，头像在左边是买家消息
                    const msgRows = main.querySelectorAll('[class*="message-row--"]');

                    msgRows.forEach(row => {
                        // 获取消息内容元素
                        const contentEl = row.querySelector('[class*="message-content--"]');
                        const imageContainer = row.querySelector('[class*="image-container--"]');

                        // 通过头像位置判断发送者（更可靠，不受"已读"状态影响）
                        const avatar = row.querySelector('[class*="avatar"]');
                        let sender = 'buyer';  // 默认为买家
                        if (avatar && contentEl) {
                            const avatarRect = avatar.getBoundingClientRect();
                            const contentRect = contentEl.getBoundingClientRect();
                            // 头像在消息内容右边 = 卖家消息
                            sender = avatarRect.left > contentRect.left ? 'seller' : 'buyer';
                        }

                        // 提取图片URL（只提取原始格式，过滤掉处理过的webp预览版本）
                        const imageUrls = [];
                        if (imageContainer) {
                            const images = imageContainer.querySelectorAll('img');
                            images.forEach(img => {
                                const src = img.src || img.getAttribute('data-src');
                                if (src && src.includes('alicdn')) {
                                    // 过滤掉：占位图、缩略图、处理过的webp预览版本
                                    // 只保留原始格式（如 .heic, .jpg, .png 等，不带处理后缀）
                                    if (!src.includes('2-tps-2-2') &&
                                        !src.includes('_230x') &&
                                        !src.includes('_.webp')) {
                                        imageUrls.push(src);
                                    }
                                }
                            });
                        }

                        // 提取文本内容（去掉"已读"和"未读"标记）
                        let text = '';
                        if (contentEl) {
                            text = contentEl.innerText.replace('已读', '').replace('未读', '').trim();
                            // 如果内容只是"图片"两个字，说明是纯图片消息
                            if (text === '图片' && imageUrls.length > 0) {
                                text = '';
                            }
                        }

                        // 如果既没有文本也没有图片，跳过
                        if (!text && imageUrls.length === 0) return;

                        // 检查是否为系统消息
                        let isSystemMsg = false;
                        if (text) {
                            for (const keyword of systemMessageKeywords) {
                                if (text.includes(keyword)) {
                                    isSystemMsg = true;
                                    break;
                                }
                            }
                        }

                        messages.push({
                            sender: sender,
                            content: text,
                            is_system: isSystemMsg,
                            image_urls: imageUrls
                        });
                    });

                    return messages;
                }
            """)

            return [Message(
                sender=m["sender"],
                content=m["content"],
                is_system=m.get("is_system", False),
                image_urls=m.get("image_urls", [])
            ) for m in messages_data]

        except Exception as e:
            logger.error(f"获取消息列表失败: {e}")
            return []

    async def get_product_info(self) -> Dict:
        """获取当前会话关联的商品信息"""
        try:
            # 获取可配置的状态映射
            status_mapping_js = self._get_status_mapping_js()

            product = await self.page.evaluate(f"""
                () => {{
                    // 查找商品卡片（通常在聊天区域顶部）
                    const main = document.querySelector('main');
                    if (!main) return {{}};

                    // 尝试多种选择器查找商品卡片
                    const card = main.querySelector('a[href*="item"], [class*="product"], [class*="goods"], [class*="item-card"], [class*="order-card"]');
                    if (!card) return {{}};

                    const text = card.innerText;
                    const lines = text.split('\\n').filter(l => l.trim());

                    // 提取价格
                    let price = '';
                    const priceMatch = text.match(/[¥￥]([\\d.]+)/);
                    if (priceMatch) {{
                        price = priceMatch[1];
                    }}

                    // 订单状态映射表：从配置文件动态加载
                    const statusMapping = {status_mapping_js};
                    const orderStatusKeywords = Object.keys(statusMapping);

                    // 提取订单状态并转换为简化状态
                    let orderStatus = '';
                    for (const keyword of orderStatusKeywords) {{
                        if (text.includes(keyword)) {{
                            orderStatus = statusMapping[keyword];
                            break;
                        }}
                    }}

                    // 提取标题：取非价格、非状态的最长文本行
                    let title = '';
                    for (const line of lines) {{
                        const l = line.trim();
                        if (!l) continue;
                        if (/^[¥￥][\\d.]+/.test(l)) continue;
                        if (/^[\\d.]+$/.test(l)) continue;
                        if (l.includes('含运费')) continue;
                        if (l.startsWith('包邮') && l.length < 15) continue;
                        let isStatus = false;
                        for (const keyword of orderStatusKeywords) {{
                            if (l.includes(keyword)) {{ isStatus = true; break; }}
                        }}
                        if (isStatus && l.length < 20) continue;
                        if (l.length > title.length) title = l;
                    }}
                    // 备选：链接内标题元素
                    if (!title) {{
                        const titleEl = card.querySelector('[class*="title"], [class*="Title"], [class*="name"]');
                        if (titleEl) title = (titleEl.innerText || '').trim();
                    }}

                    return {{
                        title: title || lines[0] || '',
                        price: price,
                        order_status: orderStatus,
                        info: text
                    }};
                }}
            """)
            return product
        except Exception as e:
            logger.debug(f"获取商品信息失败: {e}")
            return {}

    async def get_user_id(self, max_retries: int = 10) -> Optional[str]:
        """
        获取当前会话的用户唯一ID（闲鱼号）

        从聊天页面的"闲鱼号"链接中提取用户ID
        链接格式: https://www.goofish.com/personal?userId=XXXXXXXXXX

        Args:
            max_retries: 最大重试次数，默认10次（每次间隔1秒）

        Returns:
            用户ID字符串，如果获取失败返回 None
        """
        for attempt in range(max_retries):
            try:
                user_id = await self.page.evaluate(r"""
                    () => {
                        const main = document.querySelector('main');
                        if (!main) return null;

                        // 查找包含 "闲鱼号" 的链接
                        const links = main.querySelectorAll('a[href*="personal?userId="]');
                        for (const link of links) {
                            const href = link.href || link.getAttribute('href');
                            if (href) {
                                const match = href.match(/userId=(\d+)/);
                                if (match) {
                                    return match[1];
                                }
                            }
                        }

                        // 备选：查找所有链接，找包含 userId 参数的
                        const allLinks = main.querySelectorAll('a');
                        for (const link of allLinks) {
                            const href = link.href || link.getAttribute('href');
                            if (href && href.includes('userId=')) {
                                const match = href.match(/userId=(\d+)/);
                                if (match) {
                                    return match[1];
                                }
                            }
                        }

                        return null;
                    }
                """)

                if user_id:
                    logger.debug(f"获取到用户ID: {user_id}")
                    return user_id

                # 未获取到，等待后重试
                if attempt < max_retries - 1:
                    await asyncio.sleep(1)

            except Exception as e:
                logger.error(f"获取用户ID失败: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(1)

        logger.warning(f"获取用户ID失败，已重试 {max_retries} 次")
        return None

    async def get_item_id(self, max_retries: int = 10) -> Optional[str]:
        """
        获取当前会话关联的商品ID

        从商品卡片链接中提取商品ID
        链接格式: https://www.goofish.com/item?id=XXXXXXXXXX

        Args:
            max_retries: 最大重试次数，默认10次（每次间隔1秒）

        Returns:
            商品ID字符串，如果获取失败返回 None
        """
        for attempt in range(max_retries):
            if not self.is_page_alive():
                logger.warning("浏览器已关闭，停止获取商品ID")
                return None
            try:
                item_id = await self.page.evaluate(r"""
                    () => {
                        const main = document.querySelector('main');
                        if (!main) return null;

                        // 查找商品链接
                        const itemLink = main.querySelector('a[href*="item?id="], a[href*="item.htm?id="]');
                        if (itemLink) {
                            const href = itemLink.href || itemLink.getAttribute('href');
                            if (href) {
                                const match = href.match(/[?&]id=(\d+)/);
                                if (match) {
                                    return match[1];
                                }
                            }
                        }

                        // 备选：查找所有包含 item 和 id 的链接
                        const allLinks = main.querySelectorAll('a[href*="item"]');
                        for (const link of allLinks) {
                            const href = link.href || link.getAttribute('href');
                            if (href) {
                                const match = href.match(/[?&]id=(\d+)/);
                                if (match) {
                                    return match[1];
                                }
                            }
                        }

                        return null;
                    }
                """)

                if item_id:
                    logger.debug(f"获取到商品ID: {item_id}")
                    return item_id

                # 未获取到，等待后重试
                if attempt < max_retries - 1:
                    await asyncio.sleep(1)

            except Exception as e:
                if not self.is_page_alive() or 'closed' in str(e).lower():
                    logger.warning("浏览器已关闭，停止获取商品ID")
                    return None
                logger.error(f"获取商品ID失败: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(1)

        logger.debug("未能获取商品ID（可能是已完成交易的会话）")
        return None

    async def send_message(self, content: str) -> bool:
        """发送消息"""
        max_retries = 3

        for attempt in range(max_retries):
            try:
                # 等待输入框加载（多种选择器尝试）
                input_selectors = [
                    'textarea[placeholder*="输入"]',
                    'textarea[placeholder*="消息"]',
                    'textarea',
                    '[contenteditable="true"]',
                    '[class*="input"][class*="message"]',
                    '[class*="editor"]',
                    'div[class*="textarea"]',
                ]

                input_elem = None
                for selector in input_selectors:
                    input_elem = await self.page.query_selector(selector)
                    if input_elem:
                        logger.debug(f"找到输入框，选择器: {selector}")
                        break

                if not input_elem:
                    if attempt < max_retries - 1:
                        logger.warning(f"未找到消息输入框，重试 {attempt + 1}/{max_retries}")
                        await asyncio.sleep(1)
                        continue
                    else:
                        logger.error("未找到消息输入框，已达最大重试次数")
                        return False

                await input_elem.click()
                await asyncio.sleep(0.2)
                await input_elem.fill(content)
                await asyncio.sleep(0.2)

                # 点击发送按钮或按回车
                send_selectors = [
                    '[class*="send-btn"]',
                    '[class*="send"][class*="button"]',
                    'button:has-text("发送")',
                    '[class*="btn"]:has-text("发送")',
                ]

                send_btn = None
                for selector in send_selectors:
                    send_btn = await self.page.query_selector(selector)
                    if send_btn:
                        break

                if send_btn:
                    await send_btn.click()
                else:
                    await input_elem.press("Enter")

                await asyncio.sleep(0.8)

                # 验证消息是否出现在聊天区
                snippet = content[:20].replace('"', '')
                if snippet:
                    appeared = await self.page.evaluate("""
                        (snippet) => document.querySelector('main')?.innerText.includes(snippet) || false
                    """, snippet)
                    if not appeared:
                        logger.warning(f"发送后未在聊天区找到消息片段，可能未成功: {snippet}")
                        if attempt < max_retries - 1:
                            continue
                        return False

                logger.info(f"消息已发送: {content[:50]}...")
                return True

            except Exception as e:
                if attempt < max_retries - 1:
                    logger.warning(f"发送消息尝试失败: {e}，重试 {attempt + 1}/{max_retries}")
                    await asyncio.sleep(1)
                else:
                    logger.error(f"发送消息失败: {e}")
                    return False

        return False

    async def _click_selling_tab(self) -> bool:
        """个人主页切换到「在售」标签"""
        try:
            return await self.page.evaluate("""
                () => {
                    const els = document.querySelectorAll('div, span, a, button, li');
                    for (const el of els) {
                        const t = (el.innerText || '').trim();
                        if (t === '在售' || t === '在卖' || t === '发布中' || t === '宝贝') {
                            el.click();
                            return true;
                        }
                    }
                    return false;
                }
            """)
        except Exception:
            return False

    async def fetch_my_selling_items(self) -> List[Dict]:
        """仅从当前登录账号的个人主页抓取商品（不抓首页/管理页）"""
        try:
            url = Config.PERSONAL_PAGE_URL.split('?')[0] if '?' in Config.PERSONAL_PAGE_URL else Config.PERSONAL_PAGE_URL
            if not url.endswith('/personal'):
                url = 'https://www.goofish.com/personal'
            logger.info(f"打开个人主页: {url}")
            await self.page.goto(url, wait_until="domcontentloaded", timeout=25000)
            await asyncio.sleep(2.5)

            if await self._click_selling_tab():
                logger.info("已切换到「在售」标签")
                await asyncio.sleep(1.5)

            await self._scroll_page_for_items(8)
            items = await self._parse_item_cards_on_page()
            logger.info(f"从个人主页抓取到 {len(items)} 个商品")
            return items
        except Exception as e:
            logger.error(f"抓取个人主页商品失败: {e}")
            return []

    async def _scroll_page_for_items(self, times: int = 5):
        for _ in range(times):
            await self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(1.2)

    async def _parse_item_cards_on_page(self) -> List[Dict]:
        """从当前页面解析商品卡片"""
        return await self.page.evaluate(r"""
            () => {
                const map = new Map();
                const links = document.querySelectorAll('a[href*="item?id="], a[href*="item.htm?id="], a[href*="/item/"]');
                for (const a of links) {
                    const href = a.href || a.getAttribute('href') || '';
                    const m = href.match(/[?&/]id=(\d+)/) || href.match(/item\/(\d+)/);
                    if (!m) continue;
                    const id = m[1];
                    let node = a;
                    for (let i = 0; i < 5 && node.parentElement; i++) {
                        node = node.parentElement;
                    }
                    const text = (node.innerText || a.innerText || '').trim();
                    if (!text) continue;
                    const lines = text.split('\n').map(s => s.trim()).filter(Boolean);
                    let title = '';
                    let price = '';
                    for (const line of lines) {
                        if (!price) {
                            const pm = line.match(/[¥￥]\s*([\d.]+)/);
                            if (pm) { price = pm[1]; continue; }
                        }
                        if (line.length > 4 && !/^[¥￥]/.test(line) && !/^\d+$/.test(line)
                            && !line.includes('想要') && !line.includes('浏览')) {
                            if (line.length > title.length) title = line;
                        }
                    }
                    if (!title && lines.length) title = lines[0];
                    const prev = map.get(id);
                    if (!prev || (title && title.length > (prev.title || '').length)) {
                        map.set(id, { item_id: id, title: title.slice(0, 255), price: price || '' });
                    }
                }
                return Array.from(map.values());
            }
        """)

    async def fetch_item_from_url(self, url: str) -> Optional[Dict]:
        """从单个商品链接抓取标题和价格（与 GUI 同步逻辑一致）"""
        try:
            import re
            m = re.search(r'[?&]id=(\d+)', url)
            if not m:
                m = re.search(r'item/(\d+)', url)
            if not m:
                return None
            item_id = m.group(1)
            await self.page.goto(url, wait_until="domcontentloaded", timeout=25000)
            await asyncio.sleep(2)
            result = await self.page.evaluate("""
                () => {
                    let description = '';
                    let price = '';
                    const descEls = document.querySelectorAll('[class*="ItemDesc--"], [class*="itemDesc"], [class*="goods-desc"]');
                    for (const el of descEls) {
                        const txt = (el.innerText || '').trim();
                        if (txt.length > description.length) description = txt;
                    }
                    if (!description) {
                        const title = document.title || '';
                        if (title.includes('_闲鱼') || title.includes('闲鱼')) {
                            description = title.replace(/_闲鱼.*$/, '').replace(/-闲鱼.*$/, '').trim();
                        }
                    }
                    const bodyText = document.body.innerText || '';
                    const pm = bodyText.match(/[¥￥]\\s*([\\d.]+)/);
                    if (pm) price = pm[1];
                    return { description, price };
                }
            """)
            title = (result.get('description') or '').replace('\n', ' ').strip()
            if not title:
                return None
            return {
                'item_id': item_id,
                'title': title[:255],
                'price': result.get('price') or '',
            }
        except Exception as e:
            logger.error(f"抓取商品详情失败: {e}")
            return None

    async def go_back_to_list(self):
        """回到 IM 会话列表（直接导航，避免误点闲小蜜）"""
        await self.ensure_im_page()
