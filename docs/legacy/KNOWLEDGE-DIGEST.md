# 旧知识库摘要（KNOWLEDGE-DIGEST）

> 来源：旧工作区 Memory Hub `touhou-lostword-re`（27 条已采纳知识 + 17 条候选）。
> 原库已移到 `work/legacy-kb/`，不进 git（**用户指示：基线/原始资料本体不需要另外备份**）。
> 本文件只保留可复用结论；冲突与过期结论见 §0，动手前先读 §0。

## 0. 已被本仓库实测推翻或修正的结论

| 旧结论 | 现状 | 依据 |
| --- | --- | --- |
| 主表/资源包“必须等长、只能原地替换” | **不成立**。重打包主表 `2,013,619 → 2,013,396` B、剧情 bundle `412,969 → 417,189` B 均被 1.58.0 接受；等长只对 AXML/manifest 有意义 | v1.5 全量数据包已上线，700+ 包大小全部变化 |
| GL 主表里没有 `UnitMaster`，角色名只能运行时注入 | **补充**：GL 侧确实无 `UnitMaster` 文件；1.58.0 的角色相关数据在 `c04349322003664e4ed1d16a5ec17989`（1,849,472 → 2,021,040 B）。该表上游已更新，必须跟随官方字节 | 本仓库 2026-12-10 修复记录 |
| CDN 直连已判死（KNO-000012 末句） | **过期**。`d26fa2doss23za.cloudfront.net/assetbundle/android/20261102_131215/2UBPvrn5/<containerHash>` 裸 GET 仍返回 200；本轮补拉 273 个剧情包全部成功 | `work/mumu-diff/story-fetch-report.csv` |
| CN 主表可以直接拿来当“最新” | **不成立**。汉化包是某次官方数据快照的翻译，官方每轮小更新都会新增行；行数差最大的 `MissionMaster -463`、`BulletMaster -363`、`SpellcardMaster -205` | `cn-patch/baselines/1.58.0/snapshot.json` 对比 |
| 修复缓存 = 游戏更新 | **不等价**。修复只补 `__data`，不补官方新增行；官方更新会遍历内部 `files/cache` 差异并重新下载整包（59.4 MB / 311.2 MB） | 2026-12-10 排查记录 |
| 密钥不可公开 | **可公开**（决策 D1）：AES-128-CBC key `7f0605410d1f7935202a1b543f0c2344`、iv `272f3e472e44254a1d31000a32252f20`，派生常量 `MasterMsgPack` + 80 字符盐，无 HMAC/CRC | `work/mumu-diff/test_intl_decrypt.py` 对 215 张表解密成功 |

# TLW 汉化项目知识摘要

覆盖 `touhou-lostword-re/knowledge` 全部 27 个条目：decision 2 / constraint 1 / knowledge 14 / api-catalog 2 / process 3 / open-questions 1 / runtime-base 2 / playbooks 1 / assets 1。下列路径均相对工作区根目录。

## 决策（decision）

### DEC-000001 汉化主线：运行时 Localize 注入（方案 A）
- 结论：文本层运行时注入 + key 对齐词典；数据层改写（方案 B）只作覆盖率补全与可选增强；改 bundle/预制体（方案 C）不选，完整性风险最高。
- 注入点优先级：`Applet.LanguageSystem.Localize(key[,args])` → `LocalizeText.fixedText` / `ChangeLocalize` → `CommonStringMaster.FindByKey`（仅 Global）。
- 硬规则：占位符保序（`{0}`/`%s`/`\n`/`<color=…>`）、中文宽≈英文 0.5–0.6、缺词回落原文、富文本标签内不替换、同一输入幂等。
- 边界：禁止硬编码 IL2CPP 偏移（跨版本漂移），用 `index/{cn,global}_symbols.txt` 的 `Type::Method` 运行期解析、失败降级到 UI 层；加固库（libNetHTProtect/libnetmobsec/libsecsdk/libandfix）可能检测注入，先做「只读日志版」再开替换。

### DEC-000002 国服未翻译字段不处理，只替换 18.3 万中文格
- 决策（2026-11-11）：国服仍是日文/空/英文的字段不汉化，国际服保持原文——官方都不改的字段通常不展示或是内部字段。
- 数字：GL 文本格 486,584；在范围 230,214（47.3%）；需替换 182,985（37.6%）；已相同 47,229（9.7%）；保持原文 256,370（52.7%，其中 217,070 是国服日文、39,300 空/英文/仅 GL 行）。
- 执行清单 = `analysis/compare/replace-plan.csv` 的 182,985 格，不再有「必须翻译」backlog；`analysis/compare/gaps.csv` 只作证据不作 TODO。剧情正文另算：193,870 行 / 95.6% 中文，GL 资源 89.9% 有 CN 对应，按同策略可替换约 90%。
- 风险：被跳过的日文列若实际渲染会残留英文，最可疑 `BulletMaster.name` 35,863、`BulletMaster.description` 44,302、`SkillEffectMaster.name` 32,051、`SpellcardMaster.specification` 13,245、`PersonRelationMaster.c3` 3,977；建议先用只读 hook 确认是否渲染。

## 约束（constraint）

### CON-000001 范围约束：不读旧插件代码
- 本工作区是记忆中枢核心 `tlw` 的子工作区 `tlw-hanhua`（hub 根在另一目录；原 `config.yaml` 备份为 `config.yaml.bak-20261111`）。
- 硬约束：用户明确要求不读既有汉化插件源码（避免受影响），新结论只能从 APK 与运行时证据独立推导；hub 根下除 `knowledge/ pending/ records/ history/ reports/` 与 `README.md` 外不要浏览。
- 采集基线：LDPlayer 14 自带 adb，Android 14/SDK34，`emulator-5554`（Global 常驻）与 `emulator-5556`，`adb root` 可用。
- 边界：换目录或重建 hub 必须同步更新 `workspaces` 条目，否则会话落回 global 作用域（表现为 `SCOPE_FORBIDDEN`）。

## 知识（knowledge）

### KNO-000001 本地化子系统：Localize + LocalizeText，运行期只有 JA/EN
- 文本出口在托管层：`Applet.LanguageSystem` 有 4 个 `Localize` 重载（param 1/2/3/2）+ `This`/`LoadDictionary`/`LoadResource`；UI 侧 `LocalizeText`（`ChangeLocalize`、`UpdateLocalizeFixText`、`SetOriData(5)`、`get/set_fixedText`、`CheckChange`、`OnPopulateMesh`）。
- 运行期只有 JA/EN 两语言（`ConvertCommonStringTable` 只有日/英两条路径）；`CommonString` JSON 结构为 `{"keys":[…],"valueList":[{japanese,english}]}`。
- CN 的中文是整包替换：`CommonStringMaster` CSV 列 `text_key,japanese_value,english_value,chinese_value,french_value`，1,519 行中 `japanese_value` 非空 1,517（内容是中文）、`english_value` 553、`chinese_value`/`french_value` 全空 ⇒ 汉化是把 EN/JA 中文化，不是切语言。
- token 跨端不同但符号同名：CN `Applet.LanguageSystem::Localize` = 34719–34722，Global = 30767–30770，禁用硬编码 token。语料导出 `translation/common-string.zh.json`（1,517 条 key→中文）。

### KNO-000002 文本载体：masterdata CSV/JSON，不在 AssetBundle
- 抽样 40 个 CN bundle 只有 Texture2D/Sprite/AudioClip/UI 预制体，无 TextAsset 文本表 ⇒ 文本来自 masterdata。
- CN `assets/bin/Data/data.unity3d`（128,857,283 B，UnityFS 2021.3.45f2）内置 119 个 TextAsset：27 张 master CSV（`BulletMaster` 10,897 行、`SkillEffectMaster` 2,818、`CommonStringMaster` 1,519、`SkillMaster` 1,121）、`CommonString`（479 key 的 JSON）、剧情脚本（`@message` 指令）、Spine `.skel/.atlas`、xLua `util.lua`。
- Global 无 `data.unity3d`：`assets/bin/Data/*` 是 4,447 个散装对象（最大 127,612,904 B 只含 78 个 Texture2D）；masterdata 下载到设备 `/data/data/<pkg>/files/cache/<32hex>`（1,236 个，头 `EAST`/`EASTP`/`EASTAN`）。
- 文件名 32 hex = 逻辑资产 ID（非内容 hash）：同 ID 在两端大小不同，但 `0153275c…`(96 B) 逐字节相同 ⇒ 可按 ID 跨端对齐。Bundle 缓存 `/sdcard/Android/data/<pkg>/files/UnityCache/Shared/<hash>/<hash>/{__info,__data}`（Global 4,189 目录 / CN 5,957），`files/lw_installed.txt` 是已装 bundle hash 清单。
- 边界：CN 内置快照是 bootstrap 子集（`UnitMaster` 8 行、`EpisodeMaster` 7 行、`EnemyMaster` 3 行），线上内容必须靠解密下载文件或运行时抓取。

### KNO-000003 双客户端基线
- CN `com.gg.lostword.bilibili` v6.6.0(92)，单包 base.apk ≈1.82 GB（4,359 entry），arm64-v8a，UnityFS `2021.3.45f2`，`libil2cpp.so` 74,590,384 B。
- Global `jp.goodsmile.touhoulostwordglobal_android` v1.58.0(7016)，base 106,395,872 B + `split_config.arm64_v8a.apk` 33,465,561 B，Unity `6000.0.58f2`。
- 两端 `global-metadata.dat` 均为 v31：CN 66 images / 15,715 types / 90,106 methods / 83,206 fields / 14,358 string literals；Global 17,404 types / 112,590 methods。
- 结构步长可自校验：TypeDefinition=88 B、MethodDefinition=36 B（15,715 与 17,404 个类型名全部合法，方法全部拿到 owner）；计数是 metadata 声明量≠运行期加载量。APK 版本随官方更新，索引须重跑、不可复用数字。

### KNO-000004 表名映射与双端对齐：105,104 条 EN→ZH，0 冲突
- 表名不用猜：`assets/master/manifest.json` 是明文 JSON（154 KB），`AssetInfos[]` 每条给出 `Name`（磁盘文件名 hash）→ `AssetPaths[0]`（`Assets/East/Master/<Table>.bytes`）→ `Hash`/`Size`，221 条全部对得上。
- 双端按 (表名, 行 ID, 列序号) 对齐：203 张共有表里 189 张列数完全相同，14 张不同需按列名映射。
- 产出：202,424 条文本对 → 去重 105,104 条 EN→ZH，0 冲突；88.8% 是句子级长文本（en 中位长 28、p90 195），富文本标签与换行都保留。
- UI key 1,714 个（1,412 中英齐备、171 仅英文=GL 新增、105 仅中文）；CN 翻译不完整（`BulletMaster` 名称已中文化、描述仍日文），判别中文必须排除含假名的串。
- 注意：GL 的 `CommonStringMaster`（1,579 行）中文列为空，UI 中文只能来自 CN 侧。

### KNO-000005 R1 剧情抽取：顺序在 m_odrlist，测试机是 emulator-5556
- 剧情顺序只在 `ComicScript.m_odrlist`，不是 `env.objects` 顺序也不是 container 顺序；按对象顺序对齐会得到「行数相等但语义全错」的假配对。
- `UnityCache/*/__info` 里没有 URL（只有 `-1`/时间戳/`1`/`__data`），不能用 grep 判断缓存，必须用目录名（=bundle hash）与 `analysis/story/story-parity.csv` 的 `gl_bundle` 求交集。
- GL bundle 是明文 UnityFS，UnityPy 直读：`0b380218af7ad16bf80d400dffe2f7fb`=Main0、412 KB；GL `assets/east/comics/uen/main0/section1/episode1.asset` 与 CN `uo` 同资源，`m_odrlist` 各 141 行逐条对应（Alice→爱丽丝、Marisa→魔理沙、`Comic/BG/...` 原样）。
- 坑：GL 文本含 `\x1b` 控制码（`\x1bf10`、`\x1bh`）与 `\r\n`，CN 侧是 `\n`，翻译须原样保留；一个 bundle 可含 13 个 episode，必须按 `asset_key` 分别抽（用 `asset0` 兜底会错位）。
- 设备：测试机是 LDPlayer 实例 `tlw` = `emulator-5556`（`leidian1.config` 的 `playerName`），`emulator-5554` 是主号正在打关不能用；tlw 上 3,924 个缓存条目里 273 个 `gl_bundle` 只命中 1 个。

### KNO-000006 EN→ZH 词典：95,250 唯一 EN，3,793 个多译
- `analysis/compare/replace-plan.csv` 182,985 行按英文去重 → 95,250 个唯一 EN；3,793 个 EN 有多译（2–84 种中文），其余 91,457 单译。
- 产物 `analysis/compare/dict-en-zh.csv`：每个 EN 取最高频中文作 `zh`，带 `variants`/`rows`/`chosen_rows`/`tables`；19.5 MB / 95,250 行。
- 坑：不能把 `replace-plan.csv` 直接当唯一 EN 映射；多译典型冲突是「角色名/技能名」vs「同名词的普通文本」，以及不同表对同一英文的不同译法。
- 用法：运行时优先按 key（表:行:列）或 `Localize` 调用上下文注入，纯字符串词典只作 fallback；多译条目须按表/上下文校正。

### KNO-000007 R2 名称区：真实待译 4.4 万格，角色名不在 masterdata
- 产出 `translation/region/R2/`：entries 75,442 / need 59,742 / exceptions 50,888 / conflicts 1,607；名称列可替换 51.4%（75,442 / 146,717），已相同 7.9%、需翻译 34.7%、仅 GL 新行 6.0%。
- 相对主词典新增英文键 = 0（87.3% 与主词典完全一致、12.7% 同英文不同中文）；真正缺词 44,085 格（high 2,915 / mid 4,095 / low 37,075，low 全部是 `BulletMaster.name`）。
- 坑 1：列名≠语义——`CostumeMaster.name` 是序号（1/2/3…），真实服装名在 `description`，长描述在 `album_visible`；按表头名切会得到 0% 可用的废词典。
- 坑 2：角色名英文载体不在 masterdata——`PersonMaster` 两端只有日文名（`c1`=博麗霊夢，490 行），CN `UnitMaster` 只有 8 行教学单位，GL 无 `UnitMaster`；要覆盖「角色名 100%」须先定位运行时来源（`Localize` key / bundle 内表）。
- 复算：两次构建 entries.jsonl sha256 一致 = `6C468E82FA8BE932B6BA41B237F334C01EA429F135C8EC8819DD669B9D14F2A1`；`SkillEffectMaster.name` 两端都是日文内部名（`博麗霊夢-スペカA1`），标 `internal` 不进待译。

### KNO-000008 术语裁定：Lost Word = 失落之言 / 失言异变
- 双写法合规：单独作专名（现象/东西本体）= 失落之言；事件名 `Lost Word Incident` = 失言异变（短写）。
- 依据是国服原文本身混用：失落之言异变 215 处、失言异变 77 处、单独失落之言 13 处。
- 禁止写法只有两种：保留英文 `Lost Word`、以及「失落之语/失落言语」（早期误译，R1 已清零）；153,140 条 `cn_inherit` 是国服原文，不强行统一。
- 落地：`translation/region/R1/glossary-extra.csv` 记两条；R1 的 21,180 条 MT 行现状为失落之言 42、失言异变 10、英文/失落之语 0。属风格判断，后续按「短写优先」局部改即可，不必回改全表。

### KNO-000009 b077 实测：en 字段常是日文原文，另有表外昵称与乱码行
- `artifacts/work/mt/bNNN.jsonl` 的 `en` 字段不保证英文：b077 中 Event2/Episode8-9（第 1–88 行）整段是日文原文，Event1/Event0/Tower 段才是英文；两类都要译成简体中文，zh 不得残留假名。
- 表外昵称口径：`Moko-moko`→妹红红、`Tei-tei`→帝帝、`Guya`→辉夜、`Udon`→铃仙；全名姓在前：Reimu Hakurei→博丽灵梦、Marisa Kirisame→雾雨魔理沙、Sakuya Izayoi→十六夜咲夜、Youmu Konpaku→魂魄妖梦、Reisen Udongein Inaba→铃仙·优昙华院·因幡、Sanae Kochiya→东风谷早苗。
- 地名与称谓：Eientei→永远亭（国服通行）；`young mistress`（咲夜称芙兰）→二小姐、`milady`（称蕾米莉亚）→大小姐。
- 不可译行：`Tower/ScarletDevilTower/Floor410.asset#181` = `SUIMOCHINIMIISHI SESUCHINNISU NIMI<LF>KIIMITORANONNRA`（拉丁乱码/暗号），b077 原样保留拉丁字符、仅保留 `<LF>` 数量；`python tools/check_mt_batch.py b077` → ok:true, 300 行。

### KNO-000010 Event74/b045 新造译名（表外术语）
- Mompionship→妈妈大赛（mom+championship 造词，「大赛」比「锦标赛」更像活动名）；Gouyoku Alliance→强欲同盟（东方 17 原作 強欲同盟，Yuuma 尤魔所属）。
- Yamanba→山姥（妖怪名非人名，保留汉字不作音译）；Hell of Blood Pools→血池地狱（与 Former Hell→旧地狱 同体系）；Underworld→地狱（Netherworld 才走白玉楼）；Youkai Mountain→妖怪之山。
- `PF` 保留英文（Episode18#63「Ready, PF?」），指谁/什么缩写未确证，禁止自创音译；以上建议补入 R1 术语表，避免其它批次再译成别的写法。

### KNO-000011 Global AssetBundle CDN 直连配方
- `https://d26fa2doss23za.cloudfront.net/assetbundle/android/<资源版本>/<资源key>/<bundle_hash>`；`<资源版本>`=`20261102_131215`、`<资源key>`=`2UBPvrn5`（1.57 期间取得，1.58.0 资源上仍有效）；无 query string、无签名，裸 GET 返回 200。
- 逐字节验证：`0b380218af7ad16bf80d400dffe2f7fb`（412,969 B，sha256 `3923AFEC636630D87BDD2ED6C062D78B807430847A6F83FC6A3EEC2CE2AF0906`）与设备缓存中客户端自下载的包完全一致。
- 批量：`tools/fetch_gl_assetbundles.py` 按 `analysis/story/story-parity.csv` 的 273 个 `gl_bundle` 拉取 → 271 成功 / 2×403 / 95.6 MB，全部以 `UnityFS` 开头；2 个 403（`66e1074d…` Event78、`a35c0bcf…` St0040_v3）都是 `gl_only` 的新资源版本，版本滚动后重跑。
- 已排除的三条路：APK/metadata 里找版本/key（服务端下发、只在内存）；扫 `/proc/<pid>/mem`（无 `assetbundle/android`、无 `Key-Pair-Id`/`Expires=`，且 `/system/bin/dd` 是坏的须用 `toybox dd`、`grep` 吃二进制会段错误、还把 GL 进程搞成 SIGKILL）；客户端「一括下载」（误触代价真实，本轮掉过一次免费抽）。
- 注意：KNO-000012 文末称「CDN 直连已判死（签名编译期静态烧死、APK 无私钥，离线造不出 URL）」，与本条 271/273 实测（含 sha256 逐字节比对）直接冲突；以实测为准，该判死说法应视为过期结论。

### KNO-000012 剧情 CN/GL 配对键必须是 ordinal，不是 m_odrlist 序号
- 行级配对的唯一可靠键是 asset 内文本行的 ordinal（0,1,2…），不是 `m_odrlist` 元素序号 `seq`，更不是 `env.objects` 顺序。
- 两服空元素数量不同导致 seq 整体漂移（`Main0/Section1/Episode2` +2、`Main0/Section4/Episode3` +47）；按 seq 配对会在漂移点后全行错位，而「行数相等」检查照样通过 ⇒ 假配对。
- 按 ordinal：Main0 全部 13 个 asset、1,081 行 100% 命中，人名全对（Alice→爱丽丝、Kaguya→辉夜、Eirin→永琳、???→？？？）。
- 路径归一化两步缺一不可：先剥 `^assets/east/comics/`，再把 `(^|/)uo(?:en)?/` 段去掉并转小写，否则与 `asset_key`（如 `Another/St0000.../Episode1.asset`）0 命中。
- 产物：`analysis/story/cn-story-text-v2.jsonl`（CN 263/263 包、2,923 asset、261,538 行，其中 247,474 文本行、216,930 含 CJK、2,063 含假名）、`analysis/story/story-pairs-v2.csv`、`translation/region/R1/glossary-names.csv`（17 条已验证国服译名）。
- 坑：长度比守卫 0.15–1.30 会误报（国服会压缩冗词），12/13 个 asset 各有 1–5 处 `ratio_fail`，属正常改写须人读判定。
- 注意：本条末句「CDN 直连已判死」与 KNO-000011 的 271/273 实测冲突，是旧结论未清理；另「GL 侧仍只拿到 1/273 个 bundle」也已被 CDN 批量拉取取代。

### KNO-000013 Event75/76 人名补名
- Larva→拉尔瓦（「Miss Larva」→「拉尔瓦小姐」，多处稳定）、Momoyo→百百世（Momoyo Himemushi→姬虫百百世）、Hisami→日狭美（Hisami Yomotsu→豫母都日狭美）。
- Hime→姬（「Banki and Hime」→「蛮奇和姬」）、Banki→蛮奇（Sekibanki 昵称，同句确证）、Star Beast→星兽、dousojin→道祖神（已在 glossary-extra）。
- `Chimi` 保留英文（既有 MT 行统一作「Chimi小姐」，国服无对应译名）；`Sanzu Port City`→三途川港城、`Tour of the Afterlife`→死后世界巡游 属本批自定，待主会话裁定。
- 待裁定：「Miss Yukari」本批作「紫小姐」，若国服统一用「紫大人」需在 glossary 增列规则；b036 校验 `tools/check_mt_batch.py b036` 通过（ok=true）。

### KNO-000014 补名第三来源：glossary-names.csv 与 exceptions.csv
- 两张 glossary 覆盖不到的人名可从 `translation/region/R1/glossary-names.csv`（story-pair 反推，含 `Prismriver Sisters,普莉兹姆利巴三姐妹`）与 `translation/dict/pack-*/exceptions.csv`（国服原文/译文对照，含 `Lyrica Prismriver→莉莉卡·普莉兹姆利巴`、`Raiko Horikawa→堀川雷鼓`、`Shiki Eiki, Yamaxanadu→四季映姬·夜摩仙那度`）取既有权威译法。
- b053 实跑：Prismriver→普莉兹姆利巴、Horikawa→堀川、Yamaxanadu→夜摩仙那度、`Choujuu Gigaku feat. KissME`→鸟兽伎乐 feat.KissME；`LaBoSta / Ane-Mone / BOUZU / E'MOTE / Sickhack` 全部表中无中文，保留英文。校验 `python tools/check_mt_batch.py b053` 通过（300 行、占位符一致）。
- 坑：`glossary.csv` 里 `BOUZU,HESHANG`、`にとり,通臂拳` 一类条目明显是脏数据/占位，遇到不要沿用，宁可保留原文。

## API 契约（api-catalog）

### API-000001 本地化 hook 点与调用语义
- 主钩子 `Applet.LanguageSystem::Localize` 共 4 个重载（param 1/2/3/2），CN token 34719–34722、GL 30767–30770；第 1 参多为 key 或原文。
- 辅助符号：`This`(0) 取单例后再调（避免静态钩子歧义）；`LoadDictionary`/`LoadResource`(0) 词典加载处可注入；`LocalizeText::get_fixedText`/`set_fixedText`(0)、`ChangeLocalize`(0)、`SetOriData`(5)；`CommonStringMaster::FindByKey`(1，仅 Global)、`CreatePopupMessage`(1–2)、`CommonStringUtility::GetCommonString`(1)。
- 替换语义：命中返回中文、未命中返回原值、保留占位符与富文本标签、对同一输入幂等。
- 边界：参数语义是从符号名 + param_count 推得，尚未在运行期验证（M2 只读钩子须确认第 1 参到底是 key 还是已本地化文本）；token 随版本变化，升级后必须重跑 `parse_metadata.py`。

### API-000002 R3 绘卷卡国服术语对照（可复用于后续 bNNN）
- 来源：`translation/region/R3/entries.jsonl` 中 `confidence=cn_inherit` 的 PictureMaster 条目（en+zh 成对=国服原文），优先于 MT 自创译法。
- 已核实：New Lunar Capital Expo→新·月都万象展（新月万/LCX）、Villain Castle→反派城、Primate Spirit Garden→灵长园、Divine Spirit Mausoleum→神灵庙、Star Beasts→星兽、Ability Cards→能力卡、Sanctuary→圣域（Yamanba Sanctuary→圣地山姥之地）。
- 词表：yamawaro→山童、maneki-neko→招财猫、amanojaku→天邪鬼、dousojin→道祖神、haniwa→埴轮、magatama→勾玉、jidiao oil→吉吊油、Keiga Family→劲牙组、Kiketsu Family→鬼杰组、Hakurei Shrine Fall Reitaisai→博丽神社秋季例大祭（例大祭）、Hisami Yomotsu→豫母都日狭美。
- 冲突按项目 glossary：Yukkuri 国服作「馒馒来」→用「油库里」；Sanzu River 国服「三途河」→用「三途川」；Saki Kurokoma 国服作「骊驹早鬼」但 MT 批次按 R1 glossary 走「早鬼」。
- 表外人名 Mizuchi Miyadeguchi / Nareko Michigami / Ubame Chirizuka / Chimi Houjuu 保留英文，与既有批次一致，禁止自创音译。

## 流程（process）

### PRC-000001 索引流水线：tools 五步
- 产物全部由脚本生成，不手改 `index/*.csv`；顺序：`parse_metadata.py`(CN) → `parse_metadata.py`(Global) → `index_strings.py` → `build_index.py` → `build_misc_index.py`、`build_endpoints.py`。
- 当前规模：`translation/common-string.zh.json` 1,517 key、`translation/master-text.zh.csv` 27,687 行、`translation/scenario-messages.zh.csv` 91 条；符号 CN 90,106 / GL 112,590 条。
- 边界：语料来自 CN 内置 bootstrap 快照，线上新内容不在其中，覆盖率必须用运行时抓 key 统计，不能拿行数当覆盖率；metadata v31 字段偏移（TypeDefinition `fieldStart@32`/`methodStart@36`/`method_count@64`/`field_count@68`）是本轮实测反推，换版本须重新校验整除关系。

### PRC-000002 协作方式：分阶段派发 + prompts/ + 回收模板
- 主会话只做拆解、写提示词、回收结果、更新索引与记忆，执行在用户新开的会话里完成；新会话必须以本工作区为 cwd，否则预检命不中 `project:tlw-hanhua` 的记忆。
- 路线图与回收模板在 `prompts/PLAN.md`（六阶段表：内容/依赖/成本/产出/验收）；每阶段一个 `prompts/S<n>-*.md`，内容自包含（环境/步骤/判定标准/交付物/纪律/时间盒）；回收四段：结论/证据/失败/对总方案的修正。
- 排序原则「先消除最大不确定性」：S1 注入通道（决定方案 A 形态）→ S3 覆盖率抓取；纯离线的 S2 词典工程、S4 字体可随时插队。
- 边界：提示词只覆盖可独立验证的环节，跨环节取舍（如是否上方案 B）由主会话决定；每阶段设时间盒并在报告写「未验证」，不接受「看起来可以」。

### PRC-000003 MT 批次查表顺序：三表（BRIEF 只提两张）
- 顺序：`translation/region/R1/glossary.csv`（term,zh 高频角色名）→ `glossary-extra.csv`（姓氏+统一术语+地名）→ `glossary-names.csv`（term,zh,出现次数,样例路径，约 600+ 条专名/组合名）。
- 例：`Prismriver Ensemble` 前两表均无，第三表有 `Prismriver Sisters,普莉兹姆利巴三姐妹,27,Event28/Episode14.asset`，据此定「普莉兹姆利巴乐团」，不必保留英文。
- 坑：`tools/check_mt_batch.py` 只查行数/i 集合/占位符计数/空译/假名，不查 `<ESC>` 后字母与标点，须按 `<ESC>[a-z]?\d*` 逐行自行复核；三表全无者（`LaBoSta`、`Ane-Mone feat. E`）保留英文。

## 未决问题（open-questions）

### OQ-000001 未决问题（2026-11-11 收敛后）
- 已关闭：Q1 密钥/算法（AES-128-CBC 已解）；Q2 Global 是否已有中文列（`CommonStringMaster` 中文列为空，GL 1,579 行只有英文，中文必须由 CN 侧提供）；Q3 是否有 HMAC/sha256/CRC（未发现，重加密只需保持字节长度、行 ID 集合、非字符串单元格类型）；Q7 快照完整度（已直接解 CN 219 张表 / 658,211 行，不再依赖快照）。
- 仍开放 Q4 注入形态：LDPlayer（x86_64+ARM 翻译）能否跑 arm64 frida-server，否则改 LSPosed / 静态注入——决定方案 A 的工程形态。
- 仍开放 Q5 TMP 字体：`Font`/TMP_FontAsset 是否含简体字形，缺字要走 `LocalizeFontData` 换 fallback；Q6 热更通道 `https://thcdn.gggamedownload.com/text/cshotfix260709.txt` 能否作补丁载体（合规高风险，不建议）；Q8 14 张列数不一致的表（`index/master-parity.csv` 的 `diff` 行）需单独列映射后才能进词典。
- 边界：Q4/Q5 未验证前，方案 A 的「可交付形态」仍是假设，不要对外承诺具体注入方式。

## 运行时基线（runtime-base）

### RUN-000001 项目地图：入口文档、关键路径、环境基线
- 入口顺序：`README.md`（现状/红线/目录/重建命令/下一步）→ `REPORT.md`（第 0 节摘要、第 6 节本地化子系统、第 8 节汉化方案、第 10 节未决问题）→ `index/README.md`（每个索引文件的语义与生成器）。
- 关键路径：`artifacts/apk/{cn,global}/`（含 arm64 split）、`artifacts/extract/{cn,global}-global-metadata.dat`、`artifacts/extract/cn-masterdump/`（119 个 TextAsset）、`artifacts/data/{global,cn}-cache/`、`index/`、`translation/`、`tools/*.py`。
- 环境基线：LDPlayer 14 自带 adb，`emulator-5554`/`emulator-5556`，Android 14/SDK34/x86_64+ARM 翻译，`adb root` 可用；Python 用 DSH 自带运行时。
- 边界：本条只做导航不复制结论；旧汉化插件源码禁读，hub 根下除 `knowledge/ pending/ records/ history/ reports/` 与 `README.md` 外不浏览。

### RUN-000002 masterdata 解密规范（已实测）
- AES-128-CBC + PKCS#7 + 整文件，无头无魔数；明文是 MessagePack map（`row_id → [cells]`，首列=id，其余列与 CSV 表头同序），无压缩、无 HMAC/CRC。
- 固定参数：key `7f0605410d1f7935202a1b543f0c2344`、iv `272f3e472e44254a1d31000a32252f20`；派生用 `SEED="MasterMsgPack"` 与 80 字符 `SALT="jR3GTK6vR6gPz2MNA7hPiGEYbG6vBsMAS5jaretmHu4PS78zz3YcijFBM9yJha5HL7wn3DFYd4XaFNLB"`，`state=len(SEED)`，两轮独立 16 轮：`key[i]=SALT[state%80]^SEED[i%13]; state+=SEED[i%13]`，IV 循环的 `i` 必须重新从 0 开始（写成一次 32 轮会得到错 IV）。
- 范围：`assets/master/*` 与 `files/cache` 下非 EAST 文件；CN 6.6.0 与 GL 1.58.0 同一套，零失败（CN 223 个解出 219 表 / 658,211 行 + manifest，GL 218 个解出 212 表 / 704,163 行）。不适用 `EAST*` 容器（资源图，另一套未破解）与 `assets/assetbundle/*`（明文 UnityFS）。
- 自验：`python tools/decrypt_master.py --verify` 派生值逐字节一致；96 B 探针→83 B（前 24 B `86019701d10259d103e80a00000002`）、16 B 探针→`80`（空 map）。重加密必须等长原地替换（PKCS#7），行 ID 集合与非字符串单元格类型/值都不能变。

## 操作手册（playbooks）

### PLAY-000001 密钥验证协议：先探针后批量
- 拿到他人声称的密钥先验证后批量，判定只看明文特征，不看「解密是否报错」。
- 三段式：96 B 探针（`artifacts/extract/cn-master-96b.bin` = `assets/master/0153275c…`，CN/GL 逐字节相同）+ 16 B 探针（`12c9f7d9…`）→ 2.8 MB 中型样本 `cn-master-2.8m.bin`（必须它也解成文本，96 B 偶然命中概率不可忽略）→ Global `EAST` 样本（需先去头/解压再解）。
- 工具 `tools/try_decrypt.py`（`--selftest` 阴性对照：随机 key 必须 fail；阳性对照 `artifacts/extract/_pc-96b.bin`，key `00112233…eeff`）；输出 `CANDIDATE` 且 marks 命中 `text_key,` / `id,name,` / `{` 才算成立，`RESULT: REJECTED` 直接退回补参数。
- 坑（按概率）：IV 处理错（头部 16 B 是否参与）、先解压再解密顺序反、CBC 未按 16 对齐、容器头长度不对（4/5/8/16/32）、末尾有长度/CRC。示例命令中的 `--iv zero` 只是探针试参，实际 IV 见 RUN-000002 派生值；本协议只验证「能解出可读明文」，不验证与官方逐字节一致。

## 资产清单（assets）

### AST-000001 文件清单：228 张表分 10 类 / 536 剧情包 / 150 生成文件
- masterdata 228 个表名（CN 219 / GL 212，共有 203，CN 独有 16，GL 独有 9）；剧情 AssetBundle CN 263 个（91.9 MB）/ GL 273 个（96.4 MB），剧情资源 CN 2,929 / GL 3,116（共有 2,800）；`analysis/` 生成文件 150 个 / 220.2 MB。合计剧情包 536。
- 10 类（表数 / CN 行 / GL 行）：剧情 12 / 8,458 / 8,897；角色 49 / 64,300 / 68,833；技能 21 / 217,356 / 219,091；敌人 6 / 32,118 / 33,409；关卡战斗 40 / 114,357 / 110,152；活动任务奖励 38 / 175,174 / 176,458；商店抽卡付费 36 / 38,620 / 76,750；道具养成 13 / 2,611 / 2,656；系统 UI 音频 13 / 6,158 / 7,919。
- 剧情包 CN/GL：CharacterQuest 131/136、Event* 71/78、RelicQuest 29/31、Special 11/13、TaskEvent 7/0、Another 4/5、Main* 6/6、Tower/RogueLite/Daily/Yukkuri 各 1/1。
- APK 条目：CN 4,359 条（assetbundle 2,888 / 1.57 GB、masterdata 223 / 55 MB、resource 152 / 27 MB、native-lib 28 / 193 MB、unity-data 9 / 150 MB、other 1,054 / 34 MB）；GL 4,702 条（unity-data 4,446 / 398 MB、other 251 / 13 MB、audio 5，assetbundle/masterdata 走下载）。
- 产物：`analysis/INVENTORY.md`、`analysis/inventory/{master-tables,story-bundles,files}.csv`；工具 `tools/build_inventory.py`。

## 候选知识（pending，未批准，仅作线索）

| ID | 主张 | 状态/风险 |
| --- | --- | --- |
| PRO-000043 | 主表按行替换 + 剧情 bundle 重打包，写 Unity 缓存即可实机生效 | 与本仓库 v1.5 路线一致；“bundle 必须等长”已被推翻 |
| PRO-000044 | MT 术语第四查：`en-zh.jsonl` / `cn-master-text.csv` / R2 entries 反查国服成品 | 可用作查表顺序补充 |
| PRO-000045 | 白玉楼侧官方译名（白玉擂台、刻、素早丸、雷切、楼观剑…） | 候选译名 |
| PRO-000046 | R4 worklist 的 `cn` 字段常是日文原文，须按日文重译 | 语音类适用 |
| PRO-000047 | `artifacts/work/mt` 被三条流水线同名复用，会互相覆盖 | 工艺约束 |
| PRO-000048 | R4 真需翻译仅 509 格；假名判定须先去富文本再算比例 | 候选 |
| PRO-000049 | 新区域必须开新批次目录，撞车可确定性恢复 | 工艺约束 |
| PRO-000050 | 技能/符卡名优先取 CN 同英文行的国服译名 | 与 PRO-000053 部分冲突 |
| PRO-000051 | UI 图片按 sprite 名对位可换（841 同名、72 按钮） | 计划；实测见 PRO-000056 |
| PRO-000052 | PersonMaster 国服未本地化，译名需三源合成 | 行数口径与 KNO-000007 差 39 行 |
| PRO-000053 | `cn-master-text.csv` 是技能名官中与句式宝库 | 与 PRO-000057 冲突 |
| PRO-000054 | R4 符卡名 236/240 可从 `cn_inherit` 直取 | 候选 |
| PRO-000055 | b3xx 实为符卡名，官方中文取 R2 cn-snapshot | 候选 |
| PRO-000056 | UI sprite 批量替换未跑通（跨文件 Texture2D 写回失败） | 进度真相 |
| PRO-000057 | R4 主数据中文来源图谱（与 052/053 冲突） | 须实测定案 |
| PRO-000058 | 卡名批次可复用同英文名另一 id，但新卡段 id 会错位 | 候选 |
| PRO-000059 | 声音批次译前先查 translations.jsonl 与 CN 抽取表 | 候选 |

