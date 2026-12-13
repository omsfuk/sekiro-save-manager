"""Official Sekiro in-game item/skill icon loader, exact ID mapper, and painterly sumi-e fallback."""

from __future__ import annotations

import math
import sys
from collections import OrderedDict
from pathlib import Path
from typing import Dict, Optional, Tuple

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)

from sekiro_manager.ui import palette as P

_ITEM_ART_CACHE: "OrderedDict[Tuple[str, str, int, str], QPixmap]" = OrderedDict()
_RAW_ASSET_CACHE: Dict[str, Optional[QPixmap]] = {}


def _resolve_items_dir() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "sekiro_manager" / "ui" / "assets" / "items"
        if bundled.exists():
            return bundled
    return Path(__file__).resolve().parent / "assets" / "items"


ITEMS_DIR = _resolve_items_dir()

# Exact Param ID -> extracted official Sekiro in-game sprite mappings.
_GOODS_ASSET_MAP: Dict[int, str] = {
    94: "icon_00262.png",  # 系统动作：血文字录制
    95: "icon_00262.png",  # 系统动作：残影呼唤
    1000: "icon_00001.png",  # 纸人
    1100: "icon_00510.png",  # 回生之力
    1101: "icon_00510.png",  # 回生之力碎片
    1110: "icon_00510.png",  # 临时回生之力
    1200: "icon_00420.png",  # 技能点数
    2000: "icon_00510.png",  # 回生之术
    2100: "icon_01950.png",  # 忍术：血烟术
    2110: "icon_01960.png",  # 忍术：傀儡术
    2120: "icon_01970.png",  # 忍术：血刀术
    2300: "icon_01000.png",  # 楔丸 (右手持刀解锁)
    2310: "icon_00520.png",  # 忍者义手 (左手解锁)
    2390: "icon_00573.png",  # 夜视 (系统标记)
    2400: "icon_00540.png",  # 不死斩
    2420: "icon_00542.png",  # 水生呼吸术
    2450: "icon_00951.png",  # 对空忍杀技法书
    2460: "icon_01750.png",  # 秘传：秘传·龙闪解禁
    2461: "icon_00961.png",  # 飞渡浮舟技法书
    2462: "icon_01780.png",  # 秘传：火焰居合解禁
    2470: "icon_01840.png",  # 被动强化：忍者之药理知识·丙
    2471: "icon_01840.png",  # 被动强化：忍者之药理知识·丁
    2472: "icon_01840.png",  # 被动强化：忍者之药理知识·戊
    2475: "icon_01850.png",  # 被动强化：纸人持有上限·戊
    2480: "icon_01860.png",  # 被动强化：护命呼吸·阴
    2481: "icon_01870.png",  # 被动强化：躯干吐息·阴
    2490: "icon_01650.png",  # 秘传：旋风斩解禁
    2500: "icon_00543.png",  # 馨香水莲
    2501: "icon_00544.png",  # 结宿之石
    2502: "icon_00545.png",  # 常樱香木
    2503: "icon_00546.png",  # 常樱之花
    2920: "icon_00910.png",  # 忍者招式秘籍
    2921: "icon_00930.png",  # 忍者义手招式秘籍
    2922: "icon_00900.png",  # 苇名流秘籍
    2923: "icon_00920.png",  # 仙峰寺拳法秘籍
    2924: "icon_00940.png",  # 秘传·苇名无心流秘籍
    2930: "icon_00460.png",  # 龙咳治疗解禁
    3000: "icon_00151.png",  # 伤药葫芦
    3001: "icon_00150.png",  # 伤药葫芦 (空)
    3020: "icon_00010.png",  # 药丸
    3040: "icon_00015.png",  # 噬神
    3051: "icon_00100.png",  # 赤成珠
    3060: "icon_00012.png",  # 牡丹饼
    3061: "icon_00012.png",  # 牡丹饼 (惜别)
    3070: "icon_00583.png",  # 柿子
    3071: "icon_00586.png",  # 太郎柿
    3080: "icon_00013.png",  # 米
    3081: "icon_00014.png",  # 细雪
    3200: "icon_00020.png",  # 解毒粉
    3210: "icon_00021.png",  # 灭火粉
    3211: "icon_00021.png",  # 赤备灭火粉
    3220: "icon_00022.png",  # 驱怖粉
    3230: "icon_00023.png",  # 鳗鱼胆
    3250: "icon_00030.png",  # 中毒药
    3290: "icon_00031.png",  # 咬物
    3291: "icon_00280.png",  # 臼齿
    3300: "icon_00161.png",  # 绿苔歪嘴葫芦
    3310: "icon_00171.png",  # 红色干枯歪嘴葫芦
    3320: "icon_00181.png",  # 紫斑歪嘴葫芦
    3350: "icon_00270.png",  # 哼将之降灵
    3360: "icon_00271.png",  # 夜叉戮之降灵
    3370: "icon_00273.png",  # 哈将之降灵
    3380: "icon_00272.png",  # 刚躯之降灵
    3390: "icon_00274.png",  # 月隐之降灵
    3400: "icon_00040.png",  # 哼将糖
    3410: "icon_00041.png",  # 夜叉戮糖
    3420: "icon_00043.png",  # 哈将糖
    3430: "icon_00042.png",  # 刚躯糖
    3440: "icon_00044.png",  # 月隐糖
    3450: "icon_00045.png",  # 神之飞雪
    3500: "icon_00050.png",  # 陶片
    3510: "icon_00051.png",  # 灰烬团
    3520: "icon_00052.png",  # 油
    3530: "icon_00090.png",  # 鸣种
    3580: "icon_00191.png",  # 五色米
    3600: "icon_00060.png",  # 招财壬生气球
    3610: "icon_00061.png",  # 招魂壬生气球
    3620: "icon_00062.png",  # 招物壬生气球
    3630: "icon_00063.png",  # 招纸人壬生气球
    3700: "icon_00070.png",  # 小钱袋
    3704: "icon_00071.png",  # 中钱袋
    3708: "icon_00072.png",  # 大钱袋
    3720: "icon_00080.png",  # 襁褓地藏
    3721: "icon_00081.png",  # 阵左的襁褓地藏
    3730: "icon_00110.png",  # 钟鬼
    3800: "icon_00250.png",  # 纸人漂流
    3900: "icon_00260.png",  # 寄鹰筒
    3980: "icon_00262.png",  # 归佛
    3990: "icon_00261.png",  # 幻廊之铃
    4000: "icon_00400.png",  # 佛珠 (碎片)
    4100: "icon_00401.png",  # 第 1 串佛珠串
    4101: "icon_00401.png",  # 第 2 串佛珠串
    4102: "icon_00401.png",  # 第 3 串佛珠串
    4103: "icon_00401.png",  # 第 4 串佛珠串
    4104: "icon_00401.png",  # 第 5 串佛珠串
    4105: "icon_00401.png",  # 第 6 串佛珠串
    4106: "icon_00401.png",  # 第 7 串佛珠串
    4107: "icon_00401.png",  # 第 8 串佛珠串
    4108: "icon_00401.png",  # 第 9 串佛珠串
    4109: "icon_00401.png",  # 第 10 串佛珠串
    4400: "icon_00450.png",  # 葫芦种子
    5100: "icon_00410.png",  # 龙之舞乐面具
    5200: "icon_00410.png",  # 战斗记忆：鬼形部
    5201: "icon_00412.png",  # 战斗记忆：幻影之蝶
    5202: "icon_00414.png",  # 战斗记忆：苇名弦一郎
    5203: "icon_00416.png",  # 战斗记忆：屏风猿猴
    5204: "icon_00418.png",  # 战斗记忆：狮子猿
    5205: "icon_00420.png",  # 战斗记忆：幻影破戒僧
    5206: "icon_00422.png",  # 战斗记忆：巨型忍者 枭
    5207: "icon_00424.png",  # 战斗记忆：义父
    5208: "icon_00426.png",  # 战斗记忆：宫内破戒僧
    5209: "icon_00428.png",  # 战斗记忆：樱龙
    5210: "icon_00430.png",  # 战斗记忆：怨恨之鬼
    5211: "icon_00432.png",  # 战斗记忆：剑圣 苇名一心
    5212: "icon_00434.png",  # 战斗记忆：苇名一心（修罗）
    5213: "icon_00436.png",  # 战斗记忆：无首狮子猿
    5220: "icon_00972.png",  # 战斗记忆：心中的弦一郎
    5221: "icon_00974.png",  # 战斗记忆：心中的义父
    5222: "icon_00976.png",  # 战斗记忆：心中的一心
    5300: "icon_00411.png",  # 战斗残滓：鬼形部
    5301: "icon_00413.png",  # 战斗残滓：幻影之蝶
    5302: "icon_00415.png",  # 战斗残滓：苇名弦一郎
    5303: "icon_00417.png",  # 战斗残滓：屏风猿猴
    5304: "icon_00419.png",  # 战斗残滓：狮子猿
    5305: "icon_00421.png",  # 战斗残滓：幻影破戒僧
    5306: "icon_00423.png",  # 战斗残滓：巨型忍者 枭
    5307: "icon_00425.png",  # 战斗残滓：义父
    5308: "icon_00427.png",  # 战斗残滓：宫内破戒僧
    5309: "icon_00429.png",  # 战斗残滓：樱龙
    5310: "icon_00431.png",  # 战斗残滓：怨恨之鬼
    5311: "icon_00433.png",  # 战斗残滓：剑圣 苇名一心
    5312: "icon_00435.png",  # 战斗残滓：苇名一心（修罗）
    5313: "icon_00437.png",  # 战斗残滓：无首狮子猿
    5320: "icon_00973.png",  # 战斗残滓：心中的弦一郎
    5321: "icon_00975.png",  # 战斗残滓：心中的义父
    5322: "icon_00977.png",  # 战斗残滓：心中的一心
    5400: "icon_00410.png",  # 战斗记忆 (通用占位)
    5500: "icon_00440.png",  # 舞乐面具碎片·右
    5501: "icon_00441.png",  # 舞乐面具碎片·龙
    5502: "icon_00442.png",  # 舞乐面具碎片·左
    5600: "icon_00011.png",  # 龙胤露滴
    6000: "icon_00600.png",  # 铁屑
    6010: "icon_00601.png",  # 磁铁屑
    6020: "icon_00602.png",  # 金刚屑
    6100: "icon_00610.png",  # 黑色火硝
    6200: "icon_00620.png",  # 黄色火硝
    6210: "icon_00621.png",  # 雷汞
    6300: "icon_00630.png",  # 脂蜡瘤
    6310: "icon_00631.png",  # 死蜡瘤
    6400: "icon_00640.png",  # 源之琉璃
    9000: "icon_00550.png",  # 樱龙之泪
    9003: "icon_00567.png",  # 九郎的护身符
    9009: "icon_00592.png",  # 樱露
    9010: "icon_00561.png",  # 少主的守护铃
    9011: "icon_00582.png",  # 义父的守护铃
    9020: "icon_00562.png",  # 花菖蒲印笼
    9052: "icon_00576.png",  # 鲤鱼的红眼球
    9060: "icon_00569.png",  # 龙之符契
    9061: "icon_00574.png",  # 穴山的手印
    9070: "icon_00593.png",  # 京城水
    9071: "icon_00594.png",  # 鱼王的白须
    9080: "icon_00595.png",  # 红白色风车
    9081: "icon_00596.png",  # 洁白的风车
    9090: "icon_00568.png",  # 给九郎的米
    9091: "icon_00551.png",  # 冰泪
    9100: "icon_00578.png",  # 苇名酒
    9101: "icon_00579.png",  # 浊酒
    9102: "icon_00580.png",  # 猿酒
    9103: "icon_00581.png",  # 龙泉
    9104: "icon_00578.png",  # 苇名酒 (永真)
    9105: "icon_00579.png",  # 剑圣的浊酒
    9180: "icon_00571.png",  # 尊贵饵食
    9181: "icon_00572.png",  # 真正尊贵饵食 (甲)
    9182: "icon_00572.png",  # 真正尊贵饵食 (乙)
    9192: "icon_00584.png",  # 鲜柿子
    9193: "icon_00585.png",  # 干柿子
    9200: "icon_00811.png",  # 关于破幻之物的备忘
    9205: "icon_00810.png",  # 道策的手记
    9206: "icon_00800.png",  # 鼠相笔记
    9207: "icon_00801.png",  # 苇名城订购单
    9209: "icon_00805.png",  # 关于摇篮之仪的笔记
    9210: "icon_00806.png",  # 断绝龙胤之书 (上)
    9211: "icon_00807.png",  # 断绝龙胤之书 (下)
    9212: "icon_00815.png",  # 香花的手记
    9213: "icon_00817.png",  # 关于石头的书
    9214: "icon_00808.png",  # 巴的手记
    9216: "icon_00812.png",  # 关于复归常人的笔记
    9217: "icon_00813.png",  # 喷火筒的笔记
    9218: "icon_00814.png",  # 寄鹰狼烟的笔记
    9219: "icon_00822.png",  # 一心的字条
    9220: "icon_00816.png",  # 关于结石的笔记 (狼)
    9221: "icon_00818.png",  # 锈丸的笔记·购前
    9222: "icon_00818.png",  # 锈丸的笔记·购后
    9225: "icon_00820.png",  # 雾鸦素材提示·购前
    9226: "icon_00820.png",  # 雾鸦素材提示·购后
    9227: "icon_00821.png",  # 黑色卷轴
    9402: "icon_00565.png",  # 值班房的钥匙
    9403: "icon_00563.png",  # 隐藏佛堂的钥匙
    9404: "icon_00564.png",  # 暗道的钥匙
    9405: "icon_00566.png",  # 铁炮要塞神社的钥匙
    9701: "icon_00650.png",  # 幻影苦无（义手组件）
    9721: "icon_00651.png",  # 冒烟松脂
    9791: "icon_00652.png",  # 爱哭鬼的指环
    9810: "icon_00754.png",  # 其他记忆·苇名的古老忍者
    10000: "icon_02010.png",  # 宝鲤之鳞
    12000: "icon_00972.png",  # 连战：解锁心中弦一郎
    12020: "icon_00976.png",  # 连战：解锁心中一心
    12500: "icon_00262.png",  # 连战：物品重置检测
    12600: "icon_00410.png",  # 连战：心中弦一郎奖励检测
    910000: "icon_00940.png",  # 调试用：新游戏技能解禁
}

_WEAPONS_ASSET_MAP: Dict[int, str] = {
    5000: "icon_01000.png",  # 楔丸
    5100: "icon_01370.png",  # 流派招式：旋风斩
    5200: "icon_01440.png",  # 流派招式：寄鹰斩
    5300: "icon_01510.png",  # 流派招式：一字斩
    5400: "icon_01750.png",  # 秘传招式：秘传·龙闪
    5500: "icon_01530.png",  # 流派招式：绝技·苇名十字斩
    5600: "icon_01760.png",  # 秘传招式：绝技·飞渡浮舟
    5700: "icon_01770.png",  # 流派招式：绝技·不死斩
    5800: "icon_01620.png",  # 流派招式：仙峰脚
    5900: "icon_01600.png",  # 流派招式：叩拜连击拳
    6000: "icon_01380.png",  # 流派招式：绝技·巨型忍者突刺
    6100: "icon_01780.png",  # 秘传招式：秘传·一心
    7000: "icon_01450.png",  # 流派招式：寄鹰斩·反向回旋
    7100: "icon_01520.png",  # 流派招式：一字斩·二连
    7200: "icon_01710.png",  # 秘传招式：秘传·飞渡漩涡云
    7300: "icon_01720.png",  # 秘传招式：秘传·不死斩
    7400: "icon_01630.png",  # 流派招式：绝技·仙峰寺菩萨脚
    7500: "icon_01610.png",  # 流派招式：叩拜连击拳·破魔
    7600: "icon_01700.png",  # 秘传招式：秘传·巨型忍者落杀
    7700: "icon_01650.png",  # 秘传招式：秘传·樱舞
    70000: "icon_01100.png",  # 忍义手：手里剑
    70100: "icon_01200.png",  # 忍义手：陀螺手里剑
    70200: "icon_01201.png",  # 忍义手：穿刺陀螺
    70300: "icon_01202.png",  # 忍义手：幻影苦无
    70400: "icon_01204.png",  # 忍义手：金钱镖
    70500: "icon_01203.png",  # 忍义手：琉璃手里剑
    71000: "icon_01101.png",  # 忍义手：爆竹
    71100: "icon_01205.png",  # 忍义手：弹簧式爆竹
    71200: "icon_01206.png",  # 忍义手：长效火花
    71300: "icon_01207.png",  # 忍义手：紫烟火花
    72000: "icon_01102.png",  # 忍义手：吹火筒
    72100: "icon_01208.png",  # 忍义手：弹簧式吹火筒
    72200: "icon_01209.png",  # 忍义手：气长吹火筒
    72300: "icon_01210.png",  # 忍义手：琉璃之净火
    73000: "icon_01103.png",  # 忍义手：机关斧
    73100: "icon_01211.png",  # 忍义手：弹簧式机关斧
    73200: "icon_01212.png",  # 忍义手：火镰式机关斧
    73300: "icon_01213.png",  # 忍义手：琉璃斧
    74000: "icon_01104.png",  # 忍义手：雾鸦
    74100: "icon_01214.png",  # 忍义手：老羽雾鸦
    74200: "icon_01215.png",  # 忍义手：神羽雾鸦
    75000: "icon_01105.png",  # 忍义手：锈丸
    75100: "icon_01216.png",  # 忍义手：表里锈丸
    75200: "icon_01217.png",  # 忍义手：穿刺锈丸
    75300: "icon_01218.png",  # 忍义手：琉璃锈丸
    76000: "icon_01106.png",  # 忍义手：机关伞
    76100: "icon_01219.png",  # 忍义手：磁铁轴机关伞
    76200: "icon_01220.png",  # 忍义手：朱雀红莲伞
    76300: "icon_01221.png",  # 忍义手：凤凰紫青伞
    77000: "icon_01107.png",  # 忍义手：神隐
    77100: "icon_01222.png",  # 忍义手：二度神隐
    77200: "icon_01223.png",  # 忍义手：捐赠簿
    78000: "icon_01108.png",  # 忍义手：机关长枪
    78100: "icon_01224.png",  # 忍义手：突刺式机关长枪
    78200: "icon_01225.png",  # 忍义手：回旋式机关长枪
    78300: "icon_01226.png",  # 忍义手：螺旋号
    78400: "icon_01227.png",  # 忍义手：火舌
    79000: "icon_01109.png",  # 忍义手：口哨
    79100: "icon_01228.png",  # 忍义手：回声口哨
    79200: "icon_01229.png",  # 忍义手：爱哭鬼
    110000: "icon_00520.png",  # 空手 / 默认装备槽
    200000: "icon_01300.png",  # 忍者体术：钩绳攻击
    200100: "icon_01310.png",  # 忍者体术：空中弹开
    200200: "icon_01320.png",  # 忍者体术：空中义手忍具
    200300: "icon_01330.png",  # 忍者体术：识破
    200400: "icon_01340.png",  # 忍者体术：冲刺隐蔽
    200500: "icon_01350.png",  # 忍者体术：空中流派招式
    200600: "icon_01360.png",  # 忍者体术：失衡绕袭
    210000: "icon_01370.png",  # 技能解禁：旋风斩
    211000: "icon_01380.png",  # 技能解禁：绝技·巨型忍者突刺
    301000: "icon_01400.png",  # 派生攻击·追斩
    301100: "icon_01410.png",  # 派生攻击·连斩
    301200: "icon_01420.png",  # 派生攻击·释放斩
    410000: "icon_01510.png",  # 技能解禁：一字斩
    410100: "icon_01520.png",  # 技能解禁：一字斩·二连
    510000: "icon_01600.png",  # 技能解禁：叩拜连击拳
    510100: "icon_01610.png",  # 技能解禁：叩拜连击拳·破魔
    511000: "icon_01620.png",  # 技能解禁：仙峰脚
    511100: "icon_01630.png",  # 技能解禁：绝技·仙峰寺菩萨脚
    620000: "icon_01800.png",  # 被动技能：屏息
    620100: "icon_01810.png",  # 被动技能：消音
    630000: "icon_01820.png",  # 被动技能：功德
    630100: "icon_01830.png",  # 被动技能：大功德
    640000: "icon_01840.png",  # 被动技能：忍者之药理知识·甲
    640100: "icon_01840.png",  # 被动技能：忍者之药理知识·乙
    640200: "icon_01840.png",  # 被动技能：忍者之药理知识·丙
    640300: "icon_01840.png",  # 被动技能：忍者之药理知识·丁
    640400: "icon_01840.png",  # 被动技能：忍者之药理知识·戊
    650000: "icon_01850.png",  # 被动技能：忍者之恶业·身业
    650100: "icon_01850.png",  # 被动技能：忍者之恶业·心业
    650400: "icon_01850.png",  # 被动技能：兽之恶业
    660000: "icon_01860.png",  # 被动技能：护命呼吸·阳
    660100: "icon_01860.png",  # 被动技能：护命呼吸·阴
    660300: "icon_01870.png",  # 被动技能：躯干吐息·阴
    660400: "icon_01880.png",  # 被动技能：忍者之眼
    660500: "icon_01890.png",  # 被动技能：信仰
    660600: "icon_01900.png",  # 被动技能：登鲤
    660700: "icon_01910.png",  # 被动技能：下鲤
    660800: "icon_01920.png",  # 被动技能：流水
    670000: "icon_01770.png",  # 技能解禁：绝技·不死斩
    671000: "icon_01750.png",  # 技能解禁：秘传·龙闪
    672000: "icon_01760.png",  # 技能解禁：绝技·飞渡浮舟
    673000: "icon_01780.png",  # 技能解禁：秘传·一心
    674000: "icon_01650.png",  # 技能解禁：秘传·樱舞
    680000: "icon_01940.png",  # 被动技能：水生呼吸术
    681000: "icon_01790.png",  # 被动技能：对空忍杀
    701000: "icon_01200.png",  # 假想武器：陀螺手里剑
    702000: "icon_01201.png",  # 假想武器：穿刺陀螺
    711000: "icon_01205.png",  # 假想武器：弹簧式爆竹
    712000: "icon_01206.png",  # 假想武器：长效火花
    721000: "icon_01208.png",  # 假想武器：弹簧式吹火筒
    722000: "icon_01209.png",  # 假想武器：气长吹火筒
    731000: "icon_01211.png",  # 假想武器：弹簧式机关斧
    741000: "icon_01214.png",  # 假想武器：老羽雾鸦
    751000: "icon_01216.png",  # 假想武器：表里锈丸
    761000: "icon_01219.png",  # 假想武器：磁铁轴机关伞
    762000: "icon_01220.png",  # 假想武器：朱雀红莲伞
    763000: "icon_01221.png",  # 假想武器：凤凰紫青伞
    771000: "icon_01222.png",  # 假想武器：二度神隐
    772000: "icon_01223.png",  # 假想武器：捐赠簿
    781000: "icon_01224.png",  # 假想武器：突刺式机关长枪
    791000: "icon_01228.png",  # 假想武器：回声口哨
    792000: "icon_01229.png",  # 假想武器：爱哭鬼
}

_ARMOR_ASSET_MAP: Dict[int, str] = {
    100000: "original_form_wolf.png",
    101000: "original_form_wolf.png",
    102000: "original_form_wolf.png",
    103000: "original_form_wolf.png",
    112000: "original_form_wolf.png",
    131000: "original_form_wolf.png",
    141000: "original_form_wolf.png",
    300000: "anothers_memory_shura.png",
    301000: "anothers_memory_shura.png",
    302000: "anothers_memory_shura.png",
    303000: "anothers_memory_shura.png",
    331000: "anothers_memory_shura.png",
    400000: "anothers_memory_ashina.png",
    401000: "anothers_memory_ashina.png",
    402000: "anothers_memory_ashina.png",
    403000: "anothers_memory_ashina.png",
    431000: "anothers_memory_ashina.png",
    500000: "anothers_memory_tengu.png",
    501000: "anothers_memory_tengu.png",
    502000: "anothers_memory_tengu.png",
    503000: "anothers_memory_tengu.png",
    531000: "anothers_memory_tengu.png",
}

KIND_FALLBACK_ASSET: Dict[str, str] = {
    "gourd": "healing_gourd.png",
    "emblem": "spirit_emblem.png",
    "bead": "prayer_bead_necklace.png",
    "memory": "icon_00414.png",
    "lapis": "lapis_lazuli.png",
    "sugar": "icon_00040.png",
    "spiritfall": "icon_00270.png",
    "confetti": "divine_confetti.png",
    "katana": "kusabimaru.png",
    "shuriken": "icon_01100.png",
    "umbrella": "icon_01106.png",
    "prosthetic": "icon_00520.png",
    "scroll": "icon_00900.png",
    "sake": "icon_00578.png",
    "pellet": "icon_00010.png",
    "powder": "icon_00020.png",
    "balloon": "icon_00060.png",
    "jizo": "icon_00080.png",
    "sen": "sen.png",
    "material": "icon_00602.png",
    "idol": "homeward_idol.png",
    "outfit": "original_form_wolf.png",
    "clock": "homeward_idol.png",
}

def resolve_item_asset(
    category: str,
    subcategory: str,
    raw_id: int,
    name_cn: str = "",
    name_en: str = "",
) -> Optional[str]:
    """Return the bundled official icon PNG filename matching ``raw_id`` / item metadata, or ``None``."""
    param_id = raw_id & 0x0FFFFFFF
    candidate: Optional[str] = None
    if category == "good":
        candidate = _GOODS_ASSET_MAP.get(param_id)
    elif category == "weapon":
        candidate = _WEAPONS_ASSET_MAP.get(param_id)
    elif category == "armor":
        candidate = _ARMOR_ASSET_MAP.get(param_id)

    if candidate and (ITEMS_DIR / candidate).exists():
        return candidate

    # Keyword / range fallback for known coarse categories
    if (name_cn or name_en) and not (name_cn.startswith("未知")):
        kind, _tint = classify_item_art(category, subcategory, raw_id, name_cn, name_en)
        fallback = KIND_FALLBACK_ASSET.get(kind)
        if fallback and (ITEMS_DIR / fallback).exists():
            return fallback
    return None


def _load_item_asset_pixmap(filename: str) -> Optional[QPixmap]:
    if not filename:
        return None
    if filename not in _RAW_ASSET_CACHE:
        path = ITEMS_DIR / filename
        if path.exists():
            pm = QPixmap(str(path))
            _RAW_ASSET_CACHE[filename] = None if pm.isNull() else pm
        else:
            _RAW_ASSET_CACHE[filename] = None
    return _RAW_ASSET_CACHE[filename]


def classify_item_art(
    category: str,
    subcategory: str,
    raw_id: int,
    name_cn: str = "",
    name_en: str = "",
) -> Tuple[str, str]:
    """Map an item record to ``(art_kind, tint_hex)`` covering Sekiro's core archetypes."""
    param_id = raw_id & 0x0FFFFFFF
    sub = subcategory or ""
    cn = name_cn or ""
    en = (name_en or "").casefold()

    if "葫芦" in cn or "gourd" in en or param_id in (3000, 3001, 4400):
        if "种子" in cn or "seed" in en or param_id == 4400:
            return ("gourd", "#5A6E44")
        return ("gourd", "#9B2514")

    if "纸人" in cn or "形代" in cn or "emblem" in en or "tanto" in en or param_id in (1000, 3800):
        return ("emblem", "#4F7682")

    if "佛珠" in sub or "佛珠" in cn or "prayer" in en or (4000 <= param_id <= 4109):
        return ("bead", "#8E3B22")

    if "战斗记忆" in sub or "残渣" in sub or "memory" in en or "remnant" in en or (5200 <= param_id <= 5400):
        return ("memory", "#B23018")

    if "琉璃" in cn or "宝鲤" in cn or "lapis" in en or "carp" in en or param_id in (6400, 10000):
        tint = "#2C5985" if ("琉璃" in cn or "lapis" in en or param_id == 6400) else "#4A748A"
        return ("lapis", tint)

    if "降灵" in sub or "spiritfall" in en:
        return ("spiritfall", "#5A4C73")

    if "糖" in sub or "糖" in cn or "sugar" in en:
        if "哼将" in cn or "ako" in en:
            return ("sugar", "#9B2514")
        if "哈将" in cn or "ungo" in en:
            return ("sugar", "#A62C1A")
        if "刚躯" in cn or "钢躯" in cn or "gokan" in en:
            return ("sugar", "#5A6B42")
        if "月隐" in cn or "gachiin" in en:
            return ("sugar", "#4D6673")
        if "夜叉戮" in cn or "yashariku" in en:
            return ("sugar", "#6E2448")
        return ("sugar", "#9B2514")

    if "飞雪" in cn or "confetti" in en or param_id == 3450:
        return ("confetti", "#8A5E7C")

    if "气球" in sub or "气球" in cn or "balloon" in en:
        return ("balloon", "#B57C32")

    if "地藏" in cn or "龙胤露滴" in cn or "樱露" in cn or "樱滴" in cn or "回生" in sub or "jizo" in en or "droplet" in en:
        return ("jizo", "#8A4535")

    if "酒" in sub or "sake" in en or "doburoku" in en:
        return ("sake", "#7D4D2E")

    if "异常解除" in sub or "粉" in cn or "预防药" in cn or "powder" in en or "pacifying" in en:
        return ("powder", "#6B7452")

    if "恢复" in sub or "药丸" in cn or "噬神" in cn or "米" in cn or "柿" in cn or "牡丹" in cn:
        return ("pellet", "#566B43")

    if "钱袋" in sub or "佛钱" in cn or "coin" in en:
        return ("sen", "#B08438")

    if "手里剑" in cn or "苦无" in cn or "金钱镖" in cn or "钱镖" in cn or "shuriken" in en or "kunai" in en:
        return ("shuriken", "#4E463F")

    if "机关伞" in cn or "朱雀" in cn or "凤凰" in cn or "umbrella" in en:
        tint = "#5E4670" if ("紫" in cn or "phoenix" in en) else "#8A2A1C"
        return ("umbrella", tint)

    if category == "armor" or "装束" in sub or "外貌" in sub:
        return ("outfit", "#3E3530")

    if category == "weapon" or "楔丸" in cn or "不死斩" in cn:
        if "忍义手" in sub or "义手" in sub or "假想" in sub:
            return ("prosthetic", "#6D4E31")
        return ("katana", "#8A2417")

    if "秘籍" in sub or "情报" in sub or "书" in cn or "手记" in cn or "秘传" in sub or "esoteric" in en or "memo" in en:
        return ("scroll", "#8C683B")

    if "义手素材" in sub or "铁屑" in cn or "火硝" in cn or "火药" in cn or "金刚" in cn or "蜡" in cn or "雷汞" in cn:
        return ("material", "#594E45")

    if "义手" in sub:
        return ("prosthetic", "#6D4E31")

    if "鬼佛" in cn or "归佛" in cn or "钟鬼" in cn or "香炉" in cn or "护符" in cn or "关键" in sub or "贵重" in sub:
        return ("idol", "#7A5A3A")

    return ("bag", "#7A654A")


def draw_item_illustration(painter: QPainter, rect: QRectF, kind: str, tint: str = "") -> None:
    """Paint a custom sumi-e & watercolor Sekiro item illustration inside ``rect``."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    cx, cy = rect.center().x(), rect.center().y()
    s = min(rect.width(), rect.height())
    accent = QColor(tint) if tint else QColor("#9B2514")
    ink_dark = QColor("#281912")

    halo = QRadialGradient(cx, cy, s * 0.50)
    halo.setColorAt(0.0, QColor(214, 184, 138, 102))
    halo.setColorAt(0.68, QColor(214, 184, 138, 34))
    halo.setColorAt(1.0, QColor(214, 184, 138, 0))
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(halo))
    painter.drawEllipse(QPointF(cx, cy), s * 0.48, s * 0.48)

    if kind == "gourd":
        grad = QLinearGradient(cx - s * 0.2, cy - s * 0.3, cx + s * 0.22, cy + s * 0.36)
        grad.setColorAt(0.0, accent.lighter(132))
        grad.setColorAt(0.55, accent)
        grad.setColorAt(1.0, accent.darker(170))
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(ink_dark, 1.5))
        painter.drawEllipse(QPointF(cx, cy + s * 0.14), s * 0.23, s * 0.22)
        painter.drawEllipse(QPointF(cx, cy - s * 0.13), s * 0.135, s * 0.135)
        painter.setBrush(QColor("#D8B162"))
        painter.drawRoundedRect(QRectF(cx - s * 0.04, cy - s * 0.32, s * 0.08, s * 0.08), 1.0, 1.0)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor("#9E2514"), 1.9, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(QRectF(cx - s * 0.17, cy - s * 0.06, s * 0.34, s * 0.15), 190 * 16, 160 * 16)
    elif kind == "emblem":
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-8)
        poly = QPolygonF([
            QPointF(0, -s * 0.34),
            QPointF(s * 0.18, -s * 0.14),
            QPointF(s * 0.13, s * 0.32),
            QPointF(-s * 0.13, s * 0.32),
            QPointF(-s * 0.18, -s * 0.14),
        ])
        g = QLinearGradient(0, -s * 0.34, 0, s * 0.32)
        g.setColorAt(0.0, QColor("#F5EFE2"))
        g.setColorAt(1.0, QColor("#C1D2D4"))
        painter.setBrush(QBrush(g))
        painter.setPen(QPen(QColor("#3B3530"), 1.4))
        painter.drawPolygon(poly)
        painter.setPen(QPen(accent, 1.5, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(0, -s * 0.17), QPointF(0, s * 0.18))
        painter.drawLine(QPointF(-s * 0.075, -s * 0.04), QPointF(s * 0.075, -s * 0.04))
        painter.restore()
    elif kind == "bead":
        painter.setPen(QPen(QColor("#3E281C"), 1.3))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy - s * 0.04), s * 0.27, s * 0.27)
        for i in range(10):
            ang = i * (math.tau / 10.0) - math.pi / 2.0
            bx = cx + s * 0.27 * math.cos(ang)
            by = (cy - s * 0.04) + s * 0.27 * math.sin(ang)
            painter.setBrush(QColor("#5C3522") if i % 2 == 0 else accent)
            painter.setPen(QPen(ink_dark, 1.0))
            painter.drawEllipse(QPointF(bx, by), s * 0.062, s * 0.062)
        painter.setPen(QPen(QColor("#9B2514"), 2.1, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx, cy + s * 0.24), QPointF(cx - s * 0.045, cy + s * 0.38))
        painter.drawLine(QPointF(cx, cy + s * 0.24), QPointF(cx + s * 0.045, cy + s * 0.38))
    elif kind == "katana":
        for sign, blade_col in ((-1, "#544C46"), (1, accent.name())):
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(sign * 38)
            painter.setPen(QPen(QColor(blade_col), 2.7, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(0, -s * 0.35), QPointF(0, s * 0.15))
            painter.setPen(QPen(QColor("#C49A4A"), 2.1))
            painter.drawLine(QPointF(-s * 0.11, s * 0.15), QPointF(s * 0.11, s * 0.15))
            painter.setPen(QPen(ink_dark, 3.0, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(0, s * 0.17), QPointF(0, s * 0.35))
            painter.restore()
    elif kind == "sen":
        painter.setBrush(QColor("#CE9E47"))
        painter.setPen(QPen(ink_dark, 1.5))
        painter.drawEllipse(QPointF(cx, cy), s * 0.28, s * 0.28)
        painter.setBrush(QColor(P.PAPER))
        painter.drawRect(QRectF(cx - s * 0.075, cy - s * 0.075, s * 0.15, s * 0.15))
    elif kind == "idol":
        painter.setBrush(QColor("#8C6F4D"))
        painter.setPen(QPen(ink_dark, 1.4))
        painter.drawEllipse(QPointF(cx, cy - s * 0.18), s * 0.095, s * 0.095)
        body = QPolygonF([
            QPointF(cx - s * 0.18, cy + s * 0.24),
            QPointF(cx - s * 0.12, cy - s * 0.05),
            QPointF(cx + s * 0.12, cy - s * 0.05),
            QPointF(cx + s * 0.18, cy + s * 0.24),
        ])
        painter.drawPolygon(body)
        painter.drawLine(QPointF(cx - s * 0.24, cy + s * 0.30), QPointF(cx + s * 0.24, cy + s * 0.30))
    else:
        painter.setBrush(QColor("#C8AE8A"))
        painter.setPen(QPen(ink_dark, 1.4))
        painter.drawRoundedRect(QRectF(cx - s * 0.22, cy - s * 0.14, s * 0.44, s * 0.40), 5, 5)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor("#6E5035"), 1.6))
        painter.drawArc(QRectF(cx - s * 0.12, cy - s * 0.26, s * 0.24, s * 0.22), 0, 180 * 16)

    painter.restore()


def get_item_illustration_pixmap(
    kind: str,
    size: int = 76,
    tint: str = "",
    asset_file: Optional[str] = None,
) -> QPixmap:
    """Return a cached retina ``QPixmap`` using the Wiki icon if bundled, or procedural fallback."""
    chosen = asset_file or ""
    key = (kind, tint, size, chosen)
    cached = _ITEM_ART_CACHE.get(key)
    if cached is not None:
        _ITEM_ART_CACHE.move_to_end(key)
        return cached

    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(dpr)

    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

    wiki_pm = _load_item_asset_pixmap(chosen) if chosen else None
    if wiki_pm is not None and not wiki_pm.isNull():
        cx, cy = size / 2.0, size / 2.0
        # Soft feather-edged warm umber radial halo so pale icons read cleanly on aged washi.
        halo = QRadialGradient(cx, cy, size * 0.49)
        halo.setColorAt(0.0, QColor(58, 40, 25, 62))
        halo.setColorAt(0.55, QColor(88, 62, 38, 28))
        halo.setColorAt(1.0, QColor(88, 62, 38, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(halo))
        painter.drawEllipse(QPointF(cx, cy), size * 0.49, size * 0.49)

        pad = size * 0.05
        painter.drawPixmap(
            QRectF(pad, pad, size - pad * 2.0, size - pad * 2.0),
            wiki_pm,
            QRectF(0, 0, wiki_pm.width(), wiki_pm.height()),
        )
    else:
        draw_item_illustration(painter, QRectF(0, 0, size, size), kind, tint=tint)

    painter.end()
    _ITEM_ART_CACHE[key] = pm
    _ITEM_ART_CACHE.move_to_end(key)
    while len(_ITEM_ART_CACHE) > 256:
        _ITEM_ART_CACHE.popitem(last=False)
    return pm


def get_item_pixmap_for_item(item, size: int = 82) -> QPixmap:
    """Resolve an ``InventoryItem`` to its Sekiro Wiki icon (with soft parchment framing)."""
    asset = resolve_item_asset(item.category, item.subcategory, item.raw_id, item.name_cn, item.name_en)
    kind, tint = classify_item_art(item.category, item.subcategory, item.raw_id, item.name_cn, item.name_en)
    return get_item_illustration_pixmap(kind, size=size, tint=tint, asset_file=asset)


def item_display_priority(item) -> Tuple[int, str]:
    """Curated gallery display order: iconic healing/weapons/relics before repetitive chains."""
    if not getattr(item, "is_known", True):
        return (8, getattr(item, "name_cn", ""))

    param_id = getattr(item, "raw_id", 0) & 0x0FFFFFFF
    cn = getattr(item, "name_cn", "")
    sub = getattr(item, "subcategory", "")
    cat = getattr(item, "category", "")

    if sub in ("系统标记", "系统动作", "系统解锁"):
        return (7, cn)
    if cat == "armor" or sub in ("装束", "外貌皮肤"):
        return (6, cn)

    if "伤药葫芦" in cn or "纸人" in cn or param_id in (1000, 3000, 3001, 4400):
        return (0, cn)
    if "楔丸" in cn or "不死斩" in cn or "忍义手" in sub or "主武器" in sub:
        return (1, cn)
    if "源之琉璃" in cn or "宝鲤之鳞" in cn or "樱滴" in cn or "战斗记忆" in sub or "战斗残渣" in sub:
        return (2, cn)
    if "佛珠" in cn or param_id == 4000 or (4100 <= param_id <= 4109):
        return (3, cn)
    if "秘籍" in sub or "流派" in sub or "秘传" in sub or "忍术" in sub:
        return (4, cn)
    if any(k in sub for k in ("恢复", "强化道具", "糖果", "降灵", "回生", "气球", "酒")):
        return (5, cn)
    if any(k in sub for k in ("贵重", "关键", "剧情", "素材", "钱袋", "义手")):
        return (6, cn)
    if cat == "weapon":
        return (6, cn)
    return (7, cn)
