# 第 2 步：SVG 与观察计划

**目标**：先完成画前两阶段确认，再为每页锁定一个整页基底（或记录有据的自主设计）。
适用规则：STYLE-02/10/20/21/22。

## DSH 画前确认（不启浏览器）
1. 用 `ask_user_question` 分两阶段问：
   - 阶段一：画布（16:9）、模板模式（`free_design` 或 `templates`）、页数。
   - 阶段二：设计方向（主图大小、读序、页眉/页码构件），确认 `refine_spec=false`。
2. 把答案写成 `answers.json`（示意）：
   `{"asked_at":"...","question_ids":["stage1","stage2"],"stage1":{"mode":"free_design","canvas":"16:9"},"stage2":{"design_direction":"主图放大+图旁短句","page_count":12}}`
3. 生成回执：`python -X utf8 scripts/pd.py confirm answers.json`（写入 `confirm_ui/`，
   `channel:"dsh"`；机器门照旧校验整条版本链）。

## 动作
1. 打开候选 SVGs 的实际文件与观察行（`study-all-albums.csv`），记录素材号、行号、
   借用的分区关系与要改的部分；只看名字不算看过。
2. 每页写 `basis`：
   - 库内基底：`{id, svg, observation, observation_file, observation_line, structure}`
     （`observation_line` 是含表头的行号，从 2 起）。
   - 无合适样本：`{mode:"custom", reason, structure, candidates:[实际查过的候选]}`。
3. 生成候选总览并登记：`pd.py contact assets/candidates/*.png`
   → 把 `deck.json` 的 `contact_sheet` 指向输出图。
4. 两阶段答案与页数要和片段页数一致；改方向就重开确认，不沿用旧回执。

## 命令
```text
python -X utf8 scripts/pd.py contact assets/candidates/*.png
python -X utf8 scripts/pd.py confirm answers.json
python -X utf8 scripts/pd.py check --step 2
python -X utf8 scripts/pd.py pass 2 --review "实际打开 SVG 与观察行，逐页记录借用与改动"
```

## 通过判据
- 回执五件齐全、同页数、`refine_spec=false`；版本链哈希自洽（程序校验）。
- 每页 `basis` 与库内实际文件/观察行一致；`custom` 有候选、理由与构图关系。
- 没有假报样本编号，也没有把"未返工库"当正式基底。

## 退回条件
目录或文件对不上、观察行与素材不匹配、确认回执页数不符：留在本步修，不进入构图。
