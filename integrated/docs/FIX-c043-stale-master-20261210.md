# 修复：1.58.0 上的「下载游戏数据」循环、登录黑屏与商店黑屏

> 适用：国际服 1.58.0 / 7016，汉化数据 v1.5（2026-11-14 构建）。
> 结论：两张主表已被上游更新，汉化包里还是旧结构。v1.5.2 把它们换回官方字节：
>
> | 主表 | 旧汉化版 | 官方当前 | 症状 |
> |---|---|---|---|
> | `c04349322003664e4ed1d16a5ec17989` | 1,849,472 B / md5 `29abffaf…6ceb` | 2,021,040 B / md5 `fbf85dd3…c766` | 标题后弹「下载游戏数据（311.2 MB）」；取消则登录黑屏（`UnitStatus.CalcInitialValue` 空引用） |
> | `2075fff9609572132f5607c3bdde0277` | 174,464 B | 179,408 B / md5 `a76b4898…99cc` | 进「商店」黑屏（`ShopCategoryToggle.UpdateToggle` 空引用） |
>
> 其余 77 张汉化主表不动；商店界面因此回到英文（表结构已变，译文待迁移）。

## 现象

1. 汉化安装完成、进标题界面后，点 Game Start 弹出
   `Do you want to download the game data? (Size: 311.2MB)`。
2. 点 Cancel 继续，登录阶段黑屏；logcat：
   `NullReferenceException at UnitStatus.CalcInitialValue(Int32 reincarnation_stage)`
   （调用链 `UserData.UserUnit.get_power` ← `AppLogin.UpdateHelpoweTotalPower`）。
3. 点 Confirm 下载，311.2 MB 写进内部存储 `files/cache`，汉化主表被官方数据覆盖，
   界面退回英文；之后再点「缓存修复」→ 又回到第 1 步，形成循环。
4. 即使登录成功，进「商店」也会黑屏，logcat：
   `NullReferenceException at ShopCategoryToggle.UpdateToggle(...)`
   ← `ShopFeaturePanel.CreateCategoryToggle` ← `ShopPanel.UpdatePanel` ← `ShopMenuPanel.OnMenuToggle`。
5. 资源包（`UnityCache/Shared`，约 1.5 GB）在下载前后**大小、文件数完全不变** ——
   下载的是 `files/cache` 里的主表，不是资源包。

## 定位方法（同一台设备、官方包与合并包对照）

1. 模拟器（MuMu，Android 15，已 root）同时装官方包
   `jp.goodsmile.touhoulostwordglobal_android` 与合并包
   `jp.goodsmile.touhoulostwordglobal_andr0id`，缓存各自独立。
2. **登录黑屏**：先用全官方主表启动合并包 → 标题正常、Game Start 后进大厅；
   再整批换回汉化主表 → 复现黑屏。之后用「单张替换 + 二分」逐张换回官方字节，
   唯一能让大厅恢复的是 `c043…`。
3. **商店黑屏**：固定 `c043…` 为官方，其余 78 张汉化；启动 → Game Start → 大厅 →
   点「商店」，复现黑屏。再对 78 张做同样的二分（每次只把前缀换回官方），
   唯一能让商店恢复的是 `2075fff9…`。
4. 每轮判据：截图平均亮度（黑屏 ≈ 2.8，正常大厅 ≈ 145，商店 ≈ 175）+
   logcat 里对应类的 `NullReferenceException`。

## 修复（v1.5.2 数据包）

1. 从官方包缓存取出两张表的当前官方字节：
   `files/cache/c043…`（2,021,040 B）与 `files/cache/2075…`（179,408 B）。
2. 重建 `lwlocal.zip`：只替换这两条 `lwlocal/master/…`，把 `lwlocal/version.txt`
   改为 `v1.5.2-20261210`；条目顺序、压缩方式、其余 780 条不变。
   - 产物：692,081,436 B，782 条目，解包 779,001,604 B。
   - `python cn-patch/tools/datapack.py inspect` 通过。
3. 重新构建合并版 APK（`-CnVersion v1.5.2-20261210`），安装器按版本标记自动重装。
4. 实测（MuMu）：安装 → 启动自动重装 782 条目 → 标题（无下载弹窗）→ Game Start →
   大厅中文正常 → 商店正常打开、无异常日志；`installed.txt = v1.5.2-20261210`，
   两张表 md5 均为官方值。

证据：`docs/screenshots-c043/`（311.2 MB 弹窗、修复后大厅、商店、重装界面）。

## 以后再遇到同类问题

1. 先看症状对应的类名（`UnitStatus` / `ShopCategoryToggle` / …），再按弹窗大小判断范围。
2. 同设备装官方包做对照，比较两边 `files/cache` 各主表的大小 / md5；
   汉化表都会不一致，所以要「单张替换 + 进对应界面」二分，不要整批换。
3. 确认坏表后两种处理：
   - **译文尚未迁移**：换回官方字节（本文件做法），先保证能进游戏；
   - **译文已迁移**：用 `cn-patch/tools/datapack.py` 的差异打包流程，在新官方快照上迁移该表。
4. 重建数据包 → 递增 `version.txt` → 重打 APK → 在「官方包 + 合并包」同设备环境
   验证「不弹下载 + 大厅正常 + 对应界面正常」再发布。

## 已知遗留

- `UnitMaster` 仍不在汉化包内（角色名英文），原因见 `v1.5/docs/INSTALL.md`。
- 商店界面随 `2075…` 回退为英文；活动横幅、`Exchange` 等仍为英文（资源包未覆盖）。
- 若后续小版本再改这两张表，客户端会再次要求下载主数据，按上面流程重新回填即可。
