# v1.5 汉化补丁：剧情「???」与旁白台词未汉化 —— 完整排查报告

> 排查日期：2026-11-15 ~ 2026-11-17
> 游戏版本：国际服 **1.58.0**（versionCode 7016）
> 补丁版本：**v1.5**（`tlw-payload-v1.5.zip`，690,573,614 B，
> SHA-256 `4164d936c79d781e9b29d459ee181d4de07ca81b9dfb783fa2391a43153c013f`）
> 运行环境：共存版 `jp.goodsmile.touhoulostwordglobal_andr0id`，marker `v1.5-20261114+ci2`
> 分析工具：UnityPy 1.21.3
> 核对结果：271 个剧情包 md5 与 Release **271/271 全部一致**（确认分析的就是实际运行的版本）

---

## 一、问题现象

剧情对话中，**大部分是中文，但说话人显示 `???` 或没有具体名字的旁白/独白，台词仍是英文**。

同一段对话里中英交替：

```
???   In a distant western country, fairies are perceived as spirits of mizuko—…
???   No, maybe they're children who aren't fully cognizant yet? Or those wh…
???   In any case, they are souls who got lost on the way to the Land of the…
妖梦   ………在说什么呢？                    ← 中文
???   Oh, nothing important. Pay it no mind.
```

后续还发现：**不只是 `???`，硬编码英文名的角色（`Youmu`、`Yukari`、`Marisa`、`Aya`、`You` 等）也一样**，
而且**同一个角色会中英名交替出现**：

```
Youmu   Youkai of the Abyss of Death and Rebirth—the sa…
Youmu   Then, the Netherworld was separated from the m…
妖梦    ………在说什么呢？                    ← 同一角色，上一句英文名，下一句中文名
???     H-Hold on a minute!
妖梦    （下一条）
```

## 二、根因

### 2.1 剧情 bundle 里并存两套结构不同的对话对象

用 UnityPy 读取 MonoBehaviour typetree，发现对话对象分为两类：

| 结构 | 字段 | 说明 |
|---|---|---|
| **A 型** | `m_attr` `m_emo` `m_text` **`m_ucid`** | 有对话 ID（ucid），可查 `UnitMaster` 得到角色名和立绘 |
| **B 型** | `m_attr` **`m_name`** `m_text` | **没有 `m_ucid`**、没有 `m_emo`；说话人名字直接硬编码在 `m_name` 里 |

示例（同一个 bundle `006662e3` 内）：

```
[A 型]
  字段: ['m_attr', 'm_emo', 'm_text', 'm_ucid']
  m_name=None  m_ucid=105901
  m_text='各位的灵魂正在演奏出怎样的旋律呢—！？'

[B 型]
  字段: ['m_attr', 'm_name', 'm_text']
  m_name="Kaguya's Voice"  m_ucid=None
  m_text='"Kaguya Horizon, reporting just in time! Mokou! I\'m going to entrust a…'
```

### 2.2 补丁只翻译了 A 型

全量统计（271 个剧情包）：

| 结构 | 条目数 | 中文 | 英文 | 中文覆盖率 |
|---|---|---|---|---|
| **A 型**（`m_ucid`） | 152,030 | 149,085 | 2,945 | **98.1%** |
| **B 型**（`m_name`） | **19,613** | **0** | **19,613** | **0%** |
| C 型（两者都有） | 0 | — | — | — |
| D 型（都没有） | 0 | — | — | — |

**B 型 19,613 条，一条都没翻**，分布在 **179 / 271** 个剧情包里。

### 2.3 推断的机制

翻译流水线看起来是**按 `m_ucid` 定位条目**的：

```python
if tt.get('m_ucid') in translation_table:      # 只认 m_ucid
    tt['m_text'] = translation_table[tt['m_ucid']]
```

B 型没有 `m_ucid`，`translation_table.get(None)` 取不到，**整类被静默跳过** ——
不报错、不记日志，所以不容易发现。

这也解释了为什么偏偏是 `???` 和旁白：游戏显示说话人名字有两条路径——

```
有 m_ucid  →  用 ucid 去 UnitMaster 查名字和立绘    （A 型）
无 m_ucid  →  直接用 m_name 字段的值                （B 型）
```

`???`、旁白、内心独白、`Mysterious Voice` 这些**本来就没有固定角色**，
无法查表，只能硬编码，天然落在 B 型。

### 2.4 B 型里最多的说话人

| 说话人 | 条数 | 说明 |
|---|---|---|
| `???` | 2,370 | 悬念式对白 |
| **`You`** | **1,571** | **玩家主角第一人称独白** |
| `Aya` | 350 | |
| `Yukari` | 347 | |
| `Marisa` | 279 | |
| `Youmu` | 274 | |
| `Wordsmith` | 274 | |
| `Merry` | 271 | |
| `Nitori` | 260 | |
| `Yuyuko` | 249 | |
| `Mysterious Box` | 129 | |
| `Me` / `Everyone` | 92 / 92 | |

`You` 那 1,571 条是**主角视角的叙述**，属于剧情主体。

## 三、附带发现

### 3.1 A 型也有 2,945 条英文（1.9%）

多是以下几类，**不算问题**：

- 纯标点/拟声：`……。`、`？？？`、`－－－－`
- `another` / `event78` 两个新篇章（Release 说明里已注明未翻）
- 少量漏翻

### 3.2 A 型里的中英混排是正常的

扫了「`m_text` 同时含中文和英文单词」的条目，前 15 条全是 A 型，
内容是**译者主动保留的专有名词**：

```
'克劳恩皮丝（CKN的样子）超·草根学生联合所属\n完全忘却了 自身使命。'
'这只兔子是Reisen。\n虽然很容易搞混，她是和铃仙同名的月兔。'
'No more problem！\nYes，早苗！'
'可是Miss早苗，\n想要成为救世主可不简单吧？'
'这不是\x1bh吗！\n因为你穿着cos服，我都没认出来是你。'
```

**这些不是 bug**，不要写进问题清单。

### 3.3 `m_text` 含控制字符

例如 `'\x1bm20请勿取材！'`、`'\x1bbH-Hold on!'`。
`\x1b` 是富文本/表情标记（`m20`、`b`、`c01`、`f02` 等），
翻译脚本必须**原样保留**这些转义，不能当普通字符处理。

## 四、验证：B 型修改可以生效

为确认「改 B 型 `m_text` 游戏会不会读」，做了一个最小实验：

1. 选 bundle `51a48962`（677 条 B 型），备份原文件
2. 用 UnityPy 把 677 条 B 型的 `m_text` 全部替换成可见标记 `【B型测试N｜说话人名】`
3. 写回设备，`__info` 按新 `__data` 的 mtime 重写，属主改回游戏 uid
4. 进游戏 → 剧情

结果：屏幕上显示 `【B型测试100｜Youmu】`、`【B型测试546｜Youmu】`。

**结论：**

| 问题 | 结果 |
|---|---|
| 改 B 型 `m_text` 游戏会读吗？ | ✅ 会，立刻生效 |
| 改 B 型会崩溃/黑屏吗？ | ❌ 不会 |
| 需要同时改 `m_name` 吗？ | 不需要，只改 `m_text` 就够 |
| 文件变大能接受吗？ | 能，Unity 缓存按目录名判定，不校验内容 |

**所以修复只需要在翻译流水线里加一条 B 型分支，游戏侧什么都不用改。**

## 五、修复建议

### 方案 1：流水线补一条 B 型分支（推荐）

```python
for obj in bundle.objects:
    tt = obj.read_typetree()
    if 'm_text' not in tt:
        continue
    if 'm_ucid' in tt:
        key = ('ucid', tt['m_ucid'])
    elif 'm_name' in tt:
        key = ('name', tt['m_name'], original_text)   # 联合键
    else:
        continue
    if key in translation_table:
        tt['m_text'] = translation_table[key]
        obj.save_typetree(tt)
```

B 型没有稳定 ID，需要用 **`(m_name, 原文全文)` 联合键**对齐 ——
因为同一说话人（比如 `???`）会有大量不同台词。

### 方案 2：按原文反查

如果语料库里有「英文原文 → 中文译文」的映射，直接对 B 型的 `m_text` 做原文匹配：

```python
if tt['m_text'] in en2cn:
    tt['m_text'] = en2cn[tt['m_text']]
```

风险：同一句英文在不同上下文可能该翻成不同中文，但剧情台词重复率低，可接受。

### 方案 3：先人工筛一遍

有几类 B 型可能**不该翻**，建议先分类确认：

| 类型 | 例子 | 处理建议 |
|---|---|---|
| 玩家名占位 | `You` | 需确认是否含玩家自定义名，翻了可能破坏占位符 |
| 氛围型 | `Mysterious Voice`、`Chorus` | 可能是有意保留的悬念设计 |
| 纯标点 | `...`、`"Ugh...!"` | 不需要翻 |
| 正常台词 | 其余大部分 | 应翻 |

## 六、复现脚本（上游可直接跑）

```python
import UnityPy, os, re

BASE = "payload/story"          # 解压 tlw-payload-v1.5.zip 后的路径
def has_cn(s):
    return bool(re.search(r'[\u4e00-\u9fff]', s or ''))

hits = 0
for fn in sorted(os.listdir(BASE)):
    if not fn.endswith('.bundle'):
        continue
    env = UnityPy.load(os.path.join(BASE, fn))
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        tt = obj.read_typetree()
        tx = tt.get('m_text')
        if not isinstance(tx, str) or not tx.strip():
            continue
        # B 型：有 m_name、无 m_ucid，且文本没中文
        if 'm_name' in tt and 'm_ucid' not in tt and not has_cn(tx):
            hits += 1
            if hits <= 10:
                print(fn[:8], repr(tt['m_name']), repr(tx[:60]))

print("B 型未翻译条目总数:", hits)
```

**实测输出：`19613`**（与本次统计一致）。

## 七、统计汇总

| 指标 | 数值 |
|---|---|
| 剧情包总数 | 271 |
| 受影响包数 | **179**（66%） |
| 100% 中文的包 | 14 |
| 中英混合的包 | 256 |
| 全英文的包 | 0 |
| A 型总条目 | 152,030 |
| A 型已翻 | 149,085（98.1%） |
| **B 型总条目** | **19,613** |
| **B 型已翻** | **0（0%）** |

## 八、结论

1. **不是安装问题**：271 个剧情包 md5 与 Release 全部一致
2. **不是游戏问题**：A 型 98.1% 正常显示中文
3. **是翻译流水线的问题**：B 型（有 `m_name`、无 `m_ucid`）整类 19,613 条未处理
4. **可以修**：实测改 B 型 `m_text` 游戏立刻生效，不崩溃
5. **修法明确**：流水线加一条 `elif 'm_name' in tt` 分支即可

---

## 附：本次排查的产物

| 文件 | 说明 |
|---|---|
| `docs/REPORT-v15-story-btype-missing.md` | 首版报告（`???` 场景） |
| `docs/REPORT-v15-story-btype-missing-addendum.md` | 补充（`Youmu` 场景、中英混排拆解） |
| `docs/VERIFY-v15-btype-fix-feasible.md` | 实机验证报告（改 B 型能生效） |
| `docs/screenshots-v15-test/01-btype-patch-works.png` | 验证截图（`【B型测试100｜Youmu】`） |

**设备状态**：所有测试改动已恢复原状，两个测试包 md5 均与备份一致，游戏正常运行。
