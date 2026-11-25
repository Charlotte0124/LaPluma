# 羽毛笔 La Pluma · 工作守则

> 工作目录设为本仓根时自动注入。这里只放**每次都要遵守**的硬规矩；产品说明在 `README.md`，用法在 `docs\`。
> 一条规矩必须带检查点，没有检查点的规矩等于不存在。

## 一、界面改动：先出图，再做（2026-11-16 用户定）

> **规矩正本在 PRTS**：R89 / R122（`CONVENTIONS.md` §42）；本节只留本仓执行件。

1. **先画、先拍、先给图**：任何 `ui\` 的可见改动，先做样张（独立 HTML 或说明图）→ 用 Edge 无头拍到 `docs\预览\` → 把图给用户看。
2. **用户说「可以」之前，不改 `ui\index.html` 与 `ui\server.py`。** 自己判断「差不多了」不算许可。
3. **两个位置不许混**：设计稿 = `docs\预览\`（还没实现）；成品截图 = `docs\资产\界面-*.png`（已实现，能对得上真实界面）。
4. **新稿必须登记** `docs\预览\README.md`：文件名 · 画的是什么 · 解决什么 · 状态。
5. **图与码放同一个提交**：改 `ui\` 的提交里必须带上 `docs\预览`（设计稿或登记表）或 `docs\资产\界面-*.png`（真实截图）。分两次提交会被判红——这是判据的硬要求，不是建议。
6. 实现上线后：状态改「已实现」，并在 `docs\资产\` 补一张真实界面截图（不是把设计稿搬过去）。

**怎么验证它被执行**：`python tools\check\check-ui-preview.py`

| 灯 | 含义 |
|:--|:--|
| 红 A | `ui\` 最后一次提交比 `docs\预览` 晚 —— 改了界面没带新预览图 |
| 红 B | 预览目录里有没登记的孤儿图 / 一张图都没有 / 缺 `README.md` |
| 黄 C | `ui\` 有未提交改动，而 `docs\预览` 没动 —— 正在改界面，图没跟上 |
| 黄 D | `docs\资产\界面-*.png` 比 `ui\` 旧 —— 忘了重拍 |

它自带 `--selftest`：临时仓里造四种坏，五种情形全部按预期才算判据可信（先证明它会红，再看它绿）。

## 二、讲义的三道门不许绕过

- 一条命令出货：`python engine\_make.py L01`（生成 → 术语每节首次附英 → 拆长段 → 内容门 → html2pdf → 版式门）。
- **任一门红即停**，不许为了变绿改判据；判据要改，先说明旧判据放过了什么。口径见 `docs\使用\03-三道门.md`。
- 术语表必须 `class="glossary"`；文件名与路径不要手写数字，页数从产物里读。

## 三、密钥、路径、产物

- API key 只存本机：`%USERPROFILE%\.pluma\api.json`（三级回退 `PLUMA_API_KEY` → 用户目录 → 本仓 ops 下的 secrets），**任何 key 都不进 Git**。
- 成品 PDF 在 `DEMO\01_讲义\`、`out\` 都是生成物，不进库（见 `.gitignore`）。
- 写入类操作先落地再回查（有大小、有条数），不许只报「已写入」。


## 四、署名

> **规矩正本在 PRTS**：`CONVENTIONS.md` 第 1179 行（§四 第 6 条 提交署名）与第 7 条（推送前扫描）；本节只留本仓执行件。

本仓无额外执行件（作者、禁署名、扫描项全按正本）。

## 五、导入占位不许当成品（2026-11-19）

用户实测：99 页课件导进来，点生成出 7 页「原件导入占位 · 正文待补」。根因不是排版，是**导入只建骨架、生成只渲染骨架**。以后按这四条做：

1. **导入**只建骨架，数据必须带 `"stub": true` 与 `"orig": "<原件名>"`（`ui\server.py` 的 `make_stub_lesson()`）。
2. **生成前**必须走 `ensure_body()`：占位先让 DeepSeek 补正文；补不出来就停，不许渲染占位 PDF。
3. **渲染 / 内容门双闸**：`engine\_make.py` 见 `stub` 直接 `[停]`；内容门见「原件导入占位 / 正文待补」判红。
4. **扫描件**（无文字层）导入时当场提示「自动写正文不可用」，不许等到生成才失败。

**怎么验证它被执行**：`python tools\check\check-stub-guard.py` 必须 **4/4**；提交前由 `.githooks/pre-commit` 自动跑（连同 `check-ui-preview.py`），红了提交就被拦下。新克隆 `core.hooksPath` 不会跟着过来，先跑一次 `powershell -File tools\check\install-hooks.ps1`。

## 六、分发只走文件夹，不再打 exe（2026-11-21 用户定）

**为什么有这条**：2026-11-21 用户在 `dist\LaPluma.exe` 上双击只看到 `Error / Could not create temporary directory!`——PyInstaller 单文件启动第一步要把 86 MB 解包到 `%TEMP%`，这台机器上建目录被拒，我们的代码一行都没执行。用户随后定：「以后直接是文件夹的那种形式吧，不打包了。」

1. 分发形态只有一个：**仓库文件夹 + `启动羽毛笔.cmd`**（控制台可见地起 `ui\server.py`：起不来时原因就在屏幕上；要无控制台加 `-Windowed`）。不再产出 `dist\LaPluma.exe`，不再维护单文件打包脚本与 spec。
2. 仓内启动入口只有一个：`启动羽毛笔.cmd`。要 `-Lan` / `-NoWindow` 走 `一键启动.ps1`，不要另造脚本。
   2026-11-22 用户定：**桌面那条快捷方式直接指向 `powershell.exe -File 一键启动.ps1 -Windowed`**，
   绕开 `.cmd` 的「未知发布者」安全窗口；仓里仍然只留那一个 `.cmd`，不因为快捷方式多放文件。
3. **启动器必须是纯 ASCII，用 `*.ps1` 通配找启动脚本**（2026-11-21）。双击时 cmd.exe 按系统 ANSI 码页（本机 936）读 `.cmd`，文件里硬编码中文名会被解成乱码，powershell 拿到不存在的路径、控制台一闪即关——用户看到的就是「双击没反应」。同样内容改成 GBK 存的 `.bat` 就一直能用，这正是当时「只有 一键启动.bat 打得开」的原因。改启动器时不要把中文写回去。
4. 环境要求写进 README：Python 3.12 + `pymupdf`。

**怎么验证它被执行**：`python tools\check\check-distribution.py`（红 = 又出现 exe / 打包脚本、启动入口缺失、或启动器里混进非 ASCII 字节）。
## 七、模型返回的 JSON 要容错地取（2026-11-21）

**为什么有这条**：用户在「生成」页点开始生成，只拿到一句「[停] 补正文失败：JSONDecodeError('Expecting property name enclosed in double quotes: line 1 column 1126 (char 1125)')」——界面等于死路。旧实现取 JSON 是「第一个 `{` 到最后一个 `}`」一刀切：模型多吐一个对象、前面带一段示例、或者带尾逗号，就必错；输出被长度上限截断时也只会报这一句，看不出是截断。

1. 取 JSON 走 `engine\_draft._json_of`（整段 → 去掉尾逗号 → 从每个括号起点 `raw_decode`），不要在别处再写一刀切的 `json.loads`。
2. 解析不出来时**换更硬的提示重试一次**；两次都不行才停，并且把两次的原文落盘到 `<课程>\_trash\draft-*.txt`，停的时候要把路径说出来（没有原文，连作者都判不出是多了示例还是被截断）。
3. **截断要说得出口**：`api\client.chat` 返回 `finish_reason`，是 `length` 时日志要写明「输出被长度上限截断」。
4. 术语这类补充项解析失败不许把整讲判死（返回空表继续，后面会补齐）。

**怎么验证它被执行**：`python tools\check\check-draft-json.py` 必须 **7/7**（提交钩子 `.githooks\pre-commit` 自动跑）。

## 八、验证在真窗口里做，别开浏览器（2026-11-21 用户定）

> **规矩正本在 PRTS**：R113（`CONVENTIONS.md` §66）+ R89 边界（§42）；本节只留本仓执行件。

1. **任何起服务的脚本/检查，必须同时带 `--no-window --no-browser`**：`--no-window` 只是不起自绘窗口，服务端仍会 `webbrowser.open` 叫系统浏览器——这是那 7 个标签页的来源。
2. 验收以**软件自己的窗口（WebView2）**为准：截图用 `PrintWindow` 抓真窗口，不用浏览器页代替。
3. 浏览器只允许在用户明确要求时手动打开；不许把它当默认验证手段。
4. 给用户看结果时，一段话＋关键数字就够，不必附截图（用户明确说不看）。

**怎么验证它被执行**：`grep -L -- "--no-browser" tools/check/*.py` 里出现起服务的脚本即算红；`.githooks\pre-commit` 每次提交都会跑 `check-ui-conflicts`，它起服务的那一行必须带这两个开关。

## 九、改完必须落规矩，规矩必须接钩子（2026-11-22 用户定）

> **规矩正本在 PRTS**：R84 / R53 / R109（`CONVENTIONS.md` §37 / §13 / §62）；本节只留本仓执行件。

1. 每次改动收尾时，问一句：**这次踩的坑，下次怎么挡住？** 要写就写进本文件（一句为什么 + 可执行的条 + 判据）。
2. 写进 AGENTS.md 的规矩，必须有一条能失败的判据放在 `tools/check/`，并接进 `.githooks/pre-commit`。
3. `tools/check/check-rules-wired.py` 检查「判据 ↔ 规矩」两边对得上：有判据没规矩、有规矩没判据都判红。
4. **钩子的开关是每个克隆的本地配置**：`.githooks/pre-commit` 跟着仓库走，但 `core.hooksPath` 不跟着走。换机器、换视窗、重新 clone 之后第一件事是 `python tools\setup-hooks.py`（它只做 `git config core.hooksPath .githooks`）。没跑这一步，上面所有判据一条都不会执行，等于没有——`check-rules-wired.py` 会把「钩子没开」判红，不会假装通过。

**怎么验证它被执行**：`python tools/check/check-rules-wired.py` 全接上才算绿（提交钩子自动跑）。

## 十、窗口层改动（2026-11-22）

1. 全屏前必须 `keep_bounds()` 记下矩形，退出时 `restore_bounds()` 设回去——用户实测「退出全屏后占满屏幕、缩不回去」。
2. 窗口层（无边框拖动 / 缩放 / 全屏）改动只能用软件窗口验（PrintWindow），不许用浏览器页代替。

## 十一、阅读页的移动 / 翻译 / 笔记（2026-11-22 用户定）

**为什么有这条**：用户按六条实测提了「标题条拖不动 / 全屏退出缩不回去 / 原件放错课程搬不走 / 右键翻译后没法记账 / 笔记只能挤在侧栏 / 译文翻完就丢」。这些都在 WebView2 的窗口层与阅读侧栏里，光看代码「好像接上了」不算，必须逐条有判据。

1. **标题条拖动的唯一实现**：`ui\index.html` 的标题条 mousedown 只调 `window.pywebview.api.drag_window()`；`_WinApi.drag_window()` 在 Python 侧跑拖动循环——`GetWindowRect` 记左上角、`GetCursorPos` 读系统光标、`GetAsyncKeyState(VK_LBUTTON)` 判松手、`SetWindowPos` 跟着挪。双击标题条走 `toggle_max()`。
   - 不许回到 JS pointermove + move_by（每步过一次桥，卡；指针离开标题条就丢事件）。
   - 不许回到 `ReleaseCapture()` + `SendMessageW(0x00A1, HTCAPTION)`：**2026-11-22 真窗口实测无效**——本窗口是 pywebview 的无边框 WinForms 窗口，WinForms 的 WndProc 不把这消息交给 DefWindowProc，系统拖动循环根本不启动，`SendMessage` 立刻返回 0、窗口纹丝不动（`check-window-real.py --drag` 量到位移 0px）。
2. **退出全屏必须还尺寸**：`restore_bounds()` 先 `SW_RESTORE` 掉最大化，再用 `SWP_SHOWWINDOW|SWP_FRAMECHANGED`（`0x0040|0x0020`）连设两次；页面在 `exitFullscreen` 后立刻调一次、260ms 再补一次。
3. **原件能搬走**：抽屉原件行必须有「移动」，弹窗选目标课程后调 `/api/move-originals`（原件 + 占位讲次一起搬）；成功后 `await boot()` 重取课程与讲次，再重画列表。
4. **译文能记成笔记**：译文结果出来以后才出现「引用翻译记成笔记」，点了把侧栏切到写作页、引用句是 `【译文 p.N】…`，保存的笔记 `kind="trans"`（列表用琥珀色，自己写的用绿色）。选中文字菜单**只能**由 `contextmenu` 打开，不许在 mouseup / pointerup 里再弹。
5. **记笔记 = 侧栏里切一页**（2026-11-22 用户：「记笔记和引用记笔记也是在侧栏的，其实切了侧栏页面而已」「只有一个框，引用的字是灰色的，不可以被删改」）：`#noteList`（列表）与 `#noteCompose`（写作页）互斥；写作页上面是灰底**只读**引用（`#npQuote`），下面一个输入框（`#npText`）；保存走 `/api/notes`，引用随之存 `q`，列表里带出来。不再有整页 `#page-note`，也没有 `#nDraft` / `#nAdd`。
6. **翻译就两个框**（2026-11-22 用户口述）：上面一个框输入（`#trSrc`，唯一可输入的地方），中间 `↑↓`（`#trSwap`）交换方向，下面出译文（`#trOut`）；只有出了译文，下面才出现「引用翻译记成笔记」。**2026-11-23 用户**：「这个（英文 ↑↓ 中文）就不可以放在两个方块中间吗，然后翻译再重新找一个位置」——方向行现在**夹在输入框与输出框之间**，且「翻译」按钮（`#trGo`）挪到面板标题行右侧（`.tr-head`），不再占两个框之间的位置。真窗口 W10 量纵向位置钉住这三点（方向行在输入框底与输出框顶之间、翻译按钮底 < 输入框顶）。
7. **拖选自己接管**（2026-11-22 用户：「只有选中没有确认…一松手就没有选择了」「选择的是中间，却变成开始到中间」）：文字层是绝对定位 + scaleX 的 span，浏览器自带的拖选在这种层上不可靠（anchor 会落到文档开头）。现在 `pointerdown` 用 `caretRangeFromPoint` 记 anchor、`pointermove` 用 `setBaseAndExtent` 扩展、`pointerup` **保留选区**；起点永远是按下的地方。
8. **滚动条槽固定**：`body.win #appScroll` 必须 `scrollbar-gutter:stable`——内容是「刚好高过一屏」时，滚动条出现/消失会让内容宽度来回变，界面上下抖、底边闪白条（用户 2026-11-22 图1）。
9. **relayout 不许自激**（2026-11-23 用户：「依旧一直闪烁，无法选中，我电脑指针都在闪」）：`relayout()` 靠「窗口 +1px 再改回」逼 WebView2 收一次 `WM_SIZE`，页面因此收到 `resize`；如果页面在 `resize` 里又调 `relayout()`，就是每秒八九轮的自激循环——窗口一直在改尺寸，整页反复重排、PDF 反复重画，指针也跟着闪（反例实测：2 秒 16 次 resize，且一直不停）。现在两道闸：① 页面记 `lastNudge`，自己 nudge 之后 2 秒内、变化 ≤2px 的 resize 直接吞掉；② Python 侧 `REL_COOLDOWN = 0.45` 秒冷却，重复调用返回 `skipped: "cooldown"`（如实说跳过了，不假装做过）。判据见 `check-window-real.py` **W13**。
10. **没有引用就不出灰框**（2026-11-23 用户：「如果正常记笔记（就是没有引用的情况下）就不用灰字」）：灰框只给「引用原文 / 引用译文」用。点「记笔记」时只引用**当前选中**（`currentSelText()`，限定在 `#pdftext` 内），选不到就是一条纯笔记——不再拿整页文字兜底当引用。灰框藏起来时输入框贴顶（`#noteCompose.no-quote textarea{margin-top:0}`）。判据见 `check-window-real.py` **W14** 与 `check-reading-tools.py` 第 8 条。
11. **讲次芯片排版**（2026-11-23 用户：「排版问题错误」+ 图1）：芯片是 inline-flex，标题独占「可收缩」的那一份（`.ttl{flex:1 1 auto;min-width:0}` + 省略号）；「占位」徽标与讲号一律 `flex:0 0 auto;white-space:nowrap`——不然窗口一窄，徽标被挤成竖排、讲号折成「T06-」/「2」。反例实测：去掉 nowrap 后「占位」高 24px、讲号高 34px（真窗口 W17 量到）。
12. **笔记颜色 + PDF 引用高亮**（2026-11-23 用户：「指针放上去之后要看到引用的那里，点击一下就常驻高亮，右键那个笔记可以选择颜色，同时也会改变高亮的颜色和那个笔记的标签颜色」）：每条笔记存颜色键 `c`（green/amber/blue/purple/red，服务端 `NOTE_COLORS`）；高亮画在 `#pdfhl`（画布之上、文字层之下、不吃鼠标事件），按「归一化空白后的全文 indexOf」找引用段落；悬停临时亮、点击常驻（`HL_PIN`，再点取消）、右键出 5 个色点，换色走 `/api/notes` 的 `color` 动作。**引用译文时必须另存原文 `qs`**——PDF 里没有译文，只有原句能高亮。
13. **笔记列表不许被压扁 / 样式不许串**（2026-11-23 用户：「翻译笔记怎么成一坨的了」图5）：`.nlist` 是 flex 列且 `max-height`，子项默认会被压缩——一条笔记被压到 25.6px、里面引用块 46.8px，看着就是「空的一坨」，所以 `.nlist > .nitem{flex:0 0 auto}`。另：译文结果框那条 `.trans` 样式**只能写成 `.tr-out .trans`**，笔记条目也叫 `.trans`——写成全局时笔记被塞进「12/14 内边距 + 55vh + 自滚动」的译文框里（实测 223px → 修后 94px）。
14. **悬停不许制造滚动溢出**：列表是 `overflow:auto`，悬停用 `translateX` 会把位移算进滚动区（实测 sw=273 / cw=271），鼠标一进去底下就冒横向滚动条——悬停只改边框与 `box-shadow`。
15. **点空白处取消选中**：`document` 上的 `pointerdown`（capture）里，目标不在 `#pdftext` / `.note-menu` 且不是右键时清掉选区。右键**不准清**（要留给「翻译这段 / 记笔记」菜单）。
16. **「最近 5 条」翻译历史放整块最下面**（2026-11-23 用户：「最近五条翻译移动到最底下去」）：在译文框与提示语之后，上面一条分隔线。
17. **动效**：页面切换用 `fade`、侧栏换页签/译文出来用 `panelIn`、菜单用 `pop`、高亮用 `hlIn`；并保留 `@media (prefers-reduced-motion: reduce)` 全关。新增可见元素时看有没有该动的没动。
18. **「课件 p.N」可点跳原件**（2026-11-23 用户：「讲义里的『课件 p.N』现在只是文字，点了不能跳到原件那一页」）：讲义是按课件生成的，正文/图注里的出处要能一点跳过去。三条硬约束：① **只有单击**才跳——`pointerdown` 记下起点，`pointermove` 位移 >3px 就算拖选，松手绝不跳（否则「选一段去记笔记」会变成「跳走」）；`pointercancel` 也不跳。② 判「点的是不是这几个字」用**字符偏移**（`caretAt` 的光标位置 → 整页拼接文字里的区间），不按「整段包含出处」粗判，点同一行别处不跳。③ 原件由服务端算（`GET /api/orig-of` → `engine\_draft.source_of()`，只复用这一处实现），认不出/页数不够就照实提示，不静默。标记只用 `span.cite` 加类名与 `title`，**不动 left/top/宽度/字号**（W3 对位判据量的就是这些）。判据：`check-citation-jump.py` 6 项 + `check-window-real.py` **W18**（真窗口：单击 → 打开原件且页码等于页面里写的 N；拖选、点同一行别处都不跳）。**靶子必须取 p.2 以上**——p.1 分不清「翻到第 N 页」与「永远停在第 1 页」，那是假绿。
6. **翻译历史最多 5 条**：存 `%USERPROFILE%\.pluma\translate-history.json`（`PLUMA_HOME` 可改），字段为时间 / 原文前 120 字 / 译文前 400 字；翻译页签顶部列最近 5 条，点一条回填 `#trSrc` 与译文。

**怎么验证它被执行**：`python tools\check\check-reading-tools.py` 必须**全绿**（项数以它打印的 N/N 为准，2026-11-25 起为 19/19；`--selftest` 23 条全部按预期），且 `--selftest` 全按预期（临时副本逐条造坏，证明判据会红）；提交钩子 `.githooks\pre-commit` 自动跑。

## 十二、文字层 / 已成稿列表 / 干净启动器（2026-11-22 用户定）

**为什么有这条**：用户按实测提了「选中的位置跟实际的字不完全重合」「生成完了之后 应该要在列表里面消失掉（虽然他还在那个课件里面），除非在课件里面选择重新生成」，并要求启动器单独放一个干净文件夹。三件都属于「代码看着对、真用起来错」，各配一条会失败的判据。

1. **文字层用 pdf.js 官方 TextLayer**：`renderTextLayer()` 必须 `new lib.TextLayer({textContentSource, container, viewport})`——每段一个 div，left/top 是整页百分比、宽度靠 scaleX。容器必须先 `box.style.setProperty('--scale-factor', String(vp.scale))`（官方层的字号是 `calc(Npx * var(--scale-factor))`；缺这个变量字号就错，选中框跟着偏）。不许回到「按行合并成一个 span」（只有整行的 left/top，逐段宽度还原不了）。官方层不可用时才退回按行合并，并把走的路记在 `#pdftext.dataset.tl`（official / official-fail / fallback）。
2. **已成稿的讲次不出现在生成列表**：后端 `lesson_meta()` 按磁盘事实算 `done`——原件目录里还有它那份源课件（`orig` 与文件名主干对上）**且** `01_讲义` 里有 `<讲号>_…pdf`；两条都成立才算成稿（只导入没生成的占位不算，出厂示例课程没原件也不算）。界面 `syncLessons()` 过滤掉 done 的讲并提示「另有 N 讲已成稿」。重做入口只有一个：课程抽屉的成品行「重新生成」（`data-fregen`）——点了把它放回列表并勾上（`REGEN` 集合），生成成功后自动移出、又回到隐藏。
3. **启动器单独一个干净文件夹**：`F:\DSH\apps\羽毛笔\` 里只放一个纯 ASCII 的 `启动羽毛笔.cmd`（`%~dp0` + 通配符找 `..\LaPluma\*.ps1`，带 `-Windowed`）；桌面快捷方式按 §六.2 直接指向 powershell + `一键启动.ps1`，不往这个文件夹里加 `.lnk` / `.ico`。目录里多一个文件、或启动器里出现一个非 ASCII 字节，都算红——936 代码页会把中文读成乱码，双击就没反应（§六.3 的同一个坑）。
4. **自测一律跑临时数据根**：要造「原件 + 成品」这类数据，用 `tools\check\_win_launch.py` + `PLUMA_TEST_DATA=<临时目录>`（在 import 之前改 `paths.DATA_ROOT`），跑完删掉；不许往用户自己的课程目录里造样本。2026-11-23 补：`NOTES_DIR` 以前写死 `~\.pluma\notes`，绕过了 `PLUMA_HOME`，自测造的笔记全落进用户真实笔记目录（TDEMO 几十条就是这么来的）——现在跟着 `USER_DIR` 走，笔记也进临时根。

**怎么验证它被执行**：`python tools\check\check-window-layer.py` 必须 **3/3**，`--selftest` 6/6（逐条造坏都要变红）；提交钩子自动跑。只有真窗口量得出的（窗口矩形、选中框对位、拖动），跑 `python tools\check\check-window-real.py`（会弹一下软件窗口，约 40 秒；加 `--drag` 再做一次真实鼠标拖动）：W1 真窗口 / W2 全屏进出还原（±2px）/ W3 文字层与 pymupdf 词框对位（±4px）/ W4 成稿隐藏与重新生成 / W5 只有右键弹菜单 / W7 relayout 幂等 + 底色不透明 / W8 Esc 能退出全屏 / W9 记笔记（侧栏写作页：灰底只读引用 + 1 个输入、保存带引用）/ W10 翻译两框（↑↓ 可换向、没译文不出现「引用翻译记成笔记」）/ W11 拖选（起点在按下处、松手保留、反向也对）/ W12 滚动条槽（出不出滚动条，内容宽度都不变）/ W13 relayout 不自激（之后 4 秒不再持续收到 resize）/ W14 无引用时不出灰框（有选中灰框回来）/ W15 笔记悬停与点击高亮 + 右键换色（标签色与高亮色同改）/ W16 点空白处清掉选区 / W17 排版不挤（讲次芯片徽标与讲号单行、笔记不被压扁、列表不横向溢出）/ W18 出处可点（单击「课件 p.N」打开原件第 N 页；拖选与点同一行别处不跳）/ W19 侧栏会话（三页签 / 气泡 / 出处片跳原件 / 没 key 不给假答案 / 清除）/ W6 拖动。

## 十四、产品仓只放能跑的代码（2026-11-22 用户定）

> **规矩正本在 PRTS**：R110（`CONVENTIONS.md` §63）与 `registry\repo-hygiene.json`；本节只留本仓执行件。

**为什么有这条**：用户原话「全部项目是不要有外露的后台资源维护的（这些归纳 PRTS 管理）只可以保留源代码在仓库里面，这点要记得」。

1. **能进仓**：源代码、启动/构建脚本、许可与说明（README / AGENTS / CHANGELOG / LICENSE）、运行必需资源（`assets\lapluma.ico`、`tools\print\pdfjs`、`tools\print\katex\fonts`）、示例课程数据 `DEMO\`、`docs\` 下的说明与界面截图、`.githooks\`。
2. **不许进仓**：真课件与真课程名（`courses.json` 只许 DEMO）、`_trash` / `_logs` / `.build`、exe / zip、一次性脚本（`_tmp` / `_probe` / `dbg-`）、**截图脚本**（`tools\check\shot-*.py`，2026-11-22 已迁 PRTS：`projects\课程\ops\lapluma\截图脚本-20261122\`）、后台台账与成本表——这些归 PRTS `projects\课程\` 的财产。
   - 真实课程标题/说明放**不进 git** 的 `courses.local.json`（`.gitignore` 已忽略；`courses_meta()` 用它覆盖仓里的 `courses.json`），本机界面照常显示「示例课程」这类标题，但仓里只有 DEMO。
3. 本仓的判据是 `check-repo-clean.py`（进仓文件白名单 + courses.json 只留 DEMO），提交钩子自动跑。

**怎么验证它被执行**：`python tools\check\check-repo-clean.py` 必须绿（193 个进仓文件全在白名单内）；PRTS 的 `check-repo-hygiene.ps1` 是权威判据，但它按 `registry\projects.json` 扫，LaPluma 目前只登记在 `ui-repos.json` 里，所以那边会跳过——这条缺口在此登记，不假装通过。

## 十五、课件页图按重要性选，不是先到先得（2026-11-23 用户定）

**为什么有这条**：用户看到日志「课件有 48 页带图，超过单讲上限 40 张，后面的图没导出」后问「不应该是以图片对于讲解的重要性来选择的吗 而不是先到先得名额吧」，并选了「按版面启发式排」。

1. **以前的错**：`extract_figures()` 按**页序抓前 40 张**，而「这页有图片对象」这个筛子会放行只挂模板徽标的纯文字页。实测 `示例课程Lecture 1`（57 页）：前 40 页里 10 页是徽标页（p.5、6、8、14、18、21、28、29、37、38），第 41–55 页的真图（细胞器那几页）全被砍——讲义里那几节一张图都没有。
2. **现在怎么排**（`_fig_score()`，只量版面与文字，不猜语义、可复算）：
   - 真图 = 图占页面 ≥1%（`FIG_MIN_AREA`）、原图短边 ≥300px（`FIG_MIN_PX`）、且同一张图不在 >3 页重复（`FIG_DUP_MAX`）；
   - 分 = 3.0×最大真图占比 + 1.2×真图合计占比 +（字数 <120 加 0.6，<300 加 0.2）−（页首命中目录/大纲/致谢/参考/复习/作业 减 1.5）；
   - 按分数从高到低取满 `MAX_FIGS`（40），**页序只在同分时定先后**；导出的清单仍按页序给模型（提示词要求按页序取图）。
3. **必须能复盘**：日志写「共 N 页：M 页有图片对象 → 其中 K 页是真图 → 按重要性取 40 张」，并把被丢掉的真图页**点名 + 给分**（「另有 5 页真图没进讲义 —— p.35(分 0.4)…」）；一张真图都没有（纯文字/矢量版式）时仍走整页兜底（`FALLBACK_FIGS=12`）。
4. **手闸优先于自动排序**：`<课程>\_lessons\<讲号>.py» 里写 `FIG_PAGES = [12, 13]»（必须进）与 `FIG_SKIP = [1, 48]»（不要），`fig_overrides()» 读它们，日志会写「手写指定覆盖」。
5. **判据**：`tools/check/check-figure-pick.py» 造真 PDF 量五件事——① 只有徽标的页不占名额（50 页里只有 12–50 有内容图 → 必须正好导出这 39 页）；② 名额不够时丢的是「参考/复习」那种低分页且日志点名；③ `FIG_PAGES/FIG_SKIP» 一票生效；④ **图区裁切**（图占 60% 的页宽高比裁成 ≈1，图占 92% 的页不裁）；⑤ **补图按节内容选页**（讲免疫的节配到免疫那页，不是第 1 页）。`--selftest» 把「先到先得 / 关掉裁切 / 退回页序」装回去，四个方向都必须变红（不红=假绿）。提交钩子自动跑。
6. **图要裁到图区**（2026-11-23，用户要「信息量」）：实测图页上最大一张图只占页面 **8.7%–41%**，整页截图一多半是页面正文与留白——讲义里那张「原件图」等于又贴了一遍正文。现在 `_crop_rect()» 取真图并集 + 2% 留白，按比例提 dpi（目标宽 1000px、上限 150dpi），体积与整页持平而内容只有图；图区 <12%（裁了像缩略图）或 ≥85%（等于整页）时不裁。
7. **补图按节内容选页**（2026-11-23，用户要「相关性」）：`ensure_figures()» 以前给没图的节**按页序**弹一张（弹到哪页算哪页，讲免疫的节配了张化学式）。现在用「节标题 + 正文」与该页文字的 **2-gram 重合度**选页；读不到原件文字时退回页序，并在日志里写「其余 N 张退回页序」。
8. **超长课件分块生成，不再硬截断**（2026-11-23）：源文本超过 `MAX_SRC»（45000 字符）时，`_page_chunks()» 按页切段、每段一轮模型、`_merge_parts()» 拼回去——节按段顺序接、§0 导读只留一份、术语表/附录/自测按首列去重，最后统一重编号。实测单讲课件最大 17288 字符（不触发），只有 144 页合订本那种才会分块。**注意**：纯文字/矢量版式的课件走「整页兜底导出」，那条路的清单必须照常返回（重写时漏过一次，被 `check-draft-chunks» 第 1 项抓出）。
10. **防伪图**（2026-11-22 用户：「90% 都要是原课件的图，也要防伪图」）：补图之前先算「这一讲原件里哪几页**真有**内容图」（`_draft.real_figure_pages()`，与 `extract_figures` 同一套判据：占页 ≥1%、短边 ≥300px、同图不重复 >3 页），清单里「页上只有徽标 / 纯文字」的旧页图一律剔掉，不当图用；模型自己引用了这种页 → 按「对不上清单」丢掉并写日志。实测：示例课程 T01 的 `gen/` 里躺着 p.14 / 18 / 21 三张旧残留，§4 引的 p.18 就是伪图；剔掉后 §4 由图序补回一张真图页，9 节 9 图全部指向真图页。**顺序不能反**：先防伪图，再考虑「没有原件图就生成一张」，否则生成图会盖住伪图。
11. **图和节的覆盖率（现状，2026-11-22 实测）**：4 份真有正文的讲义 · 41 个内容节 · 42 个图块 · 41 张指向真图页（**98%**）、1 张伪图（已修）、0 个没图的节。也就是「≥90% 是原件图」已经达到，短片是「图是不是原件里真有的那张」，不是张数。
9. **表格补结构化文字**（2026-11-23）：`get_text("text")» 把表格拍平成一行行文字、列关系全丢。有真表（≥2 行 2 列）时 `_table_text()» 补一段「行1: a | b | c」；没有表格的页一个字都不加（实测 11 份真实课件只有 3 份有表、共 6 张）。

**怎么验证它被执行**：`python tools\check\check-figure-pick.py» **5 项全绿** + `--selftest» 四个方向都变红；`python tools\check\check-draft-chunks.py» **3 项全绿** + `--selftest» 变红；真实课件复算：`示例课程\Lecture 1» 57 页 → 45 页真图 → 导出 40 张（p.41–55 全部回来，10 个徽标页出局，另 5 页低分真图被点名）。
## 十六、新功能先在截图覆盖表占位，推送前补齐（2026-11-23 用户定）

**口径正本在 PRTS**：`PRTS\CONVENTIONS.md` §42 的 **R122**（2026-11-23 用户定：「以后检测有新功能 截图的那边就要增加一个空位留补 等推送的时候再截图」）；PRTS 侧 `template\toolchain\check\check-shot-coverage.ps1` 会遍历 `registry\ui-repos.json` 跑到本仓。本仓只留执行件，不复制正文。

1. **登记表**：`docs\资产\截图覆盖.md`——功能总表里每条 ✅/🟡 一行；有图写 `界面-*.png` 文件名，没图写「待补 · 推送前」+ 原因。
2. **判据**：`python tools\check\check-shot-coverage.py`（提交钩子自动跑；`--selftest` 三红两绿）。
3. **推送前**把「待补」换成真图（PrintWindow，真窗口）；凑不出来的写清为什么，不许把「待补」留进 release。
4. **截图脚本不进仓**（§十四）：拍照脚本在 PRTS `projects\课程\ops\lapluma\截图脚本-20261122\shots-real.py`，本仓只放图。

**怎么验证它被执行**：`check-shot-coverage.py` 全绿 + `--selftest` 5/5；PRTS `prts.ps1 -Verify` 的「截图覆盖（R122）」一项。

## 十三、判据清单（谁是自动跑、谁是手动跑）

| 判据 | 跑法 |
|:--|:--|
| `check-stub-guard.py` | 提交钩子自动 |
| `check-distribution.py` | 提交钩子自动 |
| `check-ui-preview.py` | 提交钩子自动 |
| `check-ui-conflicts.py` | 提交钩子自动 |
| `check-lecture-rules.py` | 提交钩子自动 |
| `check-draft-json.py` | 提交钩子自动 |
| `check-reading-tools.py` | 提交钩子自动（阅读页 19 项：拖动 / 全屏 / 移动 / 翻译笔记 / 侧栏写作页 / 翻译历史 / 翻译两框 / 无引用不出灰框 / 讲次芯片排版 / 历史在底部 / 笔记颜色与高亮 / 笔记不压扁·点空白取消选中 / 四角停靠 / 最近阅读 / 铺满高度 / 侧栏宽度与窗口加宽 / 全屏拖动 / 全屏出血位） |
| `check-window-layer.py` | 提交钩子自动（文字层 / 成稿隐藏 / 干净启动器） |
| `check-inline-js.py` | 提交钩子自动（ui/index.html 里每段内联脚本过 node --check；引号/反引号写错立刻红） |
| `check-figure-pick.py` | 提交钩子自动（课件页图 5 项：按重要性选 / 徽标页不占名额 / 名额不够点名低分页 / FIG_PAGES·FIG_SKIP / 图区裁切 / 补图按节内容选页） |
| `check-draft-chunks.py` | 提交钩子自动（超长课件分块生成：分块提示 / 拼装重编号去重 / 表格结构化；用假 client，不花钱） |
| `check-citation-jump.py` | 提交钩子自动（讲义里的「课件 p.N」可点：/api/orig-of 认原件、只有单击才跳、翻到该页；6 项） |
| `check-cite-verify.py` | 手动 + 生成时（`audit_lesson.py --content` 顺带跑）：出处标注可核——句与原件该页文字重合低于阈值就报「疑似标错」并给出更像的页；只报告不拦（8 项） |
| `check-repo-clean.py` | 提交钩子自动（产品仓只放能跑的代码；courses.json 只留 DEMO） |
| `check-shot-coverage.py` | 提交钩子自动（功能总表 ↔ 截图覆盖表 ↔ docs\资产 三边对上；新功能没占位 = 红） |
| `check-rules-wired.py` | 提交钩子自动（本文件与 tools/check 对账） |
| `check-error-guard.py` | 手动：`python tools\check\check-error-guard.py`（打 14 条坏请求验错误兜底） |
| `check-fresh-install.py` | 手动：全新配置跑一遍首启流程 |
| `check-paths.py` | 手动：数据根 / 保存目录解析 |
| `check-figref.py` | 手动：讲义图引用路径 |
| `check-pdf-brand.py` | 手动：成品 PDF 的固定文案与品牌 |
| `check-startup-guard.py` | 手动：启动期自保（遮蔽目录 / stdout） |
| `check-update.py` | 手动：应用内更新逻辑 |
| `check-window-real.py` | 手动：真窗口量测 19 项（全屏矩形 / 选中框对位 / 成稿隐藏 / 右键菜单 / 出处可点 / 侧栏会话），`--drag` 含真实鼠标拖动；约 3 分钟 |
| `_win_launch.py` | 不是判据：自测启动器（`PLUMA_TEST_DATA` 指临时数据根），只给 `check-window-real.py` 用 |

## 十七、分发与升级（2026-11-24 用户定）

**为什么有这条**：用户在三件事上同时踩坑——① 另一台设备打开 v1.9.17 是浏览器页，不是软件窗口（启动器只查 `pymupdf`，`import webview` 失败后静默退回浏览器）；② 应用内更新卡片不再出现（v1.9.15 改文件夹版后 `feed/latest.json` 停在 1.9.9，且 `apply_update` 只认 `.exe`）；③ 下载 1.9.17 后 1.9.16 的课程不在了（文件夹版的数据根就是程序目录，新目录自然没有旧课程）。

1. **窗口组件是启动器的责任**：`一键启动.ps1` 必须检查 `pywebview`，缺了自动 `pip install pywebview`；`ui\server.py` 在窗口起不来时**先弹窗说明**（缺什么、怎么装、日志路径），不许静默打开浏览器。只有 `--no-window` 或用户明确点「先用浏览器」才走浏览器。
2. **每次发版必须重生成更新清单**：`python tools\build\make-zip.py --version X` → `python tools\build\make-feed.py --version X --app dist\LaPluma-X.zip`；清单里的 `assets.app` 指向文件夹版整包，`sha256` 必须与上传到 Release 的 zip 一致。`make-zip.py` 剔除 `feed/latest.json`，所以「改清单」不会改变发布包 sha256。
3. **文件夹版升级只覆盖程序文件**：`tools\upgrade\apply_folder.py` 等旧进程退出后覆盖 `ui` / `engine` / `tools` / `docs` 等，用户数据（`courses.local.json`、课程目录、`out`、`_logs`、`_trash`）一个都不动；`courses.json` 已存在时不覆盖；被覆盖的旧文件先备份到 `%USERPROFILE%\.pluma\update\backup-*`，失败自动回滚。
4. **课程库位置可独立于程序目录**（2026-11-25 用户：「主要是设定好那个库是在哪吧」）：库 = `courses.local.json` + 课程目录 + `out` / `_logs` / `_trash`。默认：程序不在系统盘时 = 程序目录；程序在 C 盘时按第 7 条自动放到别的固定盘（只有一块盘才留在程序目录）。「设置 → 课程库位置」可改到任意文件夹，记录在 `%USERPROFILE%\.pluma\install.json` 的 `library_root`，**重启生效**。改库位置时「复制过去」只补目标缺的文件，旧库不动。改库后 `paths.bootstrap()` 不得把库目录插到 `sys.path` 前面（会遮住新程序的模块）。
5. **检测到旧版本要先问，不许偷偷导入**（用户：「要么就加上个检测到有以前版本的 是否要导入？」）：`upgrade.pending_for()` 只列候选（`install.json` 记的数据根 → 同级目录 → Downloads / Desktop），界面给「直接改用 / 复制到当前目录 / 不用」三个选择；「不用」写进 `import_declined`，不再反复问。`upgrade.py --from` 保留为手动入口。
6. **卸载旧版被占用**：先关窗口，再 `python upgrade.py --stop-old --kill` 结束占用 8765–8775 的旧实例；日志与命令写进 `docs\使用\10-怎么更新.md`。卸载前用 `--where` 看库在不在旧程序目录里。
7. **默认库不在 C 盘**（2026-11-25 用户：「那么默认不要在 c 盘可以吗」）：程序在系统盘、且机器还有别的固定盘时，`paths._auto_library()` 在没配置过库时自动把库放到 `<那块盘>\羽毛笔库`，写 `install.json` 的 `library_root` + `library_auto`；只有一块固定盘才留在程序目录。程序目录里已有课程、用户点过「恢复默认」、或已配置过库时**一律不动**。已经在 C 盘的旧库由界面问一次「复制过去并切换 / 先不用」（`/api/library` 的 `create` 与 `off_c_decline`），不静默搬。挪库是复制后切换，原文件不删。

**怎么验证它被执行**：`python tools\check\check-distribution.py`（启动器必须有 `pywebview` 安装与 WebView2 提示、升级件齐全、make-feed 支持 `--app`、`/api/library` 与「课程库位置」接线在）＋ `python tools\check\check-paths.py`（第 8–13 项：库配置生效 / 目录缺失回退 / `PLUMA_DATA` 优先 / 默认行为；第 12–13 项：挑盘规则（非系统盘、跳过不能写、程序不在 C 不动）/ 自动挑选一次并写状态、有数据或点过「恢复默认」不搬；`--selftest` 要求造坏会红）＋ `python tools\check\check-update.py`（第十二项：app 资产 → 下载 zip → 覆盖程序、保留课程、留备份、写 `folder apply ok`）。三项都由提交钩子或手动跑；不绿就是没接上。


## 十八、阅读页四角侧栏 / 铺满高度 / 窗口加宽 / 全屏出血位（2026-11-25 用户定）

**为什么有这条**：用户按四张实测图提了「全屏拖不动 / 侧栏底线有空位 / 同侧想放两个功能 / 讲义视窗太窄要两侧加栏」，实现后又补一句「全屏的情况下也要保留出血位」。这几条都在窗口层与阅读侧栏里，代码看着对不算，必须量。

1. **四角停靠**：每侧一列、上下两格（左上 `lt` / 左下 `lb` / 右上 `rt` / 右下 `rb`），一格一叠页签；拖动页签到四个投放区，落哪格停哪格。面板只 `appendChild` 搬家，不复制 DOM；没有面板的格子 `hidden` 收起，只剩一格时它占满整列。显式写 `grid-column`（一侧 hidden 时自动排布会把讲义顶到第 1 列，实测 reader 只剩 36px）。
2. **铺满高度**：阅读卡片高度由 `fitReadCard()` 按「窗口高 − 卡片顶 − 12」钉住，讲义与侧栏一起到窗口底边；不许再回到 `max-height:calc(100vh - 190px)`（双侧栏时卡片只有 678 高，底边到窗口底边空 273px）。阅读页用满窗口宽度（`body.read-mode .wrap` 去掉 1080 上限），并隐藏 footer。
3. **侧栏宽度与窗口加宽**：左右各可拖 260–560（双击回 300），上下比例可拖 25–75，记 `pluma.sideW` / `pluma.sideSplit`。开 / 收 / 拉宽侧栏时窗口同步加宽，**delta 必须乘 `devicePixelRatio`** 再交给 `shift_width`（不乘时 70 CSS 只长 56px，讲义列缩 14px——真窗口实测）；只还我们借过的宽度（`WIN_EXTRA`），不把用户原来的窗口缩小。
4. **全屏拖动**：全屏时标题条被收起，按住阅读工具条空白处 → `setFullscreen(false)` 退出全屏回原尺寸 → 90ms 后调 `drag_window()` 继续跟手；最大化时 `SW_RESTORE` 后不再 return，同一个循环接着拖。不许回到「只还原、要拖第二次」。
5. **全屏出血位**：全屏不贴死四边，留 12px 界面底色（与窗口模式 `.wrap` 的 12px 对齐）并保留圆角。原生全屏的 UA 样式会把 `margin` 强制成 0（实测被吃掉），所以改用 `border:12px solid var(--bg)`；浮层兜底用 `inset:12px`。`::backdrop` 也用界面底色。

**怎么验证它被执行**：`python tools\check\check-reading-tools.py` **19/19 绿**，`--selftest` 23 条全按预期（会红才会绿）；提交钩子自动跑。窗口层用真窗口实测（本次 2026-11-25）：W20 卡片底边 818 / 窗口 830、整页无滚动；W21 左列 300×649、上下各 325；W22 侧栏 300→370、窗口 1566→1636（+70）、讲义列 918 不变；W23 全屏拖动 (+151,+90) 且退出全屏、尺寸还原；W24 全屏内容四边各留 12px。
