# Modernity LabPBR

![Modernity LabPBR 2.2.1 封面，作者 Imgood](assets/cover.png)

**Full 2.2.1 · 作者 Imgood**

本版保留 2.1.0 的原版方块材质优化，补充 GT++、TecTech 等附属模组的表面细节，扩展 Structura 连接纹理、Chisel、路牌和线路的覆盖范围。

[下载 Full 2.2.1](https://github.com/ImgoodWK/Modernity-GTNH-LabPBR/releases/download/v2.2.1/Modernity-GTNH-LabPBR-Full-2.2.1.zip) · [兼容清单](docs/compatibility-2.2.1.md) · [全部 305 个模组归档](docs/compatibility-mods.csv) · [逐项缺口](docs/compatibility-gaps.csv) · [构建指南](docs/building.md#local-v22-packages)

面向 [Modernity-GTNH](https://github.com/ModernityGTNH/Modernity-GTNH)。在 GTNH 2.9.3-official 客户端离线模拟替换 Full 后，**34,523 / 38,712（89.18%）** 的方块底图路径同时具备法线和高光，较 2.1.0 增加 5,075 条。Full 单包配齐 75.30%。统计包含其他模组及已启用资源包提供的底图，未做游戏内实测。

Modernity 重画了底图，但不带 `_n` / `_s`，所以开光影时机壳依旧是平的。本项目从 Modernity 自己的贴图生成这些映射，分辨率跟着 Modernity 走，机器外壳于是有了真实的倒角、金属反射和会亮的指示灯。

> **包内不含任何底图。** 只有 `_n`（法线）和 `_s`（高光 / 自发光）。Modernity 不受影响，分辨率也保持不变。
>
> **非官方附属包。** 与 ModernityGTNH 团队无关联，也未获其背书。构建时只读取你自己安装的 Modernity 贴图，不转发任何一张。

---

## 资源包 · 2.2.1

文件名统一是 `Modernity-GTNH-LabPBR-<模块>-<版本>.zip`。

| | 包 | 内容 | 体积 |
|---|---|---|---|
| <img src="assets/icon-full.png" width="40"> | **Full 2.2.1** | 汇集下面三层，建议只启用这一包 | 62.8 MB |
| <img src="assets/icon-normals.png" width="40"> | **Normals 2.2.1** | 33,101 张 `_n` + 29,232 张 `_s`，与底图尺寸配对 | 60.9 MB |
| <img src="assets/icon-metals.png" width="40"> | **Metals 2.2.1** | 5,167 张 `_s`，改进金属表面参数 | 3.7 MB |
| <img src="assets/icon-emissive.png" width="40"> | **Emissive 3.2.1** | 969 张 `_s`，处理指示灯、屏幕、舱门和灯带 | 0.5 MB |

**建议装 Full。** 分开安装模块时从高优先级到低优先级排列为 `Emissive → Metals → Normals`，使灯光和金属层覆盖基础层（见 [docs/load-order.md](docs/load-order.md)）。

## 前置条件

- GTNH（Minecraft 1.7.10，`pack_format: 1`）。本轮客户端贴图核查基于 2.9.3-official
- [Modernity-GTNH](https://github.com/ModernityGTNH/Modernity-GTNH) 32× —— 所有映射都是照着它调的
- [Angelica](https://github.com/GTNewHorizons/Angelica) —— 提供 `AtlasPBRLoader`
- Complementary 光影 r5.5+，且 **`RP_SUPPORT=3`**

发布包的贴图尺寸按构建时的 Modernity 组合确定。使用其他分辨率的底图时，请先确认尺寸匹配。

本修正版按 32× S2X 底图构建。不要同时启用 `Modernity32x-Restore-v1.zip`，它会覆盖部分同名贴图并混入 16×动画层。

## 安装

1. 从 [2.2.1 发布页](https://github.com/ImgoodWK/Modernity-GTNH-LabPBR/releases/tag/v2.2.1) 下载 `Modernity-GTNH-LabPBR-Full-2.2.1.zip`，放进 `.minecraft/resourcepacks/`
2. 选项 → 资源包 → 停用旧版 Full 和分包，启用新版 Full，放在 Modernity 等底图包**下方**
3. `F3+T` 重载

## 效果

<!--
截图占位——四张左右拼接图，宽 1500 px，16:9：

  assets/compare-casing.png    机器外壳，掠射角
  assets/compare-hatch.png     暗房里的能源仓
  assets/compare-ae2.png       AE2 控制器状态灯
  assets/compare-room.png      整间机器房

左半 = 关包，右半 = 启用 Modernity-GTNH-LabPBR-Full。
两次必须同一机位、同一时间、同一 FOV，HUD 用 F1 隐藏。
文件到位后把这段注释换成对应图片，表格保留作文字兜底。
-->

| | 装之前 | 装之后 |
|---|---|---|
| 机器外壳 | 平面，无高光 | 有倒角、有金属反射 |
| 能源仓 | 一块死面板 | 等级色块与指示灯亮起 |
| AE2 控制器 | 一片均匀 | 状态灯发光 |

## 原理

所有贴图都从已经在本地的底图生成，分辨率与底图一致：

- **法线** —— 从底图的明暗结构反推切线空间法线；`z` 通道同时充当 `materialAO`，凹陷处会自动变暗。
- **高光** —— 局部对比度决定光滑度，`f0` 区分金属/非金属。GT 外壳硬置 `G = 255`，因为 Complementary 只在 `f0 == 1.0` 时用贴图自身颜色做反射，低于这个值会被映射到 8 种写死的金属色。
- **自发光** —— 最难的一块。GT 的仓室**没有** `_GLOW` 层：一个仓室正面是四张独立 sprite 在同一遍渲染里叠画（`底图`、`OVERLAY_PIPE_IN`、`OVERLAY_PIPE_COLORS[n]`、`FLUID_IN_SIGN`）。只有给这些 overlay 自己的 `_s` 写 A 通道，指示灯才会亮。强度按 Complementary 的 `pow(a, 2.5 + 2a)` 反解，封顶 `A = 254`（255 会直接关闭自发光）。

完整细节（通道语义、配对规则）：[docs/how-it-works.md](docs/how-it-works.md)。

## 已知限制

| 现象 | 原因 |
|---|---|
| GTNL 某些机器出现洋红/黑色方块 | `sciencenotleisure` 原始像素就是洋红，不是丢材质，与本包无关 |
| 日志里 `_s` 报 `IndexOutOfBoundsException` | Angelica 对多帧 `_s` 的缺陷。本项目所有贴图都是单帧，不会触发 |
| 某个模组发光不对劲 | 内容是按启发式判定的，带贴图路径来提 issue |

更多：[docs/troubleshooting.md](docs/troubleshooting.md)。

## 从源码构建初版模块

脚本可以从你自己的整合包构建出全部资源包，仓库不附带任何第三方素材，也不会放大任何底图。

```bash
cd .minecraft/versions/<你的实例>/
python src/build_normals.py  --go     # -> build/Normals.zip
python src/build_metals.py   --go     # -> build/Metals.zip
python src/build_emissive.py --go     # -> build/Emissive.zip
python src/publish_packs.py  --go     # -> resourcepacks/Modernity-GTNH-LabPBR-*.zip
```

只需要 Python 3.9+，不依赖第三方库。`build_normals.py` 是配对环节：它需要
`build/normals-{16,32,64}x.zip` 三份基础法线，再按每张底图的真实宽度挑版本合并。
详见 [docs/building.md](docs/building.md)。

## 致谢

- GTNH、GregTech、Applied Energistics 2 以及所有被提取底图的模组
- Angelica 提供 `AtlasPBRLoader`
- Complementary 定义了本项目对标的通道布局

本项目与 GTNH 团队、Modernity、Neon、Complementary 均无隶属关系。

## 许可

- 代码（`src/` 与脚本）：**MIT**
- 生成的贴图（release 里的 `.zip`）：**CC BY-SA 4.0**

可以转载、修改，需署名并以相同方式共享；不允许商业转售。
