"""清空并重置女装店铺演示数据（products / users / user_sessions / conversation_history / service_metrics）"""
from datetime import datetime, timedelta
import random

from db_manager import db_manager

PRODUCTS = [
    ("1058694558193", "白色100%亚麻阔腿裤 M码 | 松紧腰 | 垂感好 | 包邮", "99", "现货在售，可直接拍。议价可小刀，不包邮地区请先看运费。"),
    ("1058694558194", "法式复古碎花连衣裙 收腰显瘦 A字裙 春夏", "128", "均码适合85-115斤，面料透气不闷汗。"),
    ("1058694558195", "韩系宽松针织开衫 薄款空调衫 米白色", "89", "软软糯糯不扎皮肤，搭配吊带或连衣裙都好看。"),
    ("1058694558196", "高腰直筒牛仔裤 浅蓝色 显瘦显腿长", "118", "弹力面料，S/M/L可选，详情页有尺码表。"),
    ("1058694558197", "真丝质感衬衫 通勤百搭 香槟色", "138", "免烫好打理，适合上班约会，轻微色差以实物为准。"),
    ("1058694558198", "棉麻休闲西装外套 薄款 卡其色", "158", "春秋可穿，版型挺括，内搭T恤或衬衫均可。"),
    ("1058694558199", "黑色吊带背心 带胸垫 内搭外穿", "49", "冰丝面料，夏天必备，两件包邮更划算。"),
    ("1058694558200", "格子半身A字裙 高腰 防走光", "79", "学院风百搭，配衬衫或针织都合适。"),
    ("1058694558201", "羊毛混纺大衣 双面呢 燕麦色", "298", "秋冬款，保暖不臃肿，支持七天无理由。"),
    ("1058694558202", "运动休闲束脚裤 灰色 抽绳", "69", "居家外出都可，面料柔软有垂感。"),
    ("1058694558203", "蕾丝拼接打底衫 半高领 黑色", "59", "贴身不勒，叠穿神器，建议手洗。"),
    ("1058694558204", "泡泡袖方领上衣 纯欲风 白色", "88", "拍照很出片，微透建议穿浅色内衣。"),
    ("1058694558205", "复古灯芯绒半裙 棕色 秋冬", "95", "A字版型遮胯，搭配 boots 很好看。"),
    ("1058694558206", "轻薄防晒衬衫 长袖 天空蓝", "76", "UPF50+，夏天防晒必备，可当空调衫。"),
    ("1058694558207", "针织包臀连衣裙 修身 黑色", "109", "聚会约会款，有弹力，按平时尺码拍即可。"),
]

BUYERS = [
    {"buyer_name": "小婉爱吃草莓", "user_id": "uid_1001", "is_whitelist": 0, "conv_id": "conv_seed_1001"},
    {"buyer_name": "温柔的小姐姐", "user_id": "uid_1002", "is_whitelist": 1, "conv_id": "conv_seed_1002"},
    {"buyer_name": "阳光女孩88", "user_id": "uid_1003", "is_whitelist": 0, "conv_id": "conv_seed_1003"},
    {"buyer_name": "教堂淡定的帝王螺", "user_id": "uid_1004", "is_whitelist": 0, "conv_id": "conv_seed_1004"},
    {"buyer_name": "时尚达人Lisa", "user_id": "uid_1005", "is_whitelist": 1, "conv_id": "conv_seed_1005"},
    {"buyer_name": "砍价小能手", "user_id": "uid_1006", "is_whitelist": 0, "conv_id": "conv_seed_1006"},
    {"buyer_name": "通勤OL陈女士", "user_id": "uid_1007", "is_whitelist": 0, "conv_id": "conv_seed_1007"},
    {"buyer_name": "爱穿搭的喵酱", "user_id": "uid_1008", "is_whitelist": 0, "conv_id": "conv_seed_1008"},
]

SESSIONS = [
    ("uid_1001", "1058694558193", "小婉爱吃草莓", "白色100%亚麻阔腿裤", "conv_seed_1001", "咨询中", "new"),
    ("uid_1002", "1058694558194", "温柔的小姐姐", "法式复古碎花连衣裙", "conv_seed_1002", "已付款", "returning"),
    ("uid_1003", "1058694558195", "阳光女孩88", "韩系宽松针织开衫", "conv_seed_1003", "待付款", "new"),
    ("uid_1004", "1058694558193", "教堂淡定的帝王螺", "白色100%亚麻阔腿裤", "conv_seed_1004", "咨询中", "new"),
    ("uid_1005", "1058694558197", "时尚达人Lisa", "真丝质感衬衫", "conv_seed_1005", "已发货", "returning"),
    ("uid_1006", "1058694558199", "砍价小能手", "黑色吊带背心", "conv_seed_1006", "咨询中", "new"),
    ("uid_1007", "1058694558198", "通勤OL陈女士", "棉麻休闲西装外套", "conv_seed_1007", "已完成", "returning"),
    ("uid_1008", "1058694558204", "爱穿搭的喵酱", "泡泡袖方领上衣", "conv_seed_1008", "已付款", "new"),
    ("uid_1001", "1058694558200", "小婉爱吃草莓", "格子半身A字裙", "conv_seed_1001b", "咨询中", "returning"),
    ("uid_1005", "1058694558207", "时尚达人Lisa", "针织包臀连衣裙", "conv_seed_1005b", "待付款", "returning"),
]

CONVERSATIONS = [
    ("教堂淡定的帝王螺", "conv_seed_1004", [
        ("user", "这件商品在售吗"),
        ("assistant", "在的亲～白色亚麻阔腿裤现货在售，M码松紧腰，垂感很好，包邮可以直接拍哦～"),
        ("user", "能便宜点吗"),
        ("assistant", "价格已经很有性价比啦，99包邮，质量很好的亚麻面料，可以小刀一点点～"),
    ]),
    ("小婉爱吃草莓", "conv_seed_1001", [
        ("user", "请问M码适合多高多重穿？"),
        ("assistant", "M码适合160cm、90-110斤，松紧腰设计，穿着舒适不勒～"),
        ("user", "好的，我拍啦"),
        ("assistant", "感谢亲的支持！今天下单今天发，有问题随时联系我～"),
    ]),
    ("温柔的小姐姐", "conv_seed_1002", [
        ("user", "这条碎花裙还有吗？"),
        ("assistant", "有的亲，法式复古碎花连衣裙现货，均码适合85-115斤～"),
        ("user", "面料会不会透？"),
        ("assistant", "面料是透气不透肉的，夏天穿很凉快，建议穿浅色内衣哦～"),
    ]),
    ("阳光女孩88", "conv_seed_1003", [
        ("user", "开衫是什么材质的？"),
        ("assistant", "软软糯糯的针织面料，不扎皮肤，薄款空调衫，米白色很百搭～"),
    ]),
    ("时尚达人Lisa", "conv_seed_1005", [
        ("user", "衬衫是免烫的吗？"),
        ("assistant", "是的亲，真丝质感免烫好打理，香槟色通勤百搭，轻微色差以实物为准～"),
        ("user", "什么时候发货？"),
        ("assistant", "已付款的话今天内发出，顺丰包邮～"),
    ]),
    ("砍价小能手", "conv_seed_1006", [
        ("user", "两件吊带能包邮吗？"),
        ("assistant", "两件可以包邮哦亲，冰丝面料夏天必备，带胸垫可外穿～"),
        ("user", "最低多少？"),
        ("assistant", "单件49，两件88包邮，已经很划算啦～"),
    ]),
    ("通勤OL陈女士", "conv_seed_1007", [
        ("user", "西装外套偏码吗？"),
        ("assistant", "版型挺括，按平时尺码拍即可，卡其色春秋百搭～"),
        ("user", "收到啦，质量很好"),
        ("assistant", "谢谢亲的好评！欢迎下次再来～"),
    ]),
    ("爱穿搭的喵酱", "conv_seed_1008", [
        ("user", "泡泡袖上衣会显壮吗？"),
        ("assistant", "方领设计很显瘦哦，泡泡袖拍照很出片，微透建议穿浅色内衣～"),
    ]),
]

METRIC_DIALOGS = [
    ("教堂淡定的帝王螺", "uid_1004", "1058694558193", "咨询中", "这件商品在售吗", "在的亲～白色亚麻阔腿裤现货在售，M码松紧腰，包邮可以直接拍哦～", 4200),
    ("小婉爱吃草莓", "uid_1001", "1058694558193", "咨询中", "M码适合多高多重？", "160cm、90-110斤都可以，松紧腰设计～", 3800),
    ("温柔的小姐姐", "uid_1002", "1058694558194", "已付款", "碎花裙还有吗？", "有的亲，法式复古碎花连衣裙现货～", 5100),
    ("阳光女孩88", "uid_1003", "1058694558195", "待付款", "开衫是什么材质？", "软软糯糯针织面料，薄款空调衫～", 4500),
    ("时尚达人Lisa", "uid_1005", "1058694558197", "已发货", "什么时候发货？", "今天内发出，顺丰包邮～", 3200),
    ("砍价小能手", "uid_1006", "1058694558199", "咨询中", "两件能包邮吗？", "两件88包邮哦亲～", 6800),
    ("通勤OL陈女士", "uid_1007", "1058694558198", "已完成", "西装偏码吗？", "按平时尺码拍即可，卡其色百搭～", 2900),
    ("爱穿搭的喵酱", "uid_1008", "1058694558204", "已付款", "会显壮吗？", "方领设计显瘦，拍照很出片～", 4100),
    ("教堂淡定的帝王螺", "uid_1004", "1058694558193", "咨询中", "能便宜点吗", "可以小刀一点点，99包邮已经很划算～", 5500),
    ("小婉爱吃草莓", "uid_1001", "1058694558200", "咨询中", "A字裙有内衬吗？", "有的亲，防走光设计，学院风百搭～", 3600),
    ("时尚达人Lisa", "uid_1005", "1058694558207", "待付款", "包臀裙有弹力吗？", "有弹力哦，聚会约会款，按平时尺码拍～", 4800),
    ("温柔的小姐姐", "uid_1002", "1058694558194", "已付款", "面料会不会透？", "透气不透肉，建议穿浅色内衣～", 3900),
]

INACTIVE_MSG = "亲，还有什么想了解的吗？尺码、发货、搭配都可以问我哦～"


def _ts(days_ago: int, hour: int, minute: int) -> datetime:
    base = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
    return base - timedelta(days=days_ago)


def clear_all():
    with db_manager.connection.cursor() as c:
        c.execute("DELETE FROM service_metrics")
        c.execute("DELETE FROM conversation_history")
        c.execute("DELETE FROM user_sessions")
        c.execute("DELETE FROM users")
        c.execute("DELETE FROM products")
    db_manager.connection.commit()


def seed_products():
    for item_id, title, price, notes in PRODUCTS:
        db_manager.add_or_update_product(item_id, title, price, notes)


def seed_users():
    with db_manager.connection.cursor() as c:
        for b in BUYERS:
            c.execute(
                "INSERT INTO users (buyer_name, coze_conversation_id, is_whitelist) VALUES (%s, %s, %s)",
                (b["buyer_name"], b["conv_id"], b["is_whitelist"]),
            )
    db_manager.connection.commit()


def seed_sessions():
    with db_manager.connection.cursor() as c:
        for i, (uid, item_id, name, title, conv_id, status, ctype) in enumerate(SESSIONS):
            ts = _ts(i % 5, 10 + i, (i * 7) % 60)
            c.execute(
                """INSERT INTO user_sessions
                   (user_id, item_id, buyer_name, product_title, conversation_id,
                    order_status, customer_type, last_message_at, inactive_sent)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 0)""",
                (uid, item_id, name, title[:15], conv_id, status, ctype, ts),
            )
    db_manager.connection.commit()


def seed_conversations():
    with db_manager.connection.cursor() as c:
        for buyer_name, conv_id, messages in CONVERSATIONS:
            for j, (role, content) in enumerate(messages):
                ts = _ts(j % 3, 14 + j, (j * 11) % 60)
                c.execute(
                    """INSERT INTO conversation_history
                       (buyer_name, role, content, coze_conversation_id, created_at)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (buyer_name, role, content, conv_id, ts),
                )
    db_manager.connection.commit()


def seed_metrics():
    with db_manager.connection.cursor() as c:
        # 近 7 天自动回复记录
        for day in range(6, -1, -1):
            daily = random.sample(METRIC_DIALOGS, k=min(4 + day % 3, len(METRIC_DIALOGS)))
            for i, (name, uid, item_id, status, msg, reply, base_ms) in enumerate(daily):
                ts = _ts(day, 9 + i * 2, random.randint(0, 59))
                c.execute(
                    """INSERT INTO service_metrics
                       (event_type, user_id, buyer_name, item_id, order_status,
                        response_ms, is_auto, buyer_msg, bot_reply, created_at)
                       VALUES ('reply', %s, %s, %s, %s, %s, 1, %s, %s, %s)""",
                    (uid, name, item_id, status, base_ms + random.randint(-500, 800), msg, reply, ts),
                )
            if day % 2 == 0:
                b = random.choice(BUYERS)
                ts = _ts(day, 20, 30)
                c.execute(
                    """INSERT INTO service_metrics
                       (event_type, user_id, buyer_name, response_ms, is_auto, bot_reply, created_at)
                       VALUES ('inactive', %s, %s, 0, 1, %s, %s)""",
                    (b["user_id"], b["buyer_name"], INACTIVE_MSG, ts),
                )
            if day % 3 == 0:
                b = random.choice(BUYERS)
                ts = _ts(day, 15, 45)
                c.execute(
                    """INSERT INTO service_metrics
                       (event_type, user_id, buyer_name, buyer_msg, created_at)
                       VALUES ('merge', %s, %s, '在吗在吗', %s)""",
                    (b["user_id"], b["buyer_name"], ts),
                )
        # 今日额外几条，保证看板有数据
        for name, uid, item_id, status, msg, reply, base_ms in METRIC_DIALOGS[:5]:
            ts = datetime.now() - timedelta(minutes=random.randint(10, 120))
            c.execute(
                """INSERT INTO service_metrics
                   (event_type, user_id, buyer_name, item_id, order_status,
                    response_ms, is_auto, buyer_msg, bot_reply, created_at)
                   VALUES ('reply', %s, %s, %s, %s, %s, 1, %s, %s, %s)""",
                (uid, name, item_id, status, base_ms, msg, reply, ts),
            )
    db_manager.connection.commit()


def run_seed_women_shop() -> dict:
    """清空并写入女装店铺全套演示数据，供 Web 控制台或命令行调用。"""
    db_manager._ensure_connection()
    db_manager.init_tables()
    clear_all()
    seed_products()
    seed_users()
    seed_sessions()
    seed_conversations()
    seed_metrics()
    stats = {}
    with db_manager.connection.cursor() as c:
        for table in ("products", "users", "user_sessions", "conversation_history", "service_metrics"):
            c.execute(f"SELECT COUNT(*) AS cnt FROM {table}")
            stats[table] = c.fetchone()["cnt"]
    return stats


def main():
    if not db_manager.connect():
        raise SystemExit("数据库连接失败")

    print("清空旧数据并写入女装店铺演示数据...")
    stats = run_seed_women_shop()

    for table, cnt in stats.items():
        print(f"  {table}: {cnt} 条")

    db_manager.close()
    print("女装店铺演示数据已全部写入完成。")


if __name__ == "__main__":
    main()
