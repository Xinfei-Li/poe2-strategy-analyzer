# 版本升级手册

格式 1 保留原契约，1.0.0 自动迁移，1.1.0 可直接使用。可选的 [概览与卡片](JSON-and-outputs.md#格式-1-部件)不依赖新增数据包。旧版 `summary` 和事实照常显示。天赋面板已校正贾多第 4、5 格及希尔达第 7、9 格。使用 `observedSlots` 的旧文件请对照游戏面板，保留已确认的格位。

繁中示例采用台服公告的「[階級 15 換界石](https://pathofexile.tw/forum/view-thread/284211/filter-account-type/staff)」和「[總督碑牌](https://pathofexile.tw/forum/view-thread/284836/filter-account-type/staff)」。天赋「[領主界域](https://poe2db.tw/tw/Overlords_Domain)」和「[領主影響](https://poe2db.tw/tw/Atlas_passive_skill)」参考繁中游戏资料库。物品名和天赋名分别核对。

1. 核对客户端版本、赛季、服别和点数界面。保留原包，新增 registry/游戏版本/包名.json，在 registry/index.json 增加唯一 game、相对 file、demoOnly 和服别译名。区分游戏 patch 与数据修订 registryVersion。只有确认规则一致的服别才共用数据。
2. 在包里填写 display、masters、masterLimit、tabletIds、mechanics 与 trees。每棵树单独记录 kind、mechanicId、budget、label 和 nodes。每个节点核对 id、maxRank、简繁 label。结构变动才调整 specs/strategy.schema.json、analyzer/contract.py 和 analyzer/public.py。模板入口为 templates/atlas.html，辞条在 locales/，英文暂缓。
3. 按主树上下区域共同节点拼接位置，逐一核对子树入口、面板行列和悬浮提示。截图分配不代表攻略。比对 [简中大师](https://poe2db.tw/cn/Atlas_Masters) 与 [繁中大师](https://poe2db.tw/tw/Atlas_Masters) 的图标标识及名称，检查再分发许可，仅记录必要事实。图标标识为本项目引用键。从[简中树](https://poe2db.tw/data/atlas-skill-tree/1.0/data_cn.json)及[繁中树](https://poe2db.tw/data/atlas-skill-tree/1.0/data_tw.json)按 skill 对齐。以 root.out 各起点为 start，按 connections 分连通分量并记录 edges，去掉免费起点和 AtlasUnique 特殊点后比对预算。用组中心、orbitRadii 和 orbitIndex 计算节点 x、y，免费起点坐标写入 origin，isKeystone 节点加 major=true。坐标中的角度从正上方顺时针起算。符文节点按三列四行的阅读顺序写入。简中树若返回英文名，查对应国服详情页，用 ID 和 PassiveSkillsHash 双重核对后登记中文名与 source。仍缺某语言时省略对应 label 键，图上保留 ID。勿把旧版演示树套入新包。
4. 用新包更新 fixtures/atlas.json 和 tests/test_atlas.py。将新增资源登记进 PUBLIC_FILES.json、MANIFEST.in 和 pyproject.toml 的包数据。保留 0.x 样本回归。
5. 运行以下命令，再从安装后的环境复跑。核对两张图的节点、未知状态、项目译文、长文本和水印，检查清单中的网络请求为零。

```powershell
python -m unittest discover -s tests -v
python -m analyzer validate fixtures/mapping.json
python -m analyzer render fixtures/atlas.json --out detailed
python -m pip wheel . --no-deps --wheel-dir dist
```

当前 1.0 包登记主树与六棵子树共 269 个可选节点及连线，面板名称按公开资料配对。赛季、碑牌清单、贾多面板点数及国服与台服规则一致性仍待核实。0.x 包仅保留旧合成演示。

### 大师面板格位与赛季名

大师面板按四行三列显示全部格位，只有已选格亮框。每格都显示当前语言的官方名称，名称或对应关系无法确认时显示「待核实」或「待核實」。

按画面记录时，从左到右、从上到下，自 1 起编号。用 `observedSlots` 记录已点位置，确认节点后再用 `slotNodeIds` 按同一顺序填入节点 ID。`inactiveSlots` 可补充已核实的未点格，键为位置字符串。已核实的记录优先，其余未点格按当前版本的注册表补名。未点格不计入预算，不能与已点格重复使用位置或节点。

leagueLabel 可仅填写有正式名称的语言。未填该语言时不回退另一语言。使用待核实赛季的数据包且没有本地化名称时，标签仅显示版本号。
