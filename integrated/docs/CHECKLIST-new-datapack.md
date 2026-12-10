# 换数据包 / 换版本时的检查清单

从旧版迁移汉化时先走[差异打包流程](../../cn-patch/docs/DATAPACK-MIGRATION.md)。下面的 1.58.0 / v1.4 命令是历史示例，出包须替换为当前实际输入。

## 一、检查 `lwlocal.zip`

构建脚本会检查 ZIP 布局，并将读取条目数、安装条目数和落盘字节数写入 `assets/tlw_cn.stats`。可在构建前独立预检：

```powershell
python ..\cn-patch\tools\datapack.py inspect assets\lwlocal.zip
```

条目数包含版本文件及旧包自带的 `__info`。安装数忽略会被重新生成的 `__info`，落盘字节不含版本文件。差异包按 ZIP 注释标明目标版本，并在出包时校验 APK。旧包使用构建参数 `-GameVersion` 和 `-CnVersion`。

## 二、换游戏版本（base.apk / split）必做的

1. 换 `apk\<ver>\base.apk` + `split_arm64.apk`
2. **确认启动 Activity 名**：
   ```powershell
   & "$((Get-TlwSetting 'toolchain.sdk'))\build-tools\35.0.0\aapt2.exe" dump badging apk\<ver>\base.apk | Select-String "launchable-activity"
   ```
   如果入口类名变了，更新 `-OldActivity` 和 `CnSetupActivity.GAME_ACTIVITY`，并同步两处安装器源码。
3. **确认 `targetFrameRate` 偏移还有效**：
   ```powershell
   python tools\check_offset.py apk\<ver>\split_arm64.apk
   ```
   输出 `value=-1 OK` 才算过；不是的话要更新 `UnityFps.OFF_TFR_KNOWN`
4. **`KNOWN_VER` 加新版本号**（`src\tlw\fps\UnityFps.java`）
   不加也能用（会走 `scan()` 现场找），但每次启动多几百毫秒

## 三、出包命令

```powershell
cd integrated
$env:TLW_KEYSTORE_PASSWORD = '<keystore password>'   # 本机密码，不写进仓库
pwsh -NoProfile -File .\build-cn.ps1 `
  -Pkg "jp.goodsmile.touhoulostwordglobal_andr0id" `
  -Label "TLW CN FPS Mod!" `
  -Authority "tlw.fps.cn.coexist" `
  -Out "out\TLW-global-1.58.0-cn-fps-coexist.apk"
```

参数含义见 `build-cn.ps1` 头部注释；机器相关的 adb/SDK/JDK 路径走 `tlw.local.json`。
