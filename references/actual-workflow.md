# 一套图文稿，按实际工作顺序做

本 Skill 的默认路线不是“先做一份全套 PPTX 再做小样”，而是先逐页构造真实图文 SVG，同步整理计划；看真实图文、校验后，沿用同一构造做原生 PowerPoint。七步是七个核对动作，不是七份成稿。PowerPoint 原生试排是备选输入，并不额外强制小样。源论文与已有项目不覆盖。

1. **原文和图裁清楚。** 原始 PDF 与版本哈希；读结论与图例，先核尺度、读数和对照；每页说法不强于作者证据。记录原文页 (从 1)、可检索短原文 source_fragment（至少 12 字符）、supports 和 comparison，并标 source_review.status="pass"。结果页 figures 有真实主图，所有页面凡登记为原文证据的图，逐图列 panel、asset、asset_sha256、pdf_page、pdf_box（原页点坐标 [x0,y0,x1,y1]）及 crop_review（组别、标记、尺度、是否含邻图）。程序从原 PDF 重裁比较，人工确认“图确实支持结论”。只有原文摘得对不等于归纳得对。
2. **先确认方向、核 SVG 关系。** 画前两阶段必须真实发生：DSH 用 `ask_user_question` + `pd.py confirm` 生成 `channel:"dsh"` 回执；网页用原版 `confirm_ui` 得到 `channel:"web"`。同论文同方向才复用。打开已返工原件，对照观察 CSV 学习分区和读序，不把原形状当固定口袋；无合适样本，有据可自主设计。
3. **直接做一套真实图文稿。** 先摆主图和邻近对照、定量，再放辅助，分隔最后加。默认 composition 写 trial_mode="svg"、evidence_sha256；slides 含 page、nature、trial_svg（完整真实 SVG）、trial_render（实际 SVG 渲染图 PNG，短边至少 360 px）、trial_review（status、reading_path、spacing、legibility，结果页 figure_read 和 focal_panels）；逐页看真实画面。所有文件引用形如 {"file":"相对本清单或绝对路径","sha256":"小写 SHA-256"}。灰框不是稿；可用已打开的可编辑 PPTX+同版 PDF/PNG 替代 SVG 试排，但不两套都做。用 draft_first.py 从实际图面读图件和坐标。
4. **把同一套图文写进正式计划。** 记录每页原文出处、主图、读序，落实 Nature 图文与 PPT Master 可编辑图元；不是重新排一套。PLAN 所有已登记原文证据的 asset 和 box（含背景、方法、讨论等非结果页）都从步骤 3 的真实试排读取；两阶段确认已在步骤 2 完成，construction 清单不要求重复提供。编辑关系之后重验本步骤之前受影响的阶段。
5. **原生导出这套稿。** prepare → 原版样式压实 → canonical SVG 查验 → 原生 PPTX → 核对实际图件与坐标。源 SVG 的只读验收副本和用于压实的工作文件分开；保留同一页构造，可复制同一 SVG，不需要做第二套排版。局部修订时，实际做法是先导出原生候选，再仅合入获准页并保留旧版未改部件；命令见执行契约。转换不确定才另试一个代表页；可选 --pilot 会核验证据，与默认流程不冲突。
6. **看原生导出的实际放映画面。** 同一版 PPTX 导出 PDF，页面渲染成 PNG，然后确认字、轴、图、图注、章导航、主次和空白率；PDF 和逐页 PNG 必须同版，全部已登记证据图的落点都要对应，不限结果页。第 6 步及最终版保留已查曲线／标注，结构检查只是兜底。
7. **先交审阅稿与总览，再收按页意见。** DSH 用 `present` 发文件卡与总览，用户回复即评审入口（`pd.py deliver --turn-ref` 登记）；网页 `spec_review` 仍可选。修订后复查，用户明确确认同一版才用 `pd.py final` 写定稿记录、才放桌面。只有用户要现场演示才启三光标，不是成稿必做。

旧的全篇 PPTX 试排、2–3 页正式样片依然可以按需做；不得因不存在这两套产物阻止真实 SVG → 原生一套稿。老项目别补签；已通过的旧工作如不符合新的证据/方向要求，回最早受影响的一步。


新版执行细节见 [放映硬检查补充](execution-contract.md#放映硬检查补充)。

第 3 步按[真实排版决策和双读序验收](ecDNA-layout-replay.md)核对本页讲述顺序、实际看图顺序和必要的换组；第 6 步复核同一顺序。不是新增样稿。
