# JSON 与输出

运行 `python -m analyzer example --name atlas --out mine.json` 获取 1.0 合成样例。输入契约用 1.1.0，标题及每条事实的 text 都填 zh-CN、zh-TW。英文暂缓。旧契约 1.0.0 可迁移。示例保留 demo=true，真实样本使用项目译文时设顶层 projectTranslation=true，仅在数据中记录，不在图上显示译文标签。

game 与 registry/index.json 精确匹配。1.0 的 league 暂用 unconfirmed，realm 为 CN 或 TW，registryVersion 为 atlas-1。真实样本的服别与图片语言独立。合成示例通过顶层 demoRealms 指定 zh-CN 用 CN、zh-TW 用 TW。只有 demo=true 且两个服别共用同一规则包时才可使用。generatedAt 是示例中明确填写的日期。

## 人工审核

未填写 review 时按未审核处理。人工审核通过后，review 填 mode=manual、humanStatus=approved、reviewer（审核人）、reviewedAt（带时区的 ISO 时间）和 dataHash。用 `analyzer.contract.read_json` 读入所审文件，用 `analyzer.review.digest(data)` 计算去除顶层 review 后的规范化 SHA-256。核对所审版本后可用 `analyzer.review.decide(data, expected_hash, reviewer, "approved")` 记录决定，并用 `strategy_json` 保存。指纹只校验内容一致性，无法证明审核人身份。

内容变更后，清单将过期的通过记录标为未审核。明确拒绝或手动待审仍阻止发布。合成示例默认未审核。公开投影只附有效通过的日期，审核人和指纹留在输入中。

## 天赋输入

modules.trees 数组的一项如下。f2 必须在 facts 中存在。

```json
{"id":"a","kind":"atlas","mechanicId":null,"status":"provided","treeId":"main","version":"atlas-1","selections":[{"nodeId":"10745","rank":1,"factId":"f2"}],"factIds":["f2"]}
```

- 主树用 atlas。子树用 mechanic，treeId 可选 purple、blue、grey、red、green、triangle。大师天赋用 rune，可选 doryani、hilda、jado。后两类的 mechanicId 与 treeId 相同，并在顶层 mechanics 中声明。
- 主树和子树使用 `registry/1.0/atlas.json` 中的数字字符串，须从起点连通，起点本身不填。图例缺少译名时显示节点编号和待核实提示。亮框标出重要节点，圆内数字的含义见下文的 `choice` 规则。
- 大师天赋使用包中列出的标识，例如 `DoryaniKeystone1`。`selections` 只列已选项，每项 `rank` 为 1。面板显示全部格位的本地化名称，只有已选格亮框。无法确认名称时显示「待核实」或「待核實」。
- 同一棵树的多套方案分项填写，id 唯一，各填简繁对象 activity 和 condition 说明活动与条件。
- 适用但缺资料用 not_provided，明确不适用用 not_applicable。两者 treeId 和 version 填 null，selections 填 []。刷图策略省略主树或未提供主树点法时，地图天赋标题下只显示一行「作者未展示地图天赋，点法未知」，省略重复的小标题和图例。无天赋玩法无需声明天赋，显式不适用时不占版面。
- 1.0 大师天赋通过 rune 填写，旧大师选择模块设 not_applicable。已登记的裂隙石板可用 tablets.status=provided 和 tabletIds=["BreachAugment"]。未核实的碑牌用 tablets.factIds 描述已知事实，暂不填 tabletIds。

默认输出 standard-full 简繁两张 PNG、strategy.public.json 和 manifest.json。清单记录各输出的 SHA-256、加载的通货图标哈希和源码提交号（安装包无 Git 信息时为 null）。两张图和两个 JSON 一起交付。内部证据和来源 URL 不进入公开字段，展示文字仍需自行脱敏。

## 局部记录

当服别未经确认时可将 1.0 包的 realm 设为 unconfirmed。只标记部分语言为项目译文时，在顶层指定 projectTranslationLocales 数组，例如 ["zh-CN"]。

视频作者填入 `attribution.author`。图头将简繁 `sourceLabel` 或哔哩哔哩视频链接中的 BV 号显示为 `作者名 · BV1234567890`，不显示完整链接和查询参数。视频缺少作者名或仅填平台名（如 Bilibili）时，`validate` 会警告，仍可出图。作者未知时可用 `attribution.sourceLabel` 提供简繁来源文字。

- 主树仅能核对零散选项时，设置 partial=true，selections 只填实际观察到的选项，factIds 列出相关事实。图中不推断路径或总点数，暗色不代表一定未点。仅讲解的节点写入事实，注明是否点亮待核实，不放入 selections。
- 大师天赋名称与亮格分别可辨、对应关系未核实时，使用 observedSlots 数组，按从左至右、从上至下从 1 编号。亮格数须与 selections 数一致。已掌握对应关系时，另填 slotNodeIds，与 observedSlots 逐项对应，包含所有已选节点各一次。此时亮格显示天赋名。
- 大师面板为四行三列。用 `inactiveSlots` 指定已核实的未点格。显式记录优先，其余未点格按本版注册表补名。

## 详细图的排版字段

- 版本和赛季同栏。已知小版本填顶层 patchLabel（如 1.0.0c），leagueLabel 填简繁名称。待核实状态只保存在内部证据中，黄框只放报价时间和免责说明；服别供后台匹配使用。角色、分流、过滤器等只作内部证据，不放入展示事实。
- 主树、赛季节点、大师面板纵排，空赛季跳过。省略不适用的章节时自动连续编号。selection 可填 choice（1–99 的选项号），填 important=false 会隐藏右侧详情但保留图上数字。合成示例给每个重要节点单独指定 factId，引用所选项的效果。整图通用说明不要写入某个节点的事实。同树有选项号时，没有多选的已点节点以实心圆表示，仅已点多选节点的缺失选项以问号表示。整棵树没有选项号时沿用位置编号。不要把位置编号当成选项依据。
- facts 可用简繁 label 提供行名。攻坚和策略要点按事实 ID 合并。收益类事实放入 highlights 并填 income=true，需要数字卡时同时填 amount 和 currency（divine、chaos 或 exalted）。带图标的报价旁会自动补通货全称。数字区间由模板防断行，输入请使用普通空格。原文确认和作者补充不显示徽章。数字卡展示原始金额，不进行汇率换算。
- `render --icon-dir ./my-icons` 从使用者自备目录按上述英文名加载透明 WebP 或 PNG，缺少时显示文字。长图随内容增加高度，超出安全上限时报错，不缩放正文。

### v2 卡片

章节由 templates/badges.html 按类型选择实心 SVG，所有大师共用中性群像，未知类型使用菱形。章节使用 38 px 粗体无衬线，区块使用 30 px 常规体且不配图标，石板序号为亮金圆底上的 24 px 深色粗体数字。标题暖白、正文暖灰、辅助信息暗金，亮金仅用于必选项、重要节点、关键数字和警示。天赋详情中有说明文字的 not_provided 条目独立成框。石板 observed 省略剩余次数。同一掉落的价格与风险写在一条事实里。

以 fixtures/atlas.json 为完整样例。guide 可省略，文字都用 zh-CN 和 zh-TW 对象。

- summary 是一句话总结，chips 是难度、投入等标签数组，disclosure 汇总一次性说明。使用可公开的文字，避免放入内部证据。
- modules.tablets 设 provided，guide.tablets 每张填写 name、quantity、usage（used 实用或 suggested 推荐）。可填 rarity、required、recommended、optional、alternative、avoid、unused、observed。unused 只写明确无用的实带词缀，observed 记录实物内容。其余说明放 tablets.factIds。必选词缀缺失时保留该行并标为「未提供」。其他可选行没有内容或仅填「未提供」「未知」时省略。引路石只有一栏有内容时，该栏占满卡片宽度。含实际说明或金额的行仍保留。
- maps.factIds 引用的事实填 group 为 base 或 filter，分别进入基础属性、词缀筛选。后者的 label 与石板使用相同的必选、推荐、可选、替代、避开、实带未用和示范实物分类。无分组的事实排在双栏后。
- 收益事实的 group 可选 claim、stat、loot、jackpot，分别表示作者声称、统计格、战利品、惊喜掉落。分清报价、单次战利品与每小时收益，没有计时不得把每小时收益写成实测值。合成示例用 guide.hourly.scenario 指定每图分钟数、件数和价格区间，估算结果居中显示，分隔线下左对齐写明假设、范围和依据。每条说明写成完整句子。难度和投入在顶部只显示名称和值。

制图署名为「墨客 Mok3」，原攻略作者另列在图头。页尾固定写「AI 整理 · 人工审核」或「AI 整理 · 人工審核」，日期沿用生成日期。修改内容无需重新审核即可保留署名。实际审核状态见 `manifest.json` 的 `reviewStatus`。
