# 实图放行与可选样片

默认执行[一套图文稿](actual-workflow.md)。正式转换有不确定才做独立试制，native_build.py 的 --pilot 参数为可选；使用时按 visual_gate.py 的 pilot 校验字段。无论是否选样片，全部结果页的 SVG、PPTX 与冻结实际布局核对，不允许按图数重新分栏。
