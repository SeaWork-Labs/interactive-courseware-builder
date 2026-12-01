#!/usr/bin/env python3
"""
build_courseware.py - 校验课件内容 JSON，并把它注入运行时模板，产出单文件 HTML 课件 + 教师讲稿 Markdown。

用法:
  python3 build_courseware.py SPEC.json [-o OUT_DIR] [--theme playful|fresh|academic|chalk]
                              [--difficulty basic|standard|challenge] [--teacher] [--lock-prefs]
                              [--check] [--strict] [--no-guide] [--name 文件名]

  --check       只做校验，不输出文件
  --strict      警告也视为失败（交付前建议加上）
  --theme / --difficulty / --teacher  覆盖 spec.settings 中的默认值（重新生成不同版本时用）
  --lock-prefs  课件内不读取浏览器里保存的偏好（保证打开就是设定的风格/难度）

仅依赖 Python 标准库。
"""
import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "templates" / "runtime.html"

THEMES = {"playful", "fresh", "academic", "chalk"}
DIFFS = {"basic", "standard", "challenge"}
INTERACTIVE = {"choice", "judge", "fill", "sort", "categorize", "match", "pick", "hotspot"}
STATIC = {"text", "callout", "figure", "flipcards", "animation"}
SHAPES = {"rect", "circle", "ellipse", "line", "arrow", "polygon", "polyline", "path", "text", "wedge", "group"}
TONES = {"tip", "key", "warn", "example", "think", "life"}
SEC_KINDS = {"intro", "knowledge", "practice", "quiz", "summary"}

# 学段规则：text=单个讲解块字数上限，prompt=题干字数上限，options=选项数上限，blanks=单题空数上限
STAGES = {
    "preschool":    {"name": "学前",     "text": 60,  "prompt": 25,  "options": 3, "blanks": 1, "theme": "playful"},
    "primary-low":  {"name": "小学低段", "text": 120, "prompt": 40,  "options": 3, "blanks": 2, "theme": "playful"},
    "primary-mid":  {"name": "小学中段", "text": 200, "prompt": 60,  "options": 4, "blanks": 3, "theme": "playful"},
    "primary-high": {"name": "小学高段", "text": 280, "prompt": 80,  "options": 4, "blanks": 4, "theme": "fresh"},
    "junior":       {"name": "初中",     "text": 400, "prompt": 120, "options": 5, "blanks": 5, "theme": "academic"},
    "senior":       {"name": "高中",     "text": 600, "prompt": 160, "options": 6, "blanks": 6, "theme": "academic"},
}
BANNED = ["中考", "高考", "冲刺", "提分", "刷题", "押题", "必考", "秒杀", "满分秘籍", "抢跑"]
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF\uFE0F]")
BLANK_RE = re.compile(r"\[\[(\d+)\]\]|\{\{(\d+)\}\}")  # 空位写法 [[n]]，兼容旧写法
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def infer_stage(grade: str) -> str:
    g = str(grade or "")
    if re.search(r"幼|学前|大班|中班|小班", g):
        return "preschool"
    m = re.search(r"高([一二三])|高中", g)
    if m:
        return "senior"
    m = re.search(r"初([一二三])|初中", g)
    if m:
        return "junior"
    m = re.search(r"(\d{1,2})\s*年级", g) or re.search(r"([一二三四五六七八九])\s*年级", g)
    if m:
        n = m.group(1)
        n = int(n) if n.isdigit() else CN_NUM[n]
        if n <= 2:
            return "primary-low"
        if n <= 4:
            return "primary-mid"
        if n <= 6:
            return "primary-high"
        if n <= 9:
            return "junior"
        return "senior"
    if "小学" in g:
        return "primary-mid"
    return "primary-high"


def plain(s) -> str:
    s = str(s or "")
    s = re.sub(r"\$(\d+)/(\d+)\$", r"\1/\2", s)
    s = BLANK_RE.sub("__", s)
    s = re.sub(r"[*=$|]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def count(s) -> int:
    """按学段字数规则计数：去掉空白后的字符数。"""
    return len(re.sub(r"\s+", "", plain(s)))


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def err(self, where, msg):
        self.errors.append(f"[错误] {where}: {msg}")

    def warn(self, where, msg):
        self.warnings.append(f"[提醒] {where}: {msg}")


def collect_scene_ids(elements, ids, rep, where):
    for e in elements or []:
        shape = e.get("shape", "rect")
        if shape not in SHAPES:
            rep.err(where, f"未知图形 shape={shape}，可选 {sorted(SHAPES)}")
        if e.get("id"):
            if e["id"] in ids:
                rep.err(where, f"场景元素 id 重复：{e['id']}")
            ids.add(e["id"])
        if shape == "group":
            collect_scene_ids(e.get("children"), ids, rep, where)


def check_scene(scene, rep, where):
    if not isinstance(scene, dict) or not scene.get("elements"):
        rep.err(where, "缺少 scene.elements")
        return set()
    ids = set()
    collect_scene_ids(scene["elements"], ids, rep, where)
    return ids


def validate(spec: dict) -> tuple:
    rep = Report()
    meta = spec.get("meta") or {}
    for k in ("title", "subject", "grade"):
        if not meta.get(k):
            rep.err("meta", f"缺少必填字段 {k}")
    stage = meta.get("stage") or infer_stage(meta.get("grade"))
    if stage not in STAGES:
        rep.err("meta.stage", f"未知学段 {stage}")
        stage = "primary-high"
    rule = STAGES[stage]
    if not meta.get("objectives"):
        rep.warn("meta", "缺少 objectives（教学目标），封面和报告页将不显示目标")

    st = spec.get("settings") or {}
    if st.get("theme") and st["theme"] not in THEMES:
        rep.err("settings.theme", f"{st['theme']} 不在 {sorted(THEMES)}")
    if st.get("difficulty") and st["difficulty"] not in DIFFS:
        rep.err("settings.difficulty", f"{st['difficulty']} 不在 {sorted(DIFFS)}")

    secs = spec.get("sections") or []
    if not secs:
        rep.err("sections", "至少需要 1 个小节")
    seen_ids = set()
    levels_used = set()
    has_quiz = False
    all_text = json.dumps(spec, ensure_ascii=False)

    for si, sec in enumerate(secs, 1):
        sw = f"第{si}节「{sec.get('title', '?')}」"
        kind = sec.get("kind", "knowledge")
        if kind not in SEC_KINDS:
            rep.err(sw, f"kind={kind} 不在 {sorted(SEC_KINDS)}")
        if kind == "quiz":
            has_quiz = True
        if not sec.get("title"):
            rep.err(sw, "缺少 title")
        if not sec.get("teacherNote"):
            rep.warn(sw, "缺少 teacherNote（讲解稿），教师模式和讲稿文档里会空缺")
        blocks = sec.get("blocks") or []
        if not blocks:
            rep.err(sw, "blocks 为空")
        core_interactive = 0
        for bi, b in enumerate(blocks, 1):
            t = b.get("type")
            bw = f"{sw} 第{bi}块({t})"
            if t not in INTERACTIVE | STATIC:
                rep.err(bw, f"未知类型，可选 {sorted(INTERACTIVE | STATIC)}")
                continue
            bid = b.get("id")
            if bid:
                if bid in seen_ids:
                    rep.err(bw, f"id 重复：{bid}")
                seen_ids.add(bid)
            lv = b.get("level", 1)
            if lv not in (1, 2, 3):
                rep.err(bw, "level 只能是 1/2/3")
            levels_used.add(lv)
            if t in INTERACTIVE:
                if lv == 1:
                    core_interactive += 1
                prompt = b.get("prompt") or b.get("statement")
                if not prompt:
                    rep.err(bw, "缺少 prompt（题干）")
                elif count(prompt) > rule["prompt"]:
                    rep.warn(bw, f"题干 {count(prompt)} 字，超过{rule['name']}建议上限 {rule['prompt']} 字")
                if not b.get("explain"):
                    rep.warn(bw, "缺少 explain（答后解析），即时反馈只会显示对错")
                if not b.get("hint"):
                    rep.warn(bw, "缺少 hint（提示）")

            if t == "choice":
                opts = b.get("options") or []
                if len(opts) < 2:
                    rep.err(bw, "options 至少 2 个")
                if len(opts) > rule["options"]:
                    rep.warn(bw, f"{len(opts)} 个选项，超过{rule['name']}建议上限 {rule['options']}")
                if len(set(map(str, opts))) != len(opts):
                    rep.err(bw, "选项有重复")
                ans = b.get("answer")
                ans_list = ans if isinstance(ans, list) else [ans]
                if not ans_list or any(not isinstance(a, int) or isinstance(a, bool) or a < 0 or a >= len(opts) for a in ans_list):
                    rep.err(bw, f"answer 必须是选项下标（从 0 开始）或下标数组，当前 {ans!r}")
                if len(ans_list) > 1 and not b.get("multiple"):
                    rep.warn(bw, "answer 有多个下标，已按多选处理；建议显式写 multiple: true")
                of = b.get("optionFeedback")
                if of is not None and len(of) != len(opts):
                    rep.err(bw, "optionFeedback 长度需与 options 一致（正确项写空字符串）")
            elif t == "judge":
                if not isinstance(b.get("answer"), bool):
                    rep.err(bw, "judge 的 answer 必须是 true/false")
            elif t == "fill":
                text = b.get("text") or ""
                marks = [int(a or b) for a, b in BLANK_RE.findall(text)]
                blanks = b.get("blanks") or []
                if not marks:
                    rep.err(bw, "text 中没有 [[1]] 形式的空位")
                if sorted(marks) != list(range(1, len(blanks) + 1)):
                    rep.err(bw, f"空位编号 {marks} 与 blanks 数量 {len(blanks)} 不一致（应为 1..n 各出现一次）")
                if len(blanks) > rule["blanks"]:
                    rep.warn(bw, f"{len(blanks)} 个空，超过{rule['name']}建议上限 {rule['blanks']}")
                for k, bl in enumerate(blanks, 1):
                    answers = bl if isinstance(bl, list) else ([bl] if isinstance(bl, (str, int, float)) else (bl or {}).get("answers"))
                    if not answers or any(str(a).strip() == "" for a in (answers if isinstance(answers, list) else [answers])):
                        rep.err(bw, f"第{k}空缺少 answers")
            elif t == "sort":
                items = b.get("items") or []
                if len(items) < 3:
                    rep.err(bw, "items 至少 3 个（按正确顺序书写，运行时自动打乱）")
                if len(set(map(str, items))) != len(items):
                    rep.err(bw, "items 有重复，排序无法判定唯一答案")
            elif t == "categorize":
                bks = b.get("buckets") or []
                bids = [x.get("id") for x in bks]
                if len(bks) < 2:
                    rep.err(bw, "buckets 至少 2 个")
                if len(set(bids)) != len(bids) or None in bids:
                    rep.err(bw, "bucket id 缺失或重复")
                items = b.get("items") or []
                if len(items) < 3:
                    rep.err(bw, "items 至少 3 个")
                for it in items:
                    if it.get("bucket") is not None and it.get("bucket") not in bids:
                        rep.err(bw, f"卡片「{it.get('text')}」的 bucket={it.get('bucket')} 不存在")
                used = {it.get("bucket") for it in items}
                for x in bids:
                    if x not in used:
                        rep.warn(bw, f"分类框 {x} 没有任何正确卡片")
                if len({str(it.get('text')) for it in items}) != len(items):
                    rep.err(bw, "卡片文字有重复")
            elif t == "match":
                pairs = b.get("pairs") or []
                if len(pairs) < 2:
                    rep.err(bw, "pairs 至少 2 组")
                lefts = [str(p.get("left")) for p in pairs]
                rights = [str(p.get("right")) for p in pairs] + [str(x) for x in b.get("distractors") or []]
                if len(set(lefts)) != len(lefts) or len(set(rights)) != len(rights):
                    rep.err(bw, "left 或 right（含干扰项）有重复，配对答案不唯一")
            elif t == "pick":
                segs = str(b.get("text") or "").split("|")
                correct = [s for s in segs if s.startswith("*")]
                others = [s for s in segs if not s.startswith("*") and not re.fullmatch(r"[\s，。、！？；：,.!?;:“”\"'‘’（）()《》〈〉【】\[\]—…·\-]*", s)]
                if not correct:
                    rep.err(bw, "text 中没有用 * 标记的正确项（用 | 分隔片段）")
                if not others:
                    rep.warn(bw, "没有干扰项，学生全选即可答对")
            elif t == "hotspot":
                ids = check_scene(b.get("scene"), rep, bw)
                ans = b.get("answer")
                ans = ans if isinstance(ans, list) else [ans]
                targets = b.get("targets") or ans
                for a in ans:
                    if a not in ids:
                        rep.err(bw, f"answer 中的元素 {a} 不在 scene 中")
                    if a not in targets:
                        rep.err(bw, f"answer 中的元素 {a} 不在 targets 中")
                for a in targets:
                    if a not in ids:
                        rep.err(bw, f"targets 中的元素 {a} 不在 scene 中")
                if len(targets) == len(ans):
                    rep.warn(bw, "targets 与 answer 相同，没有干扰区域")
            elif t == "animation":
                ids = check_scene(b.get("scene"), rep, bw)
                steps = b.get("steps") or []
                if len(steps) < 2:
                    rep.err(bw, "动画至少 2 步")
                for k, s in enumerate(steps, 1):
                    if not s.get("caption") and not s.get("narration"):
                        rep.warn(bw, f"第{k}步没有 caption/narration（讲解文字）")
                    for eid in (s.get("set") or {}):
                        if eid not in ids:
                            rep.err(bw, f"第{k}步 set 引用了不存在的元素 {eid}")
            elif t == "figure":
                check_scene(b.get("scene"), rep, bw)
            elif t == "callout":
                if b.get("tone") and b["tone"] not in TONES:
                    rep.err(bw, f"tone 可选 {sorted(TONES)}")
                if not b.get("body"):
                    rep.err(bw, "缺少 body")
            elif t == "text":
                if not b.get("body"):
                    rep.err(bw, "缺少 body")
                elif count(b["body"]) > rule["text"]:
                    rep.warn(bw, f"讲解 {count(b['body'])} 字，超过{rule['name']}建议上限 {rule['text']} 字，建议拆分或配图")
            elif t == "flipcards":
                if not b.get("cards"):
                    rep.err(bw, "缺少 cards")
        if kind in ("knowledge", "practice", "quiz") and core_interactive == 0:
            rep.warn(sw, "没有基础难度（level 1）的互动题，基础模式下本节无练习")

    if not has_quiz:
        rep.warn("sections", "没有 kind=quiz 的闯关小测节，建议补一节综合检测")
    if levels_used <= {1}:
        rep.warn("sections", "所有内容都是 level 1，课件内「难度」切换不会产生差异；建议补充 level 2/3 的提升与挑战题")
    if EMOJI_RE.search(all_text):
        rep.warn("全局", "内容中含有 emoji，课件规范要求不使用 emoji，请改用文字或场景图形")
    for w in BANNED:
        if w in all_text:
            rep.warn("全局", f"出现应试导向词「{w}」，与素养导向定位不符，建议替换")
    return rep, stage


def blank_answers(bl):
    if isinstance(bl, list):
        return [str(x) for x in bl]
    if isinstance(bl, (str, int, float)):
        return [str(bl)]
    a = bl.get("answers")
    return [str(x) for x in (a if isinstance(a, list) else [a])]


TYPE_CN = {"choice": "选择", "judge": "判断", "fill": "填空", "sort": "拖拽排序", "categorize": "拖拽归类",
           "match": "拖拽配对", "pick": "点选", "hotspot": "图中点选", "animation": "动画演示", "text": "讲解",
           "callout": "提示框", "figure": "示意图", "flipcards": "翻翻卡"}
LV_CN = {1: "基础", 2: "提升", 3: "挑战"}


def answer_text(b) -> str:
    t = b["type"]
    if t == "choice":
        ans = b["answer"] if isinstance(b["answer"], list) else [b["answer"]]
        return "；".join(f"{chr(65 + a)}. {plain(b['options'][a])}" for a in ans)
    if t == "judge":
        return "对" if b["answer"] else "错"
    if t == "fill":
        return "；".join(f"第{i}空：{' / '.join(blank_answers(bl))}" for i, bl in enumerate(b["blanks"], 1))
    if t == "sort":
        ends = b.get("ends") or []
        return (f"（{ends[0]}→{ends[1]}）" if len(ends) == 2 else "") + " → ".join(plain(x) for x in b["items"])
    if t == "categorize":
        lab = {x["id"]: plain(x["label"]) for x in b["buckets"]}
        out = []
        for bid, name in lab.items():
            out.append(f"{name}：" + "、".join(plain(i["text"]) for i in b["items"] if i.get("bucket") == bid))
        return "；".join(out)
    if t == "match":
        return "；".join(f"{plain(p['left'])} — {plain(p['right'])}" for p in b["pairs"])
    if t == "pick":
        return "、".join(plain(s[1:]) for s in str(b["text"]).split("|") if s.startswith("*"))
    if t == "hotspot":
        ans = b["answer"] if isinstance(b["answer"], list) else [b["answer"]]
        return "、".join(ans) + (f"（{b['answerLabel']}）" if b.get("answerLabel") else "")
    return ""


def make_guide(spec, stage) -> str:
    m = spec["meta"]
    L = [f"# {m['title']} · 教师讲稿与参考答案", ""]
    info = [f"学科：{m.get('subject', '')}", f"年级：{m.get('grade', '')}（{STAGES[stage]['name']}）"]
    if m.get("duration"):
        info.append(f"课时：{m['duration']} 分钟")
    if m.get("textbook"):
        info.append(f"教材：{m['textbook']}")
    L += ["　".join(info), ""]
    if m.get("objectives"):
        L += ["## 教学目标", ""] + [f"{i}. {plain(o)}" for i, o in enumerate(m["objectives"], 1)] + [""]
    L += ["## 课件结构", "", "| 环节 | 标题 | 建议时长 | 互动内容 |", "|---|---|---|---|"]
    kp = 0
    for s in spec["sections"]:
        kind = s.get("kind", "knowledge")
        if kind == "quiz":
            label = "闯关小测"
        elif kind == "summary":
            label = "课堂小结"
        elif kind == "intro":
            label = "课堂导入"
        else:
            kp += 1
            label = s.get("label") or f"知识点 {kp}"
        acts = [TYPE_CN.get(b["type"], b["type"]) + (f"({LV_CN[b.get('level', 1)]})" if b.get("level", 1) > 1 else "")
                for b in s["blocks"] if b["type"] in INTERACTIVE or b["type"] in ("animation", "flipcards")]
        L.append(f"| {label} | {plain(s['title'])} | {str(s.get('minutes', '')) + ' 分钟' if s.get('minutes') else '-'} | {'、'.join(acts) or '-'} |")
    L.append("")
    L += ["## 使用说明", "",
          "- 课件为单个 HTML 文件，双击即可在浏览器打开，无需联网；电脑、平板、手机均可使用。",
          "- 右上角「设置」可切换难度（基础/标准/挑战）、视觉风格、字号；打开「教师模式」后每节会显示本讲稿，并可随时查看答案。",
          "- 拖拽题支持两种操作：按住拖动，或先点卡片再点目标位置（适合触屏与投屏遥控）。",
          "- 答题记录保存在本机浏览器中，最后一页「学习报告」汇总一次答对率和需复习的题目。", ""]
    for s in spec["sections"]:
        L += [f"## {plain(s['title'])}", ""]
        if s.get("goal"):
            L += [f"**本节目标**：{plain(s['goal'])}", ""]
        if s.get("teacherNote"):
            L += ["**讲解稿**", "", "\n\n".join(x.strip() for x in s["teacherNote"].strip().split("\n") if x.strip()), ""]
        n = 0
        for b in s["blocks"]:
            t = b["type"]
            if t == "animation":
                L += [f"**动画演示：{plain(b.get('title', ''))}**", ""]
                for k, st in enumerate(b.get("steps", []), 1):
                    L.append(f"{k}. {plain(st.get('caption', ''))}" + (f" —— {plain(st.get('narration'))}" if st.get("narration") else ""))
                L.append("")
            elif t in INTERACTIVE:
                n += 1
                lv = LV_CN[b.get("level", 1)]
                prompt = plain(b.get("prompt") or "") + (plain(b.get("statement")) if b.get("statement") else "")
                if t == "fill":
                    prompt += "　" + plain(b.get("text"))
                L.append(f"{n}. 【{TYPE_CN[t]}·{lv}】{prompt}")
                L.append(f"   - 参考答案：{answer_text(b)}")
                if b.get("explain"):
                    L.append(f"   - 解析：{plain(b['explain'])}")
                if b.get("hint"):
                    L.append(f"   - 提示：{plain(b['hint'])}")
                L.append("")
            elif t == "callout" and b.get("tone") in ("key", "warn"):
                L += [f"> {plain(b.get('title', '重点' if b.get('tone') == 'key' else '易错提醒'))}：{plain(b['body'])}", ""]
    return "\n".join(L) + "\n"


def safe_name(s: str) -> str:
    s = re.sub(r'[\\/:*?"<>|\s]+', "-", str(s)).strip("-")
    return s[:60] or "courseware"


def main():
    ap = argparse.ArgumentParser(description="构建交互式课件 HTML")
    ap.add_argument("spec")
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument("--theme", choices=sorted(THEMES))
    ap.add_argument("--difficulty", choices=sorted(DIFFS))
    ap.add_argument("--teacher", action="store_true")
    ap.add_argument("--lock-prefs", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--no-guide", action="store_true")
    ap.add_argument("--name", default=None)
    a = ap.parse_args()

    spec_path = Path(a.spec)
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"[错误] JSON 解析失败：{e}")
        sys.exit(2)

    rep, stage = validate(spec)
    for line in rep.errors + rep.warnings:
        print(line)
    print(f"学段判定：{STAGES[stage]['name']}（{stage}）　错误 {len(rep.errors)} 条，提醒 {len(rep.warnings)} 条")
    if rep.errors or (a.strict and rep.warnings):
        print("校验未通过，未输出文件。")
        sys.exit(1)
    if a.check:
        return

    spec.setdefault("settings", {})
    spec["meta"]["stage"] = stage
    s = spec["settings"]
    s.setdefault("theme", STAGES[stage]["theme"])
    if a.theme:
        s["theme"] = a.theme
    if a.difficulty:
        s["difficulty"] = a.difficulty
    if a.teacher:
        s["teacherMode"] = True
    if a.lock_prefs:
        s["lockPrefs"] = True
    spec["meta"].setdefault("id", safe_name(spec["meta"]["title"]) + "-" + hashlib.md5(json.dumps(spec["sections"], ensure_ascii=False).encode("utf-8")).hexdigest()[:8])

    tpl = TEMPLATE.read_text(encoding="utf-8")
    data = json.dumps(spec, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    out_html = tpl.replace("__CW_TITLE__", html.escape(spec["meta"]["title"]), 1).replace("__CW_DATA__", data, 1)

    out_dir = Path(a.out) if a.out else spec_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    name = a.name or safe_name(spec["meta"]["title"])
    hp = out_dir / f"{name}.html"
    hp.write_text(out_html, encoding="utf-8")
    print(f"课件：{hp}（{hp.stat().st_size // 1024} KB）")
    if not a.no_guide:
        gp = out_dir / f"{name}-教师讲稿.md"
        gp.write_text(make_guide(spec, stage), encoding="utf-8")
        print(f"讲稿：{gp}")


if __name__ == "__main__":
    main()
