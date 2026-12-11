# M1 数据层状态（DS，2026-12-10）

本文件是 `docs/MAINTENANCE-PLAN.md` M1 的落地记录。**R1/R2 修复后的最新口径以第五节为准**，第一节表格已按修复后数字更新。原始 TM 产物在 `tm/`（按 D2 不入库），脚本与 schema 入库；`tm/` 可随时用下列命令重新生成。

## 一、产出总览

| 卡 | 产物 | 行期 / 规模 | 关键数字 |
| --- | --- | --- | --- |
| T1.1 主表 schema | `cn-patch/schema/1.58.0/*.json`、`generate.py`、`REPORT-master-schema.md` | 215 张表 | 215/215 找到行类型；列数不一致 0；空表 11 |
| T1.2 主表 TM | `tm/master/*.tsv` | 79 张，578,751 个可译格 | translated 198,025 / new 30,942（空 27,341、待译 3,601）/ suspect 33 / 机翻池 119,427；回写校验 `checked 574,701 / diff 0` |
| T1.3 UI TM | `tm/ui/*.tsv`、`tm/assets/overrides.tsv` | 83 张表，7,507 行；11,630 条 overrides | 431 包全部配对成功，失败 0；Font 5 个中 2 个覆盖 |
| T1.4 剧情 TM | `tm/story/*.tsv` | 271 包，282,962 行 | translated 201,709 / untranslated 74,005；行数一致率 100.00% |
| T1.5 术语表 | `tm/glossary.tsv` | 1,944 条（角色 1,926 / 术语 12 / 地名 6） | UnitMaster 797/797 有中文名；冲突 29 条（已按维护者裁定统一用词） |
| T1.6 国服对齐 | `tm/cn_inherit/*.tsv` | 77 张可继承表，463,441 格 | translated 183,232 / suspect 41,746 / untranslated 226,455 / misaligned 12,008 / errors 0 |

## 二、重跑方法

前置：`work/baseline-1.58.0/`（官方 1.58.0 基线）、`work/cn-client/`（国服解密主表）、`integrated/assets/lwlocal.zip`（v1.5.2 汉化包）、`work/il2cpp/out/dump.cs`。

```powershell
cd repository
$env:PYTHONIOENCODING='utf-8'
python cn-patch/tools/tm/master_extract.py      # T1.2 主表 TM
python cn-patch/tools/tm/verify_master_tm.py    # T1.2 验收（diff 必须为 0）
python cn-patch/tools/tm/story_extract.py --jobs 8   # T1.4 剧情 TM
python cn-patch/tools/tm/ui_extract.py          # T1.3 UI TM + overrides
python cn-patch/tools/tm/cn_align.py            # T1.6 国服对齐
python cn-patch/tools/tm/glossary.py            # T1.5 术语表
```

`cn-patch/schema/generate.py` 需要 `work/il2cpp/out/dump.cs`（Il2CppDumper 产物，不入库）。

## 三、已知问题与限制

1. **TSV 转义**：所有 TM 值经 `tmlib.esc()` 转义（`\\` `\t` `\r` `\n`），读回用 `read_tsv()`。不走这个约定会把一行拆成多行，首版 `verify_master_tm` 报 8,472 处差异就是这个原因。
2. **剧情判据**：剧情包必须按 `ComicScript.m_odrlist` 判定（702 包中 271 个），不能按 `assets/east/comics/` 路径（只会剩 3 个）。
3. **`m_strbtn` 置换**：汉化包按钮译文有内容互相置换（`O-OK!` ↔ 密室台词），对象与 ordinal 结构一致，按 ordinal 配对；T2.2 回写时需按对象/序号重新对齐，不能按内容匹配。
4. **T1.6 覆盖**：国服 6.6.0 的 215 张表里对齐 188 张（其中 100 张双方有共享文本、写出 TSV；其余 88 张该版本无共享文本值，只计入统计）；27 张因版本较旧/表名不同未对齐，列在报告里。
5. **术语冲突 29 条**（维护者已裁定 8 条用词、4 条日文字形）、**国服/汉化译法冲突 1,494 格**：都是“候选证据”，最终由维护者按 `manual > cn_inherit > v152 > mt` 优先级裁定。R1 降级的 12,008 格与 v1.5.2 的 8,977 格在 T2 合并时转 `suspect`，进机翻或人工复核。
6. **未做**：Ghidra 里确认主表旋转参数来源（T1.1 第 3 项）——215 张表全量解密通过已构成经验证据；Gemini 的 T1.3/T1.4 实机截图复核由维护者安排。

## 四、下一步（M2）

`T2.1 主表回写` 需要合并后的 TM 与 schema；`T2.2 资源回写` 直接使用 `tm/assets/overrides.tsv` 与剧情/UI TM；`T2.3 打包`沿用现有 `datapack.py pack`。

## 五、Claude 审查与修复（2026-12-10）

审查方法：读脚本，并用独立脚本重新统计 `tm/` 的数据，不复用 DS 的统计代码。审查提出 R1–R8；本节记录**修复后**的口径与数字。

### 阻塞 M2 的两项（已修）

**R1 跨服同 id 内容不同（T1.6 / v1.5.2）**
- 判据（`cn_align.py`，已实现）：同一行 id，比较两服所有 `translatable=false` 的列；相同率 < 80% 记为行不一致，整表相同率 < 10% 则整表不继承。判据只用于**降级复核**，不删除数据。
- 修复后：77 张可继承表里 **12,008 格**标 `misaligned`；行级清单 `tm/reports/id-content-mismatch.tsv`（`table/row/same_rate/flag`），共 **9,069 行**（阈值 0.80）。`flag=low_rate` 为同 id 行内容不一致；CN 缺行是版本差，单独计数、不列入本清单。
- 已发布 v1.5.2 落在不一致行上的已译格：**8,977 格**（Claude 统计为 5,840 格，差异来自行集合口径；本仓库以 `v152-id-mismatch.tsv` 为准，该清单可直接用于 T2 降级）。
- 与 Claude 的 15,246 行差异说明：Claude 的口径含全部列且含 CN 缺行；本次只统计有可译列的 77 张表、只比非文案列、并排除 CN 缺行。
- 典型表：`GachaMaster`、`HomeBannerMaster`、`LoadingSettingMaster`、`GachaPointExchangeMaster`、`EventPointExchangeMaster`、`CostumeShopSubCategoryMaster`、`VotivePictureMaster` 判为整表不继承；`MissionMaster`、`EventMaster` 部分行不一致。

**R2 非文案列被当成文本**
- 新增 `cn-patch/tools/tm/sniff_translatable.py`，按 v1.5.2 证据 + 列名规则 + 基线抽样 + 人工白名单判定，结果就地写入 `cn-patch/schema/1.58.0/*.json` 的 `translatable/translatable_reason`，报告 `cn-patch/schema/REPORT-translatable.md`。
- 结果：2,491 列中**可译 179 列**、不可译 2,312 列；其中 130 列靠“v1.5.2 已发布中文”证据保留（日期、文件名、路径、JSON 参数、id 列表、纯假名列仍排除；`UnitMaster.name` 作为人工白名单保留）。F2/F3 返修见第七节。
- 所有 TM 工具（master/story/ui/cn_align）与后续 T2 回写只处理 `translatable=true` 的列。`generate.py` 里“UnitMaster name 是内部键”的错误说明已删除。

### 口径与质量（R3–R8，已修）

| 项 | 修复后 |
| --- | --- |
| R3 统计口径 | T1.2 `new` 拆为 `new_empty`（官方英文为空，**27,341 格**，不需翻译）与 `new_real`（真正待译，**3,601 格**）；未译 `untranslated` 349,743 格，其中机翻池 `mt_pool` 119,427 格；假名判定排除「・」「ー」后 `suspect` 仅 **33 格** |
| R4 日文字形 | `master_extract.py` 输出 `tm/reports/gb2312-lint.tsv`（主表 **6,637 格**）；新增 `glyph_lint.py` 扫描全部 TM 的待写回中文格，`tm/reports/glyph-lint.tsv` 共 **20,564 格**（以 咲/燐/鵺/椛 等专名为主，国服本身如此；真正错用的 4 条已改简体） |
| R5 换行符 | `tmlib.read_tsv` 去 `\r\n`；所有 TM 写文件统一 `newline="\n"` |
| R6 术语表 | 维护者裁定落地（`斯卡蕾特` 统一、`玛格特罗伊德`、`米斯蒂娅`、`茨木童子之臂`、`慧之子`、`言语大师25号`、`血枪`；错误候选「千亦」已移除；`宇佐见莲子/莲子/神绮/梦美/冈崎梦美/梦月/幽灵/无）` 改简体）。冲突从 36 条降到 **29 条**（全名与短名按来源列 `:short`/`:alias` 区分，不再计入冲突） |
| R7 路径写死 | `cn-patch/tools/tm/*` 全部改为 `REPO = Path(__file__).parents[3]` + `tools/tlwconfig.py`（`work` 可配），不再有 `D:\...` |
| R8 文档措辞 | `ui_extract.py` 与 `tm/reports/ui-tm-report.md` 的“按路径含 `assets/east/comics/` 排除”改为“按 `m_odrlist` 判定为 ComicScript” |

### 修复后的核心数字

| 指标 | 数值 |
| --- | --- |
| 主表 TM 可译格 | 578,751 |
| 已译 / 未译 | 198,025 / 349,743 |
| 新增 | 30,942（空 27,341 / 真正待译 3,601） |
| 机翻池上限 | 119,427 |
| 疑似假名残留 | 33 |
| 国服对齐表数 / 行数 | 77 / 463,441 |
| 对齐后 translated / suspect / untranslated | 183,232 / 41,746 / 226,455 |
| `misaligned` 格 | 12,008 |
| 跨服不一致行 | 9,069 |
| v1.5.2 受影响已译格 | 8,977 |
| 术语表条目 / 覆盖 unit / 缺名 | 1,944 / 734 / 0 |
| `verify_master_tm` | 574,701 格，diff 0 |

### 重跑顺序

```powershell
python cn-patch\tools\tm\sniff_translatable.py            # schema translatable（仅 schema 变了才需跑）
python cn-patch\tools\tm\master_extract.py                # tm/master + reports/gb2312-lint.tsv
python cn-patch\tools\tm\cn_align.py                      # tm/cn_inherit + reports/id-content-mismatch.tsv
python cn-patch\tools\tm\verify_master_tm.py              # 必须 diff 0
python cn-patch\tools\tm\glossary.py                      # tm/glossary.tsv
python cn-patch\tools\tm\glyph_lint.py                    # reports/glyph-lint.tsv
```

### 已知限制

- 剧情 TM 的说话人-台词配对以 `m_odrlist`（ComicScript）为准；`m_strbtn` 中引用的名字是另一套置换。
- `id-content-mismatch` 判据会把“数值本身分服不同”的列（排序、价格）算成不一致，因此只用于降级复核。
- `glyph-lint` 命中的多数是国服也在用的专名，不再是阻塞项；是否逐条替换由 T2 阶段决定。
- Ghidra 静态分析（T1.1）尚未做，主表结构以运行时 dump（Il2CppDumper）+ 数据自证为准。

## 六、Claude 复审（2026-12-10，R1–R8 修复后）

复审方法同第五节：用独立脚本对照 `tm/` 磁盘文件、v1.5.2 汉化包和官方基线。

### 通过
- R3（口径，见 F5）、R4、R5（`tm/` 下所有 TSV 均为 LF）、R7（`cn-patch/tools/tm` 里已没有 `D:\` 路径）、R8。
- R6：维护者定的 8 条用词都已落地，「斯卡雷特」已全部清除。
- `verify_master_tm`：507,100 格，diff 0（复跑）。`tm/` 仍未入库。

### 未通过（F1–F5，需返工）
- **F1（R1）`tm/cn_inherit/` 里留着旧版文件**：
  - 现象：100 个 TSV 里有 27 个是修复前那次运行写的。新版 `cn_align.py` 不再产出这些表，但也不删旧文件。
  - 影响：这 27 个文件正好包括判为整表不继承、或没有可译列的表，例如 `LoadingSettingMaster`、`HomeBannerMaster`、`GachaPointExchangeMaster`、`EventPointExchangeMaster`、`VotivePictureMaster`。里面仍有 16,744 格标着 `translated`，很多是两服不同的日期。T2 只要按 `*.tsv` 读这个目录，就会把这些读进去。磁盘上的状态统计（translated 194,981）也因此对不上报告（178,237）。
  - 修法：`cn_align.py`、`master_extract.py`、`story_extract.py` 写文件前先清掉本次不再产出的旧 TSV（`ui_extract.py` 已经这样做了），然后重跑。
- **F2（R2 排除过头）v1.5.2 已发布的 5,533 格中文落进了"不可译"列**，T2.5 要求的"重新生成 v1.5.2 不丢译文"会做不到：
  - `CostumeMaster.name`：849 格，理由是"非字符串列"，但实际内容是 "Hakurei Shrine Maiden" → 博丽神社的巫女小姐这种显示名。旧知识库说这一列是序号，这个结论是错的。
  - `DispatchMaster.name`：192 格，"[Spirit P] …" 开头的方括号被误判成 JSON。
  - `ValuePackShopMaster.description`：88 格，这是英文列，只因个别行含假名就被整列排除。
  - 官方原文是日文的列，v1.5.2 都翻了：`ShotMaster.description` 2,156、`CommonStringMaster.japanese_value` 674、`BulletExtraEffectMaster.description` 556、`SkillEffectMaster.name` 433、`UnitTalkMaster.title` 304、`AbilitySealEffectMaster.name` 186、`SettingMaster.description` 77、`BulletAddonMaster.description` 17、`SettingMaster.value` 1。
  - 修法：
    - v1.5.2 里有中文译文的列一律保留为可译，理由写"v152 已发布"，保证不回退；
    - 含假名的判断改为逐格判断，不再整列排除；
    - `[...]` 开头的值不能单凭这一点判成 JSON。
- **F3（R2 漏排）5 个非文案列被标成可译**：
  - `ChapterMaster.event_point_ids`（值是 "0"）；
  - `LoginbonusRewardMaster.custom_parameter`、`MissionRewardMaster.custom_parameter`（JSON）；
  - `SeriesBattleStageGroupMaster.comic_filepath_4`；
  - `UnitTalkMaster.comic_filepath`。
  - 修法："无样本，按默认可译"要改成默认不可译，列名命中 `_ids`、`param`、`path` 的一律排除。
- **F4 术语表里 3 个新角色的推断名有误**（理由是"按 person_id/kana 补名"）：
  - `Chimi Houjuu` → 千亦：错，千亦是天弓千亦。剧情 TM 里 "Chimi" → 千亦 有 42 处，问题出在 v1.5.2 的剧情数据本身。
  - `Nareko Michigami` → 娜蕾子、`Ubame Chirizuka` → 宇羽女：这两个是音译，而且只有名、没有姓。
  - **已定（维护者，2026-12-10）**：采用 THBWiki 的写法，全名 / 短名为封兽魑魅 / 魑魅、道神驯子 / 驯子、尘冢姥芽 / 姥芽。已写进 `glossary.py` 的 `RULING_CN`，并把「千亦」加入 `BAD_CANDIDATES`；重新生成后 `tm/glossary.tsv` 只有这 6 条变化。
  - v1.5.2 剧情里 "Chimi" → 千亦 的 42 处，要在 T2 回写时按术语表改正。
  - 顺带修了一个 R7 引入的问题：`glossary.py` 的 `BASE` 少了 `/cache`，`CN` 变量也没有定义，按第五节的重跑命令执行会直接报错。已改正，现在能正常跑。
  - 另外，从剧情说话人抽来的候选里有错配，例如 `[FM] Marisa` → 【幻造少女】恋、`[FM] Satori` → 【幻造少女】荷取。规则应改为：剧情候选的中文和另一个角色的全名撞车时，不进术语表。
- **F5（R3）`new_empty` / `new_real` 只出现在报告里**：TSV 的 status 列仍然只有 `new`（空 30,806、真正待译 3,232），机翻批次只能自己再判断一次英文是否为空。修法：在 status 或 note 里写明。

## 七、复审返修（F1/F2/F3/F5，2026-12-10 晚）

### F1 旧 TSV 残留（已修）
- `tmlib.prune_tsv()`：写出本次产出的文件名集合，删除目录里其余 `*.tsv`。
- `cn_align.py`、`master_extract.py` 已接入；`story_extract.py` 原本就会删未产出的 32 位 hex TSV。本次重跑 `cn_align` **清理 23 个旧文件**，`tm/cn_inherit` 从 100 张降到 **77 张**，磁盘上的 translated 与报告口径重新一致（LoadingSettingMaster / HomeBannerMaster / GachaPointExchangeMaster / EventPointExchangeMaster / VotivePictureMaster 等已不存在）。

### F2 v1.5.2 已发布译文被排除（已修）
- `sniff_translatable.py` 改为**v1.5.2 证据优先**：逐格比较汉化包与官方基线，该列只要有一格是中文且与英文不同就标可译，理由写“v1.5.2 已发布中文（N 格）”。该证据同时覆盖被误判成非字符串列的显示名列（`CostumeMaster.name` 已改回 `is_text=true`）。
- 命中 **130 列**，包括：`CostumeMaster.name` 849、`DispatchMaster.name` 192、`ValuePackShopMaster.description` 88、`ShotMaster.description` 2,156、`CommonStringMaster.japanese_value` 674、`BulletExtraEffectMaster.description` 556、`SkillEffectMaster.name` 433、`UnitTalkMaster.title` 304、`AbilitySealEffectMaster.name` 186、`SettingMaster.description` 77 等。
- `[...]` 开头的值不再单独判 JSON（`[Spirit P] …` 是名字）；假名判定只保留 `name_kana` 列名规则与逐格 `suspect`，不再整列排除。
- 结果：主表 TM 可译格 510,770 → **578,751**，translated 192,490 → **198,025**（正好补回 F2 指出的 5,533 格量级），`verify_master_tm` 574,701 格 diff 0。

### F3 非文案列被标可译（已修）
- 列名规则新增：`_ids` 后缀、`parameter`、`filepath`；无样本时默认**不可译**（原来是乐观可译）；抽样改为全表最多 80 个非空值，不再只看前 80 行。
- `ChapterMaster.event_point_ids`、`LoginbonusRewardMaster.custom_parameter`、`MissionRewardMaster.custom_parameter`、`SeriesBattleStageGroupMaster.comic_filepath_4`、`UnitTalkMaster.comic_filepath` 均已排除。
- 现共 25 列由可译翻为不可译，除上述 5 列外都是国服/国际服两边都为空的列（无可译数据，不影响 T2）。

### F5 status 区分空/实（已修）
- `master_extract.py` 的 status 直接写 `new_empty`（27,341）、`new_real`（3,601）、“仅国服有的行”写 `new_cn_only`（8 格）；`note` 同步标注“官方英文为空 / 待翻译”。
- `glyph_lint.py` 的 status 过滤同步接受这三个新值。

### F4（已按维护者裁定落地，未返修）
- `glossary.py` 的 `RULING_CN` 已加入 `封兽魑魅/魑魅`、`道神驯子/驯子`、`尘冢姥芽/姥芽`；`BAD_CANDIDATES` 加入 `Chimi` 的「千亦」；`tm/glossary.tsv` 已重生成。
- 同时修好 `glossary.py` 的 `BASE`（缺 `/cache`）与未定义的 `CN`，按第二节命令可正常运行。

### 返修后复跑结果
`sniff_translatable` 可译 179 列（v1.5.2 覆盖 130）；`master_extract` 79 表 / 578,751 格；`cn_align` 77 表 / 463,441 格 / 清理 23 个旧文件；`glossary` 1,944 条 / 冲突 29；`glyph_lint` 20,564 格；`verify_master_tm` diff 0。第一节与第五节数字已按此更新。
