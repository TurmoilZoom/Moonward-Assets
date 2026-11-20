# 第三方声明

本仓库的数据与图片由 `scripts/` 下的生成脚本从以下来源整理生成。

## 游戏素材

图片等游戏素材版权归 miHoYo / HoYoverse 所有，此处仅用于在 Moonward 中显示对应的游戏内容。本项目与 miHoYo / HoYoverse 无关。

## 数据

- [Snap.Metadata](https://github.com/SnapHutaoRemasteringProject/Snap.Metadata)（Snap.Hutao.Remastered）的 `Genshin/CHS/BeyondItem.json`，许可证如下。
- [AnimeGameData](https://gitlab.com/Dimbreath/animegamedata2) 的 `BydMaterialExcelConfigData`、`BeyondEmojiExcelConfigData`，用于补全元数据缺失的部分。
- Snap.Metadata 的 `Genshin/CHS/GachaEvent.json`（同上，MIT），用于整理原神各版本卡池的开始时间。
- [HoYoLAB](https://www.hoyolab.com/) 各游戏的官方公告（更新说明的发布时间），用于整理与核对各游戏的历史版本时间。
- [Ennead API](https://api.ennead.cc/mihoyo)（[torikushiii/hoyoverse-api](https://github.com/torikushiii/hoyoverse-api)）的卡池日历，用于追加新版本的开始时间；只调用其公开接口，不包含其代码。

## 图片来源

按顺序尝试，实际来源记录在 `data/` 清单的 `source` 字段：

1. `starward`：[Starward](https://github.com/Scighost/Starward) 的静态资源站
2. `hutao`：Snap.Hutao.Remastered 的静态资源站
3. `nanoka`：[Nanoka](https://nanoka.cc/)

---

### Snap.Metadata 许可证

```
MIT License

Copyright (c) 2022 DGP Studio

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

```
