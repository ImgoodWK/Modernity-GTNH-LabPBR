# GTNH 2.9.3-official 兼容清单

> 本次核查已由 [2.2.2 兼容清单](compatibility-2.2.2.md) 更正。2.2.1 未纳入 CoilHD 尺寸检查，原版材质也被重复处理。请以新版清单和 CSV 为准。

**Modernity LabPBR Full 2.2.1 · Imgood · Minecraft 1.7.10**

[下载 Full](https://github.com/ImgoodWK/Modernity-GTNH-LabPBR/releases/download/v2.2.1/Modernity-GTNH-LabPBR-Full-2.2.1.zip) · [模组归档清单](compatibility-mods.csv) · [全部资源域](compatibility-namespaces.csv) · [未配齐路径明细](compatibility-gaps.csv) · [统计 JSON](compatibility-summary.json)

读取了客户端中 **305 个模组归档**及两个辅助归档。模拟用 Full 2.2.1 替换已启用的 Full 1.0.0，保留其他可用资源包，**34,523 / 38,712 条方块底图路径**同时有法线 `_n` 和高光 `_s`。对这个客户端仍存在的底图，2.1.0 的配对全部保留。

本修正版的底图组合停用了 `Modernity32x-Restore-v1.zip`，因为它与 32× S2X 在 244 条同名方块路径上存在尺寸冲突。重新生成了 259 组 GregTech、GT++ 和 TecTech 方形 CTM 法线，并对离心机控制器的待机与运行贴图做了 32×统一检查。

| 比较口径 | 两层齐全 | 占比 |
|---|---:|---:|
| 客户端当前组合，Full 1.0.0 | 25,110 | 64.86% |
| 模拟替换为 Full 2.1.0 | 29,448 | 76.07% |
| 仅统计 Full 2.2.1 文件自身提供的完整配对 | 29,151 | 75.30% |
| 模拟替换为 Full 2.2.1 | **34,523** | **89.18%** |

相较客户端当前组合增加 9,413 条配对，相较 2.1.0 增加 5,075 条。172 个资源域中有 97 个全部配齐。全不透明且为正方形的底图有 16,739 / 16,800 条配齐（99.64%）。

**怎么查**　先在[归档清单](compatibility-mods.csv)中查模组名或 ID，找到它写入的资源域，再查[资源域清单](compatibility-namespaces.csv)。右侧说明列列出未配齐的原因。[缺口明细](compatibility-gaps.csv)提供每条路径、缺层、底图尺寸及分类。

## GregTech 与附属模组

`gregtech-5.09.54.279.jar` 的 `mcmod.info` 声明了 17 个模组 ID，包括 GT++ 和 TecTech。多个模组可以共用资源域，机器还会复用 GregTech 本体的纹理。表内按资源域统计，并计入已启用底图包补充的路径。两列版本均使用相同的客户端和其他可用资源包。

| 模组或资源域 | 2.1.0 配对 | 2.2.1 配对 / 底图 | 增加 | 余项 |
|---|---:|---:|---:|---|
| GregTech `gregtech` | 5,511 | 5,531 / 5,808 | 20 | 流体 262、全透明占位图 15 |
| GT++ `miscutils` | 737 | 737 / 771 | 0 | 流体 26、作物、植被或菌类 6、地狱火动画，轮廓变化 2 |
| TecTech `tectech` | 23 | 23 / 23 | 0 | 已配齐 |
| Good Generator `goodgenerator` | 93 | 93 / 123 | 0 | 流体 30 |
| BartWorks `bartworks` | 63 | 63 / 63 | 0 | 已配齐 |
| GigaGramFab `ggfab` | 6 | 6 / 6 | 0 | 已配齐 |
| GT NEI Ore Plugin `gtneioreplugin` | 270 | 270 / 270 | 0 | 已配齐 |
| KekzTech `kekztech` | 92 | 92 / 92 | 0 | 已配齐 |
| GTNH Lanthanides `gtnhlanth` | 16 | 16 / 16 | 0 | 已配齐 |
| KubaTech `kubatech` | 15 | 15 / 15 | 0 | 已配齐 |
| GTNH Intergalactic `gtnhintergalactic` | 61 | 61 / 141 | 0 | 太空电梯双帧闪灯，轮廓变化 80 |
| GTNotLeisure `sciencenotleisure` | 390 | 508 / 509 | 118 | 流体 1 |
| Twist Space Technology `gtnhcommunitymod` | 149 | 168 / 203 | 19 | 瓶装混沌长动画（128 帧） 26、星框长动画（120 帧） 6、全透明占位图 1、流体 1、玻璃长动画（64 帧） 1 |
| GTSteamReborn `gtsr` | 663 | 684 / 762 | 21 | 轮廓变化的动画 56、作物、植被或菌类 21、流体 1 |
| GT Simple Wireless Network `gtswn` | 39 | 115 / 124 | 76 | 全透明占位图 5、无线连接器动画，轮廓变化 4 |
| GTInterestingThing `gtit` | 86 | 86 / 111 | 0 | 电视长动画 25 |
| Programmable Hatches `proghatches` | 42 | 42 / 42 | 0 | 已配齐 |
| GTRH `gtrh` | 4 | 4 / 4 | 0 | 已配齐 |
| 123Technology `123technology` | 27 | 27 / 33 | 0 | 作物、植被或菌类 4、特殊大幅图标 2 |
| GTNHLib `gtnhlib` | 5 | 7 / 7 | 2 | 已配齐 |
| GTNH Core Mod `dreamcraft` | 80 | 80 / 98 | 0 | 流体 18 |

- **GregTech** 的 `iconsets/` 机器和部件贴图已配齐 2,588 / 2,588。新增范围包含时空管道机壳，以及 TST 写入 GregTech 资源域的 Axonis、Axonium 覆盖层。
- **GT++** 在 2.1.0 已经有 737 对。本版补写了 81 张高光图中空白的光滑度和反射参数，覆盖离心机外壳、聚变玻璃、面板、压缩方块等。剩余 34 条未配齐路径是 26 条流体、5 个大麻生长阶段、1 张松树苗和 2 张地狱火动画。
- **TecTech** 维持 23 / 23，修复量子玻璃、引力透镜、对应的连接纹理和电磁炮塔底座共 5 张高光图。量子物质与反应堆模拟器继续保留旧版 Full 的发光遮罩。
- 这 86 张表面只调整红、绿通道。逐像素对比确认蓝色和透明度通道未变。两域仍分别有 217 和 2 张旧版高光图的红绿通道全零，包含状态、发光和透明图层。配齐表示文件存在，不表示每张图都应有反光。

## 其他重点模组

| 模组或资源域 | 2.1.0 配对 | 2.2.1 配对 / 底图 | 增加 | 余项 |
|---|---:|---:|---:|---|
| Structura `structura` | 2,675 | 6,268 / 6,858 | 3,593 | 全透明占位图 445、轮廓变化的连接纹理 114、楼梯和斜面图标 16、空标记模板 15 |
| Chisel `chisel` | 3,617 | 4,027 / 4,045 | 410 | 粒子 11、全透明占位图 4、流体 3 |
| Applied Energistics 2 `appliedenergistics2` | 672 | 672 / 680 | 0 | 物品、模板、特效或备用图 7、全透明占位图 1 |
| AE2 Thing `ae2thing` | 62 | 73 / 73 | 11 | 已配齐 |
| Ender IO `enderio` | 371 | 379 / 410 | 8 | 物品、模板、特效或备用图 17、流体 13、全透明占位图 1 |
| IndustrialCraft 2 `ic2` | 352 | 352 / 716 | 0 | 作物、植被或菌类 346、流体 18 |
| Railcraft `railcraft` | 234 | 234 / 238 | 0 | 流体 3、轮廓变化的动画 1 |
| OpenComputers `opencomputers` | 138 | 145 / 145 | 7 | 已配齐 |
| ProjectRed `projectred` | 450 | 587 / 600 | 137 | 作物、植被或菌类 9、流体 4 |
| Road Stuff `roadstuff` | 415 | 705 / 705 | 290 | 已配齐 |
| Modern Markings `modernmarkings` | 5 | 147 / 147 | 142 | 已配齐 |
| SeamLab `seamlab` | 8 | 8 / 8 | 0 | 已配齐 |
| Carpenter’s Blocks 床纹缓存 `carpentersblockscachedresources` | 0 | 48 / 48 | 48 | 已配齐 |

- **原版 Minecraft 1.7.10** 客户端 JAR 中有 349 条方块底图，303 条配齐。177 张全不透明正方形底图均有表面参数。其余为 12 条作物阶段、28 条植被与蘑菇、2 条火焰、4 条水和熔岩。2.1.0 的原版映射保持不变。资源包还会向 `minecraft` 资源域添加其他路径，因此 CSV 中该域的统计范围更大。
- **SeamLab** 的 8 组面板原来就有两层，但每边分辨率是底图的四倍。新版从 64 和 128 像素的底图重新生成 16 张匹配的映射，不修改原模组。
- **Structura** 的组合统计包含模组已有的单层或双层映射。启用列表中的 `Structura-128x-v1.zip` 在客户端资源包目录中缺失，这份报告没有计入该包。更换分辨率后需再次核查。

## 剩余范围与验证

未配齐的 **4,189 条**中，3,615 条两层均缺，567 条只缺法线，7 条只缺高光。主要是 2,701 条作物、植被或菌类，529 条全透明占位图和 460 条流体。其余包括变形动画、特殊标记、物品模板、粒子及图标。分类依据为路径、透明度和贴图形状，详细分组见 [JSON](compatibility-summary.json)。

- 136 个模组归档含方块底图，169 个没有发现此类底图。后者也列入清单，配对率不适用。另两个辅助归档为含 48 张床纹的 Carpenter’s Blocks 缓存和无方块底图的 EJML 依赖。可读取元数据时列出模组 ID 和名称，其余使用文件名。
- 按 `assets/<资源域>/textures/blocks/` 下区分大小写的 PNG 路径去重。不同归档可能提供同一路径，不能将归档行直接相加。一个方块也可能使用多张底图。模型、实体、物品、GUI 和自定义渲染器的实际显示不在本次验证范围内。
- 对经过检查的动画，仅当所有完整帧的透明度逐像素一致才生成静态配套层。原动画仍由底图包提供。检查最终组合时，依次优先使用其他已启用的资源包、Full、客户端和模组文件。两层尺寸须一致，并匹配底图或纵向动画的方形帧。已配齐的 34,523 条路径均通过此检查。
- Full 2.2.1 保留 2.1.0 中 4 对已找不到底图的 GTSteamReborn 旧映射，分别为 `shattered_glass_base`、`shattered_glass_top`、`shattered_glass_top_side`、`shattered_spike_cluster`。如在旧整合包中使用这些路径，结果可能不同。
- 这是离线文件核查。未启动游戏，未改动模组、已安装资源包或启用顺序。实际画面还取决于渲染器、光影和游戏内加载顺序。可按[构建指南](building.md#local-v22-packages)复核。

## English summary

The audit covers 305 mod archives and two nested support archives. With the available client packs, Full 2.2.1 pairs 34,523 of 38,712 distinct block texture paths (89.18%), up 5,075 from 2.1.0. GT++ pairs 737 of 771, TecTech 23 of 23, and GregTech 5,531 of 5,808. The [archive manifest](compatibility-mods.csv), [namespace totals](compatibility-namespaces.csv) and [remaining paths](compatibility-gaps.csv) separate package contents from the combined stack. The configured Structura 128× archive was unavailable. These are offline path and dimension checks. In-game rendering remains untested.
