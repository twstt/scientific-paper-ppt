# 实图放行与可选样片

规则正文见[风格基线 STYLE-25](user-style-library.md)；本页只讲执行。

- 默认执行[一套图文稿](actual-workflow.md)：结果页的 SVG、PPTX 与冻结实际布局都要核，不允许按图数重新分栏。
- 灰框、占位块、重绘统计图不能放行；登记为原文证据的图必须有 PDF 页、裁切框与哈希。
- 只有正式转换有不确定时才做独立试制：`native_build.py --pilot` 可选，字段按 `visual_gate.py` 的 pilot 校验。
