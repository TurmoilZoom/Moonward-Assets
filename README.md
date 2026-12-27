# Moonward-Assets

[Moonward](https://github.com/TurmoilZoom/Moonward) 使用的静态资源。资源由脚本生成，经 GitHub Actions 定期更新，同时发布到两个站点。

## 发布地址

| 站点 | 根地址 | 用途 |
|---|---|---|
| Cloudflare Pages | `https://moonward-assets.pages.dev/` | 主源 |
| GitHub Pages | `https://turmoilzoom.github.io/Moonward-Assets/` | 主源不可用时兜底 |

两个站点内容相同，都只发布 `public/` 目录，访问路径即文件相对 `public/` 的路径。

## 目录约定

```
public/                 发布目录
  <游戏>/<资源>/         每类资源一个目录：数据文件，需要时再带图片子目录
  app/<功能>/           软件功能用到的数据，手工维护，不经过生成脚本
  _headers              Cloudflare Pages 的缓存规则
data/                   生成脚本的状态文件（图片来源、是否已压缩等），不发布
scripts/                生成脚本，每类资源一个
.github/workflows/      自动更新与发布
```

数据文件里引用的图片使用相对数据文件所在目录的路径，客户端从哪个站点取到数据，就从同一站点取图片。

## 更新流程

工作流 `update.yml` 在以下情况运行：每天 02:00（UTC）定时、每周一 03:00（UTC）定时、在 Actions 页面手动运行、推送到 `main`。

生成脚本分两类：

- 每日脚本：只用标准库、只请求少量接口，每次运行都执行；
- 其他脚本（含图片处理）：只在每周定时、手动运行和推送时执行，每日定时运行时跳过。

每次运行的步骤：

1. 运行生成脚本：以已发布的数据为底，下载上游数据补充新条目与缺失的图片，统一缩放与压缩；
2. `public/` 或 `data/` 有变化时，由 `github-actions[bot]` 提交并推送到 `main`；
3. 发布到 GitHub Pages。定时运行且没有变化时跳过这一步：GitHub Pages 的 ETag 随发布时间变化，重新发布会让客户端重复下载；
4. Cloudflare Pages 连接本仓库，`main` 上的每个新提交（包括机器人提交）都会自动部署，ETag 按内容生成。

上游分必需与可选两种：必需来源取不到时，这类资源本次不更新，已发布的内容保持不变；可选来源取不到时只给出警告。

某个生成脚本失败时，其余资源照常提交和发布，这次运行最后仍显示为失败。

确定不了图片、或所有来源都找不到图片的新条目不会收录，会列在本次运行的摘要里，以后每次运行都会重试。需要手动补充时，在数据文件里加上这一条并填好图片路径，把图片放进对应目录；脚本不会改动已有条目的名称与图片。

每日脚本请求失败或拿到的数据不合理时只在摘要里给出警告，不改动已有数据，也不让工作流失败。

## 性能监控样式

`public/app/performance-overlay/styles.json` 是软件「设置 > 性能监控 > 样式」里的在线样式。每个样式包含：

- `id`：标识，只用字母、数字、`-` 和 `_`，不区分大小写。发布后不要删除或改名，否则选用它的用户会变回默认样式；与内置样式相同时会替换内置样式的内容；
- `names`：各界面语言的名称，没有的语言使用 `style.name`；
- `style`：样式内容，格式见[性能监控样式文件](https://github.com/TurmoilZoom/Moonward/blob/rebase/develop/docs/PerformanceOverlayStyle.zh-CN.md)。

## 图片处理

- 统一为不超过 256×256 的 PNG；
- CI 中用 pngquant 有损压缩，画质下限 80，达不到下限时保留无损；
- 每张图片的来源与压缩状态记录在 `data/` 的清单里，已处理过的不会重复下载或压缩；
- 图片在 Cloudflare Pages 上缓存 30 天（见 `public/_headers`），GitHub Pages 统一缓存 10 分钟。

## 新增一类资源

1. 在 `scripts/` 新建生成脚本，输出到 `public/<游戏>/<资源>/`，状态文件写到 `data/`；
2. 在 `update.yml` 里调用这个脚本：轻量、需要每天更新的放进「生成每日资源」步骤，其余放进「生成资源」步骤；
3. 需要长期缓存的图片目录，在 `public/_headers` 里加一条规则；
4. 在 [NOTICE.md](NOTICE.md) 补充数据来源与许可证。

## 本地运行

```bash
pip install -r scripts/requirements.txt
python scripts/<脚本>.py --out <输出目录> --state <状态目录>
```

不带参数时直接写入 `public/` 与 `data/`。本地没有 pngquant 时图片保持无损，下次在 CI 中运行时会补做压缩。

## 数据来源

见 [NOTICE.md](NOTICE.md)。
