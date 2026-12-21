# Modernity LabPBR

![Modernity LabPBR 2.1.0 封面，作者 Imgood](assets/cover.png)

**Full 2.1.0 · 作者 Imgood**

本轮重点调整原版石材、木材、矿石、玻璃、铁轨和灯光。新版打包方法和离线对比图生成方式见[本地构建指南](docs/building.md#local-v21-packages)。

为 [Modernity-GTNH](https://github.com/ModernityGTNH/Modernity-GTNH) 在 GTNH 2.8.x / 2.9.0（Minecraft 1.7.10）上**程序化生成**法线、高光与自发光贴图。

Modernity 重画了底图，但不带 `_n` / `_s`，所以开光影时机壳依旧是平的。本项目从 Modernity 自己的贴图生成这些映射，分辨率跟着 Modernity 走，机器外壳于是有了真实的倒角、金属反射和会亮的指示灯。

> **包内不含任何底图。** 只有 `_n`（法线）和 `_s`（高光 / 自发光）。Modernity 不受影响，分辨率也保持不变。
>
> **非官方附属包。** 与 ModernityGTNH 团队无关联，也未获其背书。构建时只读取你自己安装的 Modernity 贴图，不转发任何一张。

---

## 资源包 · 2.1.0

文件名统一是 `Modernity-GTNH-LabPBR-<模块>-<版本>.zip`。

| | 包 | 内容 | 体积 |
|---|---|---|---|
| <img src="assets/icon-full.png" width="40"> | **Full 2.1.0** | 汇集下面三层，按顺序叠加。只装这一包即可 | 52.6 MB |
| <img src="assets/icon-normals.png" width="40"> | **Normals 2.1.0** | 28,032 张 `_n` + 26,857 张 `_s`，与底图分辨率配对 | 50.8 MB |
| <img src="assets/icon-metals.png" width="40"> | **Metals 2.1.0** | 5,167 张 `_s`，改进彩色金属反射和表面参数 | 3.7 MB |
| <img src="assets/icon-emissive.png" width="40"> | **Emissive 3.1.0** | 969 张 `_s`，处理指示灯、屏幕、舱门和灯带 | 0.5 MB |

**建议装 Full。** 想单独开关某一层再装三个模块；分开装时顺序必须是 `Normals → Metals → Emissive`，顺序错了会被覆盖（见 [docs/load-order.md](docs/load-order.md)）。

## 前置条件

- GTNH 2.8.x 或 2.9.0，Minecraft 1.7.10（`pack_format: 1`）
- [Modernity-GTNH](https://github.com/ModernityGTNH/Modernity-GTNH) 32× —— 所有映射都是照着它调的
- [Angelica](https://github.com/GTNewHorizons/Angelica) —— 提供 `AtlasPBRLoader`
- Complementary 光影 r5.5+，且 **`RP_SUPPORT=3`**

其他 GTNH 底图包也能用：映射分辨率跟着你的包栈走。只是全部验证都是在 Modernity 上做的。

## 安装

1. 从 [2.1.0 发布页](https://github.com/ImgoodWK/Modernity-GTNH-LabPBR/releases/tag/v2.1.0) 下载 `Modernity-GTNH-LabPBR-Full-2.1.0.zip`，放进 `.minecraft/resourcepacks/`
2. 选项 → 资源包 → 启用，并确保它排在材质包**之下**——本包不含底图，只补材质包没有定义的 `_n` / `_s`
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
