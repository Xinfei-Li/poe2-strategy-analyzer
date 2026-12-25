# PoE2 Strategy Analyzer

给想把已整理好的刷图路线做成攻略长图的玩家和作者。先复制合成样例，填入自己的配置和收益依据，再从策略 JSON 离线生成详细一图流。默认输出简体和繁体两张 PNG，英文暂缓。安装后无需账号或密钥。请自行填写简繁字段，程序不自动翻译或解析视频。

游戏 1.0 支持主树竖条、子树和大师天赋面板。主树节点按游戏坐标排布，亮框标出重要节点，选项数字直接写在图上。地图、赛季和大师天赋按出现顺序编号。主树与图例贴顶对齐，起点菱形用普通节点的暗色。图例第一行放暗色圆章和节点名，说明另起一行占满列宽。缺项仅列与策略有关的天赋，分写在对应模块下。旧版演示数据仍可校验。

- **地图天赋**　刷图策略未提供主树点法时，标题下只显示一行缺项提示，省略图例。明确不适用的模块不显示。
- **大师天赋**　每个面板三列四行，每格显示对应语言的官方名称，只有已点格亮框。已核实的格位记录优先，其余未点格按本版注册表补名。无法确认名称或对应关系的格位写「待核实」。

参阅[版本升级手册](docs/wiki/Upgrade.md)。

## 安装

已验证环境为 Windows 11、Python 3.13。其他系统尚未完成发行验收。首次安装需要联网下载 Python 依赖与 Playwright Chromium；之后校验和出图不联网。

下载本仓库的源码 ZIP 并解压，在源码根目录打开 PowerShell（此目录含 `pyproject.toml`）：

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m pip check
```

如另有同版本 wheel，可用 `python -m pip install <wheel路径>` 代替源码安装；仍需安装 Chromium。依赖版本固定在 [requirements.txt](requirements.txt)。标签、对应正文和节点说明使用包内的 Noto Sans SC / TC 常规体。标题、数字和生僻字仍可能使用系统字体，跨机器复现请保持字体环境一致。

## 断网运行

完成上面的安装和依赖检查后，可以断开网络。在同一台电脑、同一用户下重新打开源码根目录，使用已安装 Chromium 的环境。下列命令只需要本地文件。

从刚安装的源码目录执行以下步骤。使用新的工作目录，确保运行不依赖项目当前目录。

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$work = Join-Path $env:TEMP ('poe2-offline-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $work | Out-Null
Set-Location $work
& $python -m analyzer --help
& $python -m analyzer example --name atlas --out my-strategy.json
```

用文本编辑器修改 `my-strategy.json` 的 `title.zh-CN`、`title.zh-TW` 和自己的配置，再运行：

```powershell
& $python -m analyzer validate my-strategy.json
& $python -m analyzer render my-strategy.json --out detailed
```

打开 `detailed` 中两张 PNG。图上会保留合成数据标签。完整字段说明、支持范围和失败处理见 [QUICKSTART.md](QUICKSTART.md)。安装后的 `poe2-strategy` 命令与 `python -m analyzer` 等价。

## v2 模板与数据来源

视频作者填入 `attribution.author`。图头将简繁 `sourceLabel` 或哔哩哔哩视频链接中的 BV 号显示为 `作者名 · BV1234567890`，不显示完整链接和查询参数。视频缺少作者名或仅填平台名（如 Bilibili）时，`validate` 会警告，仍可出图。作者未知时可用 `attribution.sourceLabel` 提供简繁来源文字。

[原始 v2 HTML](templates/poe2-full-guide-template-v2.html) 保留设计样稿和占位内容。离线渲染使用从样稿拆出的 base.html、style.css 和分节模板，按输入生成摘要、石板卡片、引路石双栏和收益统计。字段见 [JSON 与输出](docs/wiki/JSON-and-outputs.md)。

感谢 [PoE2DB](https://poe2db.tw/tw/atlas-skill-tree/) 提供 1.0 地图天赋的坐标、连线和简繁名称。公开规则包 [atlas.json](registry/1.0/atlas.json) 的 sources 列出数据地址。游戏内容权利归其权利人，项目与 GGG 无隶属关系。

[简体示例](docs/examples/standard-full.zh-CN.png) · [繁體範例](docs/examples/standard-full.zh-TW.png) 使用 `python -m analyzer render fixtures/atlas.json --out example-output` 生成。这是一套覆盖 v2 全部模块的合成示例。先读作者更新卡，核对路线变化，再看每小时收益大卡下的假设，最后对照天赋、配置、攻坚和收益明细。每小时收益居中，假设和依据在分隔线下左对齐。合成示例的主树和裂隙子树分别标出 30 个和 4 个多选节点的选项。亮框对应图例中的重要节点，名称下方列出该选项的效果。示例采用默认配置，以文字显示通货。

只有合成示例（`demo=true`）的中文标题和正文统一使用内置字体。真实攻略的标题和部分正文使用系统字体，字形和换行可能与示例不同。

渲染器改动后，请将新生成的两张图、公开 JSON 和清单同步到 `docs/examples/`，并运行 `python -m unittest discover -s tests -v` 检查。交付时请将两张图与同批生成的 `manifest.json`、`strategy.public.json` 一起保存。

章节统一用粗体标题、序号和实心暗金图标。区块标题不配图标，石板保留两位纯数字。亮金用于必选项、重点节点、关键数字与警示。石板示范省略剩余使用次数，天赋缺项说明单独成框。制图署名为「墨客 Mok3」，原攻略作者另列在图头。页尾固定写「AI 整理 · 人工审核」或「AI 整理 · 人工審核」，日期沿用生成日期。修改内容无需重新审核即可保留署名。实际审核状态见 `manifest.json` 的 `reviewStatus`。详见[审核记录](docs/wiki/JSON-and-outputs.md#人工审核)。

## 自备通货图标

可选参数 `--icon-dir` 指向使用者自备的本机目录，例如 `python -m analyzer render my-strategy.json --out guide --icon-dir ./my-icons`。神圣石、混沌石、崇高石分别使用 divine.webp、chaos.webp、exalted.webp，也支持同名 PNG。建议透明方图，每张上限 1 MiB。缺图时显示通货全称。请自行确认素材使用许可，公开源码和安装包均不附带游戏图标。

## 输出与目录

| 路径 | 内容 |
|---|---|
| `analyzer/` | 离线命令、JSON 校验、公共字段投影和 PNG 渲染 |
| `fixtures/` | 可编辑合成样例及明确的反例 |
| `specs/` | 策略 Schema 1.0.0 / 1.1.0 与 [版本注册表](registry/index.json) |
| `templates/`、`locales/` | 详细图、共享文字水印和简繁文案 |
| `tests/` | 离线契约、命令、隐私投影、渲染回归 |
| `docs/wiki/` | 公开 Wiki 的版本化 Markdown 源文件 |
| `PUBLIC_FILES.json` | 本次公开源码的明确文件白名单 |
| `detailed/`（用户生成） | 两张 PNG、`strategy.public.json` 与带尺寸/哈希的 `manifest.json` |

公开结果只投影允许展示的字段。输入中的内部证据与来源 URL 不会进入正式 PNG/JSON，但你自己填入标题、作者或展示正文中的私人信息仍会显示，请自行检查。

## FAQ

- **是否需要 AI 或作者账号？** 不需要。首发没有采集、模型调用或自动分析命令。
- **能直接导入任意真实 1.0 天赋吗？** 不能。已收录主树与六棵子树 269 个节点及连线，主树 75 个节点已配齐简繁名称，特殊点和多选效果仍待核实。
- **离线安装也能一步完成吗？** 普通源码包不捆绑 Python、依赖或浏览器；先联网准备运行环境。准备完成后的执行已按离线模式验证。
- **报 `missing_translation` 或字段错误？** 按错误路径补齐简繁字段或修正选择，详见 [错误说明](docs/wiki/FAQ.md)。
- **输出目录已存在？** 用新的 `--out` 目录；工具不会覆盖已有结果。
- **中文出现方框？** 标签、对应正文和节点说明使用包内按 SIL OFL 授权的 Noto Sans SC / TC 常规体。标题、数字和生僻字仍可能回退到系统字体，请安装支持中文的系统字体后重新生成。
- **是否是游戏或 GitHub 官方产品？** 不是。这是独立的社区工具。
- **可以修改或商用吗？** 可以。你可以自由使用、修改本工具，也可以用于商业用途。
- **可以分发修改版吗？** 可以。分发修改版时，须沿用 [GPL-3.0-only](LICENSE)，并按协议向接收者提供对应的完整源码。
- **攻略图也要用 GPL 吗？** 不需要。你可以自行决定如何使用、发布和授权生成的攻略图。使用他人的图片、文字等素材时，仍须遵守相应授权。

Copyright (C) 2026 墨客 Mok3

本项目的原创代码、模板和示例采用 [GPL-3.0-only](LICENSE)。游戏标识、译名和天赋数据不在授权范围内。攻略图许可、字体与依赖的授权见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 文档与开发验证

[Wiki 源文档](docs/wiki/Home.md) · [GitHub Wiki](https://github.com/Xinfei-Li/poe2-strategy-analyzer/wiki) · [快速开始](QUICKSTART.md)

在公开源码根目录运行 `python -m unittest discover -s tests -v`。构建前安装 `setuptools==80.7.1 wheel==0.45.1`，再运行 `python -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist`。构建只接受带公开白名单的源码。

### 可选的联网准备步骤

确认用途符合 [GGG 使用条款](https://www.pathofexile.com/legal/terms-of-use-and-privacy-policy) 和 [PoE2DB 声明](https://poe2db.tw/us/General_disclaimer) 后，可在源码目录用 `python scripts/download_icons.py ./my-icons` 单独下载三张 WebP 到本机。脚本需要 curl，通过 HTTPS 访问 cdn.poe2db.tw，跳过已有文件。请将素材放在仓库外或忽略目录中。脚本不随渲染运行，下载也不授予再分发许可。

正式交付含报价的攻略时，先准备图标，再使用默认语言和宽度渲染。大字金额旁显示图标，小字保留通货全称。

```powershell
python scripts/download_icons.py ./my-icons
python -m analyzer render my-strategy.json --icon-dir ./my-icons --out guide
```

复现时使用同一版本、字体环境、策略文件和同一批图标。核对清单中的 `iconSha256` 后，比较简繁 PNG 的文件哈希。

原尺寸像素检查在不缩放图片的情况下测量字高、字宽和圆心偏移，哈希核对则要求文件逐字节一致。示例图回归检查先逐字节比对。简体图必须逐字节一致。繁体图若文件不同，同尺寸时要求所有 RGB 像素一致，仅在宽度相同且高度相差 1–4 px 时允许垂直对齐后按像素误差判定。

### 攻略标签与收益区间

新攻略按策略内容填写 `guide.profile`，其中 `activity` 为玩法名，`difficulty` 和 `investment` 分别为推断的难度和投入。三项均为本地化文本，见 `fixtures/atlas.json`。头部只展示难度与投入的值。旧数据没有 profile 时保留 chips。阶级和做图要求写入 maps 引用的事实。

每个收益区间使用一条 `group: stat` 收益事实，填 `amount` 为下限、`amountMax` 为严格大于下限的上限，通货共用 `currency`。将估算依据、单位和时间范围写入 `guide.disclosure`。有金额时卡片保留推断、未提供或冲突徽章，说明原文保存在公开 JSON 中。没有金额的 stat 卡片直接显示说明文字。

玩法名作为居中标题。用 `guide.summary` 写具体路线。可选 `guide.authorUpdate` 在首节之前呈现更正，原始配置仍按原样展示。

可选 `guide.hourly` 用大卡展示每小时收益。`scope` 写明范围及成本，`note` 写一行依据。作者提供时用 `factId` 指向有金额的收益事实，来源仅允许 `source_confirmed` 或 `author_supplement`。仅作者提供的单一金额可设 `floor: true` 表示下限，不能与区间或情景同时使用。缺少直接报价时可提供 `scenario`，用同一配置、同日同服单价 `priceMin`、`priceMax`，平均每图数量 `unitsPerMap`，币种 `currency` 和假设每图分钟 `minutes`。每小时毛值按数量乘单价乘 60 除以分钟，向外保留一位小数。缺少取价依据时不要填情景数字。
