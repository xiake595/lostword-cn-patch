# 官方基线 1.58.0（冻结于 2026-12-10）

本目录保存国际服 **1.58.0 / 7016** 的干净官方数据快照，供 `datapack.py pack --old-snapshot`
做跨版本差异打包时使用。**数据取自未打补丁的官方客户端**，不含任何汉化文件。

## 采集来源

| 项目 | 值 |
|---|---|
| 采集环境 | MuMu 模拟器（Android 15，KernelSU root），官方包未装任何补丁 |
| 包名 | `jp.goodsmile.touhoulostwordglobal_android` |
| versionName / versionCode | `1.58.0` / `7016` |
| ABI | arm64-v8a |
| 采集时间 | 2026-12-10 |
| 官方安装包 SHA-256 | `base.apk` = `776CBDAF3F156BD52ACDEC880FFA51A39C3E4B91F146E83C667C177073E705CE`；`split_arm64.apk` = `2C3A8393BA1A4BDAAF689B4D6C7FF92A82F7A736A9CF827E2BEF005C6B31BBD4` |

## 数据规模

| 位置 | 内容 | 数量 | 字节 |
|---|---|---|---|
| `files/cache/` | 主表（32 位十六进制文件名，平铺） | 1,129 | 421,332,262 |
| `files/UnityCache/Shared/` | 资源包 `__data`（`<container>/<key>/__data`） | 4,868 | 1,469,721,601 |
| 合计 | | 5,997 | 1,891,053,863 |

## 快照文件

`snapshot.json`（format 1）只记录上述 5,997 个文件的 SHA-256，不包含文件本体：

- `game`: `{"version": "1.58.0", "version_code": 7016}`
- `files`: 5,997 条，键为 `master/<32hex>` 或 `bundles/<32hex>/<32hex>/__data`
- `dependencies`: `{}`（本版未提供依赖清单；需要时按 `DATAPACK-MIGRATION.md` 补 `dependencies.json` 后重跑 snapshot）
- SHA-256：`8E701F4077E0B8C87922389FC15924D0BFD131B34F378C8DD9E2F24F07192781`

## 用法

新版本官方数据就绪后，把它 snapshot 成 `new.json`，直接用本文件作为旧基线：

```powershell
python .\cn-patch\tools\datapack.py pack `
  --old-snapshot .\cn-patch\baselines\1.58.0\snapshot.json `
  --new-snapshot .\out\new\snapshot.json `
  --previous .\integrated\assets\lwlocal.zip `
  --cn-version v1.6-preview --out-dir .\out\migration --report-only
```

完整流程见 [`DATAPACK-MIGRATION.md`](../../docs/DATAPACK-MIGRATION.md)。

## 备注

- 文件本体（约 1.8 GB）不入库；需要复现时从对应版本的官方客户端重新提取，
  按 `DATAPACK-MIGRATION.md` 第 1 节执行即可。
- 该快照只覆盖 `files/cache` 与 `UnityCache/Shared`。`il2cpp`、`Unity/local.*` 等
  与汉化无关的目录不参与差异打包。
