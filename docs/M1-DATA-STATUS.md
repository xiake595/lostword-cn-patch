# M1 数据层状态（DS，2026-12-10）

本文件是 `docs/MAINTENANCE-PLAN.md` M1 的落地记录。**R1/R2 修复后的最新口径以第五节为准**，第一节表格已按修复后数字更新。原始 TM 产物在 `tm/`（按 D2 不入库），脚本与 schema 入库；`tm/` 可随时用下列命令重新生成。

## 一、产出总览

| 卡 | 产物 | 行期 / 规模 | 关键数字 |
| --- | --- | --- | --- |
| T1.1 主表 schema | `cn-patch/schema/1.58.0/*.json`、`generate.py`、`REPORT-master-schema.md` | 215 张表 | 215/215 找到行类型；列数不一致 0；空表 11 |
| T1.2 主表 TM | `tm/master/*.tsv` | 79 张，510,770 个可译格 | translated 192,490 / new 34,030（空 30,798、待译 3,232）/ suspect 31 / 机翻池 113,405；回写校验 `checked 507,100 / diff 0` |
| T1.3 UI TM | `tm/ui/*.tsv`、`tm/assets/overrides.tsv` | 83 张表，7,507 行；11,630 条 overrides | 431 包全部配对成功，失败 0；Font 5 个中 2 个覆盖 |
| T1.4 剧情 TM | `tm/story/*.tsv` | 271 包，282,962 行 | translated 201,709 / untranslated 74,005；行数一致率 100.00% |
| T1.5 术语表 | `tm/glossary.tsv` | 1,944 条（角色 1,926 / 术语 12 / 地名 6） | UnitMaster 797/797 有中文名；冲突 29 条（已按维护者裁定统一用词） |
| T1.6 国服对齐 | `tm/cn_inherit/*.tsv` | 78 张可继承表，396,130 格 | translated 178,237 / suspect 35,698 / untranslated 170,882 / misaligned 11,313 / errors 0 |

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
5. **术语冲突 29 条**（维护者已裁定 8 条用词、4 条日文字形）、**国服/汉化译法冲突 1,058 格**：都是“候选证据”，最终由维护者按 `manual > cn_inherit > v152 > mt` 优先级裁定。R1 降级的 11,313 格与 v1.5.2 的 8,009 格在 T2 合并时转 `suspect`，进机翻或人工复核。
6. **未做**：Ghidra 里确认主表旋转参数来源（T1.1 第 3 项）——215 张表全量解密通过已构成经验证据；Gemini 的 T1.3/T1.4 实机截图复核由维护者安排。

## 四、下一步（M2）

`T2.1 主表回写` 需要合并后的 TM 与 schema；`T2.2 资源回写` 直接使用 `tm/assets/overrides.tsv` 与剧情/UI TM；`T2.3 打包`沿用现有 `datapack.py pack`。

## 五、Claude 审查与修复（2026-12-10）

审查方法：读脚本，并用独立脚本重新统计 `tm/` 的数据，不复用 DS 的统计代码。审查提出 R1–R8；本节记录**修复后**的口径与数字。

### 阻塞 M2 的两项（已修）

**R1 跨服同 id 内容不同（T1.6 / v1.5.2）**
- 判据（`cn_align.py`，已实现）：同一行 id，比较两服所有 `translatable=false` 的列；相同率 < 80% 记为行不一致，整表相同率 < 10% 则整表不继承。判据只用于**降级复核**，不删除数据。
- 修复后：77 张可继承表里 **11,313 格**标 `misaligned`；行级清单 `tm/reports/id-content-mismatch.tsv`（`table/row/same_rate/flag`），共 **10,658 行**（阈值 0.80）。`flag=low_rate` 为同 id 行内容不一致；CN 缺行是版本差，单独计数、不列入本清单。
- 已发布 v1.5.2 落在不一致行上的已译格：**8,009 格**（Claude 统计为 5,840 格，差异来自行集合口径；本仓库以 `v152-id-mismatch.tsv` 为准，该清单可直接用于 T2 降级）。
- 与 Claude 的 15,246 行差异说明：Claude 的口径含全部列且含 CN 缺行；本次只统计有可译列的 77 张表、只比非文案列、并排除 CN 缺行。
- 典型表：`GachaMaster`、`HomeBannerMaster`、`LoadingSettingMaster`、`GachaPointExchangeMaster`、`EventPointExchangeMaster`、`CostumeShopSubCategoryMaster`、`VotivePictureMaster` 判为整表不继承；`MissionMaster`、`EventMaster` 部分行不一致。

**R2 非文案列被当成文本**
- 新增 `cn-patch/tools/tm/sniff_translatable.py`，按列名规则 + 基线抽样 + 人工白名单判定，结果就地写入 `cn-patch/schema/1.58.0/*.json` 的 `translatable/translatable_reason`，报告 `cn-patch/schema/REPORT-translatable.md`。
- 结果：2,491 列中**可译 189 列**、不可译 2,302 列（日期、文件名、路径、JSON 参数、id 列表、纯假名列全部排除；`UnitMaster.name` 作为人工白名单保留）。
- 所有 TM 工具（master/story/ui/cn_align）与后续 T2 回写只处理 `translatable=true` 的列。`generate.py` 里“UnitMaster name 是内部键”的错误说明已删除。

### 口径与质量（R3–R8，已修）

| 项 | 修复后 |
| --- | --- |
| R3 统计口径 | T1.2 `new` 拆为 `new_empty`（官方英文为空，**30,798 格**，不需翻译）与 `new_real`（真正待译，**3,232 格**）；未译 `untranslated` 284,211 格，其中机翻池 `mt_pool` 113,405 格；假名判定排除「・」「ー」后 `suspect` 仅 **31 格** |
| R4 日文字形 | `master_extract.py` 输出 `tm/reports/gb2312-lint.tsv`（主表 **6,522 格**）；新增 `glyph_lint.py` 扫描全部 TM 的待写回中文格，`tm/reports/glyph-lint.tsv` 共 **19,920 格**（以 咲/燐/鵺/椛 等专名为主，国服本身如此；真正错用的 4 条已改简体） |
| R5 换行符 | `tmlib.read_tsv` 去 `\r\n`；所有 TM 写文件统一 `newline="\n"` |
| R6 术语表 | 维护者裁定落地（`斯卡蕾特` 统一、`玛格特罗伊德`、`米斯蒂娅`、`茨木童子之臂`、`慧之子`、`言语大师25号`、`血枪`；错误候选「千亦」已移除；`宇佐见莲子/莲子/神绮/梦美/冈崎梦美/梦月/幽灵/无）` 改简体）。冲突从 36 条降到 **29 条**（全名与短名按来源列 `:short`/`:alias` 区分，不再计入冲突） |
| R7 路径写死 | `cn-patch/tools/tm/*` 全部改为 `REPO = Path(__file__).parents[3]` + `tools/tlwconfig.py`（`work` 可配），不再有 `D:\...` |
| R8 文档措辞 | `ui_extract.py` 与 `tm/reports/ui-tm-report.md` 的“按路径含 `assets/east/comics/` 排除”改为“按 `m_odrlist` 判定为 ComicScript” |

### 修复后的核心数字

| 指标 | 数值 |
| --- | --- |
| 主表 TM 可译格 | 510,770 |
| 已译 / 未译 | 192,490 / 284,211 |
| 新增 | 34,030（空 30,798 / 真正待译 3,232） |
| 机翻池上限 | 113,405 |
| 疑似假名残留 | 31 |
| 国服对齐表数 / 行数 | 78 / 396,130 |
| 对齐后 translated / suspect / untranslated | 178,237 / 35,698 / 170,882 |
| `misaligned` 格 | 11,313 |
| 跨服不一致行 | 10,658 |
| v1.5.2 受影响已译格 | 8,009 |
| 术语表条目 / 覆盖 unit / 缺名 | 1,944 / 734 / 0 |
| `verify_master_tm` | 507,100 格，diff 0 |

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
