# 跨版本差异打包

`cn-patch/tools/datapack.py` 使用 Python 3.9+ 标准库。输入两版干净的国际服官方缓存、旧合并版 `lwlocal.zip`，以及已审查的新版汉化文件。输出 `diff-report.json` 和合并版可安装的 `lwlocal.zip`。ZIP 包含本次选中的全部汉化文件，可以用于全新安装。

## 1. 保存两版官方基线

从对应版本的官方客户端或已保存的快照提取原始 `files/cache/` 和 `files/UnityCache/Shared/`。应在应用补丁前保存，两个版本分别使用干净的环境。要判断的剧情章节和按需下载资源也要纳入快照。用客户端 APK 确认 `versionName` 和 `versionCode`，并按实际采集版本替换下面的示例值。

**已冻结的基线**：1.58.0（7016）的干净官方快照已保存在
[`cn-patch/baselines/1.58.0/snapshot.json`](../baselines/1.58.0/snapshot.json)，
共 5,997 个文件（1,129 主表 + 4,868 资源包）。从 1.58.0 升级时可直接把它当作
`--old-snapshot`，不需要再采集旧版数据；采集来源与校验值见
[`baselines/1.58.0/README.md`](../baselines/1.58.0/README.md)。

从仓库根目录执行。以下本地文件都放在 Git 忽略的 `out/` 下。

```powershell
python .\cn-patch\tools\datapack.py snapshot `
  --master-dir .\out\old\cache --bundle-dir .\out\old\Shared `
  --game-version 1.58.0 --version-code 7016 `
  --dependencies .\out\old\dependencies.json --out .\out\old\snapshot.json

python .\cn-patch\tools\datapack.py snapshot `
  --master-dir .\out\new\cache --bundle-dir .\out\new\Shared `
  --game-version 1.59.0 --version-code 7100 `
  --dependencies .\out\new\dependencies.json --out .\out\new\snapshot.json
```

`--dependencies` 可省略。依赖清单由维护者根据对应版本的资源目录提供，键和值都使用完整 `bundles/<A>/<B>/__data` 路径。只有已查证无直接依赖的资源包才填写 `[]`。例中的 A、B 等占位符要换成实际 32 位小写十六进制键。

```json
{
  "bundles/<A>/<B>/__data": ["bundles/<C>/<D>/__data"],
  "bundles/<C>/<D>/__data": []
}
```

依赖缺项、资源未下载或缺少旧官方基线时，相关条目会留在待复核清单。保留每次发布时的官方快照与依赖清单，下次迁移可直接用作旧基线。v1.5 的 `payload/*.json` 记录的是汉化成品的校验值，可以核对旧汉化包，但不能用来判断官方资源是否变化。

## 2. 生成报告，补齐需要迁移的条目

```powershell
$packArgs = @(
  '--old-snapshot', '.\out\old\snapshot.json',
  '--new-snapshot', '.\out\new\snapshot.json',
  '--previous', '.\integrated\assets\lwlocal.zip',
  '--cn-version', 'v1.6-preview',
  '--out-dir', '.\out\migration'
)
python .\cn-patch\tools\datapack.py pack @packArgs --report-only
```

| 报告状态 | 处理 |
|---|---|
| `reuse` | 缓存键、原始字节及全部传递依赖一致的资源包自动沿用。同游戏构建、原始字节一致的主表也可沿用。 |
| `original_changed` / `dependency_changed` | 在新版原始资源上迁移译文或素材。 |
| `review_master` | 跨游戏构建的主表须人工确认。优先按稳定行 ID、字段名和原文比对迁移，只改文本字段，保留新版结构、新增行、数值与关联。 |
| `old_baseline_missing` / `new_baseline_missing` / `dependency_evidence_missing` | 补采官方资源及依赖，或人工迁移。新版快照没有旧缓存键时，`candidate_keys` 列出同 `<A>` 的候选键，供人工定位。 |
| `migrated` | 人工迁移或确认过的文件已接入。 |

`new_original_keys` 列出新版快照新增、尚未提交迁移文件的键。它也会反映两次采集的资源范围差异。脚本不推断表结构或翻译对应关系。维护译文时可以把稳定 ID、旧原文与译文单独存档，供新版审核。

把已验证的汉化成品放在 `out/migrated/master/<hash>` 或 `out/migrated/bundles/<A>/<B>/__data`。位置使用**新版**缓存键。脚本检查新版基线中存在该键，排除空文件和与原版完全相同的文件。变化的旧主表、旧资源包和未确认的 `UnitMaster` 不应直接放进此目录。

```powershell
python .\cn-patch\tools\datapack.py pack @packArgs --migrated .\out\migrated
python .\cn-patch\tools\datapack.py inspect .\out\migration\lwlocal.zip
```

报告保留所有决策、旧新原始文件 SHA-256、输出包 SHA-256 与构建统计。仍有待复核项时，输出只覆盖当前已选中的文件，剩余资源由游戏读取官方数据。没有可打包文件时命令会退出报错，报告仍会保存。每次打包前检查命令成功和报告中的 `pack` 字段，尤其是复用已有输出目录时。相同输入在同一 Python/zlib 环境可重复生成字节一致的 ZIP。

## 3. 构建与验收

在 `integrated/` 运行 `build-cn.ps1`，传入输出包路径和新版同批的 base / arm64 split。JDK、SDK、R8 和签名沿用[构建准备](../../docs/BUILDING.md)中的配置。

```powershell
.\build-cn.ps1 -BaseApk .\apk\new\base.apk -SplitApk .\apk\new\split_arm64.apk `
  -CnZip ..\out\migration\lwlocal.zip -Out .\out\TLW-cn-fps-new.apk
```

差异包 ZIP 注释包含目标 `versionName`、`versionCode` 与汉化版本。合并构建会核对 APK 的包名和版本，按包内容生成安装标记，并把条目数与落盘字节数写入 APK。安装器用这些统计校验解包，维护者无需改 Java 常量。旧版 `lwlocal.zip` 沿用 `-GameVersion`、`-CnVersion` 参数。

检查 APK 签名、对齐、启动 Activity 与 FPS 偏移。设备测试覆盖全新安装、覆盖升级、联网资源下载后及「还原官方缓存」，再抽查任务、商店、伙伴、旧剧情和新版未覆盖剧情。

## 4. 上游小更新后的单表回填

游戏小版本更新后，若只在标题界面弹「下载游戏数据（Size: X MB）」或登录黑屏，
通常是**某张主表已被上游更新、而汉化包里还是旧结构**。整包主表重下会覆盖汉化，
单纯重跑「缓存修复」只会再次触发同一个弹窗。

处理流程（2026-12-10 实例见 [FIX-c043](../../integrated/docs/FIX-c043-stale-master-20261210.md)）：

1. 同一台设备同时装官方包与合并包，分别取 `files/cache` 下的主表，按大小 / md5 找出与官方不一致的表。
2. 用「单张替换 + Game Start」二分：每次只把一张表换成官方字节，确认哪一张导致弹窗 / 黑屏。
3. 译文尚未迁移时，直接把该表换回官方字节（先保证可进游戏），并把 `lwlocal/version.txt` 递增；
   译文已迁移时，按第 2 节的差异打包流程在新官方快照上迁移该表。
4. 重建 `lwlocal.zip` → 重打 APK → 在「官方包 + 合并包」同设备环境验证
   「不弹下载 + 大厅正常」后再发布。

只替换单条主表时，保持其余条目、条目顺序和压缩方式不变；`datapack.py inspect` 通过后再构建。
