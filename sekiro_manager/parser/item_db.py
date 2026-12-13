"""Sekiro item ID categories, verified Param IDs, and area/map name mappings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


ITEM_TYPE_EMPTY = 0x00000000
ITEM_TYPE_WEAPON = 0x80000000
ITEM_TYPE_ARMOR = 0x90000000
ITEM_TYPE_GOOD = 0xB0000000

CATEGORY_LABELS = {
    "weapon": "武器 / 义手 / 招式",
    "armor": "外貌 / 装束",
    "good": "道具 / 物品",
    "unknown": "未知分类",
}

SEKIRO_AREA_MAP: Dict[int, str] = {
    1000: "平田宅邸",
    1100: "苇名城 城邑",
    1110: "苇名城 主城",
    1120: "苇名城 贮水城区",
    1300: "地牢 / 弃牢",
    1500: "苇名之底",
    1700: "坠落之谷",
    2000: "金刚山 仙峰寺",
    2500: "源之宫",
}


def lookup_area_name(area_code: int, map_hex: int = 0) -> str:
    """Resolve Sekiro USER_DATA010 area_code and packed map_hex to a Chinese area name."""
    if area_code in SEKIRO_AREA_MAP:
        return SEKIRO_AREA_MAP[area_code]
    if map_hex and map_hex != 0xFFFFFFFF:
        m_major = (map_hex >> 24) & 0xFF
        m_minor = (map_hex >> 16) & 0xFF
        fallback_by_map = {
            (10, 0): "平田宅邸",
            (11, 0): "苇名城 城邑",
            (11, 1): "苇名城 主城",
            (11, 2): "苇名城 贮水城区",
            (13, 0): "地牢 / 弃牢",
            (15, 0): "苇名之底",
            (17, 0): "坠落之谷",
            (20, 0): "金刚山 仙峰寺",
            (25, 0): "源之宫",
        }
        if (m_major, m_minor) in fallback_by_map:
            return fallback_by_map[(m_major, m_minor)]
        return f"区域 m{m_major:02d}_{m_minor:02d}"
    return "未知区域"


@dataclass(frozen=True)
class ItemInfo:
    raw_id: int
    type_mask: int
    param_id: int
    category: str
    category_cn: str
    subcategory: str
    name_cn: str
    name_en: str
    is_known: bool = True


# Verified Sekiro EquipParamGoods row IDs (from real S0000.sl2 + GameParam)
_GOODS_DB: Dict[int, tuple[str, str, str]] = {
    # System / Special Quick Slots
    94: ("系统动作：血文字录制", "System: Blood Message Pose", "系统动作"),
    95: ("系统动作：残影呼唤", "System: Remnant Call Pose", "系统动作"),
    1000: ("纸人", "Spirit Emblem", "忍具消耗"),
    1100: ("回生之力", "Resurrection Power", "系统标记"),
    1110: ("临时回生之力", "Temporary Resurrection Power", "系统标记"),
    # Story & Key Items (2000~2999)
    2000: ("回生之术", "Resurrection Technique", "系统标记"),
    2300: ("楔丸 (右手持刀解锁)", "Right-hand Katana Unlock", "系统标记"),
    2310: ("忍者义手 (左手解锁)", "Left-hand Prosthetic Unlock", "系统标记"),
    2390: ("夜视 (系统标记)", "Night Vision Flag", "系统标记"),
    2400: ("不死斩", "Mortal Blade", "核心解锁"),
    2420: ("水生呼吸术", "Mibu Breathing Technique", "忍术/秘传"),
    2450: ("对空忍杀技法书", "Anti-air Deathblow Text", "秘籍"),
    2461: ("飞渡浮舟技法书", "Floating Passage Text", "秘籍"),
    2470: ("被动强化：忍者之药理知识·丙", "Medicine Effect UP (C)", "秘籍"),
    2471: ("被动强化：忍者之药理知识·丁", "Medicine Effect UP (D)", "秘籍"),
    2500: ("馨香水莲", "Lotus of the Palace", "关键道具"),
    2501: ("结宿之石", "Shelter Stone", "关键道具"),
    2502: ("常樱香木", "Aromatic Branch", "关键道具"),
    2503: ("常樱之花", "Aromatic Flower", "关键道具"),
    2920: ("忍者招式秘籍", "Shinobi Esoteric Text", "秘籍"),
    2921: ("忍者义手招式秘籍", "Prosthetic Esoteric Text", "秘籍"),
    2922: ("苇名流秘籍", "Ashina Esoteric Text", "秘籍"),
    2923: ("仙峰寺拳法秘籍", "Senpou Esoteric Text", "秘籍"),
    2924: ("秘传·苇名无心流秘籍", "Mushin Esoteric Text", "秘籍"),
    2930: ("龙咳治疗解禁", "Dragonrot Cure Unlock", "系统解锁"),
    # Healing, Cures & Buffs (3000~3999)
    3000: ("伤药葫芦", "Healing Gourd", "恢复道具"),
    3001: ("伤药葫芦 (空)", "Healing Gourd (Empty)", "恢复道具"),
    3020: ("药丸", "Pellet", "恢复道具"),
    3040: ("噬神", "Divine Grass", "恢复道具"),
    3051: ("赤成珠", "Red Lump", "特殊道具"),
    3060: ("牡丹饼", "Sweet Rice Ball", "特殊恢复"),
    3200: ("解毒粉", "Antidote Powder", "异常解除"),
    3210: ("灭火粉", "Dousing Powder", "异常解除"),
    3211: ("赤备灭火粉", "Ministry Dousing Powder", "异常解除"),
    3220: ("驱怖粉", "Pacifying Agent", "异常解除"),
    3230: ("鳗鱼胆", "Eel Liver", "异常解除"),
    3250: ("中毒药", "Contact Medicine", "特殊道具"),
    3290: ("咬物", "Bite Down", "特殊道具"),
    3350: ("哼将之降灵", "Ako's Spiritfall", "降灵"),
    3360: ("夜叉戮之降灵", "Yashariku's Spiritfall", "降灵"),
    3370: ("哈将之降灵", "Ungo's Spiritfall", "降灵"),
    3380: ("刚躯之降灵", "Gokan's Spiritfall", "降灵"),
    3390: ("月隐之降灵", "Gachiin's Spiritfall", "降灵"),
    3400: ("哼将糖", "Ako's Sugar", "糖果"),
    3410: ("夜叉戮糖", "Yashariku's Sugar", "糖果"),
    3420: ("哈将糖", "Ungo's Sugar", "糖果"),
    3430: ("刚躯糖", "Gokan's Sugar", "糖果"),
    3440: ("月隐糖", "Gachiin's Sugar", "糖果"),
    3450: ("神之飞雪", "Divine Confetti", "强化道具"),
    3500: ("陶片", "Ceramic Shard", "忍具辅助"),
    3510: ("灰烬团", "Fistful of Ash", "忍具辅助"),
    3520: ("油", "Oil", "投掷物"),
    3530: ("鸣种", "Snap Seed", "特殊道具"),
    3600: ("招财壬生气球", "Mibu Balloon of Wealth", "气球"),
    3610: ("招魂壬生气球", "Mibu Balloon of Soul", "气球"),
    3620: ("招物壬生气球", "Mibu Balloon of Possession", "气球"),
    3630: ("招纸人壬生气球", "Mibu Balloon of Spirit", "气球"),
    3720: ("襁褓地藏", "Bundled Jizo Statue", "回生道具"),
    3900: ("寄鹰筒", "Nightjar Monocular", "探索道具"),
    3980: ("归佛", "Homeward Idol", "传送道具"),
    3990: ("幻廊之铃", "Illusive Hall Bell", "探索道具"),
    # Prayer Necklaces (4100~4109)
    4000: ("佛珠 (碎片)", "Prayer Bead", "佛珠碎片"),
    4100: ("第 1 串佛珠串", "1st Prayer Necklace", "佛珠串"),
    4101: ("第 2 串佛珠串", "2nd Prayer Necklace", "佛珠串"),
    4102: ("第 3 串佛珠串", "3rd Prayer Necklace", "佛珠串"),
    4103: ("第 4 串佛珠串", "4th Prayer Necklace", "佛珠串"),
    4104: ("第 5 串佛珠串", "5th Prayer Necklace", "佛珠串"),
    4105: ("第 6 串佛珠串", "6th Prayer Necklace", "佛珠串"),
    4106: ("第 7 串佛珠串", "7th Prayer Necklace", "佛珠串"),
    4107: ("第 8 串佛珠串", "8th Prayer Necklace", "佛珠串"),
    4108: ("第 9 串佛珠串", "9th Prayer Necklace", "佛珠串"),
    4109: ("第 10 串佛珠串", "10th Prayer Necklace", "佛珠串"),
    # Coin Purses, Memories (52xx) & Remnants (53xx)
    5100: ("龙之舞乐面具", "Dancing Dragon Mask", "贵重物品"),
    5200: ("战斗记忆：鬼形部", "Memory: Gyoubu Oniwa", "战斗记忆"),
    5201: ("战斗记忆：幻影之蝶", "Memory: Lady Butterfly", "战斗记忆"),
    5202: ("战斗记忆：苇名弦一郎", "Memory: Genichiro Ashina", "战斗记忆"),
    5203: ("战斗记忆：屏风猿猴", "Memory: Folding Screen Monkeys", "战斗记忆"),
    5204: ("战斗记忆：狮子猿", "Memory: Guardian Ape", "战斗记忆"),
    5205: ("战斗记忆：幻影破戒僧", "Memory: Corrupted Monk", "战斗记忆"),
    5206: ("战斗记忆：巨型忍者 枭", "Memory: Great Shinobi Owl", "战斗记忆"),
    5207: ("战斗记忆：义父", "Memory: Owl (Father)", "战斗记忆"),
    5208: ("战斗记忆：宫内破戒僧", "Memory: True Corrupted Monk", "战斗记忆"),
    5209: ("战斗记忆：樱龙", "Memory: Divine Dragon", "战斗记忆"),
    5210: ("战斗记忆：怨恨之鬼", "Memory: Demon of Hatred", "战斗记忆"),
    5211: ("战斗记忆：剑圣 苇名一心", "Memory: Saint Isshin", "战斗记忆"),
    5212: ("战斗记忆：苇名一心（修罗）", "Memory: Isshin Ashina", "战斗记忆"),
    5213: ("战斗记忆：无首狮子猿", "Memory: Headless Ape", "战斗记忆"),
    5220: ("战斗记忆：心中的弦一郎", "Memory: Inner Genichiro", "战斗记忆"),
    5221: ("战斗记忆：心中的义父", "Memory: Inner Father", "战斗记忆"),
    5222: ("战斗记忆：心中的一心", "Memory: Inner Isshin", "战斗记忆"),
    5300: ("战斗残滓：鬼形部", "Remnant: Gyoubu Oniwa", "战斗记忆/残滓"),
    5301: ("战斗残滓：幻影之蝶", "Remnant: Lady Butterfly", "战斗记忆/残滓"),
    5302: ("战斗残滓：苇名弦一郎", "Remnant: Genichiro Ashina", "战斗记忆/残滓"),
    5303: ("战斗残滓：屏风猿猴", "Remnant: Folding Screen Monkeys", "战斗记忆/残滓"),
    5304: ("战斗残滓：狮子猿", "Remnant: Guardian Ape", "战斗记忆/残滓"),
    5305: ("战斗残滓：幻影破戒僧", "Remnant: Corrupted Monk", "战斗记忆/残滓"),
    5306: ("战斗残滓：巨型忍者 枭", "Remnant: Great Shinobi Owl", "战斗记忆/残滓"),
    5307: ("战斗残滓：义父", "Remnant: Owl (Father)", "战斗记忆/残滓"),
    5308: ("战斗残滓：宫内破戒僧", "Remnant: True Corrupted Monk", "战斗记忆/残滓"),
    5309: ("战斗残滓：樱龙", "Remnant: Divine Dragon", "战斗记忆/残滓"),
    5310: ("战斗残滓：怨恨之鬼", "Remnant: Demon of Hatred", "战斗记忆/残滓"),
    5311: ("战斗残滓：剑圣 苇名一心", "Remnant: Saint Isshin", "战斗记忆/残滓"),
    5312: ("战斗残滓：苇名一心（修罗）", "Remnant: Isshin Ashina", "战斗记忆/残滓"),
    5313: ("战斗残滓：无首狮子猿", "Remnant: Headless Ape", "战斗记忆/残滓"),
    5320: ("战斗残滓：心中的弦一郎", "Remnant: Inner Genichiro", "战斗记忆/残滓"),
    5321: ("战斗残滓：心中的义父", "Remnant: Inner Father", "战斗记忆/残滓"),
    5322: ("战斗残滓：心中的一心", "Remnant: Inner Isshin", "战斗记忆/残滓"),
    5500: ("舞乐面具碎片·右", "Mask Fragment: Right", "贵重物品"),
    5501: ("舞乐面具碎片·龙", "Mask Fragment: Dragon", "贵重物品"),
    5502: ("舞乐面具碎片·左", "Mask Fragment: Left", "贵重物品"),
    5600: ("龙胤露滴", "Dragon's Blood Droplet", "龙咳/回生"),
    # Prosthetic Upgrade Materials (6000~6999)
    6000: ("铁屑", "Scrap Iron", "义手素材"),
    6010: ("磁铁屑", "Scrap Magnetite", "义手素材"),
    6100: ("黑色火硝", "Black Gunpowder", "义手素材"),
    6200: ("黄色火硝", "Yellow Gunpowder", "义手素材"),
    6300: ("脂蜡瘤", "Lump of Fat Wax", "义手素材"),
    6310: ("死蜡瘤", "Lump of Grave Wax", "义手素材"),
    6400: ("源之琉璃", "Lapis Lazuli", "义手素材"),
    # Key Progression / Event Tokens (9000~10000)
    9000: ("樱龙之泪", "Divine Dragon's Tears", "结局关键"),
    9003: ("九郎的护身符", "Kuro's Charm", "贵重物品"),
    9010: ("少主的守护铃", "Young Lord's Bell Charm", "关键道具"),
    9011: ("义父的守护铃", "Father's Bell Charm", "关键道具"),
    9020: ("花菖蒲印笼", "Inro of Irises", "贵重物品"),
    9052: ("鲤鱼的红眼球", "Red Carp Eyes", "剧情道具"),
    9060: ("龙之符契", "Dragon's Tally Board", "贵重物品"),
    9061: ("穴山的手印", "Promissory Note", "贵重物品"),
    9070: ("京城水", "Water of the Palace", "剧情道具"),
    9071: ("鱼王的白须", "Great White Whisker", "剧情道具"),
    9091: ("冰泪", "Frozen Tears", "结局关键"),
    9100: ("苇名酒", "Ashina Sake", "酒类"),
    9103: ("龙泉", "Dragonspring Sake", "酒类"),
    9180: ("尊贵饵食", "Precious Bait", "剧情道具"),
    9182: ("真正尊贵饵食 (乙)", "Truly Precious Bait (B)", "剧情道具"),
    9200: ("关于破幻之物的备忘", "Memo: Whereabouts of Snap Seeds", "情报"),
    9206: ("鼠相笔记", "Rat Description", "情报"),
    9207: ("苇名城订购单", "Order Memo", "情报"),
    9209: ("关于摇篮之仪的笔记", "Note: Ritual of Swaying", "情报"),
    9210: ("断绝龙胤之书 (上)", "Immortal Severance Text (Vol. 1)", "情报"),
    9211: ("断绝龙胤之书 (下)", "Immortal Severance Text (Vol. 2)", "情报"),
    9212: ("香花的手记", "Fragrant Flower Note", "情报"),
    9214: ("巴的手记", "Takeru's Note", "情报"),
    9216: ("关于复归常人的笔记", "Note: Purification", "情报"),
    9217: ("喷火筒的笔记", "Flame Barrel Memo", "情报"),
    9218: ("寄鹰狼烟的笔记", "Nightjar Smoke Signal Memo", "情报"),
    9219: ("一心的字条", "Isshin's Letter", "情报"),
    9220: ("关于结石的笔记 (狼)", "Stone Note", "情报"),
    9227: ("黑色卷轴", "Black Scroll", "情报"),
    9402: ("值班房的钥匙", "Gatehouse Key", "关键道具"),
    9403: ("隐藏佛堂的钥匙", "Hidden Temple Key", "关键道具"),
    9404: ("暗道的钥匙", "Secret Passage Key", "关键道具"),
    9405: ("铁炮要塞神社的钥匙", "Gun Fort Shrine Key", "关键道具"),
    9810: ("其他记忆·苇名的古老忍者", "Another's Memory: Ashina", "外貌皮肤"),
    10000: ("宝鲤之鳞", "Treasure Carp Scale", "贵重收集"),
    # --- 以下条目经 soulsmods/Paramdex 与只狼 BWIKI 简体中文文本核对补充 ---
    1101: ("回生之力碎片", "Fragment of Resurrection Power", "贵重收集"),
    1200: ("技能点数", "Skill Points", "贵重收集"),
    2100: ("忍术：血烟术", "Bloodsmoke Ninjutsu", "忍术/秘传"),
    2110: ("忍术：傀儡术", "Puppeteer Ninjutsu", "忍术/秘传"),
    2120: ("忍术：血刀术", "Bestowal Ninjutsu", "忍术/秘传"),
    2460: ("秘传：秘传·龙闪解禁", "Kensei Iai Unlock", "秘籍"),
    2462: ("秘传：火焰居合解禁", "Flame Iai Unlock", "秘籍"),
    2472: ("被动强化：忍者之药理知识·戊", "Medicine Effect UP (E)", "秘籍"),
    2475: ("被动强化：纸人持有上限·戊", "Spirit Emblem Capacity (E)", "秘籍"),
    2480: ("被动强化：护命呼吸·阴", "HP Recovery on Deathblow (B)", "秘籍"),
    2481: ("被动强化：躯干吐息·阴", "Posture Recovery on Deathblow (B)", "秘籍"),
    2490: ("秘传：旋风斩解禁", "Vertical Spinning Slash Unlock", "秘籍"),
    3061: ("牡丹饼 (惜别)", "Ohagi (Special)", "特殊恢复"),
    3070: ("柿子", "Persimmon", "特殊恢复"),
    3071: ("太郎柿", "Taro Persimmon", "特殊恢复"),
    3080: ("米", "Rice", "特殊恢复"),
    3081: ("细雪", "Fine Snow", "特殊恢复"),
    3291: ("臼齿", "Hidden Tooth", "龙咳/回生"),
    3300: ("绿苔歪嘴葫芦", "Green Mossy Gourd", "异常解除"),
    3310: ("红色干枯歪嘴葫芦", "Withered Red Gourd", "异常解除"),
    3320: ("紫斑歪嘴葫芦", "Mottled Purple Gourd", "异常解除"),
    3580: ("五色米", "Five-color Rice", "特殊恢复"),
    3700: ("小钱袋", "Light Coin Purse", "钱袋"),
    3704: ("中钱袋", "Heavy Coin Purse", "钱袋"),
    3708: ("大钱袋", "Bulging Coin Purse", "钱袋"),
    3721: ("阵左的襁褓地藏", "Jinza's Jizo Statue", "回生道具"),
    3730: ("钟鬼", "Bell Demon", "特殊状态"),
    3800: ("纸人漂流", "Ceremonial Tanto", "忍具辅助"),
    4400: ("葫芦种子", "Gourd Seed", "贵重收集"),
    5400: ("战斗记忆 (通用占位)", "Memory (generic)", "战斗记忆"),
    6020: ("金刚屑", "Adamantite Scrap", "义手素材"),
    6210: ("雷汞", "Fulminated Mercury", "义手素材"),
    9009: ("樱露", "Sakura Droplet", "贵重收集"),
    9080: ("红白色风车", "Red and White Pinwheel", "剧情道具"),
    9081: ("洁白的风车", "White Pinwheel", "剧情道具"),
    9090: ("给九郎的米", "Rice for Kuro", "剧情道具"),
    9101: ("浊酒", "Unrefined Sake", "酒类"),
    9102: ("猿酒", "Monkey Booze", "酒类"),
    9104: ("苇名酒 (永真)", "Ashina Sake (Emma)", "酒类"),
    9105: ("剑圣的浊酒", "Unrefined Sake (Isshin)", "酒类"),
    9181: ("真正尊贵饵食 (甲)", "Truly Precious Bait (A)", "剧情道具"),
    9192: ("鲜柿子", "Fresh Serpent Viscera", "剧情道具"),
    9193: ("干柿子", "Dried Serpent Viscera", "剧情道具"),
    9205: ("道策的手记", "Dosaku's Note", "秘籍/情报"),
    9213: ("关于石头的书", "Books: About Stones", "秘籍/情报"),
    9221: ("锈丸的笔记·购前", "Sabimaru Material Memo (pre-purchase)", "情报"),
    9222: ("锈丸的笔记·购后", "Sabimaru Material Memo (post-purchase)", "情报"),
    9225: ("雾鸦素材提示·购前", "Mist Raven Material Memo (pre-purchase)", "情报"),
    9226: ("雾鸦素材提示·购后", "Mist Raven Material Memo (post-purchase)", "情报"),
    9701: ("幻影苦无（义手组件）", "Prosthetic: Phantom Kunai", "义手组件"),
    9721: ("冒烟松脂", "Pine Resin Ember", "义手组件"),
    9791: ("爱哭鬼的指环", "Prosthetic: Malcontent's Ring", "义手组件"),
    12000: ("连战：解锁心中弦一郎", "Boss Rematch: Inner Genichiro", "系统解锁"),
    12020: ("连战：解锁心中一心", "Boss Rematch: Inner Isshin", "系统解锁"),
    12500: ("连战：物品重置检测", "Boss Rematch: Item Reset Check", "系统解锁"),
    12600: ("连战：心中弦一郎奖励检测", "Boss Rematch: Inner Genichiro Reward", "系统解锁"),
    910000: ("调试用：新游戏技能解禁", "Debug: New Game Skill Unlock", "系统解锁"),
}

# Verified Sekiro EquipParamWeapon row IDs (weapons, prosthetics, combat arts)
# Source: soulsmods/Paramdex SDT/Names/EquipParamWeapon.txt (row names cross-checked
# against alfizari/Sekiro-Save-Editor). Prosthetic series mapping is authoritative:
# 70xxx 手里剑 / 71xxx 爆竹 / 72xxx 吹火筒 / 73xxx 机关斧 / 74xxx 雾鸦 / 75xxx 锖丸 /
# 76xxx 机关伞 / 77xxx 神隐 / 78xxx 长枪 / 79xxx 指笛.
_WEAPONS_DB: Dict[int, tuple[str, str, str]] = {
    # --- 主武器 / 流派招式基础条目 (5000~6100) ---
    5000: ("楔丸", "Kusabimaru", "主武器"),
    5100: ("流派招式：旋风斩", "Whirlwind Slash", "流派招式"),
    5200: ("流派招式：寄鹰斩", "Nightjar Slash", "流派招式"),
    5300: ("流派招式：一字斩", "Ichimonji", "流派招式"),
    5400: ("秘传招式：秘传·龙闪", "Dragon Flash", "秘传招式"),
    5500: ("流派招式：绝技·苇名十字斩", "Ashina Cross", "流派招式"),
    5600: ("秘传招式：绝技·飞渡浮舟", "Floating Passage", "秘传招式"),
    5700: ("流派招式：绝技·不死斩", "Mortal Draw", "流派招式"),
    5800: ("流派招式：仙峰脚", "Senpou Leaping Kicks", "流派招式"),
    5900: ("流派招式：叩拜连击拳", "Praying Strikes", "流派招式"),
    6000: ("流派招式：绝技·巨型忍者突刺", "Shadowrush", "流派招式"),
    6100: ("秘传招式：秘传·一心", "One Mind", "秘传招式"),
    # 7000~7700 为上述流派招式的强化或追加秘传招式（对齐只狼 BWIKI 简体中文名）。
    7000: ("流派招式：寄鹰斩·反向回旋", "Nightjar Slash Reversal", "流派招式"),
    7100: ("流派招式：一字斩·二连", "Ichimonji: Double", "流派招式"),
    7200: ("秘传招式：秘传·飞渡漩涡云", "Spiral Cloud Passage", "秘传招式"),
    7300: ("秘传招式：秘传·不死斩", "Empowered Mortal Draw", "秘传招式"),
    7400: ("流派招式：绝技·仙峰寺菩萨脚", "High Monk", "流派招式"),
    7500: ("流派招式：叩拜连击拳·破魔", "Praying Strikes - Exorcism", "流派招式"),
    7600: ("秘传招式：秘传·巨型忍者落杀", "Shadowfall", "秘传招式"),
    7700: ("秘传招式：秘传·樱舞", "Sakura Dance", "秘传招式"),
    # --- 忍义手：手里剑 (70xxx) ---
    70000: ("忍义手：手里剑", "Loaded Shuriken", "忍义手"),
    70100: ("忍义手：陀螺手里剑", "Spinning Shuriken", "忍义手"),
    70200: ("忍义手：穿刺陀螺", "Gouging Top", "忍义手"),
    70300: ("忍义手：幻影苦无", "Phantom Kunai", "忍义手"),
    70400: ("忍义手：金钱镖", "Sen Throw", "忍义手"),
    70500: ("忍义手：琉璃手里剑", "Lazulite Shuriken", "忍义手"),
    # --- 忍义手：爆竹 (71xxx) ---
    71000: ("忍义手：爆竹", "Shinobi Firecracker", "忍义手"),
    71100: ("忍义手：弹簧式爆竹", "Spring-load Firecracker", "忍义手"),
    71200: ("忍义手：长效火花", "Long Spark", "忍义手"),
    71300: ("忍义手：紫烟火花", "Purple Fume Spark", "忍义手"),
    # --- 忍义手：吹火筒 (72xxx) ---
    72000: ("忍义手：吹火筒", "Flame Vent", "忍义手"),
    72100: ("忍义手：弹簧式吹火筒", "Spring-load Flame Vent", "忍义手"),
    72200: ("忍义手：气长吹火筒", "Okinaga's Flame Vent", "忍义手"),
    72300: ("忍义手：琉璃之净火", "Lazulite Sacred Flame", "忍义手"),
    # --- 忍义手：机关斧 (73xxx) ---
    73000: ("忍义手：机关斧", "Loaded Axe", "忍义手"),
    73100: ("忍义手：弹簧式机关斧", "Spring-load Axe", "忍义手"),
    73200: ("忍义手：火镰式机关斧", "Sparking Axe", "忍义手"),
    73300: ("忍义手：琉璃斧", "Lazulite Axe", "忍义手"),
    # --- 忍义手：雾鸦 (74xxx) ---
    74000: ("忍义手：雾鸦", "Mist Raven", "忍义手"),
    74100: ("忍义手：老羽雾鸦", "Aged Feather Mist Raven", "忍义手"),
    74200: ("忍义手：神羽雾鸦", "Great Feather Mist Raven", "忍义手"),
    # --- 忍义手：锈丸 (75xxx) ---
    75000: ("忍义手：锈丸", "Sabimaru", "忍义手"),
    75100: ("忍义手：表里锈丸", "Improved Sabimaru", "忍义手"),
    75200: ("忍义手：穿刺锈丸", "Piercing Sabimaru", "忍义手"),
    75300: ("忍义手：琉璃锈丸", "Lazulite Sabimaru", "忍义手"),
    # --- 忍义手：机关伞 (76xxx) ---
    76000: ("忍义手：机关伞", "Loaded Umbrella", "忍义手"),
    76100: ("忍义手：磁铁轴机关伞", "Magnetic Umbrella", "忍义手"),
    76200: ("忍义手：朱雀红莲伞", "Suzaku's Lotus Umbrella", "忍义手"),
    76300: ("忍义手：凤凰紫青伞", "Phoenix's Lilac Umbrella", "忍义手"),
    # --- 忍义手：神隐 (77xxx) ---
    77000: ("忍义手：神隐", "Divine Abduction", "忍义手"),
    77100: ("忍义手：二度神隐", "Double Divine Abduction", "忍义手"),
    77200: ("忍义手：捐赠簿", "Golden Vortex", "忍义手"),
    # --- 忍义手：机关长枪 (78xxx) ---
    78000: ("忍义手：机关长枪", "Loaded Spear", "忍义手"),
    78100: ("忍义手：突刺式机关长枪", "Loaded Spear (Thrust)", "忍义手"),
    78200: ("忍义手：回旋式机关长枪", "Loaded Spear (Cleave)", "忍义手"),
    78300: ("忍义手：螺旋号", "Spiral Spear", "忍义手"),
    78400: ("忍义手：火舌", "Leaping Flame", "忍义手"),
    # --- 忍义手：口哨 (79xxx) ---
    79000: ("忍义手：口哨", "Finger Whistle", "忍义手"),
    79100: ("忍义手：回声口哨", "Finger Whistle (Upgraded)", "忍义手"),
    79200: ("忍义手：爱哭鬼", "Malcontent", "忍义手"),
    # --- 基础动作与忍者体术 (110xxx / 200xxx) ---
    110000: ("空手 / 默认装备槽", "Unarmed / Empty Slot", "基础动作"),
    200000: ("忍者体术：钩绳攻击", "Grappling Hook Attack", "基础动作"),
    200100: ("忍者体术：空中弹开", "Mid-air Deflection", "基础动作"),
    200200: ("忍者体术：空中义手忍具", "Mid-air Prosthetic Tool", "基础动作"),
    200300: ("忍者体术：识破", "Mikiri Counter", "基础动作"),
    200400: ("忍者体术：冲刺隐蔽", "Run and Slide", "基础动作"),
    200500: ("忍者体术：空中流派招式", "Mid-air Combat Arts", "基础动作"),
    200600: ("忍者体术：失衡绕袭", "Vault Over", "基础动作"),
    # --- 技能树解禁标记与义手派生攻击 (210xxx~511xxx) ---
    210000: ("技能解禁：旋风斩", "Unlock: Whirlwind Slash", "技能解禁"),
    211000: ("技能解禁：绝技·巨型忍者突刺", "Unlock: Shadowrush", "技能解禁"),
    301000: ("派生攻击·追斩", "Chasing Slice", "忍者体术"),
    301100: ("派生攻击·连斩", "Fang and Blade", "忍者体术"),
    301200: ("派生攻击·释放斩", "Projected Force", "忍者体术"),
    410000: ("技能解禁：一字斩", "Unlock: Ichimonji", "技能解禁"),
    410100: ("技能解禁：一字斩·二连", "Unlock: Ichimonji: Double", "技能解禁"),
    510000: ("技能解禁：叩拜连击拳", "Unlock: Praying Strikes", "技能解禁"),
    510100: ("技能解禁：叩拜连击拳·破魔", "Unlock: Praying Strikes - Exorcism", "技能解禁"),
    511000: ("技能解禁：仙峰脚", "Unlock: Senpou Leaping Kicks", "技能解禁"),
    511100: ("技能解禁：绝技·仙峰寺菩萨脚", "Unlock: High Monk", "技能解禁"),
    # --- 常驻被动技能与秘传解禁标记 (62xxxx~68xxxx) ---
    620000: ("被动技能：屏息", "Suppress Presence", "常驻技能"),
    620100: ("被动技能：消音", "Suppress Sound", "常驻技能"),
    630000: ("被动技能：功德", "Virtuous Deed", "常驻技能"),
    630100: ("被动技能：大功德", "Most Virtuous Deed", "常驻技能"),
    640000: ("被动技能：忍者之药理知识·甲", "Emma's Medicine: Potency", "常驻技能"),
    640100: ("被动技能：忍者之药理知识·乙", "Emma's Medicine: Aroma", "常驻技能"),
    640200: ("被动技能：忍者之药理知识·丙", "Shinobi Medicine Rank 3", "常驻技能"),
    640300: ("被动技能：忍者之药理知识·丁", "Shinobi Medicine Rank 4", "常驻技能"),
    640400: ("被动技能：忍者之药理知识·戊", "Shinobi Medicine Rank 5", "常驻技能"),
    650000: ("被动技能：忍者之恶业·身业", "A Shinobi's Karma: Body", "常驻技能"),
    650100: ("被动技能：忍者之恶业·心业", "A Shinobi's Karma: Mind", "常驻技能"),
    650400: ("被动技能：兽之恶业", "A Beast's Karma", "常驻技能"),
    660000: ("被动技能：护命呼吸·阳", "Breath of Life: Light", "常驻技能"),
    660100: ("被动技能：护命呼吸·阴", "Breath of Life: Shadow", "常驻技能"),
    660300: ("被动技能：躯干吐息·阴", "Breath of Nature: Shadow", "常驻技能"),
    660400: ("被动技能：忍者之眼", "Shinobi Eyes", "常驻技能"),
    660500: ("被动技能：信仰", "Devotion", "常驻技能"),
    660600: ("被动技能：登鲤", "Ascending Carp", "常驻技能"),
    660700: ("被动技能：下鲤", "Descending Carp", "常驻技能"),
    660800: ("被动技能：流水", "Flowing Water", "常驻技能"),
    670000: ("技能解禁：绝技·不死斩", "Unlock: Mortal Draw", "技能解禁"),
    671000: ("技能解禁：秘传·龙闪", "Unlock: Dragon Flash", "技能解禁"),
    672000: ("技能解禁：绝技·飞渡浮舟", "Unlock: Floating Passage", "技能解禁"),
    673000: ("技能解禁：秘传·一心", "Unlock: One Mind", "技能解禁"),
    674000: ("技能解禁：秘传·樱舞", "Unlock: Sakura Dance", "技能解禁"),
    680000: ("被动技能：水生呼吸术", "Mibu Breathing Technique", "常驻技能"),
    681000: ("被动技能：对空忍杀", "Anti-air Deathblow", "常驻技能"),
    # --- 假想武器条目 (70xxxx~79xxxx)，用于技能/连战内部引用 ---
    701000: ("假想武器：陀螺手里剑", "Virtual: Spinning Shuriken", "假想武器"),
    702000: ("假想武器：穿刺陀螺", "Virtual: Gouging Top", "假想武器"),
    711000: ("假想武器：弹簧式爆竹", "Virtual: Spring-load Firecracker", "假想武器"),
    712000: ("假想武器：长效火花", "Virtual: Long Spark", "假想武器"),
    721000: ("假想武器：弹簧式吹火筒", "Virtual: Spring-load Flame Vent", "假想武器"),
    722000: ("假想武器：气长吹火筒", "Virtual: Okinaga's Flame Vent", "假想武器"),
    731000: ("假想武器：弹簧式机关斧", "Virtual: Spring-load Axe", "假想武器"),
    741000: ("假想武器：老羽雾鸦", "Virtual: Aged Feather Mist Raven", "假想武器"),
    751000: ("假想武器：表里锈丸", "Virtual: Improved Sabimaru", "假想武器"),
    761000: ("假想武器：磁铁轴机关伞", "Virtual: Magnetic Umbrella", "假想武器"),
    762000: ("假想武器：朱雀红莲伞", "Virtual: Suzaku's Lotus Umbrella", "假想武器"),
    763000: ("假想武器：凤凰紫青伞", "Virtual: Phoenix's Lilac Umbrella", "假想武器"),
    771000: ("假想武器：二度神隐", "Virtual: Double Divine Abduction", "假想武器"),
    772000: ("假想武器：捐赠簿", "Virtual: Golden Vortex", "假想武器"),
    781000: ("假想武器：突刺式机关长枪", "Virtual: Loaded Spear (Thrust)", "假想武器"),
    791000: ("假想武器：回声口哨", "Virtual: Finger Whistle (Upgraded)", "假想武器"),
    792000: ("假想武器：爱哭鬼", "Virtual: Finger Whistle LV3 (Malcontent)", "假想武器"),
}

# Verified Sekiro EquipParamProtector row IDs.
# Source: soulsmods/Paramdex SDT/Names/EquipParamProtector.txt.
# Slot layout per outfit: 头 / 躯干 / 义手 / 腿部; 下方 "x31000" 条目为无不死斩的躯干变体。
_ARMOR_DB: Dict[int, tuple[str, str, str]] = {
    # --- 默认装束（狼） ---
    100000: ("狼 (头部)", "Wolf (Head)", "装束"),
    101000: ("狼 (躯干·持不死斩)", "Wolf (Torso, with Mortal Blade)", "装束"),
    102000: ("狼 (义手左臂)", "Wolf (Prosthetic Arm)", "装束"),
    103000: ("狼 (腿部)", "Wolf (Legs)", "装束"),
    112000: ("狼 (裸露手臂)", "Wolf (Bare Arm)", "装束"),
    131000: ("狼 (躯干·无不死斩)", "Wolf (Torso, no Mortal Blade)", "装束"),
    141000: ("狼 (躯干·无刀)", "Wolf (Torso, unarmed)", "装束"),
    # --- 修罗装束 ---
    300000: ("修罗 (头部)", "Shura (Head)", "外貌皮肤"),
    301000: ("修罗 (躯干·持不死斩)", "Shura (Torso, with Mortal Blade)", "外貌皮肤"),
    302000: ("修罗 (义手左臂)", "Shura (Prosthetic Arm)", "外貌皮肤"),
    303000: ("修罗 (腿部)", "Shura (Legs)", "外貌皮肤"),
    331000: ("修罗 (躯干·无不死斩)", "Shura (Torso, no Mortal Blade)", "外貌皮肤"),
    # --- 苇名忍者装束 ---
    400000: ("苇名忍者 (头部)", "Ashina Ninja (Head)", "外貌皮肤"),
    401000: ("苇名忍者 (躯干·持不死斩)", "Ashina Ninja (Torso, with Mortal Blade)", "外貌皮肤"),
    402000: ("苇名忍者 (义手左臂)", "Ashina Ninja (Prosthetic Arm)", "外貌皮肤"),
    403000: ("苇名忍者 (腿部)", "Ashina Ninja (Legs)", "外貌皮肤"),
    431000: ("苇名忍者 (躯干·无不死斩)", "Ashina Ninja (Torso, no Mortal Blade)", "外貌皮肤"),
    # --- 天狗装束 ---
    500000: ("天狗 (头部)", "Tengu (Head)", "外貌皮肤"),
    501000: ("天狗 (躯干·持不死斩)", "Tengu (Torso, with Mortal Blade)", "外貌皮肤"),
    502000: ("天狗 (义手左臂)", "Tengu (Prosthetic Arm)", "外貌皮肤"),
    503000: ("天狗 (腿部)", "Tengu (Legs)", "外貌皮肤"),
    531000: ("天狗 (躯干·无不死斩)", "Tengu (Torso, no Mortal Blade)", "外貌皮肤"),
}


#: Coarse param-id -> category inference used to label ids that are not in the curated
#: tables above. Ranges are derived from the observed PC v1.06 save and public param dumps;
#: they give a useful *category* without claiming a specific item name.
_GOODS_RANGES: tuple[tuple[int, int, str], ...] = (
    (1, 999, "忍具消耗"),
    (1000, 1999, "忍具消耗"),
    (2000, 2999, "贵重物品"),
    (3000, 3999, "恢复/强化道具"),
    (4000, 4199, "佛珠串"),
    (5100, 5299, "钱袋/战斗记忆"),
    (5300, 5399, "战斗记忆/残渣"),
    (5400, 5999, "特殊道具"),
    (6000, 6999, "义手素材"),
    (9000, 9999, "关键道具/情报"),
    (10000, 12999, "贵重收集"),
    (910000, 910999, "特殊道具"),
)

_WEAPON_RANGES: tuple[tuple[int, int, str], ...] = (
    (5000, 6999, "主武器/剑技"),
    (7000, 7999, "流派招式"),
    (70000, 79999, "忍义手基础件"),
    (200000, 299999, "忍义手衍生件"),
    (300000, 499999, "流派招式"),
    (500000, 699999, "被动技能/忍术"),
    (700000, 799999, "忍义手升级件"),
)

_ARMOR_RANGES: tuple[tuple[int, int, str], ...] = (
    (100000, 199999, "装束"),
    (400000, 499999, "外貌皮肤"),
)


def _infer_subcategory(param_id: int, table: tuple[tuple[int, int, str], ...], default: str) -> str:
    for low, high, label in table:
        if low <= param_id <= high:
            return label
    return default


def lookup_item(raw_item_id: int) -> ItemInfo:
    """Resolve a 32-bit FromSoftware item ID into bilingual metadata."""
    type_mask = raw_item_id & 0xF0000000
    param_id = raw_item_id & 0x0FFFFFFF

    if type_mask == ITEM_TYPE_GOOD:
        category = "good"
        entry = _GOODS_DB.get(param_id)
        inferred = _infer_subcategory(param_id, _GOODS_RANGES, "道具")
        fallback_cn = f"未知道具 (#{param_id} / 0x{raw_item_id:08X})"
        fallback_en = f"Unknown Good #{param_id}"
        sub_default = inferred
    elif type_mask == ITEM_TYPE_WEAPON:
        category = "weapon"
        entry = _WEAPONS_DB.get(param_id)
        inferred = _infer_subcategory(param_id, _WEAPON_RANGES, "武器/义手/招式")
        fallback_cn = f"未知武装/流派 (#{param_id} / 0x{raw_item_id:08X})"
        fallback_en = f"Unknown Weapon #{param_id}"
        sub_default = inferred
    elif type_mask == ITEM_TYPE_ARMOR:
        category = "armor"
        entry = _ARMOR_DB.get(param_id)
        inferred = _infer_subcategory(param_id, _ARMOR_RANGES, "外貌")
        fallback_cn = f"未知装束 (#{param_id} / 0x{raw_item_id:08X})"
        fallback_en = f"Unknown Outfit #{param_id}"
        sub_default = inferred
    else:
        category = "unknown"
        entry = None
        fallback_cn = f"未知条目 (0x{raw_item_id:08X})"
        fallback_en = f"Unknown Item #{raw_item_id:#x}"
        sub_default = "未知"

    if entry is not None:
        name_cn, name_en, sub = entry
        is_known = True
    else:
        name_cn, name_en, sub = fallback_cn, fallback_en, sub_default
        is_known = False

    return ItemInfo(
        raw_id=raw_item_id,
        type_mask=type_mask,
        param_id=param_id,
        category=category,
        category_cn=CATEGORY_LABELS[category],
        subcategory=sub,
        name_cn=name_cn,
        name_en=name_en,
        is_known=is_known,
    )
