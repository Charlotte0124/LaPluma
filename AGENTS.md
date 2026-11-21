# 羽毛笔 La Pluma · 工作守则

> 工作目录设为本仓根时自动注入。这里只放**每次都要遵守**的硬规矩；产品说明在 `README.md`，用法在 `docs\`。
> 一条规矩必须带检查点，没有检查点的规矩等于不存在。

## 一、界面改动：先出图，再做（2026-11-16 用户定）

**为什么有这条**：提交 `390bd7b`（2026-11-16 20:20）把「成品形态（单本/合订本）」与「问课件」两块界面直接落库，用户此前没看过任何图，事后问「不是说会给我渲染图的吗」。
真因不是忘了，是**规矩只活在助手记得的地方**：仓里没有这条文件、没有判据、也没有放设计稿的位置，所以漏了不会变红，也没人发现。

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

- 作者只用 `Ryo <210612614+Charlotte0124@users.noreply.github.com>`。
- 禁 `Co-authored-by`，禁任何 bot / AI / 工具署名。
- 一个提交做一件事；上传前扫一遍密钥、本机路径、真实人名。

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
2. 启动入口只有一个：`启动羽毛笔.cmd`。要 `-Lan` / `-NoWindow` 走 `一键启动.ps1`，不要另造入口。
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

**为什么有这条**：我为了截图和回归，反复用 Playwright / 无头浏览器跑检查，用户浏览器里堆了 7 个 `127.0.0.1:8896` 标签页。用户原话：「可以不要一直弹出浏览器吗」「你在浏览器可以做出来的，软件做不出来」「我也不会看截图」。

1. **任何起服务的脚本/检查，必须同时带 `--no-window --no-browser`**：`--no-window` 只是不起自绘窗口，服务端仍会 `webbrowser.open` 叫系统浏览器——这是那 7 个标签页的来源。
2. 验收以**软件自己的窗口（WebView2）**为准：截图用 `PrintWindow` 抓真窗口，不用浏览器页代替。
3. 浏览器只允许在用户明确要求时手动打开；不许把它当默认验证手段。
4. 给用户看结果时，一段话＋关键数字就够，不必附截图（用户明确说不看）。

**怎么验证它被执行**：`grep -L -- "--no-browser" tools/check/*.py` 里出现起服务的脚本即算红；`.githooks\pre-commit` 每次提交都会跑 `check-ui-conflicts`，它起服务的那一行必须带这两个开关。

## 九、改完必须落规矩，规矩必须接钩子（2026-11-22 用户定）

**为什么有这条**：用户原话「每次改动结束之后都要保存最新的规矩，不然永远都会发生老问题，并且制作钩子防止这事情发生、确保这规矩运行」。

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
6. **翻译历史最多 5 条**：存 `%USERPROFILE%\.pluma\translate-history.json`（`PLUMA_HOME` 可改），字段为时间 / 原文前 120 字 / 译文前 400 字；翻译页签顶部列最近 5 条，点一条回填 `#trSrc` 与译文。

**怎么验证它被执行**：`python tools\check\check-reading-tools.py` 必须 **12/12**，且 `--selftest` 12/12（临时副本逐条造坏，证明判据会红）；提交钩子 `.githooks\pre-commit` 自动跑。

## 十二、文字层 / 已成稿列表 / 干净启动器（2026-11-22 用户定）

**为什么有这条**：用户按实测提了「选中的位置跟实际的字不完全重合」「生成完了之后 应该要在列表里面消失掉（虽然他还在那个课件里面），除非在课件里面选择重新生成」，并要求启动器单独放一个干净文件夹。三件都属于「代码看着对、真用起来错」，各配一条会失败的判据。

1. **文字层用 pdf.js 官方 TextLayer**：`renderTextLayer()` 必须 `new lib.TextLayer({textContentSource, container, viewport})`——每段一个 div，left/top 是整页百分比、宽度靠 scaleX。容器必须先 `box.style.setProperty('--scale-factor', String(vp.scale))`（官方层的字号是 `calc(Npx * var(--scale-factor))`；缺这个变量字号就错，选中框跟着偏）。不许回到「按行合并成一个 span」（只有整行的 left/top，逐段宽度还原不了）。官方层不可用时才退回按行合并，并把走的路记在 `#pdftext.dataset.tl`（official / official-fail / fallback）。
2. **已成稿的讲次不出现在生成列表**：后端 `lesson_meta()` 按磁盘事实算 `done`——原件目录里还有它那份源课件（`orig` 与文件名主干对上）**且** `01_讲义` 里有 `<讲号>_…pdf`；两条都成立才算成稿（只导入没生成的占位不算，出厂示例课程没原件也不算）。界面 `syncLessons()` 过滤掉 done 的讲并提示「另有 N 讲已成稿」。重做入口只有一个：课程抽屉的成品行「重新生成」（`data-fregen`）——点了把它放回列表并勾上（`REGEN` 集合），生成成功后自动移出、又回到隐藏。
3. **启动器单独一个干净文件夹**：`F:\DSH\apps\羽毛笔\` 里只放一个纯 ASCII 的 `启动羽毛笔.cmd`（`%~dp0` + 通配符找 `..\LaPluma\*.ps1`，带 `-Windowed`）；桌面快捷方式指向它。目录里多一个文件、或启动器里出现一个非 ASCII 字节，都算红——936 代码页会把中文读成乱码，双击就没反应（§六.3 的同一个坑）。
4. **自测一律跑临时数据根**：要造「原件 + 成品」这类数据，用 `tools\check\_win_launch.py` + `PLUMA_TEST_DATA=<临时目录>`（在 import 之前改 `paths.DATA_ROOT`），跑完删掉；不许往用户自己的课程目录里造样本。2026-11-23 补：`NOTES_DIR` 以前写死 `~\.pluma\notes`，绕过了 `PLUMA_HOME`，自测造的笔记全落进用户真实笔记目录（TDEMO 几十条就是这么来的）——现在跟着 `USER_DIR` 走，笔记也进临时根。

**怎么验证它被执行**：`python tools\check\check-window-layer.py` 必须 **3/3**，`--selftest` 6/6（逐条造坏都要变红）；提交钩子自动跑。只有真窗口量得出的（窗口矩形、选中框对位、拖动），跑 `python tools\check\check-window-real.py`（会弹一下软件窗口，约 40 秒；加 `--drag` 再做一次真实鼠标拖动）：W1 真窗口 / W2 全屏进出还原（±2px）/ W3 文字层与 pymupdf 词框对位（±4px）/ W4 成稿隐藏与重新生成 / W5 只有右键弹菜单 / W7 relayout 幂等 + 底色不透明 / W8 Esc 能退出全屏 / W9 记笔记（侧栏写作页：灰底只读引用 + 1 个输入、保存带引用）/ W10 翻译两框（↑↓ 可换向、没译文不出现「引用翻译记成笔记」）/ W11 拖选（起点在按下处、松手保留、反向也对）/ W12 滚动条槽（出不出滚动条，内容宽度都不变）/ W13 relayout 不自激（之后 4 秒不再持续收到 resize）/ W14 无引用时不出灰框（有选中灰框回来）/ W15 笔记悬停与点击高亮 + 右键换色（标签色与高亮色同改）/ W16 点空白处清掉选区 / W17 排版不挤（讲次芯片徽标与讲号单行、笔记不被压扁、列表不横向溢出）/ W6 拖动。

## 十四、产品仓只放能跑的代码（2026-11-22 用户定）

**为什么有这条**：用户原话「全部项目是不要有外露的后台资源维护的（这些归纳 PRTS 管理）只可以保留源代码在仓库里面，这点要记得」。规矩**正本**在 PRTS 的 `CONVENTIONS.md` §63 与 `registry\repo-hygiene.json`（隐私仓），本仓只留指针，不复制正文。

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
4. **手闸优先于自动排序**：`<课程>_lessons<讲号>.py` 里写 `FIG_PAGES = [12, 13]`（必须进）与 `FIG_SKIP = [1, 48]`（不要），`fig_overrides()` 读它们，日志会写「手写指定覆盖」。
5. **判据**：`tools/check/check-figure-pick.py` 造真 PDF 量三件事——① 只有徽标的页不占名额（50 页里只有 12–50 有内容图 → 必须正好导出这 39 页）；② 名额不够时丢的是「参考/复习」那种低分页且日志点名；③ `FIG_PAGES/FIG_SKIP` 一票生效。`--selftest` 把「先到先得」装回去，①② 必须变红（不红=假绿）。提交钩子自动跑。

**怎么验证它被执行**：`python toolscheckcheck-figure-pick.py` **3 项全绿** + `--selftest` 两项都变红；真实课件复算：`示例课程Lecture 1` 57 页 → 45 页真图 → 导出 40 张（p.41–55 全部回来，10 个徽标页出局，另 5 页低分真图被点名）。

## 十三、判据清单（谁是自动跑、谁是手动跑）

| 判据 | 跑法 |
|:--|:--|
| `check-stub-guard.py` | 提交钩子自动 |
| `check-distribution.py` | 提交钩子自动 |
| `check-ui-preview.py` | 提交钩子自动 |
| `check-ui-conflicts.py` | 提交钩子自动 |
| `check-lecture-rules.py` | 提交钩子自动 |
| `check-draft-json.py` | 提交钩子自动 |
| `check-reading-tools.py` | 提交钩子自动（阅读页十二条：拖动 / 全屏 / 移动 / 翻译笔记 / 侧栏写作页 / 翻译历史 / 翻译两框 / 无引用不出灰框 / 讲次芯片排版 / 历史在底部 / 笔记颜色与高亮 / 笔记不压扁·点空白取消选中） |
| `check-window-layer.py` | 提交钩子自动（文字层 / 成稿隐藏 / 干净启动器） |
| `check-inline-js.py` | 提交钩子自动（ui/index.html 里每段内联脚本过 node --check；引号/反引号写错立刻红） |
| `check-figure-pick.py` | 提交钩子自动（课件页图按重要性选：徽标页不占名额 / 名额不够丢低分页并点名 / FIG_PAGES·FIG_SKIP 生效） |
| `check-repo-clean.py` | 提交钩子自动（产品仓只放能跑的代码；courses.json 只留 DEMO） |
| `check-rules-wired.py` | 提交钩子自动（本文件与 tools/check 对账） |
| `check-error-guard.py` | 手动：`python tools\check\check-error-guard.py`（打 14 条坏请求验错误兜底） |
| `check-fresh-install.py` | 手动：全新配置跑一遍首启流程 |
| `check-paths.py` | 手动：数据根 / 保存目录解析 |
| `check-figref.py` | 手动：讲义图引用路径 |
| `check-pdf-brand.py` | 手动：成品 PDF 的固定文案与品牌 |
| `check-startup-guard.py` | 手动：启动期自保（遮蔽目录 / stdout） |
| `check-update.py` | 手动：应用内更新逻辑 |
| `check-window-real.py` | 手动：真窗口量测（全屏矩形 / 选中框对位 / 成稿隐藏 / 右键菜单），`--drag` 含真实鼠标拖动；约 40 秒 |
| `_win_launch.py` | 不是判据：自测启动器（`PLUMA_TEST_DATA` 指临时数据根），只给 `check-window-real.py` 用 |
