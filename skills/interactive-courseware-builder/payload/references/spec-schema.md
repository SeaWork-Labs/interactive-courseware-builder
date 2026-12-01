# 课件内容 JSON 规格（spec）

课件 = 一个 JSON 文件。`scripts/build_courseware.py` 校验后注入运行时，产出单文件 HTML。
完整可运行样例：@templates/example-math-g3-fraction.json（三年级数学，覆盖全部块类型）。

## 目录

1. 顶层结构
2. meta / settings
3. sections（小节）
4. 富文本语法
5. 讲解类块：text / callout / figure / flipcards / animation
6. 互动题通用字段
7. 互动题：choice / judge / fill / sort / categorize / match / pick / hotspot
8. scene 场景图形（figure / animation / hotspot 共用）

---

## 1. 顶层结构

```json
{
  "meta": { ... },
  "settings": { ... },
  "sections": [ { "title": "...", "blocks": [ ... ] } ]
}
```

运行时会自动加一页「课程封面」（取自 meta）和最后一页「学习报告」，不需要在 sections 里写。

## 2. meta / settings

| 字段 | 必填 | 说明 |
|---|---|---|
| meta.title | 是 | 课题，例：认识几分之一 |
| meta.subject | 是 | 学科 |
| meta.grade | 是 | 年级原文，例：三年级 / 初二 / 高一。脚本据此推断学段 |
| meta.stage | 否 | 强制指定学段：preschool / primary-low / primary-mid / primary-high / junior / senior |
| meta.subtitle | 否 | 封面副标题，一句话 |
| meta.objectives | 建议 | 教学目标数组，2-4 条，用学生能看懂的话 |
| meta.duration | 否 | 课时（分钟） |
| meta.textbook | 否 | 教材版本与单元 |
| settings.theme | 否 | playful 童趣手帐 / fresh 清新简约 / academic 学术蓝 / chalk 黑板。缺省按学段推荐 |
| settings.difficulty | 否 | 打开时的默认难度：basic / standard / challenge，缺省 standard |
| settings.teacherMode | 否 | true 时默认开启教师模式（显示讲稿、随时看答案） |
| settings.fontSize | 否 | s / m / l |
| settings.sound | 否 | 答题音效，缺省 true |
| settings.lockPrefs | 否 | true 时不读取浏览器保存的偏好，每次打开都是设定值 |

## 3. sections（小节）

```json
{
  "id": "kp1",
  "kind": "knowledge",
  "title": "先学会「平均分」",
  "goal": "分清什么是平均分",
  "minutes": 8,
  "teacherNote": "讲解稿，多段用 \\n 分隔",
  "blocks": [ ... ]
}
```

- `kind`：intro 导入 / knowledge 知识点（默认）/ practice 练习 / quiz 闯关小测 / summary 小结。决定左侧目录的标签文字（知识点 1、闯关小测…），quiz 节底部会显示一次答对统计。
- `teacherNote`：教师讲稿。教师模式下显示在节首，同时写进讲稿 Markdown。写「怎么讲、在哪停、常见错误怎么纠」，不要复述课件文字。
- `label`：可选，覆盖自动标签。

## 4. 富文本语法

所有 `body / prompt / options / explain / hint / caption / narration / 卡片文字` 均支持：

| 写法 | 效果 |
|---|---|
| `**重点**` | 主题色加粗 |
| `==高亮==` | 底色高亮 |
| `$1/4$` | 上下排版的分数（仅限 整数/整数） |
| `$x^2$`、`$a_1$`、`$H_{2}O$` | 斜体公式，支持上标 ^、下标 _ |
| 换行 `\n` | 分段 |
| 行首 `- ` | 无序列表 |

scene 内的 SVG 文字不支持富文本，分数直接写 `1/4`。

## 5. 讲解类块

### text 讲解

```json
{ "type": "text", "title": "可选小标题", "body": "讲解正文" }
```

### callout 提示框

```json
{ "type": "callout", "tone": "key", "title": "可选", "body": "...", "reveal": "可选：点「看看答案」才显示的内容" }
```

tone：tip 小贴士 / key 重点 / warn 易错提醒 / example 例子 / think 想一想（常配 reveal）/ life 生活中的例子。

### figure 静态示意图

```json
{ "type": "figure", "title": "可选", "scene": { ... }, "caption": "图注" }
```

### flipcards 翻翻卡（复习、概念回顾、单词记忆）

```json
{ "type": "flipcards", "title": "可选", "cards": [ { "front": "问题/词语", "back": "答案/释义" } ] }
```

### animation 分步动画演示

```json
{
  "type": "animation", "id": "anim-1", "title": "动画标题",
  "scene": { "width": 600, "height": 300, "elements": [ ... ] },
  "steps": [
    { "caption": "第 1 步标题", "narration": "讲解文字" },
    { "caption": "...", "set": { "元素id": { "tx": 14, "fill": "a1", "opacity": 1 } }, "duration": 750, "hold": 2600 }
  ]
}
```

- 第 k 步的画面 = 初始画面 + 第 1..k 步所有 `set` 的累积。所以后退一步会准确回到上一步的状态。
- 数值属性（x、y、w、h、r、cx、cy、tx、ty、rotate、scale、opacity、start、end、x1..y2、size、sw 等）自动补间；颜色渐变；文字 `text` 与 `d / points` 直接切换。
- `duration` 补间时长 ms（默认 750），`hold` 自动播放时停留 ms（默认 2600）。
- 让元素「出现」：初始 `opacity: 0`，某步 `set` 为 1。让矩形「长出来」：初始 `w: 0`，某步设目标宽度。
- 学生点到最后一步即记为「已观看」，计入本节进度。
- 建议 3-6 步，每步一个变化 + 一句讲解。

## 6. 互动题通用字段

| 字段 | 说明 |
|---|---|
| id | 建议填写，稳定的 id 让学习记录在重新构建后仍有效 |
| level | 1 基础（默认）/ 2 提升 / 3 挑战。课件内难度：基础只显示 1；标准显示 1-2；挑战显示 1-3 |
| prompt | 题干（必填） |
| hint | 提示：基础难度一开始可点、答错 1 次自动弹出；挑战难度答错后才开放 |
| explain | 解析：答对或查看答案后显示（强烈建议每题都写） |
| howto | 覆盖默认的「操作提示」文字（一般不用写，运行时按题型自动给出） |
| title | 可选小标题 |

判分与反馈由运行时统一处理：即时对错、错误细节（如「选对了 2 个，还漏了 1 个」）、答错 2 次（挑战 3 次）后开放「看答案」、教师模式随时可看答案、学习报告统计一次答对率。

## 7. 互动题

### choice 单选 / 多选

```json
{ "type": "choice", "prompt": "...", "options": ["A 文本", "B 文本", "C 文本"],
  "answer": 0, "multiple": false, "columns": 2, "shuffle": false,
  "optionFeedback": ["", "选 B 时的针对性提示", "选 C 时的针对性提示"] }
```

- `answer`：下标（从 0 开始）；多选写数组并加 `"multiple": true`。
- 单选点击即判分；多选点「检查答案」。
- `optionFeedback` 与 options 等长，正确项写空串。干扰项的针对性反馈是本课件区别于普通题库的关键，尽量写。

### judge 判断

```json
{ "type": "judge", "statement": "要判断的说法", "answer": false }
```

### fill 填空

```json
{ "type": "fill", "prompt": "...", "text": "平均分成 4 份，每份是它的 [[1]]，读作 [[2]]。",
  "blanks": [ { "answers": ["1/4"], "numeric": true }, { "answers": ["四分之一"] } ] }
```

- 空位写 `[[1]] [[2]]…`，与 blanks 一一对应。blanks 简写：`"5"` 或 `["5","五"]`。
- 判分自动忽略首尾空格、全半角差异、大小写、末尾句号。
- `numeric: true`：按数值判等，`1/2`、`0.5`、`50%`、`二分之一`、`2/4` 都算对；`tolerance` 设误差。
- 文字类答案把所有可接受的说法都列进 answers（同义词、有无单位）。

### sort 拖拽排序

```json
{ "type": "sort", "prompt": "...", "items": ["按正确顺序书写", "第二", "第三"],
  "orientation": "horizontal", "ends": ["最小", "最大"] }
```

- items 按正确顺序写，运行时自动打乱（保证不与答案相同）。
- vertical（默认）适合步骤、时间线、句子排序；horizontal 适合短词、数字。
- 支持拖动或「点两张交换」。

### categorize 拖拽归类

```json
{ "type": "categorize", "prompt": "...",
  "buckets": [ { "id": "big", "label": "比 $1/5$ 大" }, { "id": "small", "label": "比 $1/5$ 小", "capacity": 0 } ],
  "items": [ { "text": "$1/2$", "bucket": "big" }, { "text": "干扰卡", "bucket": null } ] }
```

- `bucket: null` 的卡片为干扰项，正确做法是留在卡片池中。
- capacity 为 0 表示不限数量。

### match 拖拽配对

```json
{ "type": "match", "prompt": "...",
  "pairs": [ { "left": "平均分成 2 份，取 1 份", "right": "$1/2$" } ],
  "distractors": ["$2/1$"] }
```

左侧固定，学生把右侧卡片拖到对应空位（每个空位只能放 1 张，放入新卡会把旧卡换出）。

### pick 点选

```json
{ "type": "pick", "prompt": "点出句子里所有的动词。",
  "text": "小明|*跑|进|教室|，|*拿|起|书|*读|了|起来|。", "display": "inline" }
```

- 用 `|` 切分片段，`*` 开头为正确项；纯标点片段不可点。
- display：inline（默认，嵌在句子里，适合语文、英语）/ chips（独立卡片，适合数字、词语集合）。

### hotspot 图中点选

```json
{ "type": "hotspot", "prompt": "...", "scene": { ... },
  "targets": ["g1", "g2", "g3", "g4"], "answer": ["g1", "g3"], "answerLabel": "图①和图③", "multiple": true }
```

- targets 为可点击的场景元素 id（通常是 group），answer 为正确的子集。
- 单个答案且未设 multiple 时，点击即判分。
- `answerLabel` 仅用于讲稿里描述答案。

## 8. scene 场景图形

```json
{ "width": 600, "height": 300, "alt": "无障碍描述", "elements": [ ... ] }
```

坐标系左上角为原点，单位为 viewBox 单位，会按容器宽度自适应缩放（手机上同样完整显示）。

| shape | 关键属性 |
|---|---|
| rect | x, y, w, h, radius（圆角） |
| circle | cx, cy, r |
| ellipse | cx, cy, rx, ry |
| line | x1, y1, x2, y2 |
| arrow | x1, y1 → x2, y2（箭头指向 x2,y2），head 箭头大小 |
| polygon / polyline | points：`"0,0 10,0 5,8"` 或 `[[0,0],[10,0],[5,8]]` |
| path | d |
| wedge | 扇形 cx, cy, r, start, end（角度，0° 在 12 点方向，顺时针），ir 内半径（环形）。分数、饼图、钟面的利器 |
| text | x, y, text, size, anchor（middle 默认 / start / end）, weight |
| group | children：[...]，整体平移/点选 |

通用属性：`id`、`fill`、`stroke`、`sw`（线宽）、`dash`（虚线 "6 6"）、`opacity`、`tx / ty`（平移）、`rotate`（度）、`scale`、`ox / oy`（旋转缩放中心，默认取图形中心）。

颜色优先使用主题色名，切换风格时自动适配（黑板主题下 ink 为粉笔白、paper 为板面绿）：

`primary` `accent` `ok` `bad` `warn` `ink` `muted` `paper` `line2` `soft` `primary-soft` `accent-soft` `ok-soft` `bad-soft`，以及分类色板 `a1`–`a6`。
也可写十六进制色值，但切换主题时不会变化，慎用。

默认值：文字填 ink；line / arrow 描边 ink；其他形状填 soft、无描边。
