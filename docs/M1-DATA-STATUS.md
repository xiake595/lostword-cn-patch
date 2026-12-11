# M1 数据层状态（DS，2026-12-10）

本文件是 `docs/MAINTENANCE-PLAN.md` M1 的落地记录。原始 TM 产物在 `tm/`（按 D2 不入库），脚本与 schema 入库；`tm/` 可随时用下列命令重新生成。

## 一、产出总览

| 卡 | 产物 | 行期 / 规模 | 关键数字 |
| --- | --- | --- | --- |
| T1.1 主表 schema | `cn-patch/schema/1.58.0/*.json`、`generate.py`、`REPORT-master-schema.md` | 215 张表 | 215/215 找到行类型；列数不一致 0；空表 11 |
| T1.2 主表 TM | `tm/master/*.tsv` | 79 张，799,524 格 | translated 196,608 / new 81,837 / suspect 222；回写校验 `checked 793,210 / diff 0` |
| T1.3 UI TM | `tm/ui/*.tsv`、`tm/assets/overrides.tsv` | 83 张表，7,507 行；11,630 条 overrides | 431 包全部配对成功，失败 0；Font 5 个中 2 个覆盖 |
| T1.4 剧情 TM | `tm/story/*.tsv` | 271 包，282,962 行 | translated 201,709 / untranslated 74,005；行数一致率 100.00% |
| T1.5 术语表 | `tm/glossary.tsv` | 1,944 条（角色 1,926 / 术语 12 / 地名 6） | UnitMaster 797/797 有中文名；冲突 36 条待裁定 |
| T1.6 国服对齐 | `tm/cn_inherit/*.tsv` | 188 张对齐，100 张有文本落表，587,039 行 | translated 230,349 / conflicts 19,643 / errors 0 |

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
5. **术语冲突 36 条**、**国服/汉化译法冲突 19,643 格**：都是“候选证据”，最终由维护者按 `manual > cn_inherit > v152 > mt` 优先级裁定。
6. **未做**：Ghidra 里确认主表旋转参数来源（T1.1 第 3 项）——215 张表全量解密通过已构成经验证据；Gemini 的 T1.3/T1.4 实机截图复核由维护者安排。

## 四、下一步（M2）

`T2.1 主表回写` 需要合并后的 TM 与 schema；`T2.2 资源回写` 直接使用 `tm/assets/overrides.tsv` 与剧情/UI TM；`T2.3 打包`沿用现有 `datapack.py pack`。
