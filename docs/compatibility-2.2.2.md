# GTNH 2.9.3-official 兼容清单

**Modernity LabPBR Full 2.2.2 · Imgood · Minecraft 1.7.10**

[下载 Full](https://github.com/ImgoodWK/Modernity-GTNH-LabPBR/releases/download/v2.2.2/Modernity-GTNH-LabPBR-Full-2.2.2.zip) · [305 个模组归档](compatibility-mods.csv) · [172 个资源域](compatibility-namespaces.csv) · [未配齐路径](compatibility-gaps.csv) · [统计 JSON](compatibility-summary.json) · [资源包顺序](load-order.md)

当前客户端将 Full 置顶，启用了 Modernity 32× S2X 和 CoilHD，停用了 Restore。**34,523 / 38,712** 条方块底图路径同时有法线和高光，占 **89.18%**。已配齐路径中两层尺寸冲突为 **0**。与 2.2.0 相比，Full 的 62,343 张材质图路径全部保留。

## 大型离心机组

[离线对比图](https://github.com/ImgoodWK/Modernity-GTNH-LabPBR/releases/download/v2.2.2/centrifuge.png)中的上排使用旧版 2.2.0 和 Restore，下排使用 2.2.2 和 S2X。机壳拼接为六块平面的示意图，实际连接由 MyCTMLib 和模组渲染器决定。

- 客户端中 GTNotLeisure 的 `LargeCentrifuge` 使用 `CentrifugeCasing`，正面调用 GT++ 的 `industrialThermalCentrifuge` 和 `industrialThermalCentrifugeActive`。旧 Restore 将待机面板换成 16× 的另一套图，运行时仍显示 S2X 的 32× 图。
- 2.2.2 核对了 36 组 GT++ 待机与运行面板、68 张发光遮罩。11 组轮廓与灯位固定的面板共用法线和表面参数，运行时在指示区域增加发光。S2X 的透明图层保持透明。停用 Restore 后，其他依赖它恢复的空白图层也会回到 S2X 的显示效果。
- `MACHINE_CASING_CENTRIFUGE` 的普通机壳为 32×32，连接图集为 64×64。每块 32×32 子图独立计算，避免相邻区域的明暗影响边缘。构建共重算 427 张已有连接法线和 421 张已有基础法线，覆盖 GT++、GregTech、TecTech、GTNotLeisure、Good Generator 等资源域。
- CoilHD 两套目录中的 112 张底图均配有 64×64 法线和高光。其中 56 条位于方块目录，另外 56 条为 MCPatcher 的备用路径。动画仍由底图包提供。

## 其他机器状态

按文件名匹配到 956 组待机与运行图（含发光层），两态宽度均一致。952 组两态都配齐了法线和高光。另外 4 组涉及暮色森林消失的城堡门、两组星框长动画和 CropsNH 育种机的发光动画，缺少的层保留在[逐项清单](compatibility-gaps.csv)中。文件名匹配不能覆盖自定义命名或所有渲染逻辑。

两组跨来源贴图都属于 EMT 1.7.27 的天域加工机。正面待机来自 S2X，运行原本回落到模组的银白色面板。Full 统一了两态的法线和高光。本客户端另启用[可选本地补丁](building.md#optional-emt-display)，仅调整运行正面的屏幕区域。该补丁依赖用户本地的 S2X 底图，发布页仅提供生成方法。顶面在两个状态下都注册同一张图，未使用的 `topactive` 文件保持原样。

## 配对统计

| 统计范围 | 两层齐全 | 占比 |
|---|---:|---:|
| 同一客户端组合使用 Full 2.1.0 | 29,448 | 76.07% |
| 仅计 Full 2.2.2 包内提供的配对 | 29,151 | 75.30% |
| 实际启用的 Full 2.2.2 组合 | 34,523 | 89.18% |

与 2.1.0 组合相比新增 5,075 条配对，没有丢失仍有底图的配对。172 个资源域中有 97 个全部配齐。全不透明正方形底图配齐 16,755 / 16,816 条（99.64%）。

| 模组与资源域 | 2.1.0 组合 | 2.2.2 组合 / 底图 | 未配齐 |
|---|---:|---:|---:|
| GregTech `gregtech` | 5,511 | 5,531 / 5,808 | 277 |
| GT++ `miscutils` | 737 | 737 / 771 | 34 |
| TecTech `tectech` | 23 | 23 / 23 | 0 |
| GTNotLeisure `sciencenotleisure` | 390 | 508 / 509 | 1 |
| Good Generator `goodgenerator` | 93 | 93 / 123 | 30 |
| BartWorks `bartworks` | 63 | 63 / 63 | 0 |
| KekzTech `kekztech` | 92 | 92 / 92 | 0 |
| GTNH Intergalactic `gtnhintergalactic` | 61 | 61 / 141 | 80 |
| GTSteamReborn `gtsr` | 663 | 684 / 762 | 78 |
| GT Simple Wireless Network `gtswn` | 39 | 115 / 124 | 9 |
| Twist Space Technology `gtnhcommunitymod` | 149 | 168 / 203 | 35 |
| Programmable Hatches `proghatches` | 42 | 42 / 42 | 0 |
| Structura `structura` | 2,675 | 6,268 / 6,858 | 590 |
| Chisel `chisel` | 3,617 | 4,027 / 4,045 | 18 |
| AE2 `appliedenergistics2` | 672 | 672 / 680 | 8 |

## 统计范围与限制

- 检查了 305 个模组归档，其中 136 个包含方块底图。另列出两个辅助归档。GT++ 和 TecTech 随 GregTech 归档提供，机器还可能借用其他模组的纹理。归档行有重叠，不能直接相加。
- 按 `assets/<资源域>/textures/blocks/` 下区分大小写的 PNG 路径去重。逐条检查实际启用组合中的法线、高光和底图尺寸，接受与纵向动画方形帧匹配的单帧材质层。Structura 128× 包处于未启用状态。GTSteamReborn 的四组旧底图在该客户端中已不存在，相关八张旧映射未打包，详见 JSON。
- 还有 4,189 条路径未配齐，其中 2,701 条为作物、植被或菌类，529 条为全透明占位图，460 条为流体。其他项目含轮廓变化的动画、粒子及模板等。文件存在也不能保证游戏会使用该路径。
- 原版客户端的 349 条底图中有 303 条配齐，177 张全不透明方形底图均有表面参数。原版映射与 2.1.0 逐图 CRC 一致。剩余 46 张为作物、植被、蘑菇、火焰、水和熔岩。
- 以上为离线检查，未进入游戏测试。实体、物品、界面和自定义渲染器的实际画面不在覆盖率统计中。

## English summary

The installed Full 2.2.2 stack pairs 34,523 of 38,712 block texture paths (89.18%). This audit covers 305 mod archives and two support archives. All paired dimensions match, including CoilHD. The GTNotLeisure Large Centrifuge uses GT++ controller faces. Leave Restore disabled to keep both states on S2X. The comparison image is an offline simulation.
