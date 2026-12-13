# -*- coding: utf-8 -*-
"""T10 · Week10-SLIDES（导入原件时自动建的骨架）

stub-from: 00_原件/Week10-SLIDES.pdf
正文只有提示；补内容就改下面 sections，然后 python engine\_make.py T10
"""

LESSON = {
    "code": "DEMO",
    "no": "T10",
    "zh": "Week10-SLIDES",
    "en": "",
    "orig": "Week10-SLIDES",
    "lang": "zh",
    "stub": True,
    "out": "T10_Week10-SLIDES_讲义.pdf",
    "sub": "原件导入占位 · 正文待补",
    "meta": [
        ("源课件", "00_原件/Week10-SLIDES.pdf"),
        ("状态", "占位：正文未补"),
    ],
    "sections": [
        {
            "no": "0",
            "zh": "本讲导读",
            "en": "Read Me First",
            "lec": "这一讲是从原件自动建的占位：结构齐全、能过三道门、能出 PDF；正文内容还没补。",
            "body": [
                ("p", "<b>这一讲是什么。</b>原件 <code>Week10-SLIDES.pdf</code> 已导入本课，这个文件是它的讲义骨架。"),
                ("p", "<b>怎么补。</b>改本文件的 <code>sections</code>，把课件内容整理成节；改完重跑 <code>python engine\\_make.py T10</code>。"),
                ("p", "<b>引用怎么写。</b>每条引文都要标原件页码，形如 <code>课件 p.1</code>（本句就是格式示例，版式门会查）。"),
                ("code", "text", "原件：DEMO\\00_原件\\Week10-SLIDES.pdf\n数据：DEMO\\_lessons\\T10.py\n生成：python engine\\_make.py T10", "一条命令就能出 PDF"),
            ]
        },
    ],
    "tail": [],
    "summary": {
        "no": "1",
        "zh": "本讲小结",
        "en": "Takeaways",
        "lec": "占位讲次：先把流水线跑通，再往里填内容。",
        "head": ("要做什么", "在哪做", "怎么验"),
        "head_widths": ("30%", "42%", "28%"),
        "rows": [
            ("读完原件", "把 PDF 里的一节读一遍", "能复述这一节讲什么"),
            ("写成节", "改本文件的 sections", "节数 ≥ 1，每节有 code 或 eg"),
            ("重跑", "python engine\\_make.py T10", "输出里是 OK 不是 FAIL"),
        ],
        "tail": "这一讲目前是骨架：结构齐、能过门、能出 PDF，但正文是提示语。"
    },
    "glossary": {
        "no": "2",
        "zh": "术语表",
        "en": "Glossary",
        "lec": "占位讲次的术语表：先把流水线自己的词列全（回看 §0），补内容时把课件里的词加进来。",
        "rows": [
            ("占位讲次", "stub lesson", "本讲 §0", "导入原件时自动建的骨架，正文待补"),
            ("原件", "original", "本讲 §0", "导入到 00_原件 的源课件 PDF"),
            ("讲义数据", "lesson data", "本讲 §0", "_lessons\\<讲号>.py 里的 LESSON"),
            ("讲号", "lesson code", "本讲 §0", "如 T05；由原件文件名里的数字推出来"),
            ("课程代码", "course code", "本讲 §0", "仓根下的目录名，如 DEMO"),
            ("节", "section", "本讲 §0", "sections 里的一项，一页一节"),
            ("块", "block", "本讲 §0", "body 里的一条（p / code / eg / table / svg / q）"),
            ("内容门", "content gate", "本讲 §1", "逐节查代码 / 例题 / 术语 / 定位标注"),
            ("版式门", "layout gate", "本讲 §1", "逐页查首行是不是标题 / 表格 / 图"),
            ("定位标注", "citation anchor", "本讲 §1", "页码 / §号 / 时间戳 / 行号，用来回查"),
            ("术语附英", "term with English", "本讲 §2", "术语首次出现时带括号英文"),
            ("自测", "self-check", "本讲 §4", "3–8 题，答案带「回看 §x」"),
            ("附录", "appendix", "本讲 §3", "符号表与常见误解"),
            ("渲染", "render", "本讲 §1", "数据 → HTML 的过程"),
            ("讲义源", "source html", "本讲 §1", "渲染出来、交给无头浏览器打 PDF 的那个 HTML"),
            ("无头浏览器", "headless browser", "本讲 §1", "不弹窗口的 Chrome/Edge"),
            ("成品", "artifact", "本讲 §1", "跑完之后生成的 HTML / PDF"),
            ("重跑", "rebuild", "本讲 §1", "同一份数据再跑一次"),
            ("导入", "import", "本讲 §0", "把课件 PDF 放进 00_原件 并建下这一讲"),
            ("骨架", "skeleton", "本讲 §0", "结构齐全、内容未补的数据文件"),
            ("三道门", "three gates", "本讲 §1", "源 / 内容 / 版式，任一红即停"),
        ]
    },
    "appendix": {
        "no": "3",
        "zh": "附录",
        "en": "Appendix",
        "lec": "本讲要补的常见误解放这里（回看 §0 的数据文件）。",
        "symbols": [],
        "myths_title": "常见误解",
        "myths": ("以为导入原件就等于写好了讲义：原件只是资料，讲义要自己（或让模型）把内容整理成节（本讲 §0）。", "以为改 HTML 能成事：下次重跑就被盖掉，改的是 _lessons 里的数据（本讲 §1）。")
    },
    "quiz": {
        "no": "4",
        "zh": "自测",
        "en": "Self-check",
        "lec": "三题都是「这一讲的东西在哪、怎么补」（回看 §0 与 §1）。",
        "items": [
            ("这一讲的正文在哪个文件里？", "答：<课程>\\_lessons\\T10.py 的 sections；原件在同课 00_原件。回看 §0。"),
            ("补完内容后怎么出 PDF？", "答：python engine\\_make.py T10；红项不出货。回看 §1。"),
            ("导入后为什么讲次列表里多了这一讲？", "答：导入原件时会同时建一份骨架数据，它只是占位，不写内容就只是这一页。回看 §0。"),
        ]
    }
}
