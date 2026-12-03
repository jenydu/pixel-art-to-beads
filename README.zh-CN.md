# 像素画转拼豆 (Pixel Art to Beads, PA2B)

[English](README.md) | 简体中文

> 我会给朋友们画像素头像，也想用拼豆把它们做出来。但现有的图纸生成器都是直接把图片缩小，图片里的瑕疵和失真都会变成图纸上的杂色。所以我做了这个专为像素画设计的转换器。

拼豆和十字绣图纸生成器，专为像素画设计。支持 MARD、Perler、Hama、Artkal、DMC 等品牌。

**[打开生成器](https://jenydu.github.io/pixel-art-to-beads/)**。在浏览器中运行，图片不会被上传。

**不使用 AI。** 只用常规的信号处理和色彩计算，所以同一张图片总是得到同一份图纸，不会有任何猜测或凭空生成的内容。

## 和其他生成器有什么不同

大多数生成器是把照片缩小成一格一格的拼豆，边缘会变糊，细节也会丢失。这个工具假定你的图片本来就是像素画，直接把它原样还原出来。

网上的像素画很少是干净的：可能被放大了奇怪的倍数、被拉伸、存成了 JPEG、缩放后变模糊、截图时带着边框和阴影，或者画在网格线上。这个工具会找出真正的像素网格，只读取每个像素中间受损最小的部分，为每个像素还原一种干净的颜色，再匹配到你选的拼豆或绣线。一张 32 x 32 的小图即使被存成 1080 x 1920 的 JPEG 截图，也能还原成 32 x 32 的图纸。

<table>
<tr>
<th width="33%">输入：网上常见的样子</th>
<th width="33%">常见生成器：直接缩小到 32 x 32</th>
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

*左：网上常见的样子，带灰色边框、JPEG 压缩痕迹，像素也被轻微拉伸。中：整张图直接缩小，损伤被平均进颜色里，图纸上满是杂色，边框也变成了拼豆。右：本工具找出真实网格，裁掉边框，还原出原来的像素画：30 x 29 格、10 种颜色。*

**用“颜色替换”找回丢失的细节。** 颜色会自动匹配到最接近的拼豆，但相近的深浅可能落在同一种拼豆上。这里头发的两种深棕色 #231610 和 #3b302a 都变成了 H16，轮廓就和头发融在了一起。打开“颜色替换”，点开 #231610 这一行，会列出最接近的 12 种拼豆，按从近到远排列并标出色差（越小越接近）。选 H7（黑色），对比就回来了，其他部分不变。

<table>
<tr>
<th width="50%">自动匹配：两种棕色都是 H16</th>
<th width="50%">把 #231610 换成 H7 之后</th>
</tr>
<tr>
<td><img src="docs/images/swap_rows_before.png" alt="颜色替换列表：#231610 和 #3b302a 都匹配到 H16"></td>
<td><img src="docs/images/swap_rows_after.png" alt="颜色替换列表：#231610 已换成 H7，#3b302a 仍是 H16"></td>
</tr>
<tr>
<td align="center"><img src="docs/images/cleaned.png" alt="头发是一整片深棕色的图纸" width="260"></td>
<td align="center"><img src="docs/images/cleaned_swapped.png" alt="黑色轮廓把头发区分开的图纸" width="260"></td>
</tr>
</table>
<sup>像素画作者：<a href="https://github.com/jenydu">@jenydu</a> | 角色原图：<a href="https://github.com/ff-zhang">@ff-zhang</a></sup>

## 功能

**清理图片**
- 找出真实的像素大小，包括非整数倍放大和宽高不等的像素，能容忍模糊和 JPEG 压缩痕迹。
- 裁掉截图边框、投影和白色边距，忽略编辑器里淡淡的网格线。
- 清除白色或透明背景，但保留画面内部的白色。
- “合并相近颜色”会把残留的杂色并到一起。
- 没有像素网格的图片会当作照片，缩小成适合拼豆的格子数。你也可以自己设置网格大小（保持比例）。

**生成图纸**
- 按感知色差（CIELAB、CIEDE2000）把每种颜色匹配到最接近的拼豆或绣线。
- 颜色替换：查看每种图片颜色对应哪种拼豆，并可以改成别的。每一行会推荐最接近的备选，也可以从完整色板里任选。
- 图纸格子里可以显示色号或符号。Perler、DMC 这类色号很长或全是数字的品牌，默认用符号。
- 拼豆板尺寸（默认 52）会把较大的图纸拆成多块板。
- 用量清单列出每种颜色的数量和合计，可按色号或数量排序。

**查看与导出**
- 可以用按钮、双指捏合或 Ctrl/Cmd + 滚轮缩放，拖动平移，并用“上一块 / 下一块”逐块查看或一次显示全部。
- “保存 PNG”会在新标签页中打开图纸（图纸加用量清单），在那里保存即可。“保存 PDF”会打开打印窗口，选择“另存为 PDF”，每块拼豆板一页。图纸是矢量图，放大和打印都清晰。
- 手机和电脑都可以使用，界面支持英文和简体中文。

## 支持的品牌

<table>
<tr><th>数据来源</th><th>品牌</th><th align="right">颜色数</th></tr>
<tr><td rowspan="2"><a href="https://www.pixel-beads.com/mard-bead-color-chart">pixel-beads.com 的 MARD 色卡（2026 修订版）</a>，经由 <a href="https://github.com/maxcleme/beadcolors">beadcolors</a></td><td>MARD（完整版）</td><td align="right">291</td></tr>
<tr><td>MARD（基础版，A–H 和 M 系列）</td><td align="right">221</td></tr>
<tr><td rowspan="13"><a href="https://github.com/maxcleme/beadcolors">beadcolors</a></td><td>Perler</td><td align="right">103</td></tr>
<tr><td>Perler Mini</td><td align="right">41</td></tr>
<tr><td>Perler Caps</td><td align="right">26</td></tr>
<tr><td>Hama Midi</td><td align="right">92</td></tr>
<tr><td>Hama Mini</td><td align="right">78</td></tr>
<tr><td>Hama Maxi</td><td align="right">25</td></tr>
<tr><td>Nabbi</td><td align="right">30</td></tr>
<tr><td>Artkal A（2.6 mm）</td><td align="right">145</td></tr>
<tr><td>Artkal C（2.6 mm）</td><td align="right">174</td></tr>
<tr><td>Artkal M（2.6 mm）</td><td align="right">220</td></tr>
<tr><td>Artkal R（5 mm）</td><td align="right">89</td></tr>
<tr><td>Artkal S（5 mm）</td><td align="right">199</td></tr>
<tr><td>Yant</td><td align="right">119</td></tr>
<tr><td rowspan="1"><a href="https://threadcolors.com/">threadcolors.com</a>，由 <code>tools/scrape_threadcolors.py</code> 抓取</td><td>DMC（十字绣线）</td><td align="right">454</td></tr>
</table>

拼豆颜色来自 [beadcolors](https://github.com/maxcleme/beadcolors)，一个社区维护的色卡集合（MIT 许可；贡献者署名见 `data/palettes/*.csv`）。`build.py` 会把它复制到 `data/palettes/`。

所有颜色都只是屏幕上的近似值。真实的拼豆和绣线会因批次和光线而不同，做大件作品前请先对一对色样。

## 工作原理

1. **裁切**：去掉四周单色的浅色边框。
2. **检测网格**：沿每个方向，边缘强度会周期性重复，周期就是像素大小，相位就是网格偏移。只读取抽样的行和列，所以大图也不会更慢。
3. **取样**：取每个格子中心的中位数颜色，清除背景，合并几乎相同的颜色。
4. **匹配**：把每种颜色匹配到所选色卡，然后统计数量并绘制。

Python 通过 [Pyodide](https://pyodide.org/) 在浏览器中运行（numpy 和 Pillow 的 WebAssembly 版本）。页面是普通的 HTML、CSS 和 JavaScript，无需构建。详见 `ARCHITECTURE.md`。

## 局限

- 非常模糊、内容又稀疏的图片可能提示“找不到网格”，请手动输入网格大小。
- 只放大了 2 倍或更少的图片无法自动检测。
- 单边超过约 4000 px 的图片可能耗尽浏览器内存。

## 本地运行

```
pip install numpy pillow pytest openpyxl
python build.py                 # 同步 ../beadcolors/raw，生成 dmc.csv，准备 web/py
python -m http.server -d web    # 打开 http://localhost:8000
python cli.py image.png --brand mard_291 --board 52 --out out/    # 在终端运行同样的流程
python -m pytest
```

`python tools/scrape_threadcolors.py` 会重新下载 DMC 表格。推送到 `main` 后，`.github/workflows/pages.yml` 会把 `web/` 部署到 GitHub Pages（需在仓库设置里把 Pages 设为“GitHub Actions”）。
