"""Official Sekiro Sculptor's Idol catalog (BonfireWarpParam + zhoCN PlaceName FMG)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Optional, Set, Tuple


@dataclass(frozen=True)
class IdolDef:
    warp_id: int
    spawn_id: int
    entity_id: int
    text_id: int
    picture_id: int
    tab_id: int
    area_cn: str
    name_cn: str


IDOL_CATALOG: Tuple[IdolDef, ...] = (
    IdolDef(1000, 1002950, 1001950, 201000, 9201000, 9, '平田宅邸', '龙泉河畔 平田宅邸'),
    IdolDef(1001, 1002951, 1001951, 201001, 9201001, 9, '平田宅邸', '宅邸街'),
    IdolDef(1002, 1002952, 1001952, 201002, 9201002, 9, '平田宅邸', '竹林坡'),
    IdolDef(1003, 1002953, 1001953, 201003, 9201003, 9, '平田宅邸', '平田宅邸 主宅'),
    IdolDef(1004, 1002955, 1001955, 201005, 9201005, 9, '平田宅邸', '平田宅邸 回廊'),
    IdolDef(1005, 1002954, 1001954, 201004, 9201004, 9, '平田宅邸', '平田宅邸 隐藏佛堂'),
    IdolDef(1100, 1102950, 1101950, 201100, 1201100, 1, '苇名城 城邑', '破旧寺院'),
    IdolDef(1101, 1102956, 1101956, 201106, 1201106, 1, '苇名城 城邑', '苇名城 城邑'),
    IdolDef(1102, 1102951, 1101951, 201101, 1201101, 1, '苇名城 城邑', '城邑外围 城门道'),
    IdolDef(1103, 1102952, 1101952, 201102, 1201102, 1, '苇名城 城邑', '城邑外围 虎口阶梯'),
    IdolDef(1104, 1102953, 1101953, 201103, 1201103, 1, '苇名城 城邑', '桥下山谷'),
    IdolDef(1105, 1102954, 1101954, 201104, 1201104, 1, '苇名城 城邑', '正门外城区'),
    IdolDef(1106, 1102955, 1101955, 201105, 1201105, 1, '苇名城 城邑', '正门'),
    IdolDef(1107, 1102957, 1101957, 201107, 1201107, 1, '苇名城 城邑', '怨恨之火'),
    IdolDef(1110, 1112950, 1111950, 201110, 2201110, 2, '苇名城 主城', '苇名城 主城'),
    IdolDef(1111, 1112951, 1111951, 201111, 2201111, 2, '苇名城 主城', '天守阁上层 武士候命室'),
    IdolDef(1112, 1112957, 1111957, 201117, 2201117, 2, '苇名城 主城', '天守阁上层 苇名流道场'),
    IdolDef(1113, 1112952, 1111952, 201112, 2201112, 2, '苇名城 主城', '天守阁望楼'),
    IdolDef(1114, 1112953, 1111953, 201113, 2201113, 2, '苇名城 主城', '天守阁上层 神子居室'),
    IdolDef(1115, 1112956, 1111956, 201116, 2201116, 2, '苇名城 主城', '遗冢'),
    IdolDef(1116, 1112954, 1111954, 201114, 2201114, 2, '苇名城 主城', '白蛇神社'),
    IdolDef(1117, 1112955, 1111955, 201115, 2201115, 2, '苇名城 主城', '地牢入口'),
    IdolDef(1118, 1122951, 1121951, 201121, 2201121, 2, '苇名城 贮水城区', '苇名城 贮水城区'),
    IdolDef(1119, 1122950, 1121950, 201120, 2201120, 2, '苇名城 贮水城区', '暗道前'),
    IdolDef(1300, 1302950, 1301950, 201300, 4201300, 4, '地牢 / 弃牢', '地下水道'),
    IdolDef(1301, 1302951, 1301951, 201301, 4201301, 4, '地牢 / 弃牢', '投身之所'),
    IdolDef(1500, 1702955, 1701955, 201705, 7201705, 7, '苇名之底', '苇名之底'),
    IdolDef(1501, 1702954, 1701954, 201704, 7201704, 7, '苇名之底', '毒沼'),
    IdolDef(1502, 1702956, 1701956, 201706, 7201706, 7, '苇名之底', '狮子猿巢穴'),
    IdolDef(1503, 1502950, 1501950, 201500, 7201500, 7, '苇名之底', '隐藏森林'),
    IdolDef(1504, 1502951, 1501951, 201501, 7201501, 7, '苇名之底', '水生村'),
    IdolDef(1505, 1502952, 1501952, 201502, 7201502, 7, '苇名之底', '水车小屋'),
    IdolDef(1506, 1502953, 1501953, 201503, 7201503, 7, '苇名之底', '乘轿石洞'),
    IdolDef(1700, 1702957, 1701957, 201707, 6201707, 6, '坠落之谷', '社下山谷'),
    IdolDef(1701, 1702950, 1701950, 201700, 6201700, 6, '坠落之谷', '坠落之谷'),
    IdolDef(1702, 1702951, 1701951, 201701, 6201701, 6, '坠落之谷', '铁炮要塞'),
    IdolDef(1703, 1702952, 1701952, 201702, 6201702, 6, '坠落之谷', '裂缝洞窟'),
    IdolDef(1704, 1702958, 1701958, 201708, 6201708, 6, '坠落之谷', '菩萨谷'),
    IdolDef(1705, 1702953, 1701953, 201703, 6201703, 6, '坠落之谷', '狮子猿饮水处'),
    IdolDef(2000, 2002950, 2001950, 202000, 5202000, 5, '金刚山 仙峰寺', '金刚山 仙峰寺'),
    IdolDef(2001, 2002951, 2001951, 202001, 5202001, 5, '金刚山 仙峰寺', '修炼道'),
    IdolDef(2002, 2002952, 2001952, 202002, 5202002, 5, '金刚山 仙峰寺', '寺院境内'),
    IdolDef(2003, 2002953, 2001953, 202003, 5202003, 5, '金刚山 仙峰寺', '正殿'),
    IdolDef(2004, 2002954, 2001954, 202004, 5202004, 5, '金刚山 仙峰寺', '内殿'),
    IdolDef(2005, 2002955, 2001955, 202005, 5202005, 5, '金刚山 仙峰寺', '坠落之谷洞窟'),
    IdolDef(2006, 2002956, 2001956, 202006, 5202006, 5, '金刚山 仙峰寺', '钟鬼佛堂'),
    IdolDef(2500, 2502950, 2501950, 202500, 8202500, 8, '源之宫', '源之宫'),
    IdolDef(2501, 2502951, 2501951, 202501, 8202501, 8, '源之宫', '朱桥'),
    IdolDef(2502, 2502956, 2501956, 202506, 8202506, 8, '源之宫', '水生宅邸'),
    IdolDef(2503, 2502952, 2501952, 202502, 8202502, 8, '源之宫', '赏花舞台'),
    IdolDef(2504, 2502953, 2501953, 202503, 8202503, 8, '源之宫', '巨大樱树'),
    IdolDef(2505, 2502954, 2501954, 202504, 8202504, 8, '源之宫', '皇宫内'),
    IdolDef(2506, 2502957, 2501957, 202507, 8202507, 8, '源之宫', '喂食处'),
    IdolDef(2507, 2502958, 2501958, 202508, 8202508, 8, '源之宫', '坛子贵人'),
    IdolDef(2508, 2502955, 2501955, 202505, 8202505, 8, '源之宫', '神域'),
)

IDOL_BY_SPAWN_ID: Dict[int, IdolDef] = {}
IDOL_BY_PICTURE_ID: Dict[int, IdolDef] = {}
for _idol in IDOL_CATALOG:
    IDOL_BY_SPAWN_ID[_idol.spawn_id] = _idol
    IDOL_BY_SPAWN_ID.setdefault(_idol.entity_id, _idol)
    IDOL_BY_PICTURE_ID[_idol.picture_id] = _idol

DEFAULT_IDOL_BY_AREA: Dict[str, int] = {
    "平田宅邸": 9201000,
    "苇名城 城邑": 1201100,
    "苇名城 主城": 2201110,
    "苇名城 贮水城区": 2201120,
    "地牢 / 弃牢": 4201300,
    "苇名之底": 7201500,
    "坠落之谷": 6201700,
    "金刚山 仙峰寺": 5202000,
    "源之宫": 8202500,
    "稀世强者连战": 1201100,
}

WORLD_TOD_LABELS: Dict[int, str] = {
    0: "清晨",
    1: "正午",
    2: "黄昏",
    3: "深夜",
}

_TOD_NIGHT_IDS: Set[int] = {5209, 5309, 9000, 5210, 5310, 5211, 5311}
_TOD_DUSK_IDS: Set[int] = {5212, 5312, 5206, 5306, 5208, 5308}
_TOD_DUSK_RELIC_IDS: Set[int] = {2400, 2500, 2501}
_TOD_NOON_IDS: Set[int] = {5202, 5302, 5203, 5303, 5204, 5304, 5205, 5305, 2400, 2500, 2501}


def infer_world_tod(
    items: Iterable,
    acquired_ids: Optional[Iterable[int]] = None,
    idol_spawn_id: int = 0,
) -> int:
    """Infer Sekiro world time-of-day (0=清晨, 1=正午, 2=黄昏, 3=深夜) from progression goods."""
    seen: Set[int] = set()
    for it in items:
        if getattr(it, "category", "") == "good":
            seen.add(int(getattr(it, "raw_id", 0)) & 0x0FFFFFFF)
    if acquired_ids is not None:
        for pid in acquired_ids:
            seen.add(int(pid) & 0x0FFFFFFF)

    if int(idol_spawn_id or 0) == 1102957 or (seen & _TOD_NIGHT_IDS):
        return 3
    if (seen & _TOD_DUSK_IDS) or _TOD_DUSK_RELIC_IDS.issubset(seen):
        return 2
    if seen & _TOD_NOON_IDS:
        return 1
    return 0


def lookup_idol(spawn_id: int) -> Optional[IdolDef]:
    """Resolve a Record 1001 bonfire spawn/entity ID into an official IdolDef."""
    if not spawn_id or spawn_id == 0xFFFFFFFF:
        return None
    return IDOL_BY_SPAWN_ID.get(int(spawn_id))


def default_idol_picture_for_area(area_name: str) -> int:
    """Return a representative official Idol picture_id for a region name."""
    name = (area_name or '').strip()
    if name in DEFAULT_IDOL_BY_AREA:
        return DEFAULT_IDOL_BY_AREA[name]
    for region, pic_id in DEFAULT_IDOL_BY_AREA.items():
        if region and (region in name or name in region):
            return pic_id
    return 1201100
