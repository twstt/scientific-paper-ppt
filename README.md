# Scientific Paper PPT

把科研论文做成可编辑的 PowerPoint。先组织证据与讲述顺序，再做真实图文试排；不把论文塞入固定卡片，也不把整页截图伪装成可编辑 PPT。

## DSH / 小参数模型快速入口

- 入口：[SKILL.md](SKILL.md) 只给命令与硬边界；逐页写 `pages/pNN.json`，`pd.py merge` 派生五份清单。
- 门面命令：`python -X utf8 scripts/pd.py doctor --plain`、`status`、`next`、`check --step N`、`pass N`、`confirm`、`build`、`render`、`qa`、`release`、`deliver`、`final`。
- 画前确认走 `ask_user_question`（`channel:"dsh"`），审阅交付走 `present`；网页 `confirm_ui`/`spec_review` 仍作备选。
- 旧版 Codex 入口原文归档在 [archive/SKILL.codex.md](archive/SKILL.codex.md)。

## 给新 Dot / Agent

1. 把整个 `scientific-paper-ppt` 文件夹提供给 Agent，指定它先读 [SKILL.md](SKILL.md)。不要求它知道任何过去的对话。
2. 给它论文 PDF、听众、页数和交付要求；指定可用的 SVG 库和观察 CSV。没有可用参考就如实记录，别拿未返工样本充数。
3. 在能执行 PowerPoint 的电脑上按下方配置。先跑依赖检查，再做一页试排；通过后按七步走，不伪造浏览器确认或放映记录。

## 七步及责任

| 步骤 | Agent 判断与执行 | 留下什么 |
| --- | --- | --- |
| 1 证据 | 核 PDF、图注、单位；定页结论、主证、对照和讲述顺序 | 原文位置、裁图与哈希 |
| 2 参考 | 在 PPT Master 确认方向；实际打开 SVG 并看对应观察行 | 同会话回执、候选对照图和逐页取舍 |
| 3 构图 | 用真图文摆主次；逐页判读落点、看图顺序和讲述顺序 | 同源 SVG、放映预览、双读序 |
| 4 构造 | 让图元服务阅读关系，不先画等分框，不强制复合 | 逐页构造方案、规范及锁定文件 |
| 5 构建 | 调用既有工具导出；局部改稿只合入获准页 | 可编辑 PPTX、构建或局部合并报告 |
| 6 放映 | 用真实 PPTX 放映核字号、图例、裁图、读序，没过就回排 | 同版 PDF、逐页图、面积实测、验收 |
| 7 交付 | 发可审阅版本再开按页审阅；用户同版确认才叫定稿 | 文件、总览和真实交付记录 |

脚本检查步骤和产物，不代做选图、排版或审美判断。跨 Agent 交接建议从 [页面决策](references/page-design-decisions.md)、[合成案例](examples/background-comparison/README.md) 和 [执行契约](references/execution-contract.md) 开始。

## 环境与检查

- Python 3.11+。在隔离环境安装：`python -m pip install -r requirements.txt`。
- 使用兼容的 [PPT Master](https://github.com/hugohe3/ppt-master)：提供确认页、原生 SVG 导出和规范审阅。另装其实际需要的依赖；本仓库不安装 Office。当前放映脚本要求 Windows 桌面 PowerPoint；浏览器复渲染使用 Playwright 和 Microsoft Edge。
- 用 `PPT_DESIGNER_HOME` 指向素材/依赖根目录；或分别设 `SCIENTIFIC_PPT_SVG_LIBRARY`（已返工 SVG）、`SCIENTIFIC_PPT_PPTMASTER_SCRIPTS`（PPT Master scripts）。PPT Master 的 scripts 路径作为 `native_build.py` 的参数传入。
- `python scripts/doctor.py` 检查配置；`python scripts/doctor.py --strict` 缺关键依赖时返回非零。它不是一次 PowerPoint 实稿验证；Office 项只检测注册入口。
- `python -B -m unittest discover -s scripts -q` 运行回归测试。
- 初次可用 `python scripts/style_memory.py init` 建本机反馈库。默认不随包带个人历史；多人或多个 Dot 共用一台电脑时，在运行前为每位设置独立 `SCIENTIFIC_PPT_MEMORY_HOME`。这是文件级隔离，不是在线同步。
- 将文件夹安装到支持 `SKILL.md` 的 Agent 环境，或在任务中显式提供路径。不同客户端的导入机制不同，本包不假定任何 Dot 能直接访问本机。

## 随仓库提供的资料
- [版式与观察记录索引](ppt-designer/references/版式观察索引.csv)：已返工 40 份，未返工 25 份。后者仅供观察，正式设计仍先选已返工库。
- 附精选的 50 份可拆 SVG 组合、PPT Master 与小贝副本，以及 [PIONEER 第 3 页真实复盘](examples/PIONEER-页面复盘/README.md)。
- 默认优先用本仓库 ppt-designer 下的工具与素材；也支持环境变量覆盖。安装 PowerPoint 仍需自行完成。
- [style-library/](style-library/README.md)：个人视觉风格库备份（SL-01–SL-13）。运行时读的是本机默认库（`%LOCALAPPDATA%\scientific-paper-ppt\style-library`，可用 `SCIENTIFIC_PPT_STYLE_HOME` 覆盖），换电脑时按该目录的 README 拷回去即可。

## 发布前
这是拟放公开仓库的**待审候选**，未上传 GitHub。先读 [素材权属与发布清单](PUBLICATION-REVIEW.md)，确认所有目录都能公开分发，并选项目许可证。

### 随包风格基线

开工读取 [科研 PPT 风格基线](references/user-style-library.md)，将适用的 STYLE-01–24 写入逐页计划和验收。该基线不包含私人反馈历史；使用者可独立登记后续反馈。
