# 常见问题

| 问题 / 错误 | 处理方式 |
|---|---|
| 是否需要 API 密钥或作者账号？ | 不需要；首发没有模型调用、采集或自动分析命令。 |
| 可以导入链接、视频或截图吗？ | 首发只接收自己编写的受支持 JSON，自动分析留待后续测试版。 |
| `missing_translation` / `schema_validation_failed` | 按错误路径补齐简繁字段并符合 Schema；不要删掉缺项状态来伪装完整。 |
| `invalid_source_url` / sourceUrl 格式错误 | 来源必须为不含账号密码的完整 HTTP(S) URL；字符串、文件路径和无主机 URL 不作为估值依据。格式合格不代表来源事实已获证实。 |
| `unknown_*` / `registry_unavailable` | 核对 registry/index.json 的 game 与包内节点。1.0 天赋仍在核实。 |
| `manual_review_pending` | 当前输入需要人工审核，不能把自动校验冒充批准。 |
| `output_directory_exists` / `output_already_exists` | 指定新的文件或目录，保留原输出。 |
| `browser_render_failed` | 在安装环境执行 `python -m playwright install chromium`，再运行；安装阶段需要网络。 |
| `layout_overflow` / `watermark_geometry` | 缩短过长文字或改用 `--width 1440`；不要忽略错误而发布残缺图片。 |
| 中文方框或不同机器排版不同 | 简繁使用内置 Noto Sans SC / TC 常规体，缺字回退和中点会用到系统字体。请确认依赖和字体环境。 |
| `quantity exceeds tabletSlots` | 单套清单的数量超出槽数。核对 quantity，互斥方案另用 options。 |
| `supply one operator per gap` | 小格之间少了或多了符号。N 格需要 N−1 个符号。 |
| `remove sequence arrow` / `step_arrow` | 选项与情况卡不写箭头。先后动作使用 steps。 |
| `remove trailing punctuation` / `trailing_punctuation` | 去掉居中步骤每行末尾的逗号或句号，自动换行处也要核对。 |
| `tree_leader` / `leader_text_overlap` | 节点连线交叉、穿过数字或压住说明。程序会尝试上下移动和调换顺序。仍排不下时，缩短说明，用 `ringOnly` 保留金圈，或改用树下 `tip`。 |
| `split_modifier` / `short_line` | 增减词与数值被拆开，或换行后有一行只有一至三个字。去掉手动换行，缩短或改写对应语言的句子。 |
| `arrow_spacing` | 纵向步骤箭头大小或间距异常。检查模板是否保留 20 像素的箭头和上下等宽的留白。 |
| `card_alignment` / `step_alignment` / `choice_marker` | 核对卡片标题长度和图标，恢复随包样式，重新渲染。 |
| 缺成本或时长 | 保持 null；净收益或每小时收益会显示未知。 |
| 是否官方项目？ | 独立社区工具，不代表 Grinding Gear Games 或 GitHub 的认可。 |

[许可与第三方声明](https://github.com/Xinfei-Li/poe2-strategy-analyzer/blob/main/THIRD_PARTY_NOTICES.md) · [回到主页](https://github.com/Xinfei-Li/poe2-strategy-analyzer/wiki/Home)
