# PoE2 Strategy Analyzer

把自己编写的策略 JSON 变成完整攻略、极简攻略和天赋大图，每种模板支持简体中文、繁体中文、英文，共九张 PNG。适合愿意维护结构化攻略、需要自己控制文字和数据的玩家与作者。

**1.2.1 首发范围：离线校验与出图。** 安装完成后无需作者账号、AI 密钥或私人 Skill。链接、视频、图片提取和自动分析尚未公开，留待后续测试版。本工具不会自动翻译，请填写三语字段。随包注册表仅为合成演示数据，不代表当前游戏天赋；游戏 1.0 节点表、真实点法与译名尚未核定。

English: an offline JSON-to-PNG tool with three templates and three languages. No accounts or API keys are needed after setup. It includes synthetic data, not a live game database or automatic source analysis.

## 安装

已验证环境为 Windows 11、Python 3.13。其他系统尚未完成发行验收。首次安装需要联网下载 Python 依赖与 Playwright Chromium；之后校验和出图不联网。

下载本仓库的源码 ZIP 并解压，在源码根目录打开 PowerShell（此目录含 `pyproject.toml`）：

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m pip check
```

如另有同版本 wheel，可用 `python -m pip install <wheel路径>` 代替源码安装；仍需安装 Chromium。依赖版本固定在 [requirements.txt](requirements.txt)。字体使用操作系统已有的 Microsoft YaHei 或 Noto Sans CJK；包内不附字体。

## 运行

从刚安装的源码目录执行以下步骤。使用新的工作目录，确保运行不依赖项目当前目录。

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$work = Join-Path $env:TEMP ('poe2-offline-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $work | Out-Null
Set-Location $work
& $python -m analyzer --help
& $python -m analyzer example --name mapping --out my-strategy.json
```

用文本编辑器修改 `my-strategy.json` 的 `title.zh-CN`、`title.zh-TW`、`title.en` 和自己的配置，再运行：

```powershell
& $python -m analyzer validate my-strategy.json
& $python -m analyzer render my-strategy.json --templates all --languages all --out nine
```

打开 `nine` 中九张 PNG。图上会保留合成数据与实际审核状态标签；人工填写数据并不等于经过人工审核。完整字段说明、支持范围和失败处理见 [QUICKSTART.md](QUICKSTART.md)。安装后的 `poe2-strategy` 命令与 `python -m analyzer` 等价。

## 输出与目录

| 路径 | 内容 |
|---|---|
| `analyzer/` | 离线命令、JSON 校验、公共字段投影和 PNG 渲染 |
| `fixtures/` | 可编辑合成样例及明确的反例 |
| `specs/` | 策略 Schema 1.0.0 / 1.1.0 与合成注册表 |
| `templates/`、`locales/` | 三模板、共享文字水印和三语文案 |
| `tests/` | 离线契约、命令、隐私投影、渲染回归 |
| `docs/wiki/` | 公开 Wiki 的版本化 Markdown 源文件 |
| `PUBLIC_FILES.json` | 本次公开源码的明确文件白名单 |
| `nine/`（用户生成） | 九张 PNG、`strategy.public.json` 与带尺寸/哈希的 `manifest.json` |

公开结果只投影允许展示的字段。输入中的内部证据与来源 URL 不会进入正式 PNG/JSON，但你自己填入标题、作者或展示正文中的私人信息仍会显示，请自行检查。

## FAQ

- **是否需要 AI 或作者账号？** 不需要。首发没有采集、模型调用或自动分析命令。
- **能直接导入任意真实 1.0 天赋吗？** 不能。本版只接受随包合成注册表支持的结构；未知版本或节点会报错。真实版本数据将分别核对，不混用 1.0 前历史资料。
- **离线安装也能一步完成吗？** 普通源码包不捆绑 Python、依赖或浏览器；先联网准备运行环境。准备完成后的执行已按离线模式验证。
- **报 `missing_translation` 或字段错误？** 按错误路径补齐三语字段或修正选择，详见 [错误说明](docs/wiki/FAQ.md)。
- **输出目录已存在？** 用新的 `--out` 目录；工具不会覆盖已有结果。
- **中文出现方框？** 在操作系统安装支持中文的字体，再重新生成；包内不分发字体。
- **是否是游戏或 GitHub 官方产品？** 不是。项目采用 [MIT](LICENSE)，第三方依赖与品牌声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 文档与开发验证

[Wiki 源文档](docs/wiki/Home.md) · [GitHub Wiki](https://github.com/Xinfei-Li/poe2-strategy-analyzer/wiki) · [快速开始](QUICKSTART.md)

在公开源码根目录运行 `python -m unittest discover -s tests -v`。构建前安装 `setuptools==80.7.1 wheel==0.45.1`，再运行 `python -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist`。构建只接受带公开白名单的源码。
