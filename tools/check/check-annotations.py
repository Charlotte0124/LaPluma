# -*- coding: utf-8 -*-
r"""讲义术语注释的回归（2026-12-03 用户定）。

口径：
  · 每份讲义里，每个术语**首次带括号出现**的那一页才算注释位置；同一页出现两次也只算一次；
  · 一个词一条；正文写「中文（English）」或「English（中文）」两种都认；
  · 侧栏「注释」页签：搜索、P.N 虚线分段、跟随当前页、点卡片 = 点正文虚线；
  · 下划线 / 弹窗 / 卡片都走主题变量（深色可见）。

用法：
    python tools\check\check-annotations.py
    python tools\check\check-annotations.py --selftest   # 先证明它会红
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if "--selftest" not in sys.argv:
    pass

ROWS = []
def add(ok, name, detail):
    ROWS.append((ok, name, detail))
    print(("[绿] " if ok else "[红] ") + name + " — " + detail)

def build_case(tmp: str):
    """造一门临时课：术语表 4 条，PDF 5 页；文言文在第 2、3 页各出现一次。"""
    import pymupdf
    course = os.path.join(tmp, "TANN")
    os.makedirs(os.path.join(course, "_lessons"), exist_ok=True)
    os.makedirs(os.path.join(course, "01_讲义"), exist_ok=True)
    lesson = '''# -*- coding: utf-8 -*-
LESSON = {
    "code": "TANN", "no": "T01", "zh": "注释样例", "en": "Annotation Sample", "lang": "zh",
    "sections": (),
    "glossary": {"no": "7", "zh": "术语表", "en": "Glossary", "lec": "",
        "rows": (
            ("文言文", "Classical Chinese", "本讲 §3", "以先秦口语为基础、后来固定在书面上的汉语"),
            ("通假字", "phonetic loan character", "本讲 §3", "本该写甲字，借了同音或近音的乙字"),
            ("状态", "State", "本讲 §5", "智能体当前所在的位置"),
            ("桃花源", "Peach Blossom Spring", "本讲 §1", "正文没用到，不该出现在注释里"),
        )},
}
'''
    with open(os.path.join(course, "_lessons", "T01.py"), "w", encoding="utf-8") as f:
        f.write(lesson)
    pdf = os.path.join(course, "01_讲义", "T01_注释样例_讲义.pdf")
    doc = pymupdf.open()
    pages = ["封面", "文言文（Classical Chinese）读不懂，先过字词。", "再讲文言文（Classical Chinese）。",
             "通假字（phonetic loan character）：借字。", "State（状态）：智能体当前所在的位置。"]
    for txt in pages:
        page = doc.new_page(width=420, height=595)
        page.insert_text((40, 80), txt, fontname="china-s", fontsize=12)
    doc.save(pdf); doc.close()
    return course, pdf

def run_data(tmp: str, wrong: bool = False):
    os.environ["PLUMA_DATA"] = tmp
    os.environ["PLUMA_HOME"] = os.path.join(tmp, "_home")
    sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "ui"))
    import server  # noqa: E402  （只 import，不启动服务）
    course, pdf = build_case(tmp)
    r = server.annotations_of("TANN", "TANN/01_讲义/T01_注释样例_讲义.pdf")
    ok = bool(r.get("ok"))
    add(ok, "1/8 能读这一讲的注释", "ok=%r no=%r pages=%r" % (r.get("ok"), r.get("no"), r.get("pages")))
    items = r.get("items") or []
    by = {it["zh"]: it for it in items}
    add(len(items) == 3, "2/8 一个词一条、未出现的词不返回", "items=%d（%s）" % (len(items), "、".join(by)))
    expect_page = 3 if wrong else 2
    add(by.get("文言文", {}).get("page") == expect_page,
        "3/8 只认同一份讲义里的首次出现", "文言文 page=%r，期望 %d" % (by.get("文言文", {}).get("page"), expect_page))
    add(by.get("文言文", {}).get("form") == "zh", "4/8 中文在前时 form=zh", "form=%r" % (by.get("文言文", {}).get("form"),))
    add(by.get("状态", {}).get("form") == "en" and by.get("状态", {}).get("page") == 5,
        "5/8 英文在前（全英档）也认", "状态=%r" % (by.get("状态"),))
    return all(ok for ok, _, _ in ROWS if ok is not None) and len(ROWS) > 0

def ui_case(html: str) -> bool:
    need = [
        'id="sideAnn"', 'id="annList"', 'id="annQ"', "layer.id = 'annhl'", "pop.id = 'annPop'",
        "ann: 'sideAnn'", "'ann'", "async function loadAnn", "function markAnnotations",
        "function paintAnn", "function annAtPoint", "function annHitRect", "function annJump", "function annPosition",
        "function annFit", "function annClamp", "function annStartMove", "function annStartNoteDrag",
        "function annNoteFromAnn", "function annNoteFromText", "function annToNote", "function annAsk",
        "function selHasPoint", ".tonote", ".askchat", "theme-fade", "body.read-mode .top",
        "--ann:", "#annPop .ah .annterm", "it.form === 'en'", ".nitem.ann", "NP_PAGE",
    ]
    return all(x in html for x in need)

def main():
    selftest = "--selftest" in sys.argv
    tmp = tempfile.mkdtemp(prefix="pluma-ann-check-")
    try:
        if selftest:
            # 先证明它会红：故意把期望页写成第 3 页，数据检查必须失败；UI 少一个锚点也必须失败。
            run_data(tmp, wrong=True)
            # run_data 自己 add 了行；selftest 只看「有红行」即可
            red = any(not ok for ok, _, _ in ROWS)
            print(("[绿] " if red else "[红] ") + "自测 A：把期望页改错，数据检查必须红")
            html = open(os.path.join(ROOT, "ui", "index.html"), encoding="utf-8").read()
            bad_ui = ui_case(html.replace("pop.id = 'annPop'", "pop.id = 'annPopX'"))
            print(("[绿] " if not bad_ui else "[红] ") + "自测 B：删掉 #annPop，UI 检查必须红")
            bad_move = ui_case(html.replace("function annStartMove(", "function annMoveStart("))
            print(("[绿] " if not bad_move else "[红] ") + "自测 C：删掉自由拖动，UI 检查必须红")
            return 0 if (red and not bad_ui and not bad_move) else 1

        run_data(tmp)
        html = open(os.path.join(ROOT, "ui", "index.html"), encoding="utf-8").read()
        srv = open(os.path.join(ROOT, "ui", "server.py"), encoding="utf-8").read()
        add(ui_case(html), "6/9 阅读页/侧栏接线齐全", "sideAnn / annhl / annPop / loadAnn / markAnnotations / paintAnn / annJump")
        add('if u.path == "/api/annotations"' in srv, "7/9 服务端接口存在", "/api/annotations")
        add("function annStartNoteDrag" in html and "theme-fade" in html and "body.read-mode .top" in html,
            "8/9 追问 / 存笔记拖拽 / 顶栏 / 主题过渡接线齐全",
            "annStartNoteDrag + .tonote/.askchat + body.read-mode .top + theme-fade")
        add("function annStartMove" in html and "function annClamp" in html and ".nitem.ann" in html and "NP_PAGE" in html,
            "9/9 浮窗自由拖动 / 夹边 / 引用型笔记接线齐全",
            "annStartMove + annClamp + .nitem.ann + NP_PAGE")
        red = [x for x in ROWS if not x[0]]
        print("结论：%d/%d" % (len(ROWS) - len(red), len(ROWS)))
        return 0 if not red else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    sys.exit(main())