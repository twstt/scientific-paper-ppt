# 个人视觉风格库

随包的[风格基线（STYLE-01–24）](user-style-library.md)管写法、证据口径和流程；这一页只管**外观里可复用的那部分**：画布、配色、字级、页眉与页码组件、版式母题。库属于使用者本人，不随 Skill 发布，也不代替七步流程中的任何判断。

## 库在哪

- 默认 `%LOCALAPPDATA%\scientific-paper-ppt\style-library`（macOS/Linux 为 `~/.local/share/scientific-paper-ppt/style-library`）。要换位置，把 `SCIENTIFIC_PPT_STYLE_HOME` 设成库根目录。
- 库在 Skill 目录之外，重装或升级 Skill 不会丢样式；反过来，样式也不会被 Skill 发布带走。
- 一条样式一个目录：`style.json` 是唯一真源，`refs/` 放来源截图，`previews/` 放提取后的外观预览。`index.json` 由脚本重建，不手改。

## VS-01 令牌词汇固定，只填值

颜色角色取 `bg / primary / text / accent` 为必填，`band / band_text / secondary_accent / muted / line / pill / paper` 按需加，另可加只出现一次的辅助色（如封面标签 `label`）；`band_text` 是压在 `band` 上的文字色（浅色页眉带写深色字，深色页眉带写白字）。字号沿用 `display / toc_heading / toc_item / title / heading / lead / body_large / body / caption_large / caption / caption_small / annotation`。这套词汇与 `spec_lock.md` 同源，导出后现有检查不用改。
**验收：**`style_library.py add` 通过校验；`export` 产出的 `style.tokens.md` 能直接并进 `spec_lock.md`。

## VS-02 对比度是硬门槛，不是审美偏好

`text` 与 `primary` 对 `bg` 须 ≥4.5:1，`accent` 与 `muted` 对 `bg` 须 ≥3:1；同时有 `band` 与 `band_text` 时，带上文字对带的对比度也须 ≥4.5:1，否则章名在投影上糊成一片。脚本按 WCAG 相对亮度算，不靠肉眼估。
**验收：**校验器无对比度报错；第 6 步放映时正文与章名在最大投影距离仍可读。

## VS-03 字级必须真的分层

正文字号 ≥14px、图注 ≥11px，且 `display > title > heading > body > caption` 严格递减。字号倒挂意味着套用时一定出现"标题不像标题"。
**验收：**校验器通过；缩略图里能一眼分出结论句与说明。

## VS-04 组件写几何，不写形容词

页眉、页码、标题、分隔、面板这类每页复用的东西，登记 `name / role / geometry(x,y,w,h) / rules`。几何越具体，第 3 步摆图文时越不需要重新猜。
**验收：**同一稿所有正文页的页眉在导出稿里位置、高度、底色一致（对应 STYLE-14）。

## VS-05 母题记读序，不记框

母题（如"左大图＋右竖条结论"）必须写清 `applies_to` 和两句以上的 `reading_order`。母题描述的是**先看哪、再看哪**，不是等分栏和卡片位；写不出读序的东西不是母题，是模板。
**验收：**每个母题能对着实稿指出看图顺序；不出现"先定框再塞内容"（STYLE-22）。

## VS-06 建立一条样式：先看参考图，再落令牌

1. 收集参考图，按 `封面 / 目录 / 正文结果页 / 结尾` 分开放，一页一张，不要拼图。
2. 从图上读四件事：主色与强调色、页眉和页码的几何、字级层级、正文页的读序习惯。
3. 写成 `style.json` 骨架，用 `add --ref` 挂上原图。
4. `export` 出令牌，先套一页真内容，再回填 `previews/`。
5. 只在用户看过实际页面并认可后 `approve`；没认可的留在 `draft`。

**验收：**`draft` 不进正在做的稿；`approved` 才有 `approved_by` 和非空来源说明。

## VS-07 每稿开工先查库，计划里写明用了哪条

逐页计划登记 `"visual_style": {"id": "SL-01", "version": 3, "snapshot_sha256": …}`，并在受影响页注明用到的组件与母题。库为空时不要硬套，按 VS-06 新建一条，或如实记录"本稿自主设计"。
**验收：**计划里的 `id/version` 与 `style.json` 实际一致；交付前 `check --id SL-01 spec_lock.md` 返回一致。

## VS-08 样式管外观，不管证据

套用样式不能改变选图、结论、文案出处、单图面积上限和导航一致性。样式越是"好看"，越要防它把没证据的东西挤上页面。
**验收：**七步检查与放映验收全部照旧通过；样式没有被用来豁免任何一条 STYLE 规则。

## VS-09 增长靠改版，不靠就地编辑

要改一条已用的样式，走 `revise`：版本 +1、状态退回 `draft`、重出令牌；已交付的稿按原版本号保留，不追改。同一主题的纠正用同一编号积累，不新建近似重复的样式。
**验收：**`list` 里没有两条只差色值的样式；改版后旧稿 `check` 会明确报出版本与令牌差异。

## VS-10 样式不进公共发布物

参考截图可能带他人版权。打包 Skill 或发给别人时，只带 `scripts/style_library.py` 和本页说明，`style-library` 目录与其中的图片不随包。
**验收：**发布包里搜不到 `refs/` 下的原图与 `style.json`。

## 命令一览

```text
python -X utf8 scripts/style_library.py init
python -X utf8 scripts/style_library.py list
python -X utf8 scripts/style_library.py add --id SL-01 --name "浅蓝期刊组会" --from SL-01.json --ref cover.png --ref results.png
python -X utf8 scripts/style_library.py export SL-01 --out paper_deck/
python -X utf8 scripts/style_library.py check SL-01 paper_deck/spec_lock.md
python -X utf8 scripts/style_library.py approve SL-01 --by "<用户确认原话或消息 ID>"
python -X utf8 scripts/style_library.py revise SL-01 --from SL-01.v2.json --note "标题加重"
python -X utf8 scripts/style_library.py import --id SL-02 --name "深色组会" old_deck/spec_lock.md
```

`import` 只搬令牌，母题与组件几何一定标着"待补"；不补齐就不能算可用样式。校验失败时命令返回非零并说明具体角色、字号或几何。
