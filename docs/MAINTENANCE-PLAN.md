# 接手维护计划：任务拆解与分工

> 编写：2026-12-10。基线：国际服 1.58.0 / 7016，汉化数据 v1.5.2-20261210，官方基线已冻结（commit `a44f8fc`）。
> 本文是后续汉化维护的**总任务表**。每张任务卡都能单独交给一个执行者（DeepSeek / Gemini / Claude / 维护者本人），卡里写明输入、输出、验收标准和禁止事项。
> 参考资料：原作者知识库 `touhou-lostword-re`（下文用条目 ID 引用，如 `KNO-000004`；摘要见 §0.5）、主表解密指南 `文件解密指北和工具/解密与还原指南.md`。

---

## 0. 接手时的已知事实（2026-12-10 核实）

### 0.1 主表解密已打通（含知识库未解决的 3 张表）

原汉化作者提供了国服版主表解密工具：`D:\Codex_Project\Lostword\文件解密指北和工具\`，内含 `east_unpack.py`。它与知识库 `RUN-000002` 是同一套常量，可直接用于国际服 1.58.0。

| 项 | 结果 |
|---|---|
| 主表数量 | 官方 `files/cache` 里有 215 张主表。表名映射在明文清单 `6d7c73da9f77e827b76d4bf384bb509b`（`AssetInfos[].Name ↔ AssetPaths`）里；另有 911 个 EAST 图片和 7 个 JSON |
| 普通解密 | 212/215 张表用 AES-128-CBC + PKCS7 解开，内容是 MessagePack `{id: [列…]}`。知识库记录的"GL 解出 212 表"就是这 212 张 |
| **带旋转的 3 张表** | 这 3 张要先把密文**循环右移 r 字节**再解密，`r = (1 << (c - 'A')) % (len // 3)`：<br>`UnitMaster` c=`P`（r=32768，797 行）<br>`GachaMaster` c=`J`（r=512，1904 行）<br>`PriceMaster` c=`M`（r=4096，566 行）<br>对应解密指南 §3.2 里 `Decrypt` 的旋转分支。知识库 `KNO-000007` 说"GL 无 UnitMaster、角色名载体缺失"，原因就是这张表没解开 |
| 往返校验 | `UnitMaster` 解密后再加密（AES 加密后循环左移 r），**结果与原文件逐字节相同** |
| 长度 | 文件长度可以变化。`PRO-000043` 实测重加密后长度变了，游戏照样接受；`RUN-000002` 里"必须等长"的说法不成立 |
| 汉化包主表 | v1.5.2 的 79 张主表全部能解开，列数与官方一致 |

> **UnitMaster 黑屏的新解释（2026-12-10 已实机验证，变体 A 通过；见 T4.1）**：v1.5 文档说"文件长度一变就黑屏、偏移 446656 有 16 字节未知数据"。这与"该表带旋转、原作者按无旋转加解密"的现象吻合：旋转接缝处会解出一块乱码；按错误方式重新加密后，游戏用旋转解密就会失败。见任务 T4.1。

### 0.2 汉化包主表落后于官方（问题出在服务器热更新）

v1.5.2 的 79 张汉化主表与 1.58.0 官方基线逐行比较：

- 77 张表的行数**少于**官方，例如 `MissionMaster` 少 463 行、`BulletMaster` 少 363 行、`SpellcardMaster` 少 205 行。另外 `c043…`（`PictureMaster`）和 `2075…`（`FeatureProductShopMaster`）已在 v1.5.2 换回官方字节。
- 官方含拉丁字母的文本格共 412,195 格：已译 183,733 格，与知识库 `DEC-000002` 的"替换 182,985 格"基本吻合；与官方相同的 225,303 格（大多是按策略不译的列，或者不是文本，如资源路径）；所在行在汉化表里不存在的 2,845 格。

结论：**主表在同一客户端版本内也会被服务器热更新**，c043 的下载循环就是这样触发的。维护成本的主要来源不只是 APK 版本更新，还有主表热更新。所以流水线必须能"拿最新官方表 + 译文库，重新生成"，不能靠迁移旧的二进制文件。

### 0.3 资源包现状

- 汉化包有 702 个 `__data`。其中 429 个能在官方基线里找到相同缓存键，2 个容器目录存在但子键不同，**271 个（正好是剧情包）在基线里找不到**，因为官方客户端没有下载这些按需剧情。
- 汉化 UI bundle 里 `LocalizeText` 的 `m_Text` / `enText` 已改成中文，`jpText` 保留日文，**英文原文已经没有了**。要恢复"英 / 日 / 中"三列对照，必须和官方同键 bundle 配对。
- 剧情 bundle 改的是 `ComicScript` 子对象的 `m_text` / `m_strfst` / `m_strsnd` / `m_strbtn` / `m_name`，用 `env.save(pack='lz4')` 保存（`PRO-000043`）。

### 0.4 还缺什么

- 原作者的**生成工具和中间产物全部丢失**：`tools/*.py`、`translation/en-zh.jsonl`（约 10.5 万条英→中）、`glossary*.csv`、`replace-plan.csv`、MT 批次 `out*.jsonl`、国服解密数据 `emulator_data/`。保留下来的只有知识库条目，也就是方法、口径和术语裁定。
- 签名：暂不备份，FPS-Unlock 作者手里有密钥备份。
- 仓库已 fork 到维护者名下，但**本地 `origin` 仍指向 `xiake595/lostword-cn-patch`**。

### 0.5 原作者知识库摘要（`touhou-lostword-re`）

知识库已解压到 `D:\Codex_Project\Lostword\_incoming\touhou-lostword-re\`（Memory Hub 格式）：`knowledge/` 下 25 条已采纳知识，`pending/` 下 17 条未审的候选。候选同样可参考，但没经过原作者审批。

| 主题 | 要点 | 条目 |
|---|---|---|
| **译文来源** | 汉化主体**不是逐句翻译**，而是用国服（CN 6.6.0）解密后的主表，按 `(表名, 行 ID, 列序号)` 与国际服对齐取中文：203 张共有表里 189 张列数相同，对齐出 105,104 条英→中，0 冲突。国际服独有的内容才用机翻（MT）补 | KNO-000004、KNO-000006、AST-000001 |
| **翻译范围策略** | 国服自己也没译、仍是日文的字段不处理（2026-11-11 用户决策）。风险：`BulletMaster.name/description`、`SkillEffectMaster.name`、`SpellcardMaster.specification` 若实际会显示，就会残留英文 | DEC-000002 |
| 机翻工作量 | 国服没有中文可复用的部分：主表 12,616 个唯一英文、剧情 19,193 个，合计约 197 万字符 | PRO-000034（被拒但数据可参考） |
| **剧情配对** | 顺序在 `ComicScript.m_odrlist`，按"文本行 ordinal"配对，不能按元素序号或对象顺序（空元素数会漂移，造成假配对）。路径归一化要剥掉 `assets/east/comics/` 前缀和 `uo`/`uoen` 段。文本里的 `\x1b` 控制码要原样保留，`\r\n` 与 `\n` 有差异 | KNO-000005、KNO-000012 |
| **资源包直连 CDN** | `https://d26fa2doss23za.cloudfront.net/assetbundle/android/<资源版本>/<资源key>/<bundle_hash>`，不需要签名。当时的值 `20261102_131215` / `2UBPvrn5` 在 1.58.0 仍有效，271/273 个剧情包拉取成功（2 个 403：Event78、St0040_v3）。版本滚动后需要重新获取 | KNO-000011 |
| 术语裁定 | Lost Word = 失落之言 / 失言异变（按上下文）；Freeze=冻结、Paralyze=感电、Focus=仇恨值、CRIT=会心；Yukkuri=油库里；Scarlet=斯卡蕾特；44 个全名定稿；国服术语对照；昵称和表外人名的处理口径；脏数据警告（`BOUZU,HESHANG` 之类） | KNO-000008/9/10/13/14、API-000002、PRO-000048/52/57 |
| 列语义坑 | 列名 ≠ 语义（`CostumeMaster.name` 是序号，服装名在 `description`）；国服 `PersonMaster` 只有日文名；判断日文要先去掉标签再算"假名 /（假名+汉字）"，阈值 5% | KNO-000007、PRO-000048、PRO-000052 |
| UI 图片 | 国服和国际服同名 sprite 841 个（尺寸一致 804 个），主界面按钮 72 个能直接对位。卡点：国际服的 Sprite 与 Texture2D 常在不同文件，UnityPy 写不回跨文件的 Texture2D（只成功了 8/784）。解法：定位 owning file 后单独加载修改，或者直接改 `m_StreamData` | PRO-000051、PRO-000056 |
| 运行时注入 | 曾决定走 `Applet.LanguageSystem.Localize` 注入（方案 A），hook 点契约见 API-000001。但在 LDPlayer（houdini 翻译）上 IL2CPP 运行时 hook 不可行，最终交付的是数据层方案 | DEC-000001、API-000001、PRO-000016 |
| 协作方式 | 分阶段派发，每阶段一份自包含的提示词，回收时按"结论 / 证据 / 失败 / 对总方案的修正"四段写 | PRC-000002 |

> 知识库里的路径（`C:/Users/1/...`、LDPlayer `emulator-5554/5556`）属于原作者的机器，现在的环境是 MuMu。`KNO-000012` 的"CDN 直连已判死"与之后的 `KNO-000011`（实测成功）矛盾，以 `KNO-000011` 为准。

---

## 1. 角色与分工原则

| 执行者 | 擅长 / 安排 | 不安排 |
|---|---|---|
| **维护者（你）** | 设备操作（MuMu 安装、登录、下载资源、实机走查）、发布、取舍决策、密钥与账号、获取国服客户端 | — |
| **Claude** | 流水线架构与核心代码（解密 / 回写 / 打包接口）、跨任务集成、代码与结论审查、疑难逆向判断 | 大批量翻译 |
| **DeepSeek V4.1 Flash（DS）** | 批量翻译（MT 批次）、长上下文比对、重复性脚本、反编译（Il2CppDumper / Ghidra 输出分析）、表结构整理、从知识库收集术语、术语一致性扫描 | 最终发布决策；直接改 `main` |
| **Gemini 4 Neon** | **交叉审查**：独立复核 DS 的逆向结论和译文质量（抽检）；**看图任务**：实机截图走查（找残留英文 / 方块字 / 排版溢出）、国服与国际服同名 sprite 的人眼比对、EAST 图片分诊 | 和 DS 同时改同一批文件 |

原则：

1. **一人产出，另一人复核**：DS 做的逆向结论或译文，交给 Gemini 或 Claude 复核；Claude 写的核心代码，由 DS 写测试或做回归。
2. **只交付文本产物**：执行者输出脚本、TSV/JSONL、报告和 diff。二进制成品只由流水线生成，不手工编辑。
3. **不碰的东西**：签名密钥、`git push`、`main` 分支、`integrated/assets/lwlocal.zip`。执行者在各自的工作分支或 `out/` 子目录里交付。
4. **路径**：一律通过配置读取，见 T0.3。
5. **回收格式**：沿用原作者 `PRC-000002` 的四段式：结论 / 证据 / 失败 / 对总方案的修正。报告里必须写明"未验证"的部分。
6. **MT 批次纪律**（继承 `PRC-000003`、`PRO-000047`、`PRO-000049`）：
   - 每批约 300 行，文件名 `bNNN.jsonl` → `outNNN.jsonl`；
   - 按区域分目录，避免撞车；
   - 译前按顺序查表：术语表 → 国服既有译文 → 表外人名表；
   - 查不到的专名保留英文，**禁止自创音译**；
   - 每批都要过 lint（T2.4）。

---

## 2. 里程碑总览

| 阶段 | 目标 | 完成标志 |
|---|---|---|
| **M0 基础设施** | 仓库指向 fork，解密工具入库，本机路径配置化，旧知识整理入库 | T0.x 全部完成 |
| **M1 译文库（TM）** | 三个来源合成 TM：① v1.5.2 成品反抽；② 国服重新对齐；③ 机翻补缺 | `tm/` 覆盖 v1.5.2 的全部已译文本，每条都标明来源 |
| **M2 生成流水线** | 新官方数据 + TM → 自动生成汉化包 | 能在 1.58.0 基线上**重新生成**出与 v1.5.2 文本等价的包，并且包含官方新增行 |
| **M3 自动验证** | lint + MuMu 冒烟测试脚本化 | 一条命令出验证报告 |
| **M4 内容补完** | UnitMaster、落后行、新剧情、派遣 UI、图片 | 按任务卡逐项完成 |
| **M5 例行维护** | 热更新与版本更新的 SOP | 每次更新按 SOP 跑完不超过约半天的人工 |
| M6（可选研究） | 运行时文本注入 | 在 MuMu 上验证可行性后再决定是否投入 |

依赖：M0 → M1 → M2 → M3。M4 的大部分任务依赖 M2，但 T4.1（UnitMaster 实验）可以在 M0 之后立即开始。

---

## 3. 任务卡

> 卡片格式：**执行者 / 依赖 / 输入 / 输出 / 验收 / 注意**。执行者是建议，可以调整。

### M0 基础设施

#### T0.1 仓库指向 fork（维护者，5 分钟）
- 把 `origin` 改成你的 fork，加 `upstream` 指向 `xiake595/lostword-cn-patch`。
- 根 README 的"暂停更新"公告改成"已由新维护者接手"，Release 地址指向 fork。
- 验收：`git remote -v` 正确；README 不再写"暂停"。

#### T0.2 解密工具入库并补全旋转（Claude 实现，DS 写测试）
- 输入：`文件解密指北和工具/east_unpack.py`、官方基线 `work/baseline-1.58.0/cache`。
- 输出：`cn-patch/tools/master/lwmaster.py`，提供：
  - `decrypt` / `encrypt`，自动处理旋转：依次尝试无旋转和 `A`–`Z`，以 msgpack 能完整解析为准，并把每张表的旋转字母记进 `cn-patch/schema/<版本>/rotation.json`；
  - `names`：用清单把哈希映射成表名；
  - `dump <cache> -o <dir>`：每张表输出 JSON；
  - `roundtrip <cache>`：全表执行 解密→加密 后与原文件比对；
  - EAST 图片的解码和反向编码。
- 验收：在 1.58.0 基线上 `roundtrip` 通过 **215/215**；selftest 的空表向量通过。
- 注意：保留原作者署名。密钥常量可以公开提交（D1 已确认）。
- **状态：已完成（2026-12-10）**。`cn-patch/tools/master/lwmaster.py` + `test_lwmaster.py`（14 项单元测试，外加设 `LW_BASELINE_CACHE` 后的全表测试）+ `device_master.py`（设备上单表的 pull / push / restore，带备份）。
  - 1.58.0 基线 `roundtrip` 215/215 逐字节一致，字符串全部是最短编码。
  - 回写只重编码被改的字符串格，其余字节原样保留。用 Python 的 msgpack 整表重新打包，只有 25/215 张表与原文件一致，所以不能那样做。
  - 旋转表在已知表名时保留字母，即使当前长度下 r=0 也不丢。
  - 国际服的 `global-metadata.dat` 里，种子和盐不在字符串字面量表中，而是作为 const 默认值存放。所以 `metadata` 子命令改成扫描原始字节；1.58.0 上能找到盐。

#### T0.3 本机配置化（DS）— 已完成（2026-12-10）
- 新增被 git 忽略的 `tlw.local.json`（另提交一个 `tlw.local.example.json`），字段包括：adb 路径、MuMu 设备序列号、官方包名、共存包名、基线目录、SDK / JDK / R8 路径、CDN 资源版本和 key。
- 把 `work/mumu-diff/*.py`、`integrated/docs/device-testing/*.ps1`、`cn-patch/v1.5/tlw_install.py` 里写死的路径改成读这个配置。v1.5 安装器默认是 LDPlayer 的 `emulator-5556`，要改成配置项。
- 验收：`grep -rE "C:\\\\Users|D:\\\\Android|LDPlayer"` 在 tools/ 和 scripts 下只剩 example 文件命中。

#### T0.4 文档清理（DS 起草，Claude 审）— 已完成（2026-12-10）
- `CN_DATA_SPEC.md` 顶部标注"v1.3 历史规格"，并更正"不要写 `__info`"这条（现在必须写 `-1\n<mtime>\n1\n__data`）。
- `CHECKLIST-new-datapack.md` 删掉不存在的 `build-local.ps1` 和作者机器路径。
- 两份重复的 docs（`CN_DATA_SPEC.md`、`LOCALIZATION-errand-ui.md`）只保留 `cn-patch/docs/` 那份，另一处改成链接。
- `cn-patch/src/tlw/cn` 与 `integrated/src/tlw/cn` 完全相同：保留一份，构建脚本引用它（需要改 `build-cn.ps1`，由 Claude 审）。
- 验收：文档里的链接全部有效；构建脚本仍能出包。
- **落地**：`cn-patch/docs/CN_DATA_SPEC.md` 加历史横幅并更正 `__info` 说明；`CHECKLIST-new-datapack.md` 换成
  `build-cn.ps1` 现行命令；删除 `integrated/docs/` 下两份重复文档（仓库内无引用）。
  源码去重（Claude，2026-12-10）：两份逐字节相同，删除 `cn-patch/src/`，只保留构建实际读取的 `integrated/src/tlw/cn`，`build-cn.ps1` 无需改动；`cn-patch/README.md`、`docs/REPOSITORY.md`、`integrated/README.md` 已改为指向这一份。javac 编译 `src/tlw/fps + src/tlw/cn` 通过（签名步骤需要维护者的密码，未跑完整出包）。

#### T0.5 补全官方基线：剧情包（DS 写脚本，维护者兜底）— 已完成（2026-12-10）
- 问题：汉化包里的 271 个剧情包在基线中**一个也找不到**，没法做"官方 / 汉化"配对，也就抽不出剧情的英文原文。
- 做法一（优先，`KNO-000011`）：按 CDN 配方拉取。要拉的 bundle hash 来自汉化包里 271 个剧情包的容器键，以及官方资源目录清单 `9f2167e43b009c7023ae5c713301ab94`（6,445 条）里的剧情条目。先用 1 个已知包（`0b380218af7ad16bf80d400dffe2f7fb`，sha256 `3923AFEC…0906`）验证资源版本和 key 是否仍然有效。
- 做法二（如果 403）：资源版本和 key 已经滚动。由维护者在 MuMu 官方包里逐章打开剧情触发下载，再增量拉取 `UnityCache/Shared`。
- 输出：`work/baseline-1.58.0/UnityCache/Shared/<container>/<bundle>/__data`（与真实缓存同布局），以及重跑
  `datapack.py snapshot` 得到的 `cn-patch/baselines/1.58.0/snapshot.json` v2（6,270 个键 = 1,129 主表 + 5,141 资源包）。
- 验收：汉化包 702 个键里，能在基线找到的从 429 提升到接近 702。
- **结果**：273 个缺失键全部从 CDN 拉取成功（136,224,683 B，`UnityFS` 开头，报告
  `work/mumu-diff/story-fetch-report.csv`）；快照覆盖 79/79 主表 + 702/702 资源包；
  CDN 配方 `<资源版本>=20261102_131215`、`<key>=2UBPvrn5` 仍有效，URL 里的 hash 是容器键（`bundles/<A>/<B>` 的 A）。
- 注意：基线文件本体（`work/baseline-1.58.0`，约 2.0 GB）只存在本地。**用户指示：基线文件本体不需要另外备份**，
  所以不做异地副本；需要时按本卡的 CDN / 真机流程重建。

#### T0.6 旧知识入库（DS）— 已完成（2026-12-10）
- 把 `_incoming/touhou-lostword-re` 整理成 `docs/legacy/KNOWLEDGE-DIGEST.md`：按主题归并，去掉原作者本机路径，标出哪些结论已被本计划修正（"必须等长"、"GL 无 UnitMaster"、"CDN 已判死"）。
- 原始知识库搬到 `work/legacy-kb/` 保存，不入 git。
- 验收：§0.5 表里每个条目都能在摘要中找到；被修正的结论都有标注。
- **落地**：`docs/legacy/KNOWLEDGE-DIGEST.md`（27 条已采纳 + 17 条候选 + §0 修正表）；原始 Hub 移到
  `work/legacy-kb/`（不入 git）。

### M1 译文库（TM）

> **状态（2026-12-10，R1–R8 与复审 F1–F5 已全部处理完）**：DS 已交付 T1.1–T1.6，Claude 审查提出 R1–R8 并复审提出 F1–F5，两轮均已修复，详见 [`M1-DATA-STATUS.md` 第五、七节](M1-DATA-STATUS.md)。返修后口径：可译列 179（其中 130 列由 v1.5.2 已发布中文证据确认）、主表 TM 578,751 格（translated 198,025 / new_real 3,601 / new_empty 27,341）、国服对齐 77 表 463,441 格（translated 183,232 / misaligned 12,008 / v1.5.2 受影响 8,977）、`verify_master_tm` diff 0。F1（旧 TSV）与 F2（v1.5.2 译文落进不可译列）已修，**M2 可以开始**。F4 的 8 条用词已按维护者裁定写入 `glossary.py`，冲突 29 条属全名/短名并存，不阻塞。

TM 格式约定（所有 TM 任务共用）：
- 目录 `tm/`。是否入 git 见决策 D2。
- UTF-8 TSV，每张表或每个 bundle 一个文件，列为：`key  en  jp  cn  status  source  note`。
- **键不使用缓存哈希**，因为缓存哈希每次构建都会变：
  - 主表：`master:<TableName>:<rowId>:<colIndex>`（列名由 T1.1 补上）；
  - UI：`ui:<AssetBundle名或容器路径>:<GameObject路径>:<组件类型>:<字段>`；
  - 剧情：`story:<归一化 asset_key>:<ordinal>:<字段>`（归一化规则见 `KNO-000012`）。
- `status` 取值：`translated` / `untranslated` / `new`（官方有、汉化没有）/ `suspect`（中文里残留假名或英文、占位符不一致）/ `skip`（非文本列，或按 DEC-000002 不译）。
- `source` 取值：`v152`（从 v1.5.2 成品反抽）/ `cn_inherit`（国服原文）/ `mt`（机翻）/ `manual`（人工）。**合并优先级：manual > cn_inherit > v152 > mt**，冲突写进 `tm/conflicts.tsv`。

#### T1.1 主表列结构（DS 反编译，Gemini 复核）
- 输入：`integrated/apk/1580/base.apk` 和 `split_arm64.apk`（取出 `libil2cpp.so`、`global-metadata.dat`），Il2CppDumper，Ghidra。
- 任务：
  1. 用 `dump.cs` 找出每个 `*Master` 对应的行类型（MessagePack `[Key(n)]` 的字段顺序），生成 `cn-patch/schema/1.58.0/<Table>.json`：`[{index, name, type, is_text}]`。
  2. `is_text` 要按语义判断，不能只看列名（见 `KNO-000007` 的 `CostumeMaster` 例子）。
  3. 在 Ghidra 里确认 `MasterMsgPack.Decrypt` 旋转参数的来源（为什么 UnitMaster 是 `P`、Gacha 是 `J`、Price 是 `M`）。
- 输出：215 个 schema JSON 和一份 `REPORT-master-schema.md`。
- 验收：schema 列数与解密结果的列数 215/215 一致；`is_text` 抽检 20 张表，由 Gemini 复核。
- 注意：Il2CppDumper 的输出不入库，只提交 schema JSON。

✅ **DS 落地（2026-12-10）**
- 产物：`cn-patch/schema/1.58.0/*.json`（215 张）、`cn-patch/schema/generate.py`、`cn-patch/schema/REPORT-master-schema.md`。
- 结果：215/215 张表在 `dump.cs` 找到行类型；列数不一致 0；空表 11 张（无法用数据校验列序，靠全量解密通过验证）；`is_text` 按 `[Key]` 名 + 类型语义判定。
- 未做：Ghidra 中确认旋转参数来源（215 张表全部解密成功已构成经验证据，留维护者复核）。

#### T1.2 主表 TM：从 v1.5.2 反抽（Claude 写工具，DS 运行）
- 依赖：T0.2；有 T1.1 更好。
- 输入：基线主表、v1.5.2 的 79 张汉化主表。
- 输出：`tm/master/<Table>.tsv`（`source=v152`），以及统计报告（每张表已译 / 未译 / 新增 / 可疑的格数）。
- 验收：把 TM 回写到官方行上，应能**复现 v1.5.2 所有已译格**（差异为 0，或逐条列出原因）。
- 注意：v1.5 当时的官方英文可能和现在不同。用"数字 / 占位符 / 换行数不一致"做启发式检查，标成 `suspect`。

✅ **DS 落地（2026-12-10）**
- 产物：`repository/tm/master/*.tsv`（79 张，799,524 格）。数值：translated 196,608 / new 81,837 / suspect 222。
- 验收：`cn-patch/tools/tm/verify_master_tm.py` 回写官方行后逐格比对 → `{"checked":793210,"diff":0}`。TM 值必须经 `tmlib.esc()` 转义（真实 `\n`/`\t` 会破坏 TSV，首版即栽在此）。

#### T1.3 UI 文本 TM：从 v1.5.2 反抽（Claude 写工具，DS 运行）
- 输入：基线 `UnityCache/Shared`、汉化包 `bundles/` 里的 431 个 UI 包。用 UnityPy 1.25.4（本机已安装）。
- 任务：
  1. 配对同键 bundle，按对象路径对齐 `MonoBehaviour`（`LocalizeText` 的 `m_Text/enText/jpText`、`Text`、TMP 文本），导出 TM。
  2. **非文本替换**（Font、Sprite、Texture2D、SpriteAtlas、Material）单独导出成 `tm/assets/overrides.tsv`，列为：键、类型、汉化版资源的 SHA-256、官方版 SHA-256。
- 验收：429 个同键包全部处理，无失败；`overrides.tsv` 覆盖字体包。
- 注意：AssetBundle 名要从 bundle 内的 `AssetBundle` 对象（`m_Name` / `m_Container`）里取。

✅ **DS 落地（2026-12-10）**
- 产物：`repository/tm/ui/*.tsv`（83 张，7,507 行）、`tm/assets/overrides.tsv`（11,630 条）、`tm/reports/ui-tm-report.md`、`cn-patch/tools/tm/ui_extract.py`。
- 结果：431 个 UI/资源包（702 剧情剔除 271）全部配对成功、失败 0；status：translated 3,156 / untranslated 4,238 / new 94 / suspect 19；`new` 经复核是官方侧该字段为空串，非对象缺失。
- 字体：Font 5 个，2 个被汉化覆盖（`assets/east/fonts/dftfleishostdn-w7.otf`、`bo-folkpro-bold.otf`，同为方正粗雅宋_GBK，10,517,788 B，CJK 20,902 字形，测试字缺字 0），3 个 LiberationSans 未替换且无 CJK。
- 验收对应：429 同键包全处理（实际 431，差异只因剧情/UI 判定口径）；`ui_extract.py --sample` 5 包预验 + 全量两次输出 SHA-256 相同（幂等）。

#### T1.4 剧情 TM：从 v1.5.2 反抽（DS，Claude 审配对逻辑）
- 依赖：T0.5。
- 做法：按 `KNO-000012` 的方式，用 `ComicScript.m_odrlist` 的文本行 ordinal 配对官方包和汉化包，抽取 `m_text/m_strfst/m_strsnd/m_strbtn/m_name`。
- 验收：271 个剧情包全部抽取；配对行数一致率 100%（不一致的列清单）；抽 3 章让 Gemini 对照实机截图。
- 注意：一个 bundle 里可能有多个 episode，要按 asset 分别处理；不能用"行数相等"当作配对正确的证据。

✅ **DS 落地（2026-12-10）**
- 产物：`repository/tm/story/*.tsv`（271 包，282,962 行，66.3MB）、`tm/reports/story-tm-report.md`、`cn-patch/tools/tm/{story_extract,scan_bundles}.py`。
- 结果：判据从路径改为 `m_odrlist`，全量 702 包中 271 个剧情包；3,083 个 ComicScript asset，官方/汉化行数一致率 100.00%，失败 0；status：translated 201,709 / untranslated 74,005 / suspect 2,252 / skip 4,996。
- 已知问题：汉化包 `m_strbtn` 按钮译文内容互相置换（如 “O-OK!” ↔ 密室台词），对象与 ordinal 结构一致，故仍按 ordinal 配对，报告第 5 节注明。
- 验收对应：271/271 全部生成；3 章抽检的“人名/术语”自动核对通过（33 对全命中），Gemini 对照实机截图待维护者。

#### T1.5 术语表（DS 起草，Gemini 复核，维护者拍板）
- 输入：
  - 知识库中的全部术语裁定（§0.5 的"术语裁定"行所列条目，包括未审的 PRO-000045/50/53/54/55/58/59）；
  - 历史文档里的术语约定（"迅速 / 结界异常 / HP / 全角括号"，角色名"姥芽 / 驯子 / 千亦"）；
  - T1.2–T1.4 的 TM；
  - 国服数据（T1.6）。
- 输出：`tm/glossary.tsv`，列为 `en  jp  cn  类别(角色/符卡/道具/术语/地名)  来源(条目ID或表行)  备注`。
- 验收：
  - 国际服 `UnitMaster` 797 行涉及的角色全部有中文名；
  - 同一英文对应多个中文的冲突清单清零，或逐条由维护者裁定；
  - 知识库里点名的脏数据（如 `BOUZU,HESHANG`）没有进表。

✅ **DS 落地（2026-12-10）**
- 产物：`repository/tm/glossary.tsv`（1,944 条：角色 1,926 / 术语 12 / 地名 6）、`tm/reports/glossary-report.md`、`cn-patch/tools/tm/glossary.py`。
- 覆盖：`UnitMaster` 797 行 → covered 734 + filled 63 = **797/797 全部有中文名，missing 0**；冲突 36 条（同一英文多中文）逐条列报告待维护者裁定。
- 脏数据：`BOUZU`/`HESHANG`/`通臂拳` 等假名或明显脏条目被丢弃；剧情角色名用 `story m_name` 补（如 `Ubame→宇羽女`）。
- 手工补 1 条：`Marisa & Yukkuri Marisa → 魔理沙＆油库里魔理沙`（源 `UnitMaster:5005` 同类组合名）。

#### T1.6 国服对齐，重建 `en-zh` 主词典（维护者取数据，DS 跑对齐，Claude 审）
- 背景：原作者 18.3 万格译文的主要来源就是这一步（`KNO-000004`），但产物 `en-zh.jsonl` 已经丢失。重新跑一遍，能拿到**带官方来源**的 TM，以后国际服新增的行只要国服也有，就不需要机翻。
- 输入：
  - 国服客户端，以及它的 `files/cache` 解密结果（解密指南 §1–§4）。包名要先核对：知识库记 `com.gg.lostword.bilibili` 6.6.0，解密指南记 `com.gg.touhoulw` 6.6.0；
  - 国服剧情包；
  - 国际服基线。
- 做法：按 `(表名, 行 ID, 列序号)` 对齐主表；14 张列数不一致的表先做列映射（`OQ-000001` 的 Q8）。中文里含假名的格（国服残留日文）判定为无中文，判定方法见 `PRO-000048`。剧情用 ordinal 配对。
- 输出：`tm/cn_inherit/`，以及与 T1.2 的差异报告：两边都有中文但译法不同的格，要标出来。
- 验收：主表对齐条数与知识库口径同量级（约 10.5 万条唯一英→中，约 18.3 万格）。
- 依赖决策 D3（能否获取国服客户端）。

✅ **DS 落地（2026-12-10）**
- 输入：国服客户端实际用维护者给的 `D:\Tools\国服\com.gg.touhoulw_6.6.0.apk`（1.8GB，2024-11-20），包名 `com.gg.touhoulw`。
- 产物：`repository/tm/cn_inherit/<Table>.tsv`（188 张对齐、100 张有文本落表）、`tm/reports/cn-align-report.md`、`cn-patch/tools/tm/cn_align.py`。
- 结果：`rows 587,039 / translated 230,349 / suspect 36,365 / conflicts 19,643 / skipped 25 / errors 0`；国服 215 张表对齐 188 张，其余 27 张国服版本较旧或表名不同，已列报告。
- 注意：conflicts 是“两边都有中文但译法不同”，不是错误；逐条在报告里，合并时按优先级裁决。

### M2 生成流水线

> **状态（2026-12-10）**：T2.1 / T2.2 / T2.3 / T2.5 已完成（`cn-patch/tools/build/`），详见 [`M2-STATUS.md`](M2-STATUS.md)；T2.4 与 F6 由 DS 完成（见 §T2.4 状态与 [`M2-STATUS.md`](M2-STATUS.md) 第六节）。回归包与 v1.5.2 逐格等价（主表 198,058 格、资源包 207,228 字段；差异只有已带在 TM 里的 74 处用词统一和 294 格不可译列旧数据），预览包 `v1.6-preview-1.58.0-20261210` 已在共存包上冒烟通过。T2.5 发现国服层有 1,735 格非译文被标成 translated（F6，含 SettingMaster 游戏参数），构建侧已拦截，待 DS 修正 T1.4。未完成：T2.4 lint（DS）、2 章剧情实机抽查。

#### T2.1 主表回写（Claude）
- 输入：新官方主表 + `tm/master`（合并后）+ schema。
- 规则：
  - 只替换 `is_text` 列里 TM 的 `en` 与当前官方一致的格；
  - 官方英文已变的格标成 `stale`，回退官方并进入待译队列；
  - 其余行和列（数值、关联、新增行）保持官方原样；
  - 按原方式加密，含旋转。
- 验收：在 1.58.0 基线上生成的 79 张表，与 v1.5.2 的已译格一致，同时包含官方全部新增行。

#### T2.2 资源包回写（Claude，DS 做回归）
- UI：用 UnityPy 修改字段后 `save()`。剧情：`env.save(pack='lz4')`。
- `overrides` 里的资源只有在官方对应资源的 SHA-256 未变时才搬入，变了就标出来等人工处理。
- 验收：429 个 UI 包和 271 个剧情包重新生成后，用 UnityPy 重新读取，文本与 v1.5.2 一致；实机抽查 5 个界面和 2 章剧情。

#### T2.3 打包接入（Claude）
- 新增 `cn-patch/tools/build_pack.py`（或给 `datapack.py` 加 `build` 子命令），串起来：基线 → 回写 → `out/migrated/` → `datapack.py pack` → `lwlocal.zip` + 报告。
- 验收：一条命令从"官方基线 + tm/"得到可安装的 `lwlocal.zip`，`datapack.py inspect` 通过。

#### T2.4 lint（DS）
- 检查项：
  - 占位符集合一致：`{0}`、`<color…>`、`</color>`、`\x1b` 控制码（含其后的字母数字，如 `\x1bf10`、`\x1bh`）、`%s`、`%d`；
  - 换行数一致；
  - 中文字段残留假名（先去标签再算比例，阈值 5%，见 `PRO-000048`）；
  - 中文字段是纯英文（疑似漏翻）；
  - 用了 U+30FB `・` 而不是 U+00B7 `·`；
  - 违反术语表，例如出现"失落之语"；
  - **字体覆盖**：所有译文字符都在汉化字体的字形集里（从字体包读出 22,002 个字形的码点集合）；
  - 长度明显超出原文的条目（可能溢出 UI）。
- 输出：`out/lint/report.tsv`。致命项导致打包失败，警告项只记录。MT 批次也用同一个 lint。
- **状态（2026-12-10，DS）**：已完成，`cn-patch/tools/build/lint.py` + `docs/T2.4-TEXT-LINT.md`。
  致命项只留“标签不配对”和“字体缺字形”（当前全量 405,258 格、0 致命）；占位符、换行、
  假名、纯英文、`・`、术语、长度记为警告——理由见文档（国服译文会重排 `{0}`/`{1}`，
  换行是手工分行，`・` 已被裁定替换）。`build_pack.py` 默认先跑 lint，致命时退出码 2 且不出包
  （`--skip-lint` 可跳过）。**维护者已批准该口径**（2026-12-10），并裁定国服英文写法/纯英文曲名
  保留官方英文（`fix_nontext.py --pure-english` 降级 635 格）；签名密码已设为 Windows 用户环境变量
  `TLW_KEYSTORE_PASSWORD`，`build-cn.ps1` 会回读注册表，详见 [`M2-STATUS.md`](M2-STATUS.md) 第七节。

#### T2.5 回归：重新生成 v1.5.2（Claude 牵头）
- 用流水线在 1.58.0 基线上生成 v1.6-preview，与 v1.5.2 对比：文本等价，并多出官方新增行。实机过 T3.1。
- **这是 M2 的出口条件**：做到这一步，再进入 M4 的新增内容。
- **状态（2026-12-11）**：维护者已人工验收（安装 + 主线剧情），M2 出口条件达成。

#### 热更新后的"旧表覆盖"问题（2026-12-11 定位，原作者时期就存在）
- 现象（维护者报告）：① 探索→活动里看不到新活动；② 交易所的新活动兑换页空白；③ 特殊→御伽文库里未解锁漫画的解锁按钮消失。
- 根因：包内主表按 12-10 基线生成，服务器 12-11 热更了 74 张表，其中 35 张在汉化包里（EventMaster、EventMenuMaster、Chapter/Section/EpisodeMaster、ItemMaster 等）。
  安装器在游戏已下载新表之后，用包里的旧表覆盖了同名文件（热更不改缓存文件名 `Name`，只改内容）；游戏本地记录的已经是新版本，不会再下载，旧表就一直生效。
  新活动、新兑换、新漫画的行只在新表里，所以界面缺内容；表结构没变，所以不崩溃（c043 那次是结构变了，才崩溃并弹下载）。
- 验证：用"12-10 基线 + 12-11 的 74 张新表"重新生成主表（写回 197,100 格，18 格因官方改了原文回退英文），推进共存包后三个问题全部恢复（维护者确认）。

#### T2.6 安装器热更新防护（Claude）
- 包内记录每张主表生成时依据的官方哈希（`lwlocal/master/manifest.json` 增加 `base_md5`）。
- 安装器写主表前比较设备上现有文件：若既不是该官方版本、也不是本包要写的版本（说明服务器已经更新），**跳过这张表**，保留官方新表，写进 `install.log`。
  代价是这张表暂时变回英文，但功能不缺；之后按 M5-A 出新包恢复中文。
- 验收：在共存包上模拟"设备表比包新"，安装后该表保持官方版本、日志有记录、对应界面内容完整；其他表照常写入。
- **状态（2026-12-11）**：代码完成，**实机验收待做**（需要用新安装器重打 APK）。判定改用设备主表清单里的 `Hash`
  （游戏下载新表后会更新清单，之后只认清单），比较文件 md5 更可靠也更省事：
  `integrated/src/tlw/cn/MasterGuard.java`（纯 JDK，可桌面测试：`integrated/tests/MasterGuardTest.java`，12 个合成用例 +
  真实数据：12-10 的包遇到 12-11 的设备清单，正好跳过 32 张热更过的表）；安装器跳过时仍计入条目/字节统计，
  写 `install.log` 和 `tlw_cn/skipped_master.txt`，完成界面提示"N 张数据表保留官方版本"；
  `build-cn.ps1` 把数据包元数据 `master_base` 写成 `assets/tlw_cn.base`（旧数据包没有时写空文件，安装器退回全部写入）。

#### T2.7 构建基线跟随热更新（Claude，接 T3.2）
- `build_pack.py` 增加 `--hot <hotdiff cache>`：以"版本基线 + 最近一次热更的表"作为官方输入；报告里写明用到的热更标签。
- 基线快照管理：每次热更后把 T3.2 拉到的新表合入 `work/` 下的当前官方快照（只读，带日期），不改原始 1.58.0 基线。
- 验收：对 12-11 热更出包，regress 显示新增行齐全、已译格只因官方原文变化而回退。
- **状态（2026-12-11）**：完成。`cn-patch/tools/build/official.py` 把基线和各次热更拼成当前官方主表，逐张核对 md5 = 清单 `Hash`，
  缺表就报错停止；`build_pack.py --hot <dir>`（可重复，按时间顺序）。产物 `v1.6-preview-1.58.0-20261211`：
  215 张官方表中 74 张来自热更，主表 197,100 格，比 12-10 包多 1,144 行、少 20 格中文（全部是官方改了原文，
  多为日文占位换成英文，进待译队列），主表与维护者实机确认过三问题恢复的那批逐字节相同。
  热更目录要按次保留（`out/hotdiff/cache` 会被下一次 pull 覆盖），出包前复制到 `work/hot/<日期>/`。

### M3 自动验证

#### T3.1 MuMu 冒烟测试（DS 脚本，Gemini 看截图）
- 基于 `work/mumu-diff/probe*.py`、`shop_probe.py` 的现成判据（截图平均亮度 + logcat 里的 `NullReferenceException` / 类名），做成 `tools/smoke.py`。
- 流程：安装 → 首启解包 → 标题（检测下载弹窗）→ 大厅 → 商店 → 伙伴 → 绘卷 → 任务 → 一段剧情 → 抽卡页。每步截图并抓 logcat。
- Gemini：对每张截图找残留英文 / 日文、方块字、文字溢出，输出 `out/smoke/review.md`。
- 注意：脚本**不点任何消耗资源的按钮**。知识库 `KNO-000011` 记录过误触掉一次免费抽卡。

#### T3.2 热更新监测（DS）
- 每次开服维护后由维护者手动触发：从 MuMu 官方包拉取主表清单 `6d7c73da…` 和资源清单 `9f2167e4…`，与基线比较，列出被热更的表/资源包，并做逐格内容比对。
- 验收：一条命令输出"哪些表 / 包变了，哪些译文受影响"。工具 `tools/hotdiff.py`（`pull` / `report`），说明见 `docs/T3.2-HOT-UPDATE-DIFF.md`。
- 状态：**DS 已完成**（2026-12-11 实测 1.58.0：74 张主表变化、3,365 行新增、2,052 个新增可译格、现有译文 0 格受影响）。

### M4 内容补完（M2 之后，T4.1 除外）

| 卡 | 内容 | 执行者 | 关键点 |
|---|---|---|---|
| **T4.1** | **UnitMaster 角色名** | Claude 做实验包，维护者实机 | 实验包在 `out/exp-unitmaster/`，有 A、B、X 三档，测试步骤见其 README。<br>**2026-12-10 变体 A 实测通过**（MuMu 上的共存包）：<br>· 文件 483,744 → 483,808 B；<br>· 标题界面不弹下载，进大厅正常；<br>· 「伙伴」不黑屏；<br>· 名册显示博丽灵梦、雾雨魔理沙、十六夜咲夜、蕾米莉亚·…、芙兰朵露·…，未改的角色仍是英文；<br>· logcat 无异常；<br>· 退出后表仍是实验版（md5 `aa9c5804…`），没有被重新下载。<br>截图在 `out/exp-unitmaster/shots/`。共存包目前仍是 A 档，还原命令见 README。<br>**结论**：v1.5 的黑屏是没按旋转加密造成的，长度变化本身没问题。<br>**B 档**（65 行，484,480 B）：<br>· 大厅台词框的说话人显示「雾雨魔理沙」（泳装服装行）；<br>· 伙伴列表的服装卡显示「芙兰朵露·…」「蕾米莉亚·…」「雾雨魔理沙」；<br>· 无异常。<br>**X 档**（同 A 但不旋转）：<br>· Game Start 后一直停在标题界面；<br>· logcat 报 `NullReferenceException at UnitStatus.CalcInitialValue`，与 FIX-c043 的登录黑屏同一个报错；<br>· 反向对照成立。<br>测完已还原（md5 `9a2a2194…`），游戏正常进大厅。<br>**待办**：<br>· 名册卡片宽度有限，「蕾米莉亚·斯卡蕾特」会被截成「蕾米莉亚·…」，名册该用全名还是短名，要在 T1.5 里定；<br>· 之后用术语表批量生成全部 797 行，第 3 列称号也一起翻<br>**2026-12-11 DS 全量落地**：工具 `cn-patch/tools/master/unitname_patch.py`（国服 723 行直接抄 + `MANUAL` 55 行 + `KANA_FIX` 18 行，`lwmaster` 处理旋转）→ 797 行、2,712 格、483,152 B；以仓库 1.58.0 迁移包（78 表）为基线写入 `integrated/assets/lwlocal.zip`（`version.txt` = `v1.6.1-20261211`），共存包 MuMu 实测：标题不弹下载、大厅/商店/名册正常，名册为博丽灵梦、雾雨魔理沙、十六夜咲夜、蕾米莉亚·…、古明地恋等；产物 `out/TLW-global-1.58.0-cn-fps-coexist-v1.6.1.apk`（SHA-256 `6F81AFFD…DE3E0A`）。旧 v1.5.2 基线在商店黑屏（`NullReferenceException`，与 UnitMaster 无关，换官方同名表仍黑），已确认是旧的 79 张主表落后于 1.58.0 热更。详见 `docs/T4.1-UNIT-NAMES.md`。<br>遗留：名册全名/短名策略待 T1.5 定；T4.2 重新生成数据包后必须重跑本工具。 |
| T4.2 | 补译落后行（约 2,845 格）及 `PictureMaster`、`FeatureProductShopMaster` | DS 机翻批次，Gemini 抽检 | 先查 T1.6 有没有国服原文，没有再机翻 |
| T4.3 | 扩展到剩下的 136 张主表 | DS | 先用 schema 的 `is_text` 统计可见文本量，按界面优先级排序（任务、道具、抽卡、活动） |
| T4.4 | 未覆盖的 UI bundle（派遣 `218d2488…` 等） | DS 扫描 + 翻译，Claude 回写 | 对全部 4,868 个官方 bundle 跑 `ui_text_report.py`，减去 TM 已覆盖的部分，得到待译队列 |
| T4.5 | 新剧情（`another`、`event78`）与未译剧情 | DS 机翻（带上下文和术语表），Gemini 二审 | 依赖 T1.4，以及 T0.5 拿到这 2 个当时 403 的包 |
| T4.6 | UI 图片：主界面按钮 72 个（`home_btn_errand/exchange/...`）、`Exp`、`ATK/SUPP` | Gemini 比对国服 / 国际服同名 sprite，Claude 解决跨文件 Texture2D 写回 | 卡点见 `PRO-000056`：定位 `tex.assets_file` 后单独加载修改，或者直接改 `m_StreamData`，要保持原尺寸和原格式。需要国服资源（D3） |
| T4.7 | EAST 图片（`files/cache` 里 911 张，可能含活动横幅） | Gemini 分诊含字图片，维护者 / 美工重绘，Claude 回写 | EAST 变换只作用于前 128 字节，掩码取自文件尾（文件 ≥ 252 字节时是对合），重绘后按同一变换编码。**能否替换要先拿 1 张做实机验证** |
| T4.8 | 排定"国服未译列"的机翻顺序（D5 已定为交给 DS 机翻） | 维护者实机 + Gemini 截图，DS 翻译 | 先确认 `BulletMaster.description`、`SpellcardMaster.specification` 等列在游戏里是否显示，显示的先翻；不显示的放到最后 |
| T4.9 | 存量译文质量 | DS 跑术语一致性，Gemini 抽检 | 183,733 格已译主表文本 + UI，按术语表统一 |

### M5 例行维护 SOP（M2/M3 完成后写成 `docs/RUNBOOK.md`）

**A. 主表热更新（无 APK 更新）**
1. T3.2 列出变更表。
2. 拉取新官方表，跑 T2.3（`--hot`，见 T2.7）。**任何时候都不发布基线比服务器旧的包**：旧表会覆盖新表，导致新活动、新兑换、新漫画缺失。
3. 处理待译队列（DS）和 lint。
4. T3.1 冒烟测试。
5. 递增 `version.txt`，重打 APK，发布。

**B. 客户端版本更新**
1. 采集新基线：主表、UI 包、剧情包（剧情优先走 CDN）；snapshot 入库。
2. 跑 `lwmaster.py roundtrip`。失败就执行 `east_unpack.py metadata` 重新推导密钥，旋转字母按 T1.1 的方法复查。
3. schema diff：用新 `dump.cs` 重新生成 schema，与上一版对比列的增删。
4. 跑 T2.3、待译队列、lint。
5. CHECKLIST：启动 Activity、`check_offset.py`、`KNOWN_VER`、`-GameVersion`。
6. 冒烟测试，然后发布。

### M6（可选研究）运行时文本注入

- 价值：注入点在文本层（`Applet.LanguageSystem.Localize`、`LocalizeText.fixedText`、`CommonStringMaster.FindByKey`，见 `API-000001`），不受主表热更新和缓存哈希变化的影响，长期维护成本最低。
- 现状：原作者在 LDPlayer（houdini 翻译）上验证过 IL2CPP 运行时 hook 不可行（`PRO-000016`）。MuMu 的 ARM 执行方式与之不同，LSPosed 本身只能 hook Java 层，所以还需要原生 hook 方案。
- 第一步（时间盒 1 天，DS 调研 + 维护者实机）：在 MuMu 上看 `/proc/<pid>/maps` 里 `libil2cpp.so` 有没有 `r-xp` 映射。没有就直接放弃这条路线。
- 在 M2 完成之前不投入。

---

## 4. 需要维护者决定的事

| # | 决策 | 建议 |
|---|---|---|
| D1 | 解密常量和工具能否公开提交到 fork | **已定（2026-12-10）：可以公开提交** |
| D2 | `tm/` 放在哪里 | **已定（2026-12-10）：不上传，只留在本地**。`tm/` 已加入 `.gitignore`；备份由维护者自行安排 |
| D3 | 能否获取国服客户端和数据（T1.6、T4.6 依赖它） | **已就绪（2026-12-10）**：MuMu（`127.0.0.1:16384`）上装有国服 `com.gg.lostword.bilibili`，已下载必备资源，能进主界面；同一台设备上的国际服官方包同样就绪 |
| D4 | 版本号规则 | **已定（2026-12-10）**：<br>· 数据版本用 `v<主>.<次>-<游戏版本>-<日期>`，例如 `v1.6-1.58.0-20261220`；<br>· 合并版 APK **保持游戏原有的 versionCode**（1.58.0 为 7016），不额外递增。游戏或服务器可能会读取 versionCode，改它有风险。<br>· 同 versionCode 的新包可以 `adb install -r` 覆盖旧包；安装器按 `tlw_cn.version` 标记识别新数据包，自动重装 |
| D5 | 国服没译的字段怎么处理（DEC-000002） | **已定（2026-12-10）：交给 DeepSeek 机翻**，不再整列跳过。仍先用 T4.8 实机确认哪些列会显示，按可见度排进 T4.3 的批次 |

---

## 5. 建议的开工顺序（第一周）

1. 维护者：T0.1——本地 `origin` 仍指向 xiake595；按 `SuperMite233/lostword-cn-patch` 查不到仓库（可能改了名或是私有仓库），本机 `gh` 登录也已失效，需要维护者给出 fork 地址后再改 remote。决策 D1–D5 已全部定下。M0 其余任务（T0.2–T0.6）均已完成。
2. Claude：T0.2 已完成，T4.1 三档实验全部完成，T0.4 的源码去重已完成。下一步做 T1.2、T1.3 的抽取工具。
3. DS：
   - T0.5（CDN 拉剧情包）；
   - T1.1（schema 与旋转参数来源）；
   - T0.6（知识库摘要），顺带产出 T1.5 术语表的初稿；
   - T0.3 / T0.4（配置化和文档清理）。
4. Gemini：复核 T1.1 的报告；拿现有截图（`work/mumu-diff/*.png`、`out/mumu-cn-audit/`）试做一次 T3.1 的看图走查，校准提示词。

第二周开始 M1 → M2。在 T2.5 通过之前，不发布基于新流水线的数据包。
