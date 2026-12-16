# 第 3 步：Nature 构图与真实图文试排

**目标**：用真实原图逐页摆出主辅与读序，产出同版 SVG 与逐页预览 PNG。
适用规则：STYLE-03/06/07/11/12/13/22；模块 `modules/nature-visual/MODULE.md`。

## 动作
1. 先放主证据与其紧邻配文，再放同口径对照与补证，最后才补分隔线；禁先定等分框。
2. 每页写 `nature`：`archetype, focal_point, typography, reading_order(≥2), render_checks(≥2)`。
3. 把试排写成完整真实 SVG（`svg_output/pNN.svg`），图件用项目内相对路径引用真实裁图。
4. 片段补 `trial_svg`，`pd.py merge` 后运行 `pd.py trial` 用 Edge 渲染逐页 PNG；
   把输出路径写进 `trial_render`。
5. 逐页看真实画面，写 `trial_review`：`status:"pass", reading_path, spacing, legibility`；
   结果页另写 `figure_read`、`focal_panels`（只能选 primary 面板）。
6. 背景页写 `trial_review.background_flow`：`{gap:[行号], prior:[行号], question:[行号]}`
   （行号指第 1 步 `on_screen` 从 1 起的声明行）。

## 命令
```text
python -X utf8 scripts/pd.py trial
python -X utf8 scripts/pd.py check --step 3
python -X utf8 scripts/pd.py pass 3 --review "逐页看同源预览：主证据第一落点、对照贴近、读数可读"
```

## 通过判据
- 每页 SVG 与 `trial_render` 绑定且文件存在；复渲染与预览像素一致（Edge/Playwright）。
- 原图完整在画布上，面板与登记一致；主证据组面积不小于任一辅图（或有 `size_exception`）。
- SVG 上屏文字集合与第 1 步 `on_screen` 完全一致（多一个标点都会报错）。

## 退回条件
主证据不清晰、对照散开、靠缩小字号或单图填满：留在本步重排；证据或文案不成立退回第 1 步。
