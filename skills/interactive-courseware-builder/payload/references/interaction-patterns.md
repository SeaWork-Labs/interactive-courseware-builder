# 互动编排模式库

用于第 3 步「互动编排」：先按教学目标动词选题型，再按学科套用常见范式，最后检查节奏。

## 1. 目标动词 → 互动类型

| 目标层级 | 典型动词 | 首选互动 | 备选 |
|---|---|---|---|
| 识记 | 认识、说出、读写、记住 | flipcards、match、judge | choice、fill |
| 理解 | 解释、区分、举例、归纳 | categorize、animation + choice | pick、hotspot |
| 应用 | 计算、运用、解决 | fill（numeric）、choice（情境） | sort（解题步骤） |
| 分析 | 比较、排序、找出原因 | sort、categorize、hotspot | choice 多选 |
| 评价 | 判断对错、说明理由 | judge + explain、choice + optionFeedback | callout think + reveal |
| 过程/现象 | 观察、经历、体会 | animation | figure + hotspot |

## 2. 学科常用范式

| 学科 | 讲解演示 | 高频互动 |
|---|---|---|
| 数学 | wedge 画分数/钟面/统计图；rect 画线段图、面积；动画展示平移、折叠、拼组 | fill(numeric) 计算、sort 大小排序、categorize 按性质分类、hotspot 选图形 |
| 语文 | text 范文片段；callout 写法提示 | pick 找词句（动词、修辞、错别字）、sort 句子/段落排序、match 词语与释义、categorize 近反义词 |
| 英语 | flipcards 单词；text 对话 | match 单词-释义/图片、fill 词形变化、sort 连词成句（horizontal）、pick 找出语法点 |
| 科学/物理 | animation 实验过程、状态变化、受力 | sort 实验步骤、categorize 物质分类、hotspot 点选装置部件、choice 预测现象 |
| 化学 | animation 粒子模型、反应前后 | match 化学式-名称、categorize 物质类别、fill 配平系数 |
| 生物 | figure 结构图（group 分部件） | hotspot 点选器官/结构、match 结构-功能、sort 生命周期 |
| 地理 | figure 简化示意图（不画国界地图） | hotspot 点选区域、categorize 气候/地形归类 |
| 历史 | figure 时间轴（line + text） | sort 事件时间顺序、match 人物-事件 |
| 道德与法治 / 综合实践 | text 情境案例 | judge 行为判断、categorize 对/不对的做法、callout think 讨论 |
| 信息科技 / AI | animation 流程、数据流 | sort 算法步骤、categorize 输入/处理/输出、judge 常见误解 |

地图类内容不要绘制国界、行政区划，只用示意性的形状与文字标注。

## 3. 单个知识点的标准节奏

```
导入（text 或 callout think，1 个问题引发好奇）
  → 演示（animation 3-6 步，或 figure）
  → 归纳（callout key，一句话结论）
  → 基础练习 level 1 × 2（不同题型）
  → 提升 level 2 × 1
  → 挑战 level 3 × 0-1（生活情境 / 反例）
```

- 同一节内相邻两题不要用同一题型。
- 每节至少一个需要「动手」的互动（拖拽、点选、动画），避免全是选择题。
- 易错点用 callout warn 提前点出，再用题目检验。

## 4. 整课结构

```
[自动] 封面：目标 + 学习路线
知识点 1..n（kind: knowledge，每节 6-12 分钟）
闯关小测（kind: quiz，5-8 题，三档难度都有，题型混合）
课堂小结（kind: summary，flipcards + callout think/life 迁移任务）
[自动] 学习报告
```

## 5. 动画设计要点

- 一步只变化一处，配一句 caption；讲解细节写在 narration。
- 先放结构（全部元素，必要的设为 opacity 0），再用 steps 逐步「显现 / 移动 / 变色 / 生长」。
- 移动扇形：沿扇形角平分线方向平移 8-14 个单位，形成「拿出来」的效果。
  角平分线方向 θ（0° 为 12 点、顺时针）：tx = sin θ × d，ty = −cos θ × d。
- 生长：rect 初始 w 或 h 为 0；wedge 初始 end 等于 start。
- 对比：两组图形上下或左右并排，最后一步用虚线（dash）或结论文字收束。
- 场景宽 600-640、高 260-340 在手机上可读性最好；文字 size ≥ 20。

## 6. 干扰项与反馈写法

- 干扰项来自真实的典型错误（如「分母大的分数就大」），而不是随便编的错误答案。
- optionFeedback 点出错误想法本身：「4 比 3 大，但 $1/4$ 比 $1/3$ 小哦」，而不是「错误」。
- explain 讲清「为什么」，一般 1-2 句；hint 只给思考方向，不直接给答案。
