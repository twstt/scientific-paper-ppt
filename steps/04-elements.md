# 第 4 步：PPT Master 图元与最终计划

**目标**：把已核试排转成可编辑图元方案，并补齐逐页计划字段。
适用规则：STYLE-10/12/14/19；模块 `modules/ppt-master-design/MODULE.md`。

## 动作
1. 每页写 `pptmaster`：`basis_action, composition, compounds[], no_compound_reason`
   （无复合元素时 `compounds:[]` 且必须写实际理由）。
2. 写 `groups`：每组 `id, boundary, claim, source, mode`；`figures` 每项
   `panel, priority, role, comparison, contribution, must_read, source, box`（归一化 `[x,y,w,h]`）。
3. 正文页写 `layout`：`focal, relationship, skeleton, adaptation, if_sparse, if_crowded,
   spacing, reading_order, regions[{purpose,box}]`；结果页加 `focal_panels`。
4. 准备 `design_spec.md` 与 `spec_lock.md`（在 `deck.json` 登记路径）；样式库有可用条目时
   在计划里登记编号/版本/快照哈希（VS-07）。
5. `pd.py merge --check` 校验计划与两个设计模块；不通过按字段路径改。

## 命令
```text
python -X utf8 scripts/pd.py merge --check
python -X utf8 scripts/pd.py check --step 4
python -X utf8 scripts/pd.py pass 4 --review "图元服务读序；plan 与 design_spec/spec_lock 一致"
```

## 通过判据
- `check_plan` + `check_design_modules` 全通过；每页 `nature`/`pptmaster` 齐全。
- 证据组 id 唯一，`reading_order` 覆盖全部组；`box` 不越界；单幅 `<50%`。
- `design_spec`/`spec_lock` 与本版当前文件哈希一致。

## 退回条件
图元只是装饰、组界靠等分框、或计划细度不足：回第 3 步在同一 SVG 上改，不先画第二套。
