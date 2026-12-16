# 科研 PPT 跨 Agent 执行契约（STYLE-24）

先读主 Skill，再依 1→7 做。**不会读到前一轮聊天的 Agent，也应能按本文件独立执行。** 用户已有要求优先：禁止先定框；正文统一导航；发挥图文主辅，不固定正文模板，不给单图硬配说明。折角章签只是一份稿件的已认可组件，不是全局样式。保留原始图表和重要标注，已有条件下可修改版式。

## 画前到交付

新增字段与默认路线见[一套真实图文稿](actual-workflow.md)。

另须执行 [STYLE-25 证据实图关](visual-pilot.md)：PLAN 保存主图面板及实际素材；只有选做实图小样时填 pilot_pages 并绑定 pilot 文件。

- **先做画前两阶段确认（`confirm_ui` 或 DSH 问答）。** 阶段一、二必须是同一次真实会话；DSH 用 `ask_user_question` 后交 `pd.py confirm` 生成 `channel:"dsh"` 回执，网页用原版 `confirm_ui` 得到 `channel:"web"`。程序核对原件、上下游散列、最终状态、页数和 `refine_spec=false`；两种回执都不可伪造。旧项目可沿用同论文、同页数、方向仍有效的回执；改方向先重开。`spec_review` 不能替代任一前置阶段。
- **先证据后图文，再参考 SVG。** 从原 PDF 或用户稿锁源；为每页提炼作者结论、原文页／段落／图号，列主证据、对照及辅助证据的实际阅读顺序。裁原图记页码与裁切位置；保留组名、图例、尺度、坐标和统计标记。不给每图强加解释。封面核发表日期与 IF 年份及来源；评审记录留定位。
- **真看原件与观察。** 递归布局按目录分类 `封面/目录/正文/*_elements.svg`（也兼容旧 `样本目录/elements.svg`），不碰未返工合集。打开实际 SVG 看预览，对照 CSV 的素材编号、物理行号及该行的 SVG 候选，记录用什么结构、如何按证据改。汇成原件对照图；自主设计页在图集中展示候选及自拟草图，不充当库内原件。发现旧版路径失效，按同源 ID、归属和原件查证，不静默替换。
- **Nature 阶段先做真实图文试排，再用 PPT Master 定正式可编辑图元。** 看清主次、图文配比和阅读路线后才允许用分隔线；配色、形状、图元必须服务内容。逐页计划至少和观察计划一样详细，不够具体或只有模板格子不准开画。
- **原生绘制。** 跑 `workflow_gate.py prepare` 后，将已核对的同一 SVG 复制到正式工作目录，再运行 `native_build.py PROJECT PPTMASTER_SCRIPTS PLAN PLAN_OK PPTX DRAWING_JSON`。依序执行原版 SVG 样式收紧、canonical final 质量检查、PPT Master 原生 PPTX 导出，并保存原始报告与命令日志；不能用整页截图当可编辑页。只改已存在的原生 PPTX（如导航）可走明确的 `native-revision`，记录实际改动、受影响页和比对报告，不能伪称跑了 SVG 导出。发现换行或尾字裁切时，只修受影响的文字框：先核字体和实际字宽，再按锚点适当扩框或关闭自动换行、自动缩放，不以缩字塞回；改完更新绘制版本并重渲染。
- **原生质检报告与局部修订。** 新报告必须写入制作目录 validation/svg_quality_report.json，由 PPT Master 核对当前 SVG 指纹，不复用旧报告。失败后使用独立工作目录重试。仅换版式不增删媒体；新增原图必须已在获准页面的第 1 步证据中登记哈希，并实际被该页引用。未改页与原媒体继续按原字节核验。
- **同版视觉验收。** 看每张渲染与整套总览，独立核主证据字号、对照贴近性、读序与导航一致性。每正文页填实际空白率和最大的单幅原图占比，单幅 < 50%，同组真实多面板组合不算一张单图，仍需核组合中主证据清楚。不以底色、装饰或大单图填空。图号、顺序和剪裁不对即退回。局部改稿检查基线的未改页不变，纯版式稿保护媒体字节。
- **先发技术通过的初稿和总览，再收按页意见。** DSH 用 `present` 发文件卡与同版总览，用户回复即评审；网页用 `spec_review`，批注以已发初稿版本为依据。评审记录都绑定原始回执、版本哈希与总览；打不开网页记原因并改用聊天，不假写已开网页。首次 `release` 只得到 `draft-cleared`；定稿额外传 `--final-review`。

## 清单字段速查

每步 `start`；复核后 `pass --artifact 此步清单.json --review "具体结果"`。首件必须是该步类型，不可拿同一个占位文件串关。需要版本绑定的文件都写成 `{"file":"相对清单或绝对路径","sha256":"实际 SHA-256"}`（PowerShell: `Get-FileHash -Algorithm SHA256`，使用小写）。每个清单根层 `schema:1, kind, source`；source 与计划使用同一论文版本标识。逐页条目从 `page:1` 开始连续。项目内每版使用独立 STATE。

| 步骤 / kind | 最少产物与字段 |
|---|---|
| 1 `evidence` | `paper` 锁定原文；`mode:"new"` 或 `"revision"`。修订额外填 `baseline`、`changed_pages`、`preserve_media`（仅改排版时 true）。`slides[]` 每页 `claim, source, reading_order`，在最终计划对应 `page_claim, page_source, evidence_order`。 |
| 2 `references` | `contact_sheet` 锁定总览，`library_root` 可显式配置已返工库；confirm 在本步绑定同会话的 stage1、selection、stage2、result、session 及 source、confirmation_ref。`slides[].basis` 与最终计划完全一致。`basis` 有 `id, svg, observation, observation_file, observation_line, structure`。svg、CSV 路径相对 PLAN；行号含表头。无合适的库内候选时用 `mode:"custom", candidates:[实际核查项], reason, structure`，不填假 SVG。 |
| 3 `composition` | `slides[].nature` 与最终计划一致，第 3 步默认 trial_mode=svg，逐页 trial_svg 与 trial_render；可选 PPTX 模式。普通文献结果页按 [Nature 模块](../modules/nature-visual/MODULE.md) 登记逐组图文、排法取舍和元素落点，步骤 3 与最终计划绑定时均检查。 |
| 4 `construction` | `slides[].pptmaster` 与最终计划一致；design_spec、spec_lock 绑定文件；不再提供 confirm，第 2 步回执继续生效。 |
| 5 `drawing` | `method:"ppt-master-native"`，`prepare, pptx, svg_report, build_log` 由 `native_build.py` 生成。原生局部编辑使用 `method:"native-revision"`，`svg_report` 写实际比对 JSON（类型 `native-revision-report`；见下），日志真实记录修改和必要的文字修正。 |
| 6 `screening` | `qa, montage` 为同版逐页验收与总览文件的引用；另加 measurement 绑定下节测量输出。QA 根字段 `pptx_sha256, slides`；每页 `page, render, render_sha256, status:"pass", review`，正文另加 `blank_pct, max_single_image_pct, navigation, reading_order_review`。 |
| 7 `delivery` | `pptx, preview, release` 加 `destination`，并给 `presented{turn_ref, files}`（网页通道用 `message_id`）；须先通过 release 再填真实交付结果。`preview` 是第 6 步总览。 |

`native-revision-report`：根字段 `kind:"native-revision-report", pptx_sha256, baseline_sha256, changed_pages`，按实际比对产生。脚本交付时再独立比对基线。没有 user 认可不得把版式规则从单个项目升级为所有项目规则。

定稿 `--final-review` 根字段：`source, pptx_sha256, approved:true, approval_ref, draft_release, draft_turn_ref`（网页通道用 `draft_message_id`）, `draft_pptx_sha256, preview_sha256, review_log`。`draft_release, review_log` 是版本引用。评审日志填 `mode:"dsh_review"`（网页 `"spec_review"`、聊天 `"chat_fallback"`），带 `draft_turn_ref` 或 `draft_message_id`、`draft_pptx_sha256, preview_sha256, opened_after_delivery:true, review`；网页方式绑定 `browser_record`，聊天方式写 `reason`。两者都必须在发初稿后真实执行。

**程序验的是文件、状态、范围和版本，不会替人判断构图是否好看，也不会证明人工填的用户确认或视觉测量是真的。** 必须看同版导出成片；不合格写 `hold` 退回原步。旧稿使用 `--audit-existing` 仅复核，不补签、不产生新版放行回执。


## 哪些检查自动卡关

- 默认自动卡关：原文证据与同版确认；全部已登记证据图的图件身份、坐标和尺寸，从实际试排、计划、导出工作 SVG 到原生 PPTX，并在放映 PDF 核对实际落点。非结果页也查。与实验无关的装饰不混进证据表；没有图的页不强制填图。
- 人工必须做：核原文语义、图注、投影可读性和页序。程序不代替人判断是否好看、是否把研究设计讲歪。
- SVG 对 PNG 同源复渲染是第 3 步自动放行条件；第 6 步的放映 PDF 与逐页 PNG 相符是交付自动硬检查。第 7 步先发审阅稿（DSH `present` 或网页 `spec_review`）再留真实评审记录；只有定稿才硬查同版评审记录与用户批准，不能在发审阅稿前补写。

## 实际使用的原生局部修订与审阅命令

- **DSH 通道速记**：画前 `pd.py confirm answers.json`；交付 `pd.py deliver --turn-ref`；定稿 `pd.py final --approval …`；底层脚本照旧可单独运行。
- **局部修订**：先以同版 SVG 导出候选，不另画第二套。再运行 python scripts/assemble_native_revision.py EVIDENCE PLAN CANDIDATE_DRAWING OUTPUT_PPTX DRAWING_JSON BUILD_LOG REVISION_REPORT。只合入获准页；用已有图片字节或经获准页证据匹配的新图。母版、未改页、旧媒体逐字节保留。若候选需要变更母版或含不支持的原生依赖（如图表、批注、音视频），停下检查，不强制合入。候选不是交付文件，合入后对实际成品走步骤 6、7。
- **审阅留证**：DSH 通道用 `pd.py final` 写 `review_log.json` 与 `final-review.json` 并绑定 `presented.turn_ref`；网页通道仍用 `record_review_open.py` 绑定实际访问。只接受初稿发出后的真实记录；输出不表示用户已批准定稿。过去只有日志、未正式绑定的版本仍属历史缺口，不伪造回执。
- **第 3 步预览**：第 3 步自动放行除核对原图和坐标，还须复渲染同比；也可独立运行 python scripts/verify_trial_previews.py COMPOSITION（依赖 Playwright、Edge、Pillow），在本机复渲染并逐图比对，不做第二套稿；同环境须使用相同字体。人工逐页判读仍不可省略。

## 可重复的图文测量

用当前版 PPTX 导出同版 PDF，PDF 逐页生成 PNG/JPEG 和总览，再运行：

    python -X utf8 scripts/measure_render.py PLAN PPTX RENDERED_PDF MARKINGS MEASURED_JSON

依赖已有 PyMuPDF（import fitz）。MARKINGS 不需例外时填空对象 {}。工具输出每页 PDF 图片框编号；可排除占幅不足 10%、不属于原文证据的小装饰（如 {"4":{"exclude":{"1":"小型装饰标志"}}}），仅影响空白率。组合图须分别放入面板，不再接受 compound 面积豁免。图框与文字行框并集测量，程序不认识有意义的轴、图例或对照，图内空白仍计在图片框内。输出写入 screening.measurement；QA 的两项数值须对得上，不能只凭目测估值。

初稿与定稿文件字节不变并已提交第 7 步时，用 hold 7（说明由审阅稿进入定稿）、start 7，再以新交付回执路径运行 --final-review；画稿有变化就从最早受影响步骤开始，不复用旧版 QA。

### 放映硬检查补充

- **第 1–4 步文案绑定。** 除封面和目录，每页 evidence 的 `on_screen` 是稿件上实际出现的文字清单，一条对应一个原生文字框或表格单元；同框手动换行仍是一条，重复显示须重复登记。每条 `text` 按最终上屏字样写，`mode` 为 `quote`、`translation`、`paraphrase` 或 `label`。前三种逐条记录从 1 起的 `pdf_page`、同一原文页可搜索到的 `source_fragment`（至少 12 个非空字符）和实际语义核对 `review:"pass"`；直接引文还须和原字一致。例：`{"text":"Foo","mode":"translation","pdf_page":4,"source_fragment":"actual searchable words from PDF","review":"pass"}`。用 `label` 只登记客观章名、本页页码、已登记原图号，不能把结论标成标签。原论文图片内部标签保留原状，不是新增的文字框。程序在开画前对 SVG 试排比对、交付前对 PPTX 原生文字比对；它不判断总结翻译是否忠实，制作者仍必须真正逐条核对。不改变已有封面书目信息核对规则。
- **第 3 步同图复渲染为必过项。** 走默认 SVG 路线时，`workflow_steps.py ... pass 3` 调用 `verify_trial_previews.py`，使用本机 Microsoft Edge + Playwright 对实际 SVG 逐页复渲染并比对 PNG。不需要另制 PPTX。依赖不可用应停在本步，不能伪填。若需要生成供人先审的 PNG，可运行 `python scripts/verify_trial_previews.py COMPOSITION --render-dir NEW_DIRECTORY`，看过后按实记录每页 PNG 路径、哈希与复核；生成本身不等于通过。建议 SVG 明确像素宽高、viewBox，证据图用本项目相对路径或内联位图。
- **第 6 步用 PowerPoint 产生放映文件。** `python scripts/render_powerpoint.py PPTX NEW_OUTPUT_DIRECTORY`（Windows PowerPoint、pywin32、PyMuPDF、Pillow），实际输出 deck.pdf、逐页 PNG、montage.png 与源文件指纹，源稿只读。读完每页 PDF/PNG 后按规范填 QA。程序在交付前从 PDF 重新测量，不能靠手填与测量表互相对上。正文导航用同一真实构件：位置、颜色/图形、字级、字重与对齐一致；当前章节按计划变化。默认顶部区域到页高 9%，非默认方案在 PLAN 的 `navigation_bottom` 记录实际区域（0.025–0.20），不能用来藏第二页顶标题。章名字符长度不同允许文本框自然宽度不同；不允许换位置或缩小字体蒙混。导航建议使用原生、可审的实际形状，不只填 QA 声明。
- **组合图不是例外申报。** 如须让一组图跨半页，由同一组结论组织多个真实原始面板，面板分别置为原生图片，使图表可逐个核查；总组可以跨半页，不限制。单个图片框不能只写两个面板号就免测。`markings.json` 可空，排除仅适用于小于 10% 的装饰图，且不能排除原文证据；所有实际图片框都计算最大单图面积。
- **第 7 步必须绑定本次放行文件。** 交付文件、总览和 QA 同时匹配第 5、6 步实际产物；同论文的旧版真实回执也不能登记到新稿。以上为新项目要求，旧稿只作回看，不补签。

第 3 步按[真实排版决策和双读序验收](ecDNA-layout-replay.md)核对本页讲述顺序、实际看图顺序和必要的换组；第 6 步复核同一顺序。不是新增样稿。

**独立反馈记忆（必走）：** 执行[反馈登记 → 项目召回 → 画前校验 → 放映复核](../modules/style-memory/MODULE.md)。以现有风格库为基础，新要求提交给结构化记忆脚本，按范围复用；不能只在聊天里答应，也不能把单稿要求写成全局规则。

第 2 步放行时就核对实际 SVG 与观察 CSV 行、论文和页数，所选原件和 CSV 的指纹纳入阶段总账。不等到开画前才发现选错或被换版；如果其间变动，从第 2 步重验。

## 第 3 步正文实物检查（普通文献，不改开题分支）

第 2 步仍先选合适的整页 SVG 和观察行，不固定原框、原比例与配色。第 3 步 `composition.references_sha256` 必须是同版第 2 步参考清单的 SHA-256。每张非封面/目录的正文页，使用已返工 SVG 时在 `trial_review.basis_links` 记录至少一条真正沿用的区域关系。例：

```json
{"source_ids":["main","side"],"relation":"left_of","targets":[{"panel":"Fig. 2i"},{"text_row":5}]}
```

- 两个源 ID 必须在打开的已返工 SVG 中唯一且有实际渲染几何。选原有区域的 ID，不改素材。两个落点只能是该页真实原图（同版已核图号）或第 1 步 `on_screen` 中有原文出处的文字（1 起算）；不能用装饰或空容器当证据。支持左/右 `left_of` 和上/下 `above`，比较的是实际分区，不检查像不像固定模板。有其他布局先找一个真正继承的主关系作为锚点。实无合适基底，回第 2 步按原有自设计分支记录看过的候选与理由，不填假 ID。
- 结果页原有 `figure_text_pairs` 仍逐组覆盖图件；为每组补 `visual_role`（`comparison` 或 `support`，每页至少一个比较组）。每个比较组补 `screen_comparison`，如 `{"rows":[6,7],"test":"联合组","control":"抗 PD-L1 单药","finding":"终点重量低于"}`。三项必须在这些实际配文中出现；不把图注、测量名称或全页标题当每组结论。程序检查被绑定配文与本组实际距离、是否覆盖原图、是否更近别组，以及跨比较组重复使用同一句。辅助图可以从属于同一主结论，不强制补数值或逐图另配一句。确属原文没有对应对照的直接观察，可用 `visual_role:"observation"`，沿用 `screen_comparison.rows`，填 `observed`、`finding` 对应实际文字及 `why_no_comparator`；不可用它跳过作者已做的对照。结果页至少有一个比较组或直接观察组；措辞不得把相关性或观察夸成因果。
- 背景页加 `trial_review.background_flow`，如 `{"gap":[3],"prior":[4,5],"question":[6]}`。同一页或连续背景页要完整呈现原文的研究缺口、已有依据、本文问题，不能同一句占三个位置。程序查真实上屏与分区顺序；人工核对作者有没有给出这条联系，不为了填字段造“已知机制”。
- SVG 路线借用本来就要运行的同源复渲染，读取画面文字框；可编辑 PPTX 试排路线从同版放映 PDF 读取文字位置。所有科学比较仍需实际读图核对。自动通过不保证视觉美观、文字准确或语义充分；看不懂仍在第 3 步改。既有已交付文件不改；未完成项目若只有旧第 3 步回执，应保留原记录或备份，再回第 3 步复验，不沿用旧放行。
