# PPT Master · 页面构造模块

**输入**：逐页任务、用户库中的整页 SVG 及对应观察行、原图比例、必须保留的分区。**输出**：页面构造草图、可编辑图元组合、逐页计划中的 pptmaster 记录。先过 Nature 的视觉构图模块，再决定局部图元怎么做；不能拿上游模板覆盖用户的基底。

1. 打开原 SVG 核对观察记录，标出要保留的读序、主辅区和几何。为每个新增或重组的局部写清关系：并列、比较、顺序、分支、归属或没有连接。关系决定图元数，不因模板有槽就硬填。
2. 用随模块迁入的 executor-structure、topology-assembly、native-shape-authoring 和 preset-shape-vocabulary 查构造。对需各自移动、配色或编辑的图元先拆件，再定共享基线、接缝、箭头端点、留缝与遮挡顺序。拿不准或无真实关系时，用对齐、留白或分隔线，不画假箭头。
3. 从用户 SVG 拆件、缩放、改排和补件；优先保留原生 PowerPoint 形状或可编辑 SVG 图元组合。缺预置形状时用现有 PPT Master 安装的 scripts/preset_shape_svg.py（先查看 --help），不要新造几何生成器。原论文结果图不在重绘范围。
4. 每个页面填 pptmaster.basis_action（保留、改动区块和原因）、pptmaster.composition（说明哪些关系怎样表达）；若使用复合元素，逐项写 function、parts（至少两个独立图元）、assembly（如何接合）、editability（哪些仍可改）。没必要时填空列表，不为过检查硬加组合。
5. 导出后看接缝、对齐、裁切和可编辑性。导航和页码等固定元素不能成为异类证据的伪连接。

[原版结构](upstream/executor-structure.md) · [原版拓扑组合](upstream/topology-assembly.md) · [原版形状构造](upstream/native-shape-authoring.md) · [原版预置形状词汇](upstream/preset-shape-vocabulary.md)

## 上游资料和运行依赖

本目录只附带已核用的 PPT Master 参考摘编，不是完整的 PPT Master 分发包。摘编中未随附的相对链接应到实际 PPT Master 安装中查，不代表此 Skill 内有那些文件。找引用时，upstream 中的引用按上游 references 的原相对位置查；scripts/docs 中的引用按上游 scripts/docs 的原相对位置查。找不到就注明，不猜命令，也不为补链接复制与本流程无关的模块。

开画前确认已安装的 PPT Master 内有 scripts/compact_svg_styles.py、scripts/svg_quality_checker.py、scripts/svg_to_pptx.py；两阶段确认及后续审阅另需原版 confirm_ui 与 spec_review。只有 Skill ZIP、没有 PPT Master 和本机素材库时，不能承诺执行原生导出路线。
