---
name: scientific-paper-ppt
description: 制作或修改科研论文组会、文献汇报、研究进展的可编辑 PPTX。按原文归纳、按结论分组展示论文原始图件，七步放行；命令可直接复制，适合小参数模型在 DSH 中执行。用于做PPT、文献汇报、组会汇报、进展汇报、改版、可编辑PPTX。不用于一般商务或课堂幻灯片。
---

# 科研汇报 PPT（DSH 入口）

以科研原文为文字依据，以真实图件为版面主体。本文件只给路径、命令和硬边界；
规则本体只在 [风格基线 STYLE-01–26](references/user-style-library.md) 定义一次，
这里和步骤卡只引编号，不重复长文。

## 开工先做三件事

1. `python -X utf8 scripts/pd.py doctor --plain`
   确认依赖与路径：PowerPoint、Edge、PPT Master scripts、SVG 参考库、`.venv` Python。
2. `python -X utf8 scripts/pd.py init --source "<DOI 或标题>" --paper paper.pdf --pages 12`
   建立 `pages/`、`assets/`、`svg_output/`、`trials/`、`render/`、`output/` 与 `deck.json`。
3. 逐页**只**写 `pages/pNN.json`。`pd.py merge` 自动派生 `evidence.json`、
   `references.json`、`composition.json`、`construction.json`、`plan.json` 并计算哈希；
   不要手写 sha256，也不要在五份清单里重复同一页字段。

## 五条铁律

1. **逐步放行（STYLE-23）**：按 1→7 执行；`pd.py check --step N` 过了再
   `pd.py pass N --review "具体依据"`。产物改动后回最早受影响步重验，禁止跳步与补签。
2. **文案只出自原文（STYLE-09）**：每页 `on_screen` 逐条登记实际上屏文字
   （`label` 或 `quote/translation/paraphrase` + 原文页 + ≥12 字可检索短引）。
3. **真图作证据（STYLE-04/13/25）**：原图按页裁切并登记坐标，保留轴、单位、
   图例、组名、统计标记；单幅原图占页小于 50%，不用整页截图冒充可编辑页。
4. **导航统一（STYLE-14）**：正文页复用同一导航构件；第 6 步先跑 `pd.py nav` 早检。
5. **确认才定稿（STYLE-16）**：先发审阅稿；用户对**同一版本**明确确认后才写
   `final`，才允许放桌面。程序通过不等于用户确认。

## 七步

| 步 | 做什么 | 步骤卡 | 命令（项目目录内） |
|---|---|---|---|
| 1 | 锁原文、页主张、主证/对照、上屏文字、裁图 | [01-evidence](steps/01-evidence.md) | `pd.py check --step 1` → `pd.py pass 1 --review "…"` |
| 2 | 画前两阶段确认；整页基底或 `custom` 记录 | [02-basis](steps/02-basis.md) | `pd.py confirm answers.json` → `pd.py check --step 2` |
| 3 | 真实图文试排（逐页 SVG + 同源预览） | [03-compose](steps/03-compose.md) | `pd.py trial` → `pd.py check --step 3` |
| 4 | Nature 构图 + PPT Master 可编辑图元 | [04-elements](steps/04-elements.md) | `pd.py check --step 4` |
| 5 | 开画检查 + 原生导出 PPTX | [05-build](steps/05-build.md) | `pd.py build` → `pd.py check --step 5` |
| 6 | 放映渲染、导航、空白率、逐页 5 问 | [06-screen](steps/06-screen.md) | `pd.py render` → `pd.py qa --answers qa_answers.json` |
| 7 | 交付检查、审阅稿、确认后定稿 | [07-deliver](steps/07-deliver.md) | `pd.py release` → `pd.py deliver --turn-ref …` |

随时用 `pd.py status` 看当前步与缺项（≤30 行），`pd.py next` 只打印下一步命令。

## DSH 交互约定

- **画前确认**：用 `ask_user_question` 问画布、模板模式、页数与设计方向，把答案写成
  `answers.json`，再 `pd.py confirm answers.json`。它生成与 PPT Master 同结构的五件回执
  （`channel:"dsh"`，带 `question_ids`/`asked_at`），不启浏览器。原 `confirm_ui` 网页
  回执仍可用，作为 `channel:"web"` 备选。
- **审阅与交付**：用 `present` 发文件卡 + 总览图；用户回复即按页意见，下一回合改稿。
  第 7 步清单用 `presented{turn_ref, files}`，不需要 Codex 式 `message_id`。
- **长任务**：把七步镜像到 `todo_write`；状态以 `workflow_steps.json` 为准，上下文被
  压缩后仍用 `pd.py status` 重述，不靠回忆。
- **子代理**：只在独立、可结构化的产物上用 `subagent`/`workflow`（逐页证据抽取、
  逐页 QA 打分）；绘制与导航一致性保持串行，避免并行写出不一致页面。

## 规则边界与冲突

- **唯一出处**：STYLE 规则只在 [user-style-library.md](references/user-style-library.md)；
  其他文件出现编号即为引用。
- **优先级**：机器门（`scripts/`） > 本文件与步骤卡 > `ppt-designer/` 及其 vendor 文档。
  例：vendor 要求"库内无基底就不放行"，而本 Skill 的机器门允许有据的
  `basis.mode="custom"`（`reason`/`structure`/`candidates` 齐全）；以机器门为准。
- **vendor 只读**：`ppt-designer/`（含 `vendor/ppt-master`、`vendor/xiaobei-swarm`）不修改；
  现场绘制只在用户明确要求时按 [live.md](references/live.md) 执行。

## 依赖定位

`pd.py doctor --plain` 会打印解析后的真实路径；解析顺序为
`SCIENTIFIC_PPT_SVG_LIBRARY` / `SCIENTIFIC_PPT_PPTMASTER_SCRIPTS` 环境变量 →
技能目录内 `ppt-designer/`。`ppt-designer/SKILL.md` 是 vendor 文档，不是 DSH 技能：
DSH 只发现 `<root>/<name>/SKILL.md` 一级，不要假设存在"同级的 ppt-designer 技能"。

## 按需深读

- 证据与裁图：[evidence.md](references/evidence.md)；版式验收：[layout.md](references/layout.md)
- 密度与读序：[density-and-reading-order.md](references/density-and-reading-order.md)
- 跨 Agent 契约与全部字段：[execution-contract.md](references/execution-contract.md)（`pd.py` 是它的门面）
- 外观风格库：[visual-style-library.md](references/visual-style-library.md)；反馈记忆：[style-memory](modules/style-memory/MODULE.md)
- 随包参考样式：[style-library/README.md](style-library/README.md)（SL-01–SL-13，含色板、字号、页眉页码几何）。**默认不启用**：脚本只读本机库，需把 `style-library/SL-*` 与 `index.json` 拷进默认库，或设 `SCIENTIFIC_PPT_STYLE_HOME` 指向该目录后 `style_library.py list` 才可见；已有自建样式时只拷 `SL-*` 再 `style_library.py index` 重建索引。选定时用 `show SL-xx` 读定义、`export SL-xx --out <项目目录>` 出令牌并入 `spec_lock.md`
- 旧版入口（Codex 原文）：[archive/SKILL.codex.md](archive/SKILL.codex.md)

## 失败即停

机器检查失败时读 `[P03.layout.regions[2].box] …` 这样的字段路径，只改该字段再重跑；
不要绕过检查、改旧记录或把"已生成"当"已通过"。连续两次同一字段失败，回 `pd.py status`
确认当前步，再决定补证据还是收窄结论。
