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
   & "D:\...\aapt2.exe" dump badging apk\<ver>\base.apk | Select-String "launchable-activity"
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
cd tlw\TLW-cn-fps-project
powershell -NoProfile -ExecutionPolicy Bypass -File .\build-local.ps1 `
  -BaseApk apk\1580\base.apk `
  -SplitApk apk\1580\split_arm64.apk `
  -CnZip assets\lwlocal-v1.4.zip `
  -CnVersion "v1.4-20261110b+ci2" `
  -Out out\TLW-global-1.58.0-cn-fps-v14c2.apk
```

## 四、出包后必须验的

```powershell
$apk = "out\TLW-global-1.58.0-cn-fps-v14c2.apk"
$bt  = "C:\Users\Quan\Documents\deepseek-harness\default-workspace\tlw\lwmod-adapt\sdk\bt\android-14"

# 1) 包名 / versionCode / launcher / ABI
& "$bt\aapt2.exe" dump badging $apk | Select-String "^package:|^launchable-activity:|^native-code:"

# 2) 签名
& "$bt\apksigner.bat" verify --print-certs $apk | Select-Object -First 2

# 3) 对齐
& "$bt\zipalign.exe" -c -p 4 $apk ; "align=$LASTEXITCODE"

# 4) 内置数据包是不是新的那份（大小要对上）
python -c "import zipfile; z=zipfile.ZipFile(r'$apk'); i=z.getinfo('assets/lwlocal.zip'); print('lwlocal',i.file_size,'stored' if i.compress_type==0 else 'DEFLATED'); print('version',z.read('assets/tlw_cn.version'))"
```

## 五、上机后必须看的三条日志

```
TlwCn : extract done: entries=… seen=… master=… bundles=… cacheInfo=… packagedInfo=… prunedMaster=… prunedBundles=… version=…
TlwCn : game activity started: …
TlwFps: attach base=0x… views=… tfr=0x… writable=true via 内置/缓存/扫描 <ver>
```

- `seen`、`entries`、`bytes` 应分别等于 APK 内 `assets/tlw_cn.stats` 的三项
- `version` 应等于 APK 内 `assets/tlw_cn.version`。差异包的安装标记会带数据包 SHA-256 前缀
- `via` 最好是 `内置 <ver>` 或 `缓存 <ver>`；如果是 `扫描` 说明 `KNOWN_VER` 没加，如果是 `回退` 说明偏移失效

## 六、踩过的坑（别再踩）

| 坑 | 现象 | 解法 |
|---|---|---|
| ZIP 路径或条目不符合格式 | 构建校验失败 | 用 `datapack.py inspect` 检查异常条目后重新打包 |
| APK 版本与差异包目标不匹配 | 构建校验失败 | 核对基线快照和原始 APK 的版本及构建号 |
| 数据包 master 数量变少但没清旧表 | **商店/任务面板黑屏**（NullReferenceException） | ci2 起有 `pruneStale` 自动清；更早版本要手动删 |
| PS 5.1 下跑 `build-cn.ps1` 原件 | `NameError: name 'wb' is not defined` | 用 `build-local.ps1` 包装（它会替换那一行） |
| 本机没有标准 SDK 根 | `Android SDK not found` | `build-local.ps1` 会用 `..\lwmod-adapt\sdk` 拼临时根 |
| `build-local.ps1` 存成无 BOM 的 UTF-8 | 脚本里中文变乱码、解析报错 | 存成 **UTF-8 with BOM** |
