# PowerPoint 光标绘制

用户要求光标绘制、观看现场制作或录制绘制过程时，使用本 Skill 随附的小贝多光标引擎。普通生成沿用 PPT Master 的出稿流程。现场绘制需要 Windows 桌面版 PowerPoint、Python 的 Tkinter 和 pywin32。需要 MP4 时还需要 FFmpeg。引擎和许可证位于 [vendor/xiaobei-swarm](../vendor/xiaobei-swarm)。

## 从同一份逐页设计生成绘制计划

1. 先定页纲、主视觉、图片和元素锚点。以当前页确认的内容、位置、叠放与字号为依据，给每个对象写一条绘制动作。图片使用本项目已锁定的高清文件。装饰用形状、线、连接点或可编辑路径。图像容器、画布坐标与字号换算成 PowerPoint 点，与成品页面实际点尺寸一致。PPT Master 的常用 1280 × 720 px 画布在导出后对应 960 × 540 pt，以实际文件的页面尺寸为准。
2. 先完成当前 PPT Master 路线的最终校验并保留正式版。用 `scripts/prepare_cursor_deck.py <正式PPTX> <新工作副本.pptx> --pages <页号...>` 创建光标绘制副本。工具按成品中的页序只清空选中页的页面对象和对象动画，保留其他页面、母版、背景和备注。副本路径须是新文件。若只演示一页，可直接按相同画布在空白工作文件中绘制。
3. 每页建一个计划文件，按[小贝计划字段](../vendor/xiaobei-swarm/references/swarm-cursors.md)填写 `deck`、`slide`、`canvas` 和 `actions`。用相同的文字、字体、图件、配色和元素边界。按遮挡和连接关系设置绘制顺序及层级。默认六枚光标，简单页可减到合适数量。用户要求录制时才配置每页独立的 `record` 路径。

文字动作和带文字的形状显式填写 `font_color`，采用同一页最终字色的六位 RGB，例如 SVG 的 `fill="#17212C"` 对应小贝的 `"font_color": "17212C"`。局部强调的 `runs` 也用同一调色板。按实际字体同时填写 `font_name` 和 `font_name_east_asian`，微软雅黑正文两项均写 `Microsoft YaHei`。

## 检查与运行

以本 Skill 的绝对路径定位 `vendor/xiaobei-swarm/scripts/start-swarm-draw.ps1`。对每张已建计划先检查，再按页串行启动。若使用上面创建的工作副本，使用以下参数，保留副本的页序。

```powershell
& '<Skill绝对目录>/vendor/xiaobei-swarm/scripts/start-swarm-draw.ps1' -Plan '<项目目录>/P01-swarm.json' -CheckOnly
& '<Skill绝对目录>/vendor/xiaobei-swarm/scripts/start-swarm-draw.ps1' -Plan '<项目目录>/P01-swarm.json' -Wait -ExportPreview '<项目目录>/P01-live.png'
```

如果只画一张全新空白页，可将计划配置为新文件、`slide: 1`，并在第二条命令加上 `-CreateBlank`。运行后看导出的预览和 [绘制检查](../vendor/xiaobei-swarm/references/self-correction.md)，核对图层、连线、文字溢出和原图裁切。出现硬错误先修计划，再从未绘制的工作副本重跑该页。静态交付用 PPT Master 通过校验的 PPTX，现场绘制的工作文件、预览和确实生成的过程视频作为相应交付。
