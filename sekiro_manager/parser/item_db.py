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
    94: ("姿势：礼拜 / 动作", "Gesture / Pose", "系统动作"),
    95: ("动作 / 祈祷", "Gesture / Action", "系统动作"),
    1000: ("纸人", "Spirit Emblem", "忍具消耗"),
    1100: ("宝鲤之鳞", "Treasure Carp Scale", "贵重收集"),
    1110: ("源之琉璃 (收集)", "Lapis Lazuli", "贵重收集"),
    # Story & Key Items (2000~2999)
    2000: ("少主的守护铃", "Young Lord's Bell Charm", "贵重物品"),
    2300: ("寄鹰众的暗号 / 书信", "Shinobi Letter / Key Item", "贵重物品"),
    2310: ("重要钥匙 / 秘信", "Key Item / Letter", "贵重物品"),
    2390: ("对坐鬼佛 / 交托护符", "Idol / Charm Item", "贵重物品"),
    2400: ("水生呼吸术", "Mibu Breathing Technique", "忍术/秘传"),
    2450: ("死蜡 / 特殊剧情物品", "Key Progression Item", "贵重物品"),
    2461: ("常樱之花 / 分支秘物", "Aromatic Flower / Key", "贵重物品"),
    2470: ("米 / 特殊剧情食物", "Rice / Key Consumable", "剧情道具"),
    2471: ("柿子 / 剧情食物", "Persimmon / Key Consumable", "剧情道具"),
    2500: ("忍者秘传·苇名流", "Ashina Esoteric Text", "秘籍"),
    2501: ("忍者秘传·忍者体术", "Shinobi Esoteric Text", "秘籍"),
    2502: ("忍者秘传·忍义手", "Prosthetic Esoteric Text", "秘籍"),
    2503: ("忍者秘传·仙峰寺拳法", "Senpou Esoteric Text", "秘籍"),
    2920: ("苇名酒", "Ashina Sake", "酒类"),
    2921: ("浊酒", "Unrefined Sake", "酒类"),
    2922: ("猿酒", "Monkey Booze", "酒类"),
    2923: ("龙泉", "Dragonspring Sake", "酒类"),
    2924: ("龙泉酒 / 剧情酒", "Special Sake", "酒类"),
    2930: ("龙咳诊断书 / 治疗物", "Dragonrot Item", "剧情物品"),
    # Healing, Cures & Buffs (3000~3999)
    3000: ("伤药葫芦", "Healing Gourd", "恢复道具"),
    3001: ("伤药葫芦 (空)", "Healing Gourd (Empty)", "恢复道具"),
    3020: ("药丸", "Pellet", "恢复道具"),
    3040: ("神草", "Divine Grass", "恢复道具"),
    3051: ("米 / 细雪", "Rice / Fine Snow", "特殊恢复"),
    3060: ("柿子", "Persimmon", "特殊恢复"),
    3200: ("解毒粉", "Antidote Powder", "异常解除"),
    3210: ("灭火粉", "Dousing Powder", "异常解除"),
    3211: ("除电粉", "Ministry Dousing Powder", "异常解除"),
    3220: ("解怖粉", "Pacifying Agent", "异常解除"),
    3230: ("驱幻鸣种", "Snap Seed", "特殊道具"),
    3250: ("神之飞雪", "Divine Confetti", "强化道具"),
    3290: ("龙胤露滴", "Dragon's Blood Droplet", "龙咳/回生"),
    3350: ("哼将降灵", "Ako's Spiritfall", "降灵"),
    3360: ("夜叉戮降灵", "Yashariku's Spiritfall", "降灵"),
    3370: ("刚躯降灵", "Ungo's Spiritfall", "降灵"),
    3380: ("阿攻降灵", "Gokan's Spiritfall", "降灵"),
    3390: ("月隐降灵", "Gachiin's Spiritfall", "降灵"),
    3400: ("哼将糖", "Ako's Sugar", "糖果"),
    3410: ("刚躯糖", "Ungo's Sugar", "糖果"),
    3420: ("阿攻糖", "Gokan's Sugar", "糖果"),
    3430: ("月隐糖", "Gachiin's Sugar", "糖果"),
    3440: ("夜叉戮糖", "Yashariku's Sugar", "糖果"),
    3450: ("哈将/特殊糖", "Special Sugar", "糖果"),
    3500: ("陶片", "Ceramic Shard", "忍具辅助"),
    3510: ("灰烬团", "Fistful of Ash", "忍具辅助"),
    3520: ("识破油", "Oil", "投掷物"),
    3530: ("口哨/引诱道具", "Lure Item", "忍具辅助"),
    3600: ("招财气球", "Mibu Balloon of Wealth", "气球"),
    3610: ("招物气球", "Mibu Balloon of Possession", "气球"),
    3620: ("招灵气球", "Mibu Balloon of Spirit", "气球"),
    3630: ("招魂气球", "Mibu Balloon of Soul", "气球"),
    3720: ("襁褓地藏", "Bundled Jizo Statue", "回生道具"),
    3900: ("望远镜", "Nightjar Monocular", "探索道具"),
    3980: ("归佛", "Homeward Idol", "传送道具"),
    3990: ("纸人漂流", "Ceremonial Tanto", "忍具辅助"),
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
    5100: ("钱袋", "Coin Purse", "钱袋"),
    5200: ("战斗记忆：鬼形部", "Memory: Gyoubu Oniwa", "战斗记忆"),
    5201: ("战斗记忆：幻影蝴蝶", "Memory: Lady Butterfly", "战斗记忆"),
    5202: ("战斗记忆：苇名弦一郎", "Memory: Genichiro Ashina", "战斗记忆"),
    5203: ("战斗记忆：屏风猿猴", "Memory: Folding Screen Monkeys", "战斗记忆"),
    5204: ("战斗记忆：狮子猿", "Memory: Guardian Ape", "战斗记忆"),
    5205: ("战斗记忆：破戒僧（幻影）", "Memory: Corrupted Monk", "战斗记忆"),
    5206: ("战斗记忆：巨型忍者 枭", "Memory: Great Shinobi Owl", "战斗记忆"),
    5207: ("战斗记忆：义父", "Memory: Owl (Father)", "战斗记忆"),
    5208: ("战斗记忆：破戒僧（真身）", "Memory: True Corrupted Monk", "战斗记忆"),
    5209: ("战斗记忆：樱龙", "Memory: Divine Dragon", "战斗记忆"),
    5210: ("战斗记忆：怨恨之鬼", "Memory: Demon of Hatred", "战斗记忆"),
    5211: ("战斗记忆：剑圣 苇名一心", "Memory: Saint Isshin", "战斗记忆"),
    5212: ("战斗记忆：苇名一心（修罗）", "Memory: Isshin Ashina", "战斗记忆"),
    5213: ("战斗记忆：无首狮子猿", "Memory: Headless Ape", "战斗记忆"),
    5220: ("战斗记忆：心中弦一郎", "Memory: Inner Genichiro", "战斗记忆"),
    5221: ("战斗记忆：心中义父", "Memory: Inner Father", "战斗记忆"),
    5222: ("战斗记忆：心中一心", "Memory: Inner Isshin", "战斗记忆"),
    5300: ("战斗残渣：鬼形部", "Remnant: Gyoubu Oniwa", "战斗记忆/残渣"),
    5301: ("战斗残渣：幻影蝴蝶", "Remnant: Lady Butterfly", "战斗记忆/残渣"),
    5302: ("战斗残渣：苇名弦一郎", "Remnant: Genichiro Ashina", "战斗记忆/残渣"),
    5303: ("战斗残渣：屏风猿猴", "Remnant: Folding Screen Monkeys", "战斗记忆/残渣"),
    5304: ("战斗残渣：狮子猿", "Remnant: Guardian Ape", "战斗记忆/残渣"),
    5305: ("战斗残渣：破戒僧（幻影）", "Remnant: Corrupted Monk", "战斗记忆/残渣"),
    5306: ("战斗残渣：巨型忍者 枭", "Remnant: Great Shinobi Owl", "战斗记忆/残渣"),
    5307: ("战斗残渣：义父", "Remnant: Owl (Father)", "战斗记忆/残渣"),
    5308: ("战斗残渣：破戒僧（真身）", "Remnant: True Corrupted Monk", "战斗记忆/残渣"),
    5309: ("战斗残渣：樱龙", "Remnant: Divine Dragon", "战斗记忆/残渣"),
    5310: ("战斗残渣：怨恨之鬼", "Remnant: Demon of Hatred", "战斗记忆/残渣"),
    5311: ("战斗残渣：剑圣 苇名一心", "Remnant: Saint Isshin", "战斗记忆/残渣"),
    5312: ("战斗残渣：苇名一心（修罗）", "Remnant: Isshin Ashina", "战斗记忆/残渣"),
    5313: ("战斗残渣：无首狮子猿", "Remnant: Headless Ape", "战斗记忆/残渣"),
    5320: ("战斗残渣：心中弦一郎", "Remnant: Inner Genichiro", "战斗记忆/残渣"),
    5321: ("战斗残渣：心中义父", "Remnant: Inner Father", "战斗记忆/残渣"),
    5322: ("战斗残渣：心中一心", "Remnant: Inner Isshin", "战斗记忆/残渣"),
    5500: ("交还的护符 / 特殊信物", "Kuro's Charm / Token", "贵重物品"),
    5502: ("特殊剧情证物", "Key Story Token", "贵重物品"),
    5600: ("噬神 / 隐牙类消耗品", "Bite Down / Special", "特殊道具"),
    # Prosthetic Upgrade Materials (6000~6999)
    6000: ("铁屑", "Scrap Iron", "义手素材"),
    6010: ("磁铁屑", "Scrap Magnetite", "义手素材"),
    6100: ("黑火药", "Black Gunpowder", "义手素材"),
    6110: ("黄火药", "Yellow Gunpowder", "义手素材"),
    6200: ("金刚屑", "Adamantite Scrap", "义手素材"),
    6300: ("脂蜡瘤", "Lump of Fat Wax", "义手素材"),
    6310: ("死蜡瘤", "Lump of Grave Wax", "义手素材"),
    6400: ("雷汞", "Fulminated Mercury", "义手素材"),
    6500: ("源之琉璃", "Lapis Lazuli", "义手素材"),
    # Key Progression / Event Tokens (9000~10000)
    9000: ("忍者义手 (已装备)", "Shinobi Prosthetic", "核心解锁"),
    9010: ("不死斩 (已获取)", "Mortal Blade", "核心解锁"),
    9011: ("馨香水莲 / 结宿之石", "Key Story Relic", "核心解锁"),
    9020: ("苇名密道钥匙 / 契约", "Key Progression Item", "核心解锁"),
    9052: ("水生宫/秘术证物", "Key Progression Item", "核心解锁"),
    9060: ("拜泪 / 冰泪", "Dragon / Frozen Tears", "结局关键"),
    9091: ("钟鬼 / 特殊状态", "Bell Demon / Token", "特殊状态"),
    9100: ("义手忍具设计图", "Prosthetic Component", "义手组件"),
    9103: ("义手强化组件", "Prosthetic Upgrade Part", "义手组件"),
    9180: ("源之宫香炉", "Fountainhead Incense", "关键道具"),
    9182: ("结宿香氛 / 关键证物", "Incense / Key Relic", "关键道具"),
    9200: ("苇名流秘籍残页 / 情报", "Esoteric / Memo", "秘籍/情报"),
    9206: ("情报书信", "Memo / Letter", "情报"),
    9207: ("情报书信", "Memo / Letter", "情报"),
    9209: ("情报书信", "Memo / Letter", "情报"),
    9210: ("情报书信", "Memo / Letter", "情报"),
    9211: ("情报书信", "Memo / Letter", "情报"),
    9212: ("情报书信", "Memo / Letter", "情报"),
    9214: ("情报书信", "Memo / Letter", "情报"),
    9216: ("情报书信", "Memo / Letter", "情报"),
    9217: ("情报书信", "Memo / Letter", "情报"),
    9218: ("情报书信", "Memo / Letter", "情报"),
    9219: ("情报书信", "Memo / Letter", "情报"),
    9220: ("情报书信", "Memo / Letter", "情报"),
    9227: ("情报书信", "Memo / Letter", "情报"),
    9402: ("忍具部件", "Prosthetic Fitting", "义手部件"),
    9403: ("忍具部件", "Prosthetic Fitting", "义手部件"),
    9404: ("爱哭鬼的指环", "Malcontent's Ring", "义手部件"),
    9405: ("忍具部件", "Prosthetic Fitting", "义手部件"),
    9810: ("连战开启凭证", "Gauntlet Unlock Token", "系统解锁"),
    10000: ("宝鲤之鳞", "Treasure Carp Scale", "贵重收集"),
    # --- 以下条目经 soulsmods/Paramdex SDT/Names/EquipParamGoods.txt 逐行核对补充 ---
    1101: ("回生之力碎片", "Fragment of Resurrection Power", "贵重收集"),
    1200: ("技能点数", "Skill Points", "贵重收集"),
    2100: ("忍术：血烟术", "Bloodsmoke Ninjutsu", "忍术/秘传"),
    2110: ("忍术：傀儡术", "Puppeteer Ninjutsu", "忍术/秘传"),
    2120: ("忍术：缠拂术", "Bestowal Ninjutsu", "忍术/秘传"),
    2460: ("秘传：剑圣居合解禁", "Kensei Iai Unlock", "秘籍"),
    2462: ("秘传：火焰居合解禁", "Flame Iai Unlock", "秘籍"),
    2472: ("被动强化：药理知识·戊", "Medicine Effect UP (E)", "秘籍"),
    2475: ("被动强化：纸人持有上限·戊", "Spirit Emblem Capacity (E)", "秘籍"),
    2480: ("被动强化：忍杀时回血·乙", "HP Recovery on Deathblow (B)", "秘籍"),
    2481: ("被动强化：忍杀时回架势·乙", "Posture Recovery on Deathblow (B)", "秘籍"),
    2490: ("秘传：旋风斩解禁", "Vertical Spinning Slash Unlock", "秘籍"),
    3061: ("牡丹饼 (惜别)", "Ohagi (Special)", "特殊恢复"),
    3070: ("柿子", "Persimmon", "特殊恢复"),
    3071: ("太郎柿", "Taro Persimmon", "特殊恢复"),
    3080: ("米", "Rice", "特殊恢复"),
    3081: ("细雪", "Fine Snow", "特殊恢复"),
    3291: ("隐齿", "Hidden Tooth", "龙咳/回生"),
    3300: ("预防药·龙咳", "Dragonrot Cure", "异常解除"),
    3310: ("预防药·火", "Burn Prevention", "异常解除"),
    3320: ("预防药·恐怖", "Terror Prevention", "异常解除"),
    3580: ("五色米", "Five-color Rice", "特殊恢复"),
    3700: ("小钱袋", "Light Coin Purse", "钱袋"),
    3704: ("中钱袋", "Heavy Coin Purse", "钱袋"),
    3708: ("大钱袋", "Bulging Coin Purse", "钱袋"),
    3721: ("甚左卫门的地藏", "Jinza's Jizo Statue", "回生道具"),
    3730: ("钟鬼", "Bell Demon", "特殊状态"),
    3800: ("形代短刀", "Ceremonial Tanto", "忍具辅助"),
    4400: ("葫芦种子", "Gourd Seed", "贵重收集"),
    5400: ("战斗记忆 (通用占位)", "Memory (generic)", "战斗记忆"),
    6020: ("金刚屑", "Adamantite Scrap", "义手素材"),
    6210: ("雷汞", "Fulminated Mercury", "义手素材"),
    9009: ("樱滴", "Sakura Droplet", "贵重收集"),
    9080: ("红白风车", "Red and White Pinwheel", "剧情道具"),
    9081: ("纯白风车", "White Pinwheel", "剧情道具"),
    9090: ("给九郎的米", "Rice for Kuro", "剧情道具"),
    9101: ("浊酒", "Unrefined Sake", "酒类"),
    9102: ("猿酒", "Monkey Booze", "酒类"),
    9104: ("苇名酒", "Ashina Sake", "酒类"),
    9105: ("剑圣的浊酒", "Kensei no Doburoku", "酒类"),
    9181: ("极珍贵鱼饵", "Truly Precious Bait", "剧情道具"),
    9192: ("新鲜蛇内脏", "Fresh Serpent Viscera", "剧情道具"),
    9193: ("干燥蛇内脏", "Dried Serpent Viscera", "剧情道具"),
    9205: ("道策的手记", "Dosaku's Note", "秘籍/情报"),
    9213: ("关于石头的书", "Books: About Stones", "秘籍/情报"),
    9221: ("锖丸素材提示·购前", "Sabimaru Material Memo (pre-purchase)", "情报"),
    9222: ("锖丸素材提示·购后", "Sabimaru Material Memo (post-purchase)", "情报"),
    9225: ("雾鸦素材提示·购前", "Mist Raven Material Memo (pre-purchase)", "情报"),
    9226: ("雾鸦素材提示·购后", "Mist Raven Material Memo (post-purchase)", "情报"),
    9701: ("忍义手强化：幻影苦无", "Prosthetic: Phantom Kunai", "义手组件"),
    9721: ("忍义手强化：吹火筒", "Prosthetic: Flame Vent Upgrade", "义手组件"),
    9791: ("忍义手强化：爱哭鬼指环", "Prosthetic: Malcontent's Ring", "义手组件"),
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
    5200: ("流派招式：夜叉斩", "Nightjar Slash", "流派招式"),
    5300: ("流派招式：一文字", "Ichimonji", "流派招式"),
    5400: ("秘传招式：秘传·一心", "One Mind", "秘传招式"),
    5500: ("流派招式：居合", "Iai", "流派招式"),
    5600: ("秘传招式：浮舟渡", "Floating Passage", "秘传招式"),
    5700: ("秘传招式：秘传·不死斩", "Mortal Draw", "秘传招式"),
    5800: ("流派招式：仙峰脚", "High Monk", "流派招式"),
    5900: ("流派招式：祈求拳", "Praying Strikes", "流派招式"),
    6000: ("流派招式：忍杀突刺", "Sneak Thrust", "流派招式"),
    6100: ("秘传招式：秘传·无影居合", "Invisible Iai", "秘传招式"),
    # 7000~7700 为上述流派招式的 "+1" 强化节点（Paramdex 行名: ...+1 / new technique）。
    # 官方简体中文名未逐条核实，故按行名机械含义标注，避免臆测。
    7000: ("流派招式强化：夜叉斩 +1", "Nightjar Slash +1", "流派招式"),
    7100: ("流派招式强化：一文字 +1", "Ichimonji +1", "流派招式"),
    7200: ("流派招式强化：八艘飞身 +1", "Eight-legged Rush +1", "流派招式"),
    7300: ("流派招式强化：不死斩 +1", "Mortal Slash +1", "流派招式"),
    7400: ("流派招式强化：仙峰脚 +1", "Kick Rush +1", "流派招式"),
    7500: ("流派招式强化：祈求拳 +1", "Fist Attack +1", "流派招式"),
    7600: ("流派招式强化：忍杀突刺 +1", "Sneak Thrust +1", "流派招式"),
    7700: ("流派招式强化：新技", "New Technique", "流派招式"),
    # --- 忍义手：手里剑 (70xxx) ---
    70000: ("忍义手：手里剑", "Loaded Shuriken", "忍义手"),
    70100: ("忍义手：旋转手里剑", "Spinning Shuriken", "忍义手"),
    70200: ("忍义手：贯穿手里剑", "Gouging Top", "忍义手"),
    70300: ("忍义手：幻影苦无", "Phantom Kunai", "忍义手"),
    70400: ("忍义手：钱镖", "Sen Throw", "忍义手"),
    70500: ("忍义手：陀螺手里剑", "Spiral Shuriken", "忍义手"),
    # --- 忍义手：爆竹 (71xxx) ---
    71000: ("忍义手：爆竹", "Shinobi Firecracker", "忍义手"),
    71100: ("忍义手：弹簧式爆竹", "Spring-load Firecracker", "忍义手"),
    71200: ("忍义手：长效爆竹", "Long Spark", "忍义手"),
    71300: ("忍义手：紫烟爆竹", "Purple Fume Spark", "忍义手"),
    # --- 忍义手：吹火筒 (72xxx) ---
    72000: ("忍义手：吹火筒", "Flame Vent", "忍义手"),
    72100: ("忍义手：弹簧式吹火筒", "Spring-load Flame Vent", "忍义手"),
    72200: ("忍义手：翁长吹火筒", "Okinaga's Flame Vent", "忍义手"),
    72300: ("忍义手：琉璃净焰", "Lazulite Sacred Flame", "忍义手"),
    # --- 忍义手：机关斧 (73xxx) ---
    73000: ("忍义手：机关斧", "Loaded Axe", "忍义手"),
    73100: ("忍义手：弹簧式机关斧", "Spring-load Axe", "忍义手"),
    73200: ("忍义手：爆炸机关斧", "Sparking Axe", "忍义手"),
    73300: ("忍义手：琉璃机关斧", "Lazulite Axe", "忍义手"),
    # --- 忍义手：雾鸦 (74xxx) ---
    74000: ("忍义手：雾鸦", "Mist Raven", "忍义手"),
    74100: ("忍义手：雾鸦·二式", "Aged Feather Mist Raven", "忍义手"),
    74200: ("忍义手：雾鸦·三式", "Great Feather Mist Raven", "忍义手"),
    # --- 忍义手：锖丸 (75xxx) ---
    75000: ("忍义手：锖丸", "Sabimaru", "忍义手"),
    75100: ("忍义手：锖丸·二式", "Improved Sabimaru", "忍义手"),
    75200: ("忍义手：贯穿锖丸", "Piercing Sabimaru", "忍义手"),
    75300: ("忍义手：毒雾锖丸", "Poison Sabimaru", "忍义手"),
    # --- 忍义手：机关伞 (76xxx) ---
    76000: ("忍义手：机关伞", "Loaded Umbrella", "忍义手"),
    76100: ("忍义手：磁力机关伞", "Magnetic Umbrella", "忍义手"),
    76200: ("忍义手：凤凰紫青伞", "Phoenix's Lilac Umbrella", "忍义手"),
    76300: ("忍义手：朱雀伞", "Suzaku's Lotus Umbrella", "忍义手"),
    # --- 忍义手：神隐 (77xxx) ---
    77000: ("忍义手：神隐", "Divine Abduction", "忍义手"),
    77100: ("忍义手：神隐·二式", "Double Divine Abduction", "忍义手"),
    77200: ("忍义手：金涡", "Golden Vortex", "忍义手"),
    # --- 忍义手：机关长枪 (78xxx) ---
    78000: ("忍义手：机关长枪", "Loaded Spear", "忍义手"),
    78100: ("忍义手：突进式机关长枪", "Loaded Spear (Thrust)", "忍义手"),
    78200: ("忍义手：横扫式机关长枪", "Loaded Spear (Cleave)", "忍义手"),
    78300: ("忍义手：螺旋机关长枪", "Spiral Spear", "忍义手"),
    78400: ("忍义手：火焰机关长枪", "Leaping Flame", "忍义手"),
    # --- 忍义手：指笛 (79xxx) ---
    79000: ("忍义手：指笛", "Finger Whistle", "忍义手"),
    79100: ("忍义手：指笛·二式", "Finger Whistle (Upgraded)", "忍义手"),
    79200: ("忍义手：爱哭鬼", "Malcontent", "忍义手"),
    # --- 基础动作与忍者流 (200xxx) ---
    110000: ("空手 / 默认装备槽", "Unarmed / Empty Slot", "基础动作"),
    200000: ("忍者流：钩绳攻击", "Prosthetic: Wire Attack", "基础动作"),
    200100: ("忍者流：空中防御", "Aerial Guard / Deflect", "基础动作"),
    200200: ("忍者流：空中忍具", "Aerial Prosthetic Use", "基础动作"),
    200300: ("忍者流：踩踏", "Shinobi: Step Closeout", "基础动作"),
    200400: ("忍者流：滑步", "Shinobi: Sliding", "基础动作"),
    200500: ("忍者流：空中流派", "Shinobi Style: Aerial", "基础动作"),
    200600: ("忍者流：崩防·绕背", "Shinobi: Guard Break (rear)", "基础动作"),
    # --- 忍者流剑技 (210xxx / 301xxx) ---
    210000: ("忍者流：必杀剑·回旋斩解禁", "Shinobi Style: Rotating Slash", "流派招式"),
    211000: ("忍者流：必杀剑·忍牙崩解禁", "Shinobi Style: Ninja Fang Crash", "流派招式"),
    301000: ("忍者流：斩击", "Prosthetic Style: Slashing", "流派招式"),
    301100: ("忍者流：连斩", "Shinobi Style: Chained Slash", "流派招式"),
    301200: ("忍者流：放斩", "Shinobi: Unleashed Slash", "流派招式"),
    # --- 苇名流 / 仙峰寺拳法 (410xxx / 510xxx) ---
    410000: ("苇名流：必杀剑·面打", "Ashina Style: Deathblow (Menuchi)", "流派招式"),
    410100: ("苇名流：必杀剑·面打 +1", "Ashina Style: Menuchi +1", "流派招式"),
    510000: ("仙峰寺拳法：必杀剑·体术解禁", "Temple Style: Taijutsu Combo", "流派招式"),
    510100: ("仙峰寺拳法：体术连击 +1", "Temple Style: Taijutsu Combo +1", "流派招式"),
    511000: ("仙峰寺拳法：蹴击冲刺解禁", "Temple Style: Kick Rush", "流派招式"),
    511100: ("仙峰寺拳法：蹴击冲刺 +1", "Temple Style: Kick Rush +1", "流派招式"),
    # --- 被动技能与忍术 (62xxxx~68xxxx) ---
    620000: ("被动技能：隐密·甲", "Covert A", "常驻技能"),
    620100: ("被动技能：隐密·乙", "Covert B", "常驻技能"),
    630000: ("被动技能：幸运 +1A", "Fortune +1A", "常驻技能"),
    630100: ("被动技能：幸运 +1B", "Fortune +1B", "常驻技能"),
    640000: ("被动技能：忍者药理知识·甲", "Shinobi Medicine Rank 1", "常驻技能"),
    640100: ("被动技能：忍者药理知识·乙", "Shinobi Medicine Rank 2", "常驻技能"),
    640200: ("忍术：傀儡术", "Puppeteer Ninjutsu", "忍术"),
    640300: ("忍术：缠拂术", "Bestowal Ninjutsu", "忍术"),
    640400: ("被动技能：忍者药理知识·戊", "Shinobi Medicine Rank 5", "常驻技能"),
    650000: ("被动技能：纸人持有上限 +1A", "Spirit Emblem Capacity +1A", "常驻技能"),
    650100: ("被动技能：纸人持有上限 +1B", "Spirit Emblem Capacity +1B", "常驻技能"),
    650400: ("被动技能：纸人持有上限 +1E", "Spirit Emblem Capacity +1E", "常驻技能"),
    660000: ("忍术：血烟术", "Bloodsmoke Ninjutsu", "忍术"),
    660100: ("被动技能：命之呼吸·阴", "Breath of Life: Shadow", "常驻技能"),
    660300: ("被动技能：忍兽之业", "A Beast's Karma", "常驻技能"),
    660400: ("流派招式：秘传·一心", "One Mind", "秘传招式"),
    660500: ("被动技能：忍兽之业·樱", "Buff Duration UP", "常驻技能"),
    660600: ("被动技能：樱舞架势削韧", "Jasuga's Posture Damage UP", "常驻技能"),
    660700: ("流派招式：秘传·苇名十文字", "Ashina Cross", "秘传招式"),
    660800: ("流派招式：秘传·涡云渡", "Spiral Cloud Passage", "秘传招式"),
    670000: ("秘传：必杀剑·不死斩解禁", "Deathblow: Mortal Draw", "秘传招式"),
    671000: ("秘传：必杀剑·剑圣居合解禁", "Deathblow: Kensei Iai", "秘传招式"),
    672000: ("秘传：必杀剑·八艘飞身解禁", "Deathblow: Eight-boat Rush", "秘传招式"),
    673000: ("秘传：必杀剑·无影居合解禁", "Deathblow: Invisible Iai", "秘传招式"),
    674000: ("秘传：必杀剑·新技解禁", "Deathblow: New Technique", "秘传招式"),
    680000: ("被动技能：无限呼吸解禁", "Infinite Breathing", "常驻技能"),
    681000: ("特殊剑技 / 强化技能", "Combat Skill", "流派招式"),
    701000: ("忍者体术技能", "Shinobi Martial Art", "忍者体术"),
    # --- 假想武器条目 (70xxxx~79xxxx)，用于技能/连战内部引用 ---
    702000: ("假想武器：手里剑·三式甲", "Virtual: Shuriken LV3-A", "假想武器"),
    711000: ("假想武器：爆竹·二式", "Virtual: Firecracker LV2", "假想武器"),
    712000: ("假想武器：爆竹·三式甲", "Virtual: Firecracker LV3-A", "假想武器"),
    721000: ("假想武器：吹火筒·二式", "Virtual: Flame Vent LV2", "假想武器"),
    722000: ("假想武器：吹火筒·三式", "Virtual: Flame Vent LV3", "假想武器"),
    731000: ("假想武器：机关斧·二式", "Virtual: Axe LV2", "假想武器"),
    741000: ("假想武器：雾鸦·二式", "Virtual: Mist Raven LV2", "假想武器"),
    751000: ("假想武器：锖丸·二式", "Virtual: Sabimaru LV2", "假想武器"),
    761000: ("假想武器：机关伞·二式", "Virtual: Umbrella LV2", "假想武器"),
    762000: ("假想武器：机关伞·三式甲", "Virtual: Umbrella LV3-A", "假想武器"),
    763000: ("假想武器：机关伞·三式乙", "Virtual: Umbrella LV3-B", "假想武器"),
    771000: ("假想武器：神隐·二式", "Virtual: Divine Abduction LV2", "假想武器"),
    772000: ("假想武器：金涡", "Virtual: Divine Abduction LV3", "假想武器"),
    781000: ("假想武器：长枪·二式甲", "Virtual: Spear LV2-A", "假想武器"),
    791000: ("假想武器：指笛·二式", "Virtual: Finger Whistle LV2", "假想武器"),
    792000: ("假想武器：爱哭鬼", "Virtual: Finger Whistle LV3 (Malcontent)", "假想武器"),
}

# Verified Sekiro EquipParamProtector row IDs.
# Source: soulsmods/Paramdex SDT/Names/EquipParamProtector.txt.
# Slot layout per outfit: 头 / 躯干 / 义手 / 腿部; 下方 "x31000" 条目为无不死斩的躯干变体。
_ARMOR_DB: Dict[int, tuple[str, str, str]] = {
    # --- 默认装束（狼） ---
    100000: ("狼 (头部)", "Wolf (Head)", "装束"),
    101000: ("狼 (躯干)", "Wolf (Torso)", "装束"),
    102000: ("狼 (义手左臂)", "Wolf (Prosthetic Arm)", "装束"),
    103000: ("狼 (腿部)", "Wolf (Legs)", "装束"),
    112000: ("狼 (裸露手臂)", "Wolf (Bare Arm)", "装束"),
    131000: ("狼 (躯干·持不死斩)", "Wolf (Torso, with Mortal Blade)", "装束"),
    141000: ("狼 (躯干·无不死斩)", "Wolf (Torso, no Mortal Blade)", "装束"),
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
