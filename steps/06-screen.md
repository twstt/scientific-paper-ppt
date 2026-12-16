# 第 6 步：放映复核

**目标**：看实际放映画面，逐页核主辅、读序、密度、导航与遮挡。
适用规则：STYLE-03/13/14/19/24；命令 `scripts/measure_render.py`、`scripts/nav_check.py`。

## 动作
1. `pd.py render` 导出同版 PDF、逐页 PNG 与总览（Windows PowerPoint COM）。
2. 先跑 `pd.py nav`：正文页导航位置/形状/样式必须一致，只允许章名与页码变化。
3. 先看 `montage.png` 总览；只对异常页读单页 PNG，控制看图开销。
4. 每页填固定 5 问（pass/fail + 一句依据）写进 `qa_answers.json`：
   主证据是否第一落点；对照是否邻近；关键读数/轴/图例是否可读；
   导航是否一致；是否有遮挡、裁切、文字压图。
5. `pd.py qa --answers qa_answers.json` 自动填入渲染路径、渲染哈希、空白率与最大单图占比，
   写 `qa.json` 与 `screening.json`。

## qa_answers.json
```json
{"slides":[{"page":3,"status":"pass","review":"主图第一落点；对照在同组右侧；读数可读",
 "navigation":"顶部带一致","reading_order_review":"先主图再配文"}]}
```
封面/目录只需 `status` 与 `review`；正文页必须有 `navigation` 与 `reading_order_review`。

## 命令
```text
python -X utf8 scripts/pd.py render
python -X utf8 scripts/pd.py nav
python -X utf8 scripts/pd.py qa --answers qa_answers.json
python -X utf8 scripts/pd.py check --step 6
python -X utf8 scripts/pd.py pass 6 --review "逐页看同版放映：主证据、对照、导航、读数均通过"
```

## 通过判据
- `qa.pptx_sha256` 与当前 PPTX 一致；逐页渲染独立且哈希对得上。
- 正文页有有效 `blank_pct` 与 `<50` 的 `max_single_image_pct`（实测值，非手填）。
- 导航早检通过；空白率偏离目标时在 `review` 说明原因。

## 退回条件
证据错 → 回第 1 步；读序错 → 回第 3 步；换版后必须重渲染，不复用旧 QA。
