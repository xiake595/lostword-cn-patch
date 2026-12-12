# M2 生成流水线：现状（2026-12-10）

T2.1–T2.5 已完成；2026-12-11 维护者人工验收（安装 + 主线剧情）通过，M2 出口条件达成。热更新引出的 T2.6 / T2.7 见第九节。
代码在 `cn-patch/tools/build/`，用词裁定在 `cn-patch/tools/tm/rulings.py`。

## 一、怎么用

```powershell
# 生成预览包（默认优先级 manual > cn_inherit > v152，应用维护者用词裁定）
python cn-patch/tools/build/build_pack.py --version v1.6-preview-1.58.0-20261210 --jobs 7
# 回归：只用 v1.5.2 译文、不应用裁定，应与 v1.5.2 逐格等价
python cn-patch/tools/build/build_pack.py --version v1.6-regress-1.58.0-20261210 --order v152 --no-rulings --jobs 7
# 对比 v1.5.2
python cn-patch/tools/build/regress_master.py  --gen out/build/<版本>/migrated
python cn-patch/tools/build/regress_bundles.py --gen out/build/<版本>/migrated --jobs 7
# 不重装 APK，直接把资源推进共存包（带备份，可还原；拒绝操作官方包）
python cn-patch/tools/build/device_pack.py push    out/build/<版本>/migrated --serial 127.0.0.1:16384
python cn-patch/tools/build/device_pack.py restore --serial 127.0.0.1:16384
```

输出：`out/build/<版本>/lwlocal.zip`，还有 `migrated/`（展开的资源）、`build-report.json`、`master-report.json`、`bundle-report.json`。
同样的输入两次生成的 zip 字节相同（回归包两次的 sha256 都是 `68eccd2f…`）。

| 文件 | 作用 |
|---|---|
| `layers.py` | 按优先级合并 TM 各层；接受哪些状态；`finalize()` 应用用词裁定 |
| `master_apply.py` | T2.1：从官方表出发，只写 schema 里 `translatable` 列中 TM `en` 与官方一致的格；官方用 CRLF 的格转成 CRLF；保留原旋转加密，写完重新读取校验 |
| `bundle_apply.py` | T2.2：UI / 剧情字段；键与 `ui_extract` / `story_extract` 逐包核对；底包选择见下 |
| `build_pack.py` | T2.3：一条命令完成主表 → 资源包 → zip（version.txt 放在第一项，带元数据注释，`datapack.inspect_archive` 校验） |
| `regress_master.py` / `regress_bundles.py` | T2.5：与上一版 zip 独立地逐格、逐字段比较 |
| `device_pack.py` | 冒烟测试用：校验 md5 后只推送有差异的文件，覆盖前先备份；资源包会重写 `__info` |

**资源包底包**（`--base auto`，默认）：官方包与 v1.5.2 打包时的快照 sha256 相同 → 在 v1.5.2 的包上改文字（保留重打的图集和字体）；
官方包已变 → 用官方包，按名移植字体，把有差异的 Texture2D/Sprite 写进报告的 `assets_todo` 等人工处理。
在 1.58.0 上所有 702 个包都走第一条路径。用 `--base official` 强制走第二条，会列出 388 个包、4,814 张图，
这也是今后官方更新资源包时人工改图的工作量上限。

## 二、T2.5 回归结果

### 回归包 `v1.6-regress-1.58.0-20261210`（`--order v152 --no-rulings`）

- 主表：写入 76 张，198,058 格，stale 0。与 v1.5.2 相比，v1.5.2 改过的 198,352 格中保留 198,058 格；
  294 格未带过来，全部是不可译列里 v1.5.2 残留的旧数据（旧 EventMaster 日期参数、SkillEffectMaster/SkillMaster 的 icon_filename 等），属于正确舍弃；另有 2 行 BgmMaster 只存在于 v1.5.2。
- 资源包：702 个，207,228 字段，stale 0。UI 431 包 / 7,802 字段与 v1.5.2 **0 差异**；剧情 271 包 / 282,962 字段有 74 处差异，
  全部是剧情 TM 里已经带着的用词统一（斯卡雷特→斯卡蕾特、玛格特洛依德→玛格特罗伊德）。字体 0 差异，677 个包字节完全相同。
- 包：779 项（76 主表 + 702 资源包 + version.txt），`datapack.py inspect` 通过。
- v1.5.2 有 79 张主表，新包少 3 张：2075 FeatureProductShopMaster、c043 PictureMaster 与官方相同（没有译文，不必带）；
  **5d92 MissionTabMaster** 见第四节。

### 预览包 `v1.6-preview-1.58.0-20261210`（默认优先级 + 裁定）

sha256 `cef1caf0094556c8f19fd500446451c961f7da8c009177a0427efa3bc20f2c02`，779 项。与 v1.5.2 的全部差异：

| 差异 | 数量 | 内容 |
|---|---|---|
| 主表用词裁定 | 882 格 | 雷→蕾 655、霊夢/博麗霊夢→灵梦 144、霊→灵 29、洛依德→罗伊德 10、無→无 6、茨木童子的手臂→之臂 3 等 |
| 主表国服补译 | 21 格 | 官方英文列仍是日文、v1.5.2 未译的技能/特性名（如「アンチミサイル！」→「反追踪！」） |
| 剧情 | 548 字段 | 用词统一，以及说话人名修正：v1.5.2 把 Chimi 42 句、Chiyari 24 句标成「千亦」，现在分别是魑魅、血枪；驯子、姥芽的说话人名补齐 |

另外，在国服与 v1.5.2 都有译文的 181,476 格里，两者**完全一致**，所以国服层没有改动任何 v1.5.2 已有的译文。

### 实机冒烟（MuMu，共存包 `…andr0id`）

回归包和预览包都推进共存包测过：标题 → 大厅不再触发下载；任务、伙伴、商店界面正常；`logcat` Unity 异常 0；
玩过一轮之后 778 个资源仍与推送的完全一致（游戏没有重新下载覆盖）。截图在 `out/m2-shots/`。
**还没做**：T2.2 要求的 2 章剧情实机抽查。设备上现在装的是预览包；需要时用 `device_pack.py restore` 还原到 v1.5.2。

## 三、本轮发现并已在构建侧处理的问题

1. **国服层把非译文当成 translated（新发现，F6，需 DS 修 T1.4）**。只有国服层提供的 1,756 格中，只有 21 格含中文，其余 1,735 格：
   - CommonStringMaster `english_value` 430 格是**键名**（如 `APP_MISSION_TITLE_NAME`）。第一次生成的预览包里，任务界面标题直接显示了这个键名，是实机发现的；
   - BulletMaster / ShotMaster / SpellcardMaster 的说明列是占位 `-`（365 + 25 + 21 格），写入会抹掉国际服说明；
   - 国服自己的英文写法（BulletMaster 名称 221、SkillMaster 154、ShotMaster レイセン→`ADS` 38 等）；
   - EnemyMaster 等全角 `？？？`；
   - **SettingMaster.value 4 格是国服的游戏参数**：GOLD_MAX 999999→9999999、ANNIVERSARY_PRESENT_EVENT_ID、两个日期。
   构建侧现在规定：国服层的值必须含汉字或假名才使用（`layers.NEEDS_CJK`），否则回落到 v1.5.2 / 官方，报告里记为 `rejected_no_cjk`。
   请 DS 在 `cn_align` 里把这些格标为 misaligned（或新增状态），并把 SettingMaster.value 从可译列中去掉
   （它被标成可译，只因为 v1.5.2 译过一格 `TOWER_FIRST_COMIC_TITLE`=序章）。
2. **用词裁定原先只作用于术语表，没有作用于写进游戏的文本**。TM 里仍有斯卡雷特 715 处、霊夢 8,405 处等。
   现在 `glossary.py` 的裁定移到 `cn-patch/tools/tm/rulings.py`，术语表和构建共用：整词替换作用于所有写入的中文；
   英文恰好等于某个人名时用裁定的名字，但如果译文里已经含有该名字（例如国服的「[妖]七色的人形师 爱丽丝·玛格特罗伊德」），就保留译文。
   本轮补进 rulings 的已定用词：米斯蒂亚→米斯蒂娅、茨木童子之手→之臂、慧乃子→慧之子、词匠25号→言语大师25号，以及 Chiyari→血枪、Chimata→千亦。
3. `tmlib` 没有解码剧情 TM 里的 `\x1b`、`\x00` 转义，248 行被误判为 stale。照原样写回会把玩家名位置显示成字面的 `\x1bh`。已修。
4. `ui_extract.py` 缺 `from pathlib import Path`，导入就报错（R7 回归）。已修。
5. 写回剧情时不能统一换行：v1.5.2 用 LF，转换会凭空改动几千个字段。现在 TM 文本原样写入。
6. 容器 `e862eb60…`、`dbf25e7b…` 里各有一个多余的资源包版本。现在优先选 v1.5.2 指向的那个包哈希。
7. `.gitignore` 的 `**/build/` 会把 `cn-patch/tools/build/` 整个忽略，已加例外。

## 四、MissionTabMaster（5d92…）结构过期

v1.5.2 带的这张表是旧结构：第 2 列放的是中文页签名（主线任务、支线任务…），官方 1.58.0 的第 2 列是 int `event_id`（=0）；
v1.5.2 有 338 行，官方有 344 行。这与 c043 的过期问题同类。实机上 v1.5.2 的任务界面能打开，没有报异常，属于潜在问题。
新包不再带这张表，用官方版本（页签文字来自资源包，显示不受影响）。

## 五、遗留

- ~~T2.4 lint（DS）~~：已完成，见第六节。
- ~~F6：DS 修正 T1.4 的国服对齐状态，以及 SettingMaster 的可译标记~~：已完成，见第六节。
- 2 章剧情实机抽查（T2.2 / T3.1）。
- 正式安装测试需要用新包重建 APK 并签名（需维护者本人输入签名密码）；本轮用 `device_pack.py` 直接推送资源代替。
- 全量重跑 `cn_align`：解密后的两份主表是本机 gitignore 缓存，本轮开始前已不在磁盘上，故只做了
  代码修正 + 单元测试 + 现有 TM 的一次性降级（详见第六节与 `T2.4-TEXT-LINT.md`）。

## 六、T2.4 lint 与 F6（DS，2026-12-10）

- **lint**：`cn-patch/tools/build/lint.py`，说明见 [`T2.4-TEXT-LINT.md`](T2.4-TEXT-LINT.md)。
  致命项只保留标签不配对和字体缺字形；占位符/换行/假名/纯英文/`・`/术语/长度为警告，理由写进文档。
  全量 405,307 格：致命 0；警告 43,502（换行 38,958、占位符 4,121、纯英文 339、假名 52、溢出 32）。
- **打包门禁**：`build_pack.py` 先跑 lint（步骤 [1/4]），有致命项退出码 2、不出包；`--skip-lint` 可跳过。
  已用故意构造的坏 TM 验证：退出码 2 且 `lwlocal.zip` 未生成。
- **F6 规则**：`cn_align.py` 新增 `cn_nontext` 状态（不含汉字/假名的值不再算译文），
  回归测试 `cn-patch/tools/tm/test_cn_align.py` 7 项全过；`sniff_translatable.py` 把
  `SettingMaster.value` 判为不可译（游戏参数），schema 已同步。
- **F6 数据**：`cn-patch/tools/tm/fix_nontext.py` 把历史误标降级为“untranslated + F6 非译文·待人工翻译”，
  本次 12 个文件 / 1,149 格（键名 282、`-` 405、`？？？` 447、数字 15），清单 `tm/reports/f6-nontext.tsv`；
  剧情层不动（整句“？？？”是正常台词）。
- **仍未做**：国服层里“国服英文写法”类（Bullet 名 221、Skill 154 等）和曲名属人工判断范围，未自动降级；
  重跑 `cn_align` 需要先恢复解密主表（见 `T2.4-TEXT-LINT.md` 已知限制）。

## 七、维护者裁定（2026-12-10）

| # | 事项 | 裁定 |
|---|---|---|
| 1 | lint 口径 | **批准**：致命只留“标签不配对、字体缺字形”，占位符/换行等降为警告（否则现网数据出不了包） |
| 2 | 国服英文写法 / 纯英文曲名 | **保留官方英文**，不写回国服写法；`fix_nontext.py --pure-english` 已降级 635 格（清单 `tm/reports/f6-pure-english.tsv`） |
| 3 | 9,069 行跨服内容不一致 | 按建议**先抽样复核**：`tm/reports/mismatch-sample.tsv`（任务/活动各 50 行）、`cn-patch/tools/tm/sample_mismatch.py` / `score_mismatch.py`；批量处置待抽样结论 |
| 4 | `tm/` 备份 | 不做（维护者自管） |
| 5 | 签名密码 | 已把 `TLW_KEYSTORE_PASSWORD=tlw123456` 设为 Windows **用户环境变量**；`build-cn.ps1` 在会话未继承时回读注册表，已实测不带内联密码可出包 |

### 抽样复核（2026-12-10，决策 3 的执行结果）

- 判据：同一行里非文本列 `same_rate < 0.8` 记为跨服内容不一致；任务表 5,171 / 34,402 行（15%），
  活动表 627 / 1,499 行（42%）。
- 抽样 50+50 行（`tm/reports/mismatch-sample.tsv`）人工阅判：**绝大多数确为错位**，例如
  `[L2.4] A Friend in Need` 对「通关记号 L^2 日照与蛇之眼」、`Win 40 battles` 对「通关 50 次」；
  少数（约 1–2 成）只是国服与官方同名活动的不同措辞。规则精度足以支撑批量复核，但不足以“自动删除”。
- 机器初筛（`score_mismatch.py`）只能覆盖带 `L^x` 记号的 17 行（8 行直接矛盾、9 行记号相同仍需人眼），
  其余 133 行没有可机器比对的锚点 → 批量处置建议按表分批人工过，或只对 `<0.4` 桶（任务 723、活动 129）
  先回退官方英文。
- v1.5.2 已发布的错位格仍在 TM 中（`source=v152`），不自动改写；修完再统一进下一版数据包。

## 八、R1 批量处置（决策 3-A，2026-12-10）

维护者选定 **A**：先把 `same_rate < 0.4` 的桶整体回退官方英文，其余按表分批人工复核。

- 工具：`cn-patch/tools/tm/fix_misaligned.py`（`--rate 0.4 --tables MissionMaster,EventMaster`）。
- 结果：**852 行 / 911 格**降级（任务 723 格、活动 188 格；少数行只有一个可译格）。
  原文全部留在 `tm/reports/r1-downgraded.tsv`（key / en / old_cn / old_status / rate），
  人工复核后可按行恢复，不是删数据。
- 降级后 lint：404,347 格、0 致命；`newline` 警告 38,857（少 100 格是因为这些格回退了英文）。
- **剩余待人工**：任务 4,448 行、活动 439 行（`same_rate` 0.4–0.8），清单仍是
  `tm/reports/id-content-mismatch.tsv`，按表分批过；v1.5.2 已有的错位格也在其中，会随复核一起修。
- 已知取舍：`same_rate` 只是“非文本列一致率”，极少数同活动不同措辞的译文会被误回退成英文；
  这是可接受的（英文是官方原文），清单保留了原文以便恢复。

## 九、热更新后的旧表覆盖（2026-12-11）

维护者报告：新活动不显示、交易所新活动兑换页空白、御伽文库未解锁漫画的解锁按钮消失。

- 设备上装的是 `v1.6-preview-1.58.0-20261210+2091fe67`（12-11 19:11 安装）。12-11 热更的 74 张表里，有 35 张在包内，
  这 35 张在设备上都是包里的版本，既不是 v1.5.2 也不是官方新版；包里没有的表（PictureMaster、MissionTabMaster、EventPointExchangeMaster）是官方新版。
- 机制：热更不改缓存文件名，安装器写入时覆盖了游戏已下载的新表；游戏认为本地已是新版，不会再下载。
- 验证：以基线 + `out/hotdiff/cache` 的 74 张新表重新生成主表（197,100 格，stale 18），用 `device_pack.py` 只推送主表（32 个有差异），三个问题全部恢复。
  该批主表只在共存包上，没有正式出包。注意：设备上的备份目录保存的是**最早一次**被覆盖的版本（12-10 v1.5.2 时期），
  要回到维护者安装的 v1.6-preview，推送 `out/build/v1.6-preview-1.58.0-20261210/migrated` 即可。
- 后续任务：T2.6 安装器跳过已被服务器更新的表；T2.7 构建基线跟随热更新；M5-A 明确"不发布基线比服务器旧的包"。

## 十、T2.6 / T2.7（2026-12-11）

- **T2.7 构建跟随热更新**：`official.py` + `build_pack.py --hot out/hotdiff/cache`。
  `v1.6-preview-1.58.0-20261211`：sha256 `bcbfb50c85ddbd8b0b9d326b02cac4ad2ab82da94ddb8f7c14aa5fbfed0555f9`，779 项，lint 致命 0；
  主表 197,100 格（stale 18），资源包与 12-10 相同（这次热更没有改资源包，只增删了活动图）。
  元数据新增 `master_base`（76 张表各自依据的官方 md5）和 `official`（清单 md5、来自热更的表数），`datapack.py inspect` 会校验并输出。
  相比 12-10 包：主表多 1,144 行；少 20 格中文，全部是官方改了原文（如「アンチミサイル！」→ "Anti-Missile!"），需重译。
- **T2.6 安装器防护**：只有设备主表清单里的 `Hash` 等于 `master_base` 时才写这张表，否则保留官方版本并记日志。
  桌面测试全过；用当前设备清单判定，12-10 的包会跳过 32 张、12-11 的包跳过 0 张。
  **还差实机验收**：要用新安装器重打 APK（`integrated/build-local.ps1`）。建议两步：① 装 12-11 包，确认全部写入、三问题正常；
  ② 等下次热更（或在共存包上把某张表的清单 `Hash` 改掉模拟），重装同一包，确认该表被跳过、界面内容完整。
