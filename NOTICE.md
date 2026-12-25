# 第三方声明

本仓库的数据与图片由 `scripts/` 下的生成脚本从以下来源整理生成。

## 游戏素材

图片等游戏素材版权归 miHoYo / HoYoverse 所有，此处仅用于在 Moonward 中显示对应的游戏内容。本项目与 miHoYo / HoYoverse 无关。

## 数据

- [AnimeGameData](https://gitlab.com/Dimbreath/animegamedata2) 的 `BydMaterialExcelConfigData`、`BeyondEmojiExcelConfigData`、`BeyondCostumeDrawingExcelConfigData`，用于追加新物品。
- Snap.Metadata（Snap.Hutao.Remastered，原仓库 `SnapHutaoRemasteringProject/Snap.Metadata` 已不可用）的 `Genshin/CHS/BeyondItem.json`，许可证如下：截至 2026-12-21 的物品数据由它整理而来；之后只从 [wangdage12/Snap.Metadata](https://github.com/wangdage12/Snap.Metadata) 镜像补充缺少的名称与图片名。
- Snap.Metadata 的 `Genshin/CHS/GachaEvent.json`（同上，MIT），用于整理原神各版本卡池的开始时间。
- [HoYoLAB](https://www.hoyolab.com/) 各游戏的官方公告（更新说明的发布时间），用于整理与核对各游戏的历史版本时间。
- [Ennead API](https://api.ennead.cc/mihoyo)（[torikushiii/hoyoverse-api](https://github.com/torikushiii/hoyoverse-api)）的卡池日历，用于追加新版本的开始时间；只调用其公开接口，不包含其代码。

## 图片来源

按顺序尝试，实际来源记录在 `data/` 清单的 `source` 字段：

1. `starward`：[Starward](https://github.com/Scighost/Starward) 的静态资源站
2. `nanoka`：[Nanoka](https://nanoka.cc/)

清单里来源为 `hutao` 的图片取自 Snap.Hutao.Remastered 的静态资源站，该来源已停用。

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
