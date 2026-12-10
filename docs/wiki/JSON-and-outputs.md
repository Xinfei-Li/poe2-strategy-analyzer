# JSON 与输出

使用 `example` 复制 mapping、bossing 或 missing-information 合成样例。填写 title 和 facts 的 zh-CN、zh-TW、en 三种文字；不会调用 AI 补全翻译。选项与节点须存在于随包合成注册表，未知值保持未知。

`schemaVersion` 指输入契约；当前支持 1.0.0 / 1.1.0。游戏版本与注册表版本分别记录，不能将旧数据冒充为游戏 1.0 核验结果。实际当前赛季节点和译名尚未随首发交付。

默认生成 standard-full、compact-strategy、atlas-large 各三语 PNG，以及公共字段 JSON 和带哈希/尺寸的清单。输入内部证据和来源 URL 不进入正式投影；你主动写进标题或展示正文的私人信息仍会显示。

图片显示实际审核状态，不把机器校验当成人工审核。改动已批准的内容会使旧批准失效。输出已有时拒绝覆盖。

水印统一为左侧 `Made with GitHub · PoE2 Strategy Analyzer`，右侧 `by 墨客 Mok3`，没有图标。手机上可以先看全图，再缩放查看原图细节。

[完整字段说明](https://github.com/Xinfei-Li/poe2-strategy-analyzer/blob/main/QUICKSTART.md) · [回到主页](https://github.com/Xinfei-Li/poe2-strategy-analyzer/wiki/Home)
