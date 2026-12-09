# 设计元素库

公开候选包收录 50 份可拆用的 SVG 组合样本，不是 50 个已单独导出的零件。[精选索引](设计元素精选索引.csv)记录来源及项目使用情况；[逐图观察表](study-all-albums.csv)和另一批观察表保留相关观察，公开包不含原图路径。新参考图入库时，先核对图中哪些线、形、块在定位焦点、分组或连接，再写清它们的位置和组合方式。

观察表的「文字配色」记录从截图字形取样的近似色值，以及标题、正文、强调字或反白字的用途。「字色对应SVG」给出同素材的骨架 ID，内容完全相同的文件可共用骨架。先看「字色核对状态」：已人工核对的记录按子页对应，自动取样的记录需要打开原图核对页别，多个骨架时按原图选对应子页。字色不足或暂无骨架的情况也注明在状态中。SVG 用于核对分区和落位，字色以原图为准。

从 SVG 反查时，可用 `prompt <SVG样本ID>` 取出关联字色，或读取同目录 `elements.json` 的 `source_asset` 与 `also_seen_in`，再到观察表用素材编号查找。例：`A027.07` 的中间风险页记录了蓝表头上的黄绿短标签和正文里的深红重点，对应 `a027-07-risk`。迁移时参考字色与底色的关系，按新 PPT 的主题重新配色。

## 从页面骨架选元素

1. 标好标题、主图与正文的位置，看清需要强调的区域和需要串起来的关系。
2. 按关系搜索原图案例。例如，组合项可以查「虚线框」，递进关系可以查「箭头」。打开原图核对元素出现在哪里、连到哪里、占多大，以及它与主图的视觉层级。
3. 每页先选一个库内整页 SVG，实际继承主辅区和布局关系；可改比例、方向和图位，也可跨案例补局部，不能以局部元素替代整页基底。试排时登记锚点、线条和底色。保留有实际作用的组合，让第一眼能落在本页指定的主视觉上。

## 取图形或导出提示词

在此技能目录下运行：

```powershell
python -X utf8 scripts/design_knowledge.py search '虚线框' --limit 5
python -X utf8 scripts/design_knowledge.py show A027.07
python -X utf8 scripts/design_knowledge.py search '文字配色'
python -X utf8 scripts/design_knowledge.py show A027.07
python -X utf8 scripts/design_knowledge.py prompt a027-07-risk
python -X utf8 scripts/design_knowledge.py elements
python -X utf8 scripts/design_knowledge.py prompt method-and-figure
python -X utf8 scripts/design_knowledge.py prompt method-and-figure --element folded-tab
python -X utf8 scripts/design_knowledge.py export-element method-and-figure folded-tab folded-tab.svg
python -X utf8 scripts/design_knowledge.py export-skeleton l047-05-study-flow l047-05-skeleton.svg
python -X utf8 scripts/design_knowledge.py element-candidates folded-tab
```

- 按图片编号导出的提示词依据逐图观察，将布局、阅读顺序、对齐和叠放关系写入描述。照片、插图和图表用空心矩形框展示参考图位与长宽比。正式设计时按当前素材重新排布。对已登记图位的样本，可用 `export-skeleton` 直接导出带空心图框的 SVG。
- 首个可编辑样本「研究方法与示意图」含 18 组图形。打开 [SVG](../assets/design-elements/method-and-figure/elements.svg) 可按图形组取用，[参数表](../assets/design-elements/method-and-figure/elements.json) 记录截图测得的近似尺寸、颜色、层级及关系。支持生成整页骨架或单组元素的提示词。原始参考图未随包附带。
- 单组图形可导出为带独立画布的透明 SVG。跨图集归并时，同样的几何构造共用一份图形，每张原图继续用各自的素材编号追溯。结构有差异时保留变体，例如普通矩形标签和带折边的标签。关键词命中后打开原图核对构造、锚点和叠放，再判定是否属于同款。
- `element-candidates` 按元素 ID 从逐图观察中找出需对照的原图，返回图号、路径和原观察。检索结果仅供逐图核对，确认同款后再记录对应关系。
- 图集 `L033.08` 的中间页已按截图描绘为 [三联图与双向发散](../assets/design-elements/l033-08-three-figures/elements.svg)，共六组。双端渐隐色带和镜像渐变箭头各保留独立构造。运行 `prompt l033-08-three-figures --element mirrored-arrows` 可提取箭头组的提示词。
- `A029.01` 与 `A095.02` 均使用横跨卡片右上角的斜切色片。单独取用时共用 `a029-01-elements/corner-ribbon`，按卡片大小及主题色调整。两张原图仍分别保留布局和图形的位置。
- 蓝色五边页签、紫色双竖块和紫色细线已登记共享图形。样本元素的 `reuse` 指向共用组件。单元素导出与 Prompt 使用共用图形，页面骨架保留各页实际位置和配色。
- `A152.01` 的上区标签为上宽下窄的梯形，下区两条标签各有右端小折耳。分别取用 `a152-01-elements/hanging-tab` 和 `a152-01-elements/folded-panel-tabs`。
- [六阶段轴与两组三联证据](../assets/design-elements/aligned-timeline/elements.svg) 采用同一阶段框、节点和箭头构造，末段只改变颜色。单独取用阶段轴时保留阶段框、节点和箭头中心的竖向对齐。骨架导出会保留下面六个证据图位的矩形框。
- 补充已收录图集的逐图观察时，更新[逐图观察表](study-all-albums.csv)，再运行 `python -X utf8 scripts/design_knowledge.py sync-study`。新增矢量样本时在 `assets/design-elements/` 下新建样本目录，按现有结构放置 `elements.svg` 与 `elements.json`，确保 JSON 和 SVG 使用相同的元素 ID。
