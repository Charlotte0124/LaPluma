# 羽毛笔 La Pluma · 工作守则

> **定位**：课程讲义生成器（Windows 文件夹版）：导入课件 → 三道门 → 可核对的讲义 PDF；数据留在本机。
> **本仓 = 库根**：`F:\DSH\apps\LaPluma`（单仓，只有这一份）。
> **守则正文（27 节全文）**：`PRTS\projects\羽毛笔\ops\AGENTS-正文-20261206.md`（私有仓；本页只留路由与红线，细节以正文为准）。

## 〇、开工先看（错误记忆）

**每次开工先读 `docs\质量\事故台账.md`**：用户指出过的问题都在那里，每条绑一条会红的判据（check-reading / check-quotes / check-content-dupes / check-incident-ledger / quality_gate）。
同一个问题第二次出现 = 台账缺一条判据：**先补判据，再修当前文件**。只写“下次注意”不算记住。

## 一、红线（破一条就返工）

1. **任何改动先出图再做**：界面给预览稿；版式/生成物给“改动前 → 改动后”各一页 + 数字（§一）。
2. **三道门不许绕过**：版式门 / 内容门 / 引用核对，任一没过不许出成稿（§二）。
3. **密钥与产物**：密钥不写进仓；产物只进 `dist\` 与被忽略目录；路径不写死本机用户目录（§三）。
4. **署名只写 Ryo**：禁止 Co-authored-by 与任何 AI / 工具署名（§四）。
5. **导入占位不许当成品**：占位内容必须在界面与产物上标明（§五）。
6. **分发只走文件夹**：不再打 exe；zip 从 HEAD 造，feed 的 sha256 必须等于上传包（§六、§十七）。
7. **真窗口验证**：界面类改动在真窗口跑 `check-window-real.py`，不开浏览器冒充（§八）。
8. **产品仓只放能跑的代码**：后台 / 台账 / 截图 / 备份一律进 PRTS 对应项目目录（§十四）。
9. **截图与发布包一律模拟数据**：不许出现真实课程名、真实人名、访问码、内网地址（§二十三）。
10. **截图一律白天（浅色）模式**；版本速览图随每次更新进推送（§二十、§二十二）。
11. **只以「别人的干净环境」为基准，我这台能跑不算通过**（用户 2026-12-13 两次强调：软件要推广给别人，必须在别人的运行环境里也能跑）。发版前必须：用 `make-zip.py` 从 HEAD 造包 → 解到临时目录 + 空 `PLUMA_HOME`（无 key、无缓存、无本机残留）→ 跑 `tools/check/check-fresh-folder.py` **至少 3 次全绿** + `check-update.py`，结果贴进发布说明；只在我这台通过、换台电脑就翻车的改动一律不许推。检查点：`check-fresh-folder.py --runs 3` 三次全绿（E09 就是只在本机验过一次）。

## 二、判据清单（谁是自动、谁是手动）

| 入口 | 命令 | 期望 |
|:--|:--|:--|
| CI 同款 28 项 | `python -X utf8 tools/run-ci.py` | 红 0 |
| 真窗口 W1–W23 | `python -X utf8 tools\check\check-window-real.py` | 全绿（手动，约 3 分钟） |
| 窗口证据 | `python -X utf8 tools\check\check-window-fresh.py` | W1–W4 绿并落证据 |
| 隐私 | `python -X utf8 tools\check\check-privacy.py` | 通过（没词表说「跳过」） |
| Release 收敛 | `python -X utf8 tools\build\prune-releases.py` | ≤ 3 |
| 文档版本 | `python -X utf8 tools/sync-readme.py` | 版本一致 |
| 干净环境验收（发版前必跑） | `python -X utf8 tools\build\make-zip.py --version <ver>` → `python -X utf8 tools\check\check-fresh-folder.py --runs 3` + `check-update.py` | 三次全绿；只在本机绿不算 |

**自动（钩子 / CI，28 项）**：check-reading.py · check-quotes.py · check-content-dupes.py · check-incident-ledger.py · check-stub-guard.py · check-distribution.py · check-folder-core.py ·
check-draft-json.py · check-draft-chunks.py · check-dual-lang.py · check-figure-pick.py · check-talk-rules.py · check-citation-jump.py ·
check-annotations.py · check-lecture-rules.py · check-inline-js.py · check-window-layer.py ·
check-reading-tools.py · check-criteria-doc.py · check-rules-wired.py · check-repo-clean.py ·
check-shot-coverage.py · check-shot-light.py · check-ui-conflicts.py · check-ui-preview.py ·
check-ui-random.py（随机 3 套；推送前 `--strict`）· check-readme-fresh.py · check-privacy.py · check-translate-packs.py

**手动**：check-annotation-ui.py（注释卡真窗口）· check-cite-verify.py（生成时顺带，只报告）· check-error-guard.py · check-fresh-install.py ·
check-paths.py · check-figref.py · check-pdf-brand.py · check-startup-guard.py ·
check-update.py（应用内更新 14 项，联网）· check-window-fresh.py · check-window-real.py（W1–W23）

**非判据**：_win_launch.py（只给窗口自测当启动器）。

**生成口径（2026-12-09 用户四条，判据 = check-talk-rules.py）**：
① 段首不许写「是什么：」「为什么：」「怎么用：」「易错点：」「与前后节的联系：」这类标签，按节型选骨架（引擎 `_draft._norm` 兜底削标签）；
② 课件有公式 / 更新式 / 定义式时用 `eq` 块照抄并逐符号解释，符号收进 `appendix.symbols`；
③ 术语注释两句 30-60 字（是什么 / 为什么或怎么用），带符号的词要把符号写进注释；
④ 一页并排多张幻灯片的「讲义拼版」课件按张切开导出（`pNNN_k.png`），图注写看点，不许整页贴。
旧讲迁移：`python -X utf8 tools\fix-template.py --course <课> --apply`（改写前自动备份到 `_trash\`）。

**2026-12-10 版式与留痕（判据 = check-reading.py / check-quotes.py）**：
⓪ **每次改动必须附预览图**（版式/生成物：改动前后各 1 页；界面：先出预览稿、等确认再写代码）。
   生成时自动留 6 页预览在 `<课>/_材料/<讲>/<时间戳>/预览/`；改动记录里写「前图 → 后图 + 数字」。
⑤ **S1 图文同排**：fig 按 `_place_figures()` 挪到讲它的那段后面，右侧 64mm 浮动；不再堆节尾；
⑥ **详细档连续排版**：节标题可落页中（不再一节新起一页留半页白），页预算由质量门兜底；
⑦ **公式加粗**（`.eq` 700）+ **引文瘦身**（两行小条，标题不再占大块）；
⑧ **成品必过阅读质量门**（F1–F7）才返回 0；材料默认保留到 `<课>\_材料\<讲>\<时间戳>\`（`PLUMA_KEEP_MATERIALS=0` 关）。
跨项目协议：`F:\DSH\shared\质量协议\生成质量协议-v1.md`（事故→不变量→判据，任何软件照抄）。

## 三、规则索引（正文在 PRTS 正本）

| 节 | 一句话 | 节 | 一句话 |
|:--|:--|:--|:--|
| 一 | 先出图再做 | 十五 | 课件页图按重要性选 |
| 二 | 三道门 | 十六 | 新功能先占截图表 |
| 三 | 密钥 / 路径 / 产物 | 十三 | 判据清单（自动 / 手动） |
| 四 | 署名 Ryo | 十七 | 分发与升级 |
| 五 | 导入占位 | 十八 | 阅读页四角侧栏 |
| 六 | 只发文件夹 | 十九 | 缩放重排、拖边不露白 |
| 七 | JSON 容错取 | 二十 | 每版一张速览图 |
| 八 | 真窗口验证 | 二十一 | 主页与最新版同一步 |
| 九 | 改完落规矩并接钩子 | 二十二 | 截图白天模式 |
| 十 | 窗口层改动 | 二十三 | 模拟数据 |
| 十一 | 移动 / 翻译 / 笔记 | 二十四 | 术语注释首次加虚线 |
| 十二 | 文字层与干净启动器 | 二十五 | 每节「章节引言」 |
| 十四 | 产品仓只放代码 | 二十六 | CI 与本地同一份判据 |
| — | — | 二十七 | 一个项目一个仓 |

## 四、交接与入口

- 交接卡：本库根 `_交接-羽毛笔.md`；后台台账在 PRTS `projects\羽毛笔\`。
- 接手顺序：本页 → 交接卡 → PRTS 入口页 `projects\羽毛笔\docs\入口\入口.md`。
