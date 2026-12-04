# 像素画转拼豆

[English](README.md) | 简体中文

**把像素画变成拼豆（或十字绣）图纸，用的是你手上那个品牌的真实颜色。**
支持 MARD、Perler、Hama、Artkal、Nabbi、Yant 和 DMC 绣线，全部在浏览器里完成。

**[✦ 打开生成器](https://jenydu.github.io/pixel-art-to-beads/)**

> 我会给朋友们画像素头像，也想用拼豆把它们做出来。但现有的图纸生成器都是直接把图片缩小，图片里的瑕疵和失真都会变成图纸上的杂色。所以我做了这个专为像素画设计的转换器。

<p align="center"><img src="docs/images/screenshot.png" alt="界面：中间是原图、清理后和图案预览，右侧是拼豆清单和颜色调整" width="860"></p>

- **保护隐私。** 一切都在浏览器里运行，图片不会被上传到任何地方。
- **不使用 AI。** 只用信号处理和色彩计算，同一张图片永远得到同一份图纸，不会猜测或凭空生成任何内容。
- **免费。** 不用注册，没有水印，也没有“升级后才能导出”。

## 怎么用

1. **放入像素画。** 拖到页面上、直接粘贴（Ctrl/⌘ + V），或选择文件。截图或模糊的 JPEG 也没问题。
2. **选择拼豆品牌。** 预览会显示原图、清理后的像素，以及换成真实拼豆颜色的图案。
3. **按需调整颜色。** 在“调整颜色”里点击任意一种颜色，就能在图案上看到它的位置，并换成其他拼豆。
4. **保存。** “保存 PNG”每块拼豆板一张图（外加一张完整图纸），“打印 / PDF”每块板一页，“.oxs”可导入 Cross Stitch Saga、Pattern Keeper 等应用。

## 和其他生成器有什么不同

大多数生成器会把任何图片缩小成一格一格的拼豆，边缘会变糊，细节也会丢失。这个工具假定你的图片*本来就是*像素画，把原本的像素找回来。

网上的像素画很少是干净的：可能被放大了奇怪的倍数、被拉伸、存成了 JPEG、缩放后变模糊、截图时带着边框和阴影，或者画在网格线上。这个工具会先找出真正的像素网格，只读取每个像素中间受损最小的部分，为每个像素还原一种干净的颜色，然后才去挑拼豆。一张 32 × 32 的小图即使被存成 1080 × 1920 的 JPEG 截图，也能还原成 32 × 32。

<table>
<tr>
<th width="33%">输入：网上常见的样子</th>
<th width="33%">常见生成器：直接缩小到 32 × 32</th>
<th width="33%">本工具：还原真实像素</th>
</tr>
<tr>
<td align="center"><img src="docs/images/input.jpg" alt="一张 32 x 32 的小图，被存成 JPEG 截图，带灰色边框，像素也被拉伸"></td>
<td align="center"><img src="docs/images/shrunk.png" alt="整张截图直接平均缩小到 32 x 32：变糊、错位，边框也变成了拼豆"></td>
<td align="center"><img src="docs/images/cleaned.png" alt="还原出的 30 x 29 像素画，边框已去除"></td>
</tr>
<tr>
<td></td>
<td align="center"><img src="docs/images/shrunk_pattern.png" alt="缩小后的图生成的图纸：46 种颜色，1024 颗拼豆，大多是杂色"></td>
<td align="center"><img src="docs/images/cleaned_pattern.png" alt="本工具生成的图纸：10 种颜色，637 颗拼豆"></td>
</tr>
</table>

*左：网上常见的样子，带灰色边框、JPEG 压缩痕迹，像素也被轻微拉伸。中：整张图直接缩小，损伤被平均进颜色里，图纸上满是杂色（46 种颜色！），边框也变成了拼豆。右：本工具找出真实网格，裁掉边框，还原出原来的像素画：30 × 29 格、10 种颜色。*

### 用“调整颜色”找回丢失的细节

颜色会自动匹配到最接近的拼豆，但两种相近的颜色可能落在同一种拼豆上。这里头发的两种深棕色 `#231610` 和 `#3b302a` 都变成了 H16，轮廓就和头发融在了一起。点击 `#231610` 这一行：它所在的格子会在预览上标出来，并列出最接近的 12 种拼豆，按从近到远排列并标出色差（越小越接近）。选 H7（黑色），轮廓就回来了，其他部分不变。

<table>
<tr>
<th width="50%">自动匹配：两种棕色都是 H16</th>
<th width="50%">把 #231610 换成 H7 之后</th>
</tr>
<tr>
<td><img src="docs/images/swap_rows_before.png" alt="调整颜色列表：#231610 和 #3b302a 都匹配到 H16"></td>
<td><img src="docs/images/swap_rows_after.png" alt="调整颜色列表：#231610 已换成 H7，#3b302a 仍是 H16"></td>
</tr>
<tr>
<td align="center"><img src="docs/images/cleaned.png" alt="头发是一整片深棕色的图纸" width="260"></td>
<td align="center"><img src="docs/images/cleaned_swapped.png" alt="黑色轮廓把头发区分开的图纸" width="260"></td>
</tr>
</table>
<sup>像素画作者：<a href="https://github.com/jenydu">@jenydu</a> · 角色原型：<a href="https://github.com/ff-zhang">@ff-zhang</a></sup>

## 功能

**清理图片**
- 找出真实的像素大小，包括非整数倍放大和宽高不等的像素；能应付模糊、平滑（bicubic）放大和 JPEG 色块。
- 裁掉截图边框、投影和白色边距，忽略编辑器里淡淡的网格线。
- 清除白色或透明背景，但保留画面内部的白色（眼睛里的高光会留下来！）。
- “合并相近颜色”会把残留的杂色并到一起。
- 没有像素网格的图片会当作照片，缩小成适合拼豆的格子数。你也随时可以自己输入网格大小（保持比例）。

**挑选拼豆**
- 按感知色差（CIEDE2000）而不是简单的 RGB 距离，把每种颜色匹配到最接近的拼豆。
- **肤色保护：** 遇到皮肤、头发、木头这类颜色时，宁可选稍微柔和一点的拼豆，也不选更鲜艳的，免得脸颊的阴影变成三文鱼粉。其他颜色保持原本的鲜艳度。
- “调整颜色”会列出每种图片颜色对应哪种拼豆，可以从推荐的备选或完整色板里改成别的。
- 图纸格子里可以显示色号或符号。Perler、DMC 这类色号很长或全是数字的品牌，默认用符号。

**图纸与保存**
- 把大图纸拆成多块拼豆板（29 × 29、52 × 52 或任意尺寸），每块都有编号。
- 每块板都有可缩放的图纸：双指捏合、Ctrl/⌘ + 滚轮或按钮缩放，拖动平移。
- 拼豆清单列出每种颜色的数量和合计；点击“色号”或“数量”即可排序，保存的图纸也会跟着排。
- 支持“保存 PNG”、“打印 / PDF”（图纸是矢量图，打印也清晰）和 .oxs（Open Cross Stitch）导出。
- 手机和电脑都能用，界面支持英文和简体中文。

## 支持的品牌

| 数据来源 | 品牌 | 颜色数 |
| --- | --- | ---: |
| [beadcolors](https://github.com/maxcleme/beadcolors) | MARD（完整版） | 291 |
|  | MARD（基础版） | 221 |
|  | Perler | 103 |
|  | Perler Mini | 41 |
|  | Perler Caps | 26 |
|  | Hama Midi | 92 |
|  | Hama Mini | 78 |
|  | Hama Maxi | 25 |
|  | Nabbi | 30 |
|  | Artkal A（2.6 mm） | 145 |
|  | Artkal C（2.6 mm） | 174 |
|  | Artkal M（2.6 mm） | 220 |
|  | Artkal R（5 mm） | 89 |
|  | Artkal S（5 mm） | 199 |
|  | Yant | 119 |
| [threadcolors.com](https://threadcolors.com/) | DMC（十字绣线） | 454 |

拼豆颜色来自 [beadcolors](https://github.com/maxcleme/beadcolors)，一个社区维护的色卡集合（MIT 许可；贡献者署名见 `data/palettes/*.csv`）。MARD 的色值取自 [pixel-beads.com 的 MARD 色卡（2026 修订版）](https://www.pixel-beads.com/mard-bead-color-chart)；MARD（基础版）是其中的 A–H 和 M 系列，即标准的 221 色。

> **提醒：** 所有颜色都只是屏幕上的近似值。真实的拼豆和绣线会因批次和光线而不同，开始一个三千颗的大作品之前，先对一对色样吧。

## 小贴士

- **找不到网格，或者尺寸不对？** 非常模糊或压缩严重的图片可能会骗过检测，在“像素网格”里手动输入尺寸即可。
- **放大倍数很小**（2 倍或更少）的图片无法自动检测，也请手动输入尺寸。
- **特别大的图片**（单边超过约 4000 px）可能耗尽浏览器内存。
- **第一次打开会下载约 10 MB**（浏览器版 Python），之后会被缓存。

## 工作原理

1. **裁切**：去掉四周单色的边框、相框和阴影。
2. **检测网格**：像素边界沿每个方向周期性重复，边缘信号的频谱给出像素大小，相位给出网格偏移。谐波、JPEG 的 8 × 8 色块和平滑放大都有专门处理。
3. **取样**：取每个格子中心的中位数颜色，清除背景，合并几乎相同的颜色。
4. **匹配**：把每种颜色匹配到色卡（CIEDE2000 加肤色保护），然后统计数量并绘制图纸。

图像处理部分是普通的 Python（numpy 和 Pillow），通过 [Pyodide](https://pyodide.org/) 在浏览器里运行。页面是普通的 HTML、CSS 和 JavaScript，无需构建。详见 [`ARCHITECTURE.md`](ARCHITECTURE.md)。

## 开发者

```sh
pip install numpy pillow pytest openpyxl
python build.py                 # 同步 ../beadcolors/raw，生成 dmc.csv，准备 web/py
python -m http.server -d web    # 然后打开 http://localhost:8000
python -m pytest

# 在终端运行同样的流程
python cli.py image.png --brand mard_291 --board 52 --out out/
```

- `python build.py --no-sync` 会跳过色卡同步（不需要 `../beadcolors`）。
- `python tools/scrape_threadcolors.py` 会重新下载 DMC 表格。
- 推送到 `main` 后，`.github/workflows/pages.yml` 会把 `web/` 部署到 GitHub Pages（需在仓库设置里把 Pages 设为“GitHub Actions”）。

献给所有小方块。欢迎提 issue 和 pull request。✦
