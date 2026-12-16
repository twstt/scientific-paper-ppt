# 第 5 步：开画检查与原生导出

**目标**：计划放行后，把同一套 SVG 导出成可编辑 PPTX。
适用规则：STYLE-19；契约 `references/execution-contract.md`。

## 动作
1. 把已核的试排 SVG 复制到 `svg_output/`（正式工作副本），不要就地改试排原稿。
2. `pd.py build` 依次执行 `workflow_gate prepare` → `compact_svg_styles.py` →
   `svg_quality_checker.py --canonical-authoring --stage final` → `svg_to_pptx.py`，
   生成 `output/<项目>-vN.pptx`、`drawing.json`、`validation/svg_quality_report.json` 与构建日志。
3. 只改已存在原生 PPTX 的页（如导航文字）走 `native-revision`：先导候选，再用
   `assemble_native_revision.py` 只合入获准页；其余页与媒体逐字节保留。
4. 换行或裁字只修受影响文字框（扩框或关自动换行），不靠缩小字号塞回。

## 命令
```text
python -X utf8 scripts/pd.py build
python -X utf8 scripts/pd.py check --step 5
python -X utf8 scripts/pd.py pass 5 --review "最终 SVG 预检 blocking=0；原生导出页数与计划一致"
```

## 通过判据
- 报告 `categories.blocking.count == 0`；日志顺序为 compact → quality → to_pptx。
- PPTX 页数与计划一致；图件与坐标随计划；不是整页截图。
- 旧版文件不被覆盖（新文件名 + 新回执）。

## 退回条件
预检不过、页数不符、图件换版：修 SVG 或回第 3/4 步重验，不手工改 PPTX 绕开。
