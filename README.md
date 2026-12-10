# 东方归言录：简体汉化与帧率解锁

> [!IMPORTANT]
> **本项目已暂停更新。**
>
> 游戏每次版本更新都会带来大量适配问题（资源包哈希变动、缓存条目换新、界面反复调整），维护成本已超出可承受范围，**汉化与合并版暂停更新**。
>
> v1.5 仍可下载，但只保证对应游戏 **1.58.0 / versionCode 7016**；游戏更新后大概率失效，请自行评估。
>
> 有意继续维护、做新版本适配的，欢迎 **fork 本仓库自行适配**，也欢迎直接提 PR。数据规格、构建脚本、安装器源码均已在仓库内，各目录 README 与 docs 已尽量写全。

国际服简体中文汉化、独立帧率解锁，以及两者合并的 APK 构建项目。仓库按功能分为三个目录，保存源码、脚本、必要图标与技术文档。

当前国际服适配基线为 **1.58.0 / versionCode 7016 / arm64-v8a**，包名 `jp.goodsmile.touhoulostwordglobal_android`；**1.57.0 / 6728** 亦可构建（替换 `apk/` 下的 base 与 split，步骤见 [换数据包检查清单](integrated/docs/CHECKLIST-new-datapack.md)）。FPS 悬浮窗另保留日服 **1.71.1** 的构建入口；汉化与合并版仅针对国际服。合并版还支持**等长改名的共存版**（`-Pkg jp.goodsmile.touhoulostwordglobal_andr0id`，可与官方客户端并存），并带旧表清理、版本校验和「还原官方缓存」兜底，见 [共存版 ci3 记录](integrated/docs/BUILD-1.58.0-coexist-ci3.md)。

## 目录与选择

| 目录 | 内容 | 使用方式 |
|---|---|---|
| [cn-patch](cn-patch/README.md) | 汉化安装器源码、root 安装/还原脚本、数据规格与分析工具 | 只需要汉化；旧 LSPatch 模块由 Release 获取 |
| [unlock-FPS](unlock-FPS/README.md) | APK 内置悬浮窗源码、独立 root/ADB 工具 | 只需要帧率解锁 |
| [integrated](integrated/README.md) | 汉化首启安装器 + FPS 悬浮窗的合并构建 | 一个 APK，首启离线解包汉化数据，无需 root/LSPatch |

源码仓库不包含游戏原始安装包、汉化大数据包、生成的 APK/dex/class、反编译输出、设备缓存、第三方 SDK/ADB/R8，以及签名密钥。这些输入与工具需自行准备，见 [构建准备](docs/BUILDING.md)。原工作目录及安装包留在本地。

## 下载与安装

[Releases](https://github.com/xiake595/lostword-cn-patch/releases) 保留既有汉化发布；本次整理不发布新的二进制成品。**v1.3 / v1.4 / v1.5 是汉化数据版本**，并不代表 FPS 或合并版的版本。v1.3 对应游戏 1.57.0；v1.4、v1.5 适配 1.58.0（v1.5 为 2026-11-14 的完整版：431 个资源包 + 271 个剧情包 + 79 张主表，含任务/商店，不含 UnitMaster）。

- 汉化数据：v1.5 的 `lwlocal.zip`（适配 1.58.0）、`version.txt`；v1.4 仍可用于 1.58.0，v1.3 用于 1.57.0。旧手机模块：`LwLocal-1.4.1.apk` / `LwLocal-1.3.apk`。
- 只用汉化：见 [cn-patch 使用说明](cn-patch/README.md)。
- FPS 与合并版：按各目录 README 自行构建；GitHub 的“Download ZIP”仅含源码。

`lwlocal.zip` SHA-256：

| 版本 | SHA-256 | 大小 | 解包后 | 内容 |
|---|---|---|---|---|
| v1.5 | `72219c050b0dcb8f358d0ad999b73a61c0bc048ef3e2f1d8114d3acdd9ad87c5` | 691,904,867 B（659.9 MiB，合并版重打包；上游 `tlw-payload-v1.5.zip` 690,573,614 B / `4164d936…013f`） | 778,825,092 B | **79 张表 + 431 个资源包 + 271 个剧情包 + version.txt**；`__info` 由安装器生成 |
| v1.4 | `9b6f1c90269278b85d1bee80d7ff11aedd2e6b742673076d5fab5b92e9b2c7e2` | 378,134,402 B（360.6 MiB） | 438,036,025 B | **70 张表 + 345 个资源包（自带 345 个 `__info`）+ version.txt** |
| v1.3 | `a96657bfecd65a4eb1f84ea2055b927956c4ac8c29bcd66650217a1307030792` | 445,336,186 B（424.7 MiB） | 445,234,868 B | 84 个 master 文件（83 张表 + manifest.json）+ 345 个资源包 + version.txt |

合并版会为资源包生成 `__info`（`-1` / mtime / `1` / `__data`）；v1.4 自带的 `__info` 时间戳是打包时的固定值，v1.5 不带 `__info`，统一由安装器按 `__data` 的真实 mtime 生成。

## 当前行为与限制

- 合并版首启解包，后续按版本标记快速进入游戏；升级标记会触发重新安装汉化数据。修复了缺少 Unity `__info` 导致中文缓存被丢弃的问题，并提供悬浮窗“缓存修复”按钮。
- 安装器会记录本次写入的主表与资源包清单（`files/tlw_cn/installed.list`、`installed.bundles`），下次安装时清掉「上次写过、但新数据包已不含」的旧条目。**主表按大小校验**：只有文件大小仍等于当时写入值才删，游戏后来重新下载成官方版本的文件一律保留（避免「缺文件 → 主数据整包重下 → 覆盖汉化」）；旧格式清单（只有名字）不删。对更早的 v1.3/ci1 装机用内置 `assets/tlw_cn_legacy.txt` 兜底（同样按大小校验，且不含 UnitMaster）；数据包还会写入适配的 `-GameVersion`，与客户端 `versionName` 不符时拒绝解包。
- 悬浮窗新增「还原官方缓存」兜底：黑屏/进不去主界面时删掉安装器写过的汉化数据并跳过解包重启，由游戏重下官方数据；想恢复汉化再点「缓存修复」。解包失败界面另提供「跳过汉化，直接启动游戏」。
- FPS 悬浮窗支持设置目标帧率、还原默认、隐藏与拖动；实际帧率受屏幕刷新率、vsync、温控和设备性能影响。
- v1.5 覆盖：界面文本/图片、字体（方正雅宋 GBK）、绘卷、角色能力、技能/特性与 **79 张主表**（含任务与商店）与 **271 个剧情包**。**UnitMaster（角色名）暂不包含**：该表只要文件长度变化，进「伙伴」界面就会黑屏（更新说明：偏移 446656 处有 16 字节未知数据疑似校验值），因此角色名保持英文；「伙伴」界面 `Friend List` / `一健保护` / `告别` 等少量标签仍英文；任务卡片背景为国际服原生素材，无法替换。
- 1.58 新增的 `another`、`event78` 两个剧情篇章与派遣 UI 等仍有未翻译内容，见 [派遣 UI 分析](cn-patch/docs/LOCALIZATION-errand-ui.md)。
- 旧工作区结论已归档到 [旧知识库摘要](docs/legacy/KNOWLEDGE-DIGEST.md)；动手前先看其中「已被推翻的结论」。
- 本机相关配置放 `tlw.local.json`（不入 git），模板见 [tlw.local.example.json](tlw.local.example.json)。
- 重打包会改变签名。同包名无法直接覆盖官方客户端，卸载会删除本地数据；先确认引继方式。自行生成的签名也不能覆盖旧作者签名的补丁包。Google 登录可能受签名校验影响。
- 游戏更新后，可用[差异打包流程](cn-patch/docs/DATAPACK-MIGRATION.md)比较官方资源、复用未变条目并接入新版译文，再核对 APK、ABI 和 FPS 偏移。

整理记录与文件来源见 [仓库维护说明](docs/REPOSITORY.md)。
