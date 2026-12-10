# 离线 JSON 出图快速开始

安装步骤见 [README](README.md)。公开命令仅有 `example`、`validate`、`migrate`、`export-public`、`render`；命令帮助与安装后的功能一致。所有命令都只处理本地文件。

## 写自己的 JSON

运行 `python -m analyzer example --name mapping --out my-strategy.json`，再用 UTF-8 文本编辑器填写。也可选择 `bossing` 或 `missing-information`。这三份文件及其派生 JSON 可随项目 MIT 许可再分发。

| 字段 | 可编辑内容 |
|---|---|
| `title.zh-CN / zh-TW / en` | 三种语言的攻略标题，均不得留空 |
| `attribution.author` | 公开显示的作者名 |
| `facts[].text.zh-CN / zh-TW / en` | 各条配置、操作、收益或提醒的三语文字 |
| `modules.*.factIds`、`highlights`、`cautions` | 引用同一文件中存在的 fact ID |
| `modules.master.selectedIds` | 随包合成注册表中已有选项，不得重复或超额 |
| `modules.trees[].selections` | 随包合成节点的合法点数和关联 fact ID |
| `economy` | 自己的收益、成本及时间；未知值保持 null，不伪造净收益 |

`schemaVersion` 是输入契约版本，不是游戏版本。支持 1.0.0 自动迁移到 1.1.0；其他契约版本报错。`game` 必须对应 `specs/demo-registry.json` 的 context，`demo` 必须保留 true。合成节点不能改称真实游戏 1.0 数据。真实版本注册表与译名属于后续逐版本核对的工作，本版没有当前赛季准确率承诺。

`review.mode=auto` 只代表允许导出并标为未人工审核。手工修改已批准内容会使旧批准失效；手动审核模式未批准时禁止正式导出。内部证据 ID 必须可解析，否则校验失败。来源 URL 必须是完整 HTTP(S) URL，不含账号密码；非法来源不会计入估值。格式合法仅说明地址结构有效，不表示该来源真实或已核验。

## 校验与出图

```powershell
python -m analyzer validate my-strategy.json
python -m analyzer render my-strategy.json --templates all --languages all --out nine
python -m analyzer export-public my-strategy.json --out strategy.public.json
```

若当前终端未激活安装环境，将 `python` 替换成 README 中的 `$python` 绝对路径（PowerShell 用 `& $python`）。输出目录必须不存在。`strategy.public.json` 是展示投影，不能重新作为策略输入；保留自己的原始 JSON。

三模板分别为 `standard-full`、`compact-strategy`、`atlas-large`；语言为 `zh-CN`、`zh-TW`、`en`。可只选一部分，或用 `--width 1440` 放大画布。原图为 1080 或 1440 像素宽，手机先看全图，再放大阅读小字；全图缩到手机宽时小字不会保持原字号。

水印固定一行，左为 `Made with GitHub · PoE2 Strategy Analyzer`，右为 `by 墨客 Mok3`。三语言都使用这一固定文字。渲染会检查边界、单行、基线、文字完整性及布局溢出。

## 导出后自检

打开九张 PNG，逐一核对自己改动的标题、数字、选项、缺项、来源署名及底部水印。`manifest.json` 记录各图的 SHA-256、尺寸、语言、模板、渲染环境和网络请求计数；成功只说明技术校验通过，不代表真实游戏事实已核定。渲染浏览器会禁用网络并拒绝外部资源请求。

错误说明见 [FAQ](docs/wiki/FAQ.md)。许可和可分发内容见 [第三方声明](THIRD_PARTY_NOTICES.md)。
