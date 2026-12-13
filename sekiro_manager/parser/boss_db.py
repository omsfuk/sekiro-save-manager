"""Sekiro Boss and Mini-Boss progression catalogs using Memory/Remnant IDs and Record 1000 Event Flags."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Optional, Set, Tuple

from .event_flags import EventFlagTable


@dataclass(frozen=True)
class BossDef:
    order: int
    boss_id: str
    name_cn: str
    name_en: str
    memory_id: int
    remnant_id: int
    category: str  # "main" | "optional" | "severance" | "severance_opt" | "shura" | "inner"
    category_cn: str
    area_cn: str
    reward_note: str


BOSS_CATALOG: Tuple[BossDef, ...] = (
    BossDef(1, "gyoubu", "鬼形部", "Gyoubu Oniwa", 5200, 5300, "main", "主线必打", "苇名城 城邑·大手门", "战斗记忆 + 机关筒"),
    BossDef(2, "lady_butterfly", "幻影之蝶", "Lady Butterfly", 5201, 5301, "optional", "支线可选", "平田宅邸·隐秘佛堂", "战斗记忆 + 樱露"),
    BossDef(3, "genichiro", "苇名弦一郎", "Genichiro Ashina", 5202, 5302, "main", "主线必打", "苇名城 主城·天守阁", "战斗记忆 + 巴流秘传"),
    BossDef(4, "screen_monkeys", "屏风猿猴", "Folding Screen Monkeys", 5203, 5303, "main", "主线必打", "金刚山 仙峰寺·幻廊", "战斗记忆 + 傀儡术"),
    BossDef(5, "guardian_ape", "狮子猿", "Guardian Ape", 5204, 5304, "main", "主线必打", "坠落之谷·菩萨谷", "战斗记忆 + 细指"),
    BossDef(6, "headless_ape", "无首狮子猿", "Headless Ape", 5213, 5313, "optional", "支线可选", "苇名之底·毒沼深处", "战斗记忆 + 血烟术 + 2颗佛珠"),
    BossDef(7, "corrupted_monk", "幻影破戒僧", "Corrupted Monk", 5205, 5305, "main", "主线必打", "苇名之底·水生村", "战斗记忆 + 水生呼吸术"),
    BossDef(8, "great_shinobi_owl", "巨型忍者 枭", "Great Shinobi Owl", 5206, 5306, "severance", "非修罗主线", "苇名城 主城·天守阁", "战斗记忆 + 常樱香木"),
    BossDef(9, "owl_father", "义父", "Owl (Father)", 5207, 5307, "severance_opt", "复归线可选", "平田宅邸·复归常人", "战斗记忆 + 常樱之花"),
    BossDef(10, "true_monk", "宫内破戒僧", "True Corrupted Monk", 5208, 5308, "severance", "非修罗主线", "源之宫·朱桥", "战斗记忆 + 龙之符契"),
    BossDef(11, "divine_dragon", "樱龙", "Divine Dragon", 5209, 5309, "severance", "非修罗主线", "源之宫·神域", "战斗记忆 + 樱龙之泪"),
    BossDef(12, "isshin_shura", "苇名一心（修罗）", "Isshin Ashina", 5212, 5312, "shura", "修罗线专属", "苇名城 主城·天守阁", "战斗记忆 + 秘传·一心"),
    BossDef(13, "demon_of_hatred", "怨恨之鬼", "Demon of Hatred", 5210, 5310, "severance_opt", "非修罗可选", "苇名城 城邑·大手门(内府来袭)", "战斗记忆 + 源之琉璃×2"),
    BossDef(14, "sword_saint_isshin", "剑圣 苇名一心", "Isshin, the Sword Saint", 5211, 5311, "severance", "非修罗终战", "苇名城 贮水城区·芒草地", "战斗记忆 + 秘传·龙闪"),
    BossDef(15, "inner_genichiro", "心中的弦一郎", "Inner Genichiro", 5220, 5320, "inner", "心中连战", "稀世强者连战·御子", "秘传·樱舞"),
    BossDef(16, "inner_father", "心中的义父", "Inner Father", 5221, 5321, "inner", "心中连战", "稀世强者连战·修罗", "其他记忆·修罗（连战奖励）"),
    BossDef(17, "inner_isshin", "心中的一心", "Inner Isshin", 5222, 5322, "inner", "心中连战", "稀世强者连战·断绝不死", "其他记忆·天狗（连战奖励）"),
)

_SEVERANCE_TRIGGER_IDS: Set[int] = {
    5206, 5306, 5207, 5307, 5208, 5308, 5209, 5309, 5210, 5310, 5211, 5311
}


@dataclass
class BossStatus:
    boss: BossDef
    state: str  # "defeated_consumed" | "defeated_pending" | "remaining" | "locked_other_route"
    state_cn: str
    defeated: bool


@dataclass
class BossProgressSummary:
    statuses: List[BossStatus]
    route: str  # "shura" | "severance" | "early"
    route_cn: str

    @property
    def defeated_base(self) -> int:
        return sum(1 for s in self.statuses if s.defeated and s.boss.category != "inner")

    @property
    def reachable_base_total(self) -> int:
        if self.route == "shura":
            return 8
        if self.route == "severance":
            return 13
        return 14

    @property
    def defeated_inner(self) -> int:
        return sum(1 for s in self.statuses if s.defeated and s.boss.category == "inner")

    @property
    def total_inner(self) -> int:
        return 3

    @property
    def defeated_all(self) -> int:
        return self.defeated_base + self.defeated_inner

    @property
    def defeated_list(self) -> List[BossStatus]:
        return [s for s in self.statuses if s.defeated]

    @property
    def remaining_base_list(self) -> List[BossStatus]:
        return [s for s in self.statuses if s.state == "remaining" and s.boss.category != "inner"]

    @property
    def remaining_inner_list(self) -> List[BossStatus]:
        return [s for s in self.statuses if s.state == "remaining" and s.boss.category == "inner"]

    @property
    def pending_memory_list(self) -> List[BossStatus]:
        return [s for s in self.statuses if s.state == "defeated_pending"]


def analyze_boss_progress(items: Iterable, acquired_ids: Optional[Iterable[int]] = None) -> BossProgressSummary:
    """Analyze defeated and remaining Sekiro bosses from parsed inventory/key items.

    ``acquired_ids`` optionally accepts Record 1007 param ids. Those entries survive after
    the memory/remnant is consumed at an idol, so they are an independent and more reliable
    defeat signal than the inventory alone.
    """
    pids: Set[int] = set()
    for it in items:
        if getattr(it, "category", "") == "good":
            pids.add(int(getattr(it, "raw_id", 0)) & 0x0FFFFFFF)

    acquired: Set[int] = set()
    if acquired_ids is not None:
        acquired = {int(pid) & 0x0FFFFFFF for pid in acquired_ids}

    # Memory/remnant ids seen anywhere (inventory or the persistent acquired-goods table)
    seen = pids | acquired

    has_shura = (5212 in seen) or (5312 in seen)
    has_severance = any(pid in seen for pid in _SEVERANCE_TRIGGER_IDS)

    if has_shura and not has_severance:
        route = "shura"
        route_cn = "修罗结局线"
    elif has_severance:
        route = "severance"
        route_cn = "非修罗路线 (断绝不死/复归/还乡)"
    else:
        route = "early"
        route_cn = "前中期 (尚未抉择路线)"

    statuses: List[BossStatus] = []
    for boss in BOSS_CATALOG:
        if boss.remnant_id in pids:
            statuses.append(
                BossStatus(
                    boss=boss,
                    state="defeated_consumed",
                    state_cn="已击败（已强化）",
                    defeated=True,
                )
            )
        elif boss.memory_id in pids:
            statuses.append(
                BossStatus(
                    boss=boss,
                    state="defeated_pending",
                    state_cn="已击败（待鬼佛强化）",
                    defeated=True,
                )
            )
        elif boss.remnant_id in acquired or boss.memory_id in acquired:
            # Consumed at an idol: gone from the inventory but still in Record 1007.
            statuses.append(
                BossStatus(
                    boss=boss,
                    state="defeated_consumed",
                    state_cn="已击败（记录 1007 证实已强化）",
                    defeated=True,
                )
            )
        elif (route == "shura" and boss.category in ("severance", "severance_opt")) or (
            route == "severance" and boss.category == "shura" and not has_shura
        ):
            statuses.append(
                BossStatus(
                    boss=boss,
                    state="locked_other_route",
                    state_cn="另一结局线专属",
                    defeated=False,
                )
            )
        else:
            statuses.append(
                BossStatus(
                    boss=boss,
                    state="remaining",
                    state_cn="尚未击败",
                    defeated=False,
                )
            )

    return BossProgressSummary(statuses=statuses, route=route, route_cn=route_cn)


@dataclass(frozen=True)
class EliteDef:
    order: int
    elite_id: str
    name_cn: str
    name_en: str
    category: str  # "general" | "spears" | "lone_shadow" | "drunkard" | "area_elite" | "headless" | "shichimen"
    category_cn: str
    area_cn: str
    evidence_cn: str
    defeat_flag: int
    reward_flag: int
    good_ids: Tuple[int, ...] = ()
    weapon_ids: Tuple[int, ...] = ()


ELITE_CATALOG: Tuple[EliteDef, ...] = (
    EliteDef(1, "leader_shigenori_yamauchi", "组长 山内重则", "Leader Shigenori Yamauchi", "general", "武士大将", "苇名城 贮水城区·序章", "药丸（序章教学精英）", defeat_flag=11120390, reward_flag=51112920),
    EliteDef(2, "general_naomori_kawarada", "武士大将 河原田直盛", "General Naomori Kawarada", "general", "武士大将", "苇名城 城邑·城门道", "佛珠 + 伤药葫芦种子", defeat_flag=11100300, reward_flag=6760),
    EliteDef(3, "general_tenzen_yamauchi", "武士大将 山内典膳", "General Tenzen Yamauchi", "general", "武士大将", "苇名城 城邑·虎口阶梯后", "佛珠 + 伤药葫芦种子", defeat_flag=11100301, reward_flag=6762),
    EliteDef(4, "general_kuranosuke_matsumoto", "武士大将 松本内藏佑", "General Kuranosuke Matsumoto", "general", "武士大将", "苇名城 主城·正门石阶", "佛珠", defeat_flag=11110410, reward_flag=6766),
    EliteDef(5, "seven_spears_shikibu", "苇名七本枪 山内式部利胜", "Seven Ashina Spears - Shikibu Toshikatsu Yamauchi", "spears", "苇名七本枪", "苇名城 贮水城区·观月望楼", "佛珠", defeat_flag=11120530, reward_flag=6769),
    EliteDef(6, "seven_spears_shume", "苇名七本枪 鬼庭主马雅次", "Seven Ashina Spears - Shume Masaji Oniwa", "spears", "苇名七本枪", "苇名城 贮水城区（内府来袭）", "佛珠", defeat_flag=11120521, reward_flag=6786),
    EliteDef(7, "lone_shadow_longswordsman", "孤影众 太刀足", "Lone Shadow Longswordsman", "lone_shadow", "孤影众", "苇名城 贮水城区·枯井底", "佛珠 + 铁屑", defeat_flag=11120450, reward_flag=6770),
    EliteDef(8, "lone_shadow_vilehand", "孤影众 忌手", "Lone Shadow Vilehand", "lone_shadow", "孤影众", "苇名城 主城·武士候命室（内府初袭）", "佛珠 + 死蜡瘤", defeat_flag=11110305, reward_flag=6779),
    EliteDef(9, "lone_shadow_masanaga_castle", "孤影众 枪足之正长（白蛇神社）", "Lone Shadow Masanaga (Ashina Castle)", "lone_shadow", "孤影众", "苇名城 主城·白蛇神社（内府初袭）", "佛珠 + 黄色火硝", defeat_flag=11110316, reward_flag=6780),
    EliteDef(10, "lone_shadow_masanaga_hirata", "孤影众 枪足之正长（平田宅邸）", "Lone Shadow Masanaga (Hirata Revisit)", "lone_shadow", "孤影众", "平田宅邸·复归常人（义父铃铛）", "佛珠", defeat_flag=11000353, reward_flag=6781),
    EliteDef(11, "juzou_hirata", "蚺蛇重藏（平田宅邸）", "Juzou the Drunkard", "drunkard", "酒鬼 / 重藏系", "平田宅邸·正殿前", "佛珠 + 浊酒", defeat_flag=11000300, reward_flag=6764),
    EliteDef(12, "tokujiro_glutton", "牛饮德次郎", "Tokujiro the Glutton", "drunkard", "酒鬼 / 重藏系", "苇名之底·隐藏森林", "佛珠 + 猿酒", defeat_flag=11500490, reward_flag=6776),
    EliteDef(13, "juzou_hirata_revisit", "蚺蛇重藏（复归常人）", "Juzou the Drunkard (Hirata Revisit)", "drunkard", "酒鬼 / 重藏系", "平田宅邸·复归常人（义父铃铛）", "佛珠", defeat_flag=11000301, reward_flag=6782),
    EliteDef(14, "shigekichi_red_guard", "赤备重吉", "Shigekichi of the Red Guard", "drunkard", "酒鬼 / 重藏系", "苇名城 城邑·桥下山谷（内府来袭）", "佛珠", defeat_flag=11100480, reward_flag=6787),
    EliteDef(15, "chained_ogre", "赤鬼（虎口阶梯）", "Chained Ogre (Outskirts)", "area_elite", "各地精英", "苇名城 城邑·虎口阶梯", "忍者之药理知识·甲 + 佛珠", defeat_flag=11100310, reward_flag=6761, weapon_ids=(620000,)),
    EliteDef(16, "shinobi_hunter_enshin", "忍者猎人 弥山院圆真", "Shinobi Hunter Enshin of Misen", "area_elite", "各地精英", "平田宅邸·竹林坡前", "佛珠", defeat_flag=11000330, reward_flag=6763),
    EliteDef(17, "blazing_bull", "火牛", "Blazing Bull", "area_elite", "各地精英", "苇名城 主城·正门", "兽之恶业 + 佛珠", defeat_flag=11110440, reward_flag=6765, weapon_ids=(660300,)),
    EliteDef(18, "ashina_elite_jinsuke", "苇名流 佐濑甚助", "Ashina Elite - Jinsuke Saze", "area_elite", "各地精英", "苇名城 主城·苇名流道场", "佛珠", defeat_flag=11110504, reward_flag=6767),
    EliteDef(19, "armored_warrior", "铠甲武士", "Armored Warrior", "area_elite", "各地精英", "金刚山 仙峰寺·廊桥", "躯干吐息·阴 + 佛珠", defeat_flag=12000400, reward_flag=6771, weapon_ids=(630000,)),
    EliteDef(20, "centipede_senun", "长爪蜈蚣 仙云", "Long-arm Centipede Sen-Un", "area_elite", "各地精英", "金刚山 仙峰寺·经堂", "佛珠 + 黄色火硝", defeat_flag=12000279, reward_flag=6772),
    EliteDef(21, "snake_eyes_shirafuji", "蛇眼 白藤", "Snake Eyes Shirafuji", "area_elite", "各地精英", "坠落之谷·铁炮要塞前", "佛珠", defeat_flag=11700200, reward_flag=6773),
    EliteDef(22, "centipede_giraffe", "长爪蜈蚣 峰云", "Long-arm Centipede Giraffe", "area_elite", "各地精英", "坠落之谷·铁炮要塞", "佛珠 + 黄色火硝", defeat_flag=11700425, reward_flag=6774),
    EliteDef(23, "snake_eyes_shirahagi", "蛇眼 白秋", "Snake Eyes Shirahagi", "area_elite", "各地精英", "苇名之底·毒沼", "佛珠", defeat_flag=11700201, reward_flag=6775),
    EliteDef(24, "mist_noble", "雾隐贵人", "Mist Noble", "area_elite", "各地精英", "苇名之底·隐藏森林寺院", "死蜡瘤 + 解除迷雾", defeat_flag=11500200, reward_flag=51500900),
    EliteDef(25, "orin_water", "水生的凛", "O'Rin of the Water", "area_elite", "各地精英", "苇名之底·水生村", "护命呼吸·阴 + 佛珠", defeat_flag=11500690, reward_flag=6777, weapon_ids=(660100,)),
    EliteDef(26, "chained_ogre_castle", "赤鬼（主城天守阁底层）", "Chained Ogre (Ashina Castle)", "area_elite", "各地精英", "苇名城 主城·天守阁底层（内府初袭）", "忍者之药理知识·乙 + 佛珠", defeat_flag=11110620, reward_flag=6778),
    EliteDef(27, "ashina_elite_ujinari", "苇名流 水生氏成", "Ashina Elite - Ujinari Mizuo", "area_elite", "各地精英", "苇名城 主城·天守阁下层密室（内府来袭）", "佛珠", defeat_flag=11110511, reward_flag=6785),
    EliteDef(28, "sakura_bull", "宫之樱牛", "Sakura Bull of the Palace", "area_elite", "各地精英", "源之宫·赏花舞台", "兽之恶业 + 佛珠", defeat_flag=12500570, reward_flag=6783, weapon_ids=(660500,)),
    EliteDef(29, "okami_leader_shizu", "淤加美长老 静", "Okami Leader Shizu", "area_elite", "各地精英", "源之宫·大樱树", "佛珠", defeat_flag=12500406, reward_flag=6784),
    EliteDef(30, "headless_outskirts", "哼将无首（城邑）", "Headless (Ashina Outskirts)", "headless", "五无首", "苇名城 城邑·洞穴", "哼将之降灵", defeat_flag=11100330, reward_flag=51100950, good_ids=(3350,)),
    EliteDef(31, "headless_castle", "哈将无首（主城护城河）", "Headless (Ashina Castle Moat)", "headless", "五无首", "苇名城 主城·护城河水底", "哈将之降灵", defeat_flag=11110660, reward_flag=51110973, good_ids=(3370,)),
    EliteDef(32, "headless_valley", "刚躯无首（坠落之谷）", "Headless (Sunken Valley)", "headless", "五无首", "坠落之谷·水下洞穴", "刚躯之降灵", defeat_flag=11700500, reward_flag=51700990, good_ids=(3380,)),
    EliteDef(33, "headless_forest", "月隐无首（隐藏森林）", "Headless (Hidden Forest)", "headless", "五无首", "苇名之底·隐藏森林", "月隐之降灵", defeat_flag=11500680, reward_flag=51500910, good_ids=(3390,)),
    EliteDef(34, "headless_palace", "夜叉无首（源之宫水底）", "Headless (Fountainhead Palace)", "headless", "五无首", "源之宫·水底", "夜叉戮之降灵", defeat_flag=12500550, reward_flag=52500940, good_ids=(3360,)),
    EliteDef(35, "shichimen_dungeon", "七面武士（地牢）", "Shichimen Warrior (Abandoned Dungeon)", "shichimen", "三七面武士", "地牢·投身之处", "纸人漂流", defeat_flag=11300200, reward_flag=51300910, good_ids=(3800,)),
    EliteDef(36, "shichimen_burrow", "七面武士（狮子猿巢穴）", "Shichimen Warrior (Ape's Burrow)", "shichimen", "三七面武士", "苇名之底·狮子猿巢穴", "爱哭鬼的指环", defeat_flag=11700520, reward_flag=6743, good_ids=(9791,), weapon_ids=(792000,)),
    EliteDef(37, "shichimen_palace", "七面武士（源之宫瀑布下）", "Shichimen Warrior (Fountainhead Palace)", "shichimen", "三七面武士", "源之宫·瀑布下", "源之琉璃", defeat_flag=12500580, reward_flag=52500930),
)


@dataclass
class EliteStatus:
    elite: EliteDef
    defeated: bool
    state_cn: str
    state: str = "remaining"  # "defeated" | "defeated_prev_ng" | "remaining"


@dataclass
class EliteProgressSummary:
    statuses: List[EliteStatus]
    used_event_flags: bool = False

    def category_counts(self, category: str) -> Tuple[int, int]:
        items = [s for s in self.statuses if s.elite.category == category]
        return sum(1 for s in items if s.defeated), len(items)

    @property
    def defeated_count(self) -> int:
        return sum(1 for s in self.statuses if s.defeated)

    @property
    def total_count(self) -> int:
        return len(self.statuses)

    @property
    def general_defeated(self) -> int:
        return self.category_counts("general")[0]

    @property
    def general_total(self) -> int:
        return self.category_counts("general")[1]

    @property
    def spears_defeated(self) -> int:
        return self.category_counts("spears")[0]

    @property
    def spears_total(self) -> int:
        return self.category_counts("spears")[1]

    @property
    def lone_shadow_defeated(self) -> int:
        return self.category_counts("lone_shadow")[0]

    @property
    def lone_shadow_total(self) -> int:
        return self.category_counts("lone_shadow")[1]

    @property
    def drunkard_defeated(self) -> int:
        return self.category_counts("drunkard")[0]

    @property
    def drunkard_total(self) -> int:
        return self.category_counts("drunkard")[1]

    @property
    def area_elite_defeated(self) -> int:
        return self.category_counts("area_elite")[0]

    @property
    def area_elite_total(self) -> int:
        return self.category_counts("area_elite")[1]

    @property
    def headless_defeated(self) -> int:
        return self.category_counts("headless")[0]

    @property
    def headless_total(self) -> int:
        return self.category_counts("headless")[1]

    @property
    def shichimen_defeated(self) -> int:
        return self.category_counts("shichimen")[0]

    @property
    def shichimen_total(self) -> int:
        return self.category_counts("shichimen")[1]

    @property
    def defeated_list(self) -> List[EliteStatus]:
        return [s for s in self.statuses if s.defeated]

    @property
    def remaining_list(self) -> List[EliteStatus]:
        return [s for s in self.statuses if not s.defeated]


def analyze_elite_progress(
    items: Iterable,
    event_flags: Optional[EventFlagTable] = None,
) -> EliteProgressSummary:
    """Analyze all 37 mini-bosses via Record 1000 Event Flags, falling back to unique drops."""
    if event_flags is not None and event_flags.has_valid_header:
        statuses: List[EliteStatus] = []
        for elite in ELITE_CATALOG:
            defeated_now = event_flags.is_set(elite.defeat_flag)
            reward_done = event_flags.is_set(elite.reward_flag)
            if defeated_now:
                statuses.append(
                    EliteStatus(elite=elite, defeated=True, state_cn="已击败", state="defeated")
                )
            elif reward_done:
                statuses.append(
                    EliteStatus(
                        elite=elite,
                        defeated=True,
                        state_cn="前周目已击败（本周目未重打）",
                        state="defeated_prev_ng",
                    )
                )
            else:
                statuses.append(
                    EliteStatus(elite=elite, defeated=False, state_cn="尚未击败", state="remaining")
                )
        return EliteProgressSummary(statuses=statuses, used_event_flags=True)

    good_pids: Set[int] = set()
    weapon_pids: Set[int] = set()
    for it in items:
        cat = getattr(it, "category", "")
        pid = int(getattr(it, "raw_id", 0)) & 0x0FFFFFFF
        if cat == "good":
            good_pids.add(pid)
        elif cat == "weapon":
            weapon_pids.add(pid)

    statuses = []
    for elite in ELITE_CATALOG:
        defeated = any(g in good_pids for g in elite.good_ids) or any(
            w in weapon_pids for w in elite.weapon_ids
        )
        statuses.append(
            EliteStatus(
                elite=elite,
                defeated=defeated,
                state_cn="已击败" if defeated else "尚未击败",
                state="defeated" if defeated else "remaining",
            )
        )
    return EliteProgressSummary(statuses=statuses, used_event_flags=False)


MAP_ORDER: Tuple[str, ...] = (
    "苇名城 城邑",
    "平田宅邸",
    "苇名城 主城",
    "苇名城 贮水城区",
    "金刚山 仙峰寺",
    "坠落之谷",
    "地牢 / 弃牢",
    "苇名之底",
    "源之宫",
    "稀世强者连战",
)


@dataclass(frozen=True)
class EncounterOption:
    map_name: str
    kind: str  # "boss" | "elite"
    target_id: str
    name_cn: str
    name_en: str
    category: str
    category_cn: str
    area_detail: str


def _extract_map_name(area_cn: str) -> str:
    if area_cn.startswith("地牢"):
        return "地牢 / 弃牢"
    for m in MAP_ORDER:
        if area_cn.startswith(m):
            return m
    return MAP_ORDER[0]


def get_encounters_by_map() -> List[Tuple[str, List[EncounterOption]]]:
    """Return ordered (map_name, [EncounterOption...]) with Bosses first, then Elites."""
    grouped = {m: [] for m in MAP_ORDER}
    for b in BOSS_CATALOG:
        m = _extract_map_name(b.area_cn)
        grouped[m].append(
            EncounterOption(
                map_name=m,
                kind="boss",
                target_id=b.boss_id,
                name_cn=b.name_cn,
                name_en=b.name_en,
                category=b.category,
                category_cn=b.category_cn,
                area_detail=b.area_cn,
            )
        )
    for e in ELITE_CATALOG:
        m = _extract_map_name(e.area_cn)
        grouped[m].append(
            EncounterOption(
                map_name=m,
                kind="elite",
                target_id=e.elite_id,
                name_cn=e.name_cn,
                name_en=e.name_en,
                category=e.category,
                category_cn=e.category_cn,
                area_detail=e.area_cn,
            )
        )
    return [(m, grouped[m]) for m in MAP_ORDER if grouped[m]]


def find_encounter(target_id: str) -> Optional[EncounterOption]:
    """Lookup an EncounterOption by boss_id or elite_id."""
    if not target_id:
        return None
    for _m, opts in get_encounters_by_map():
        for opt in opts:
            if opt.target_id == target_id:
                return opt
    return None
