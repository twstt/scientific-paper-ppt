# 第 7 步：验收交付

**目标**：先交审阅稿，得到同版确认后才定稿。
适用规则：STYLE-16/24；命令 `workflow_gate release`、`pd.py final`。

## 动作
1. `pd.py release`：核结构、当前版本与逐页放映记录，得到
   `output/release-N.json`（`status:"draft-cleared"`）。
2. `pd.py deliver --turn-ref "<本回合时间>"` 写 `delivery.json`：
   `pptx/preview/release` 三件绑定 + `presented{turn_ref, files}`（无需 `message_id`）。
3. 用 `present` 发文件卡与总览图，结束回合，等用户按页回复。
4. 用户回复后改稿，回受影响步骤重验，重新 `release`。
5. 用户对**同一版本**明确确认后：`pd.py final --approval "<确认原话>" --turn-ref "<同一回合>"`
   写评审记录与 `final-review.json`，再 `pd.py release --final-review final-review.json`
   得到 `status:"final-cleared"`。
6. 只有 `final-cleared` 且用户确认的文件才可放桌面；审阅稿、试排、预览留在项目目录。

## 命令
```text
python -X utf8 scripts/pd.py release
python -X utf8 scripts/pd.py deliver --turn-ref "2026-12-16T15:00+08:00"
python -X utf8 scripts/pd.py final --approval "同意，定稿" --turn-ref "2026-12-16T15:00+08:00" --review "按页意见已处理"
python -X utf8 scripts/pd.py release --final-review final-review.json
python -X utf8 scripts/pd.py pass 7 --review "同版 release + present 回执已登记"
```

## 通过判据
- `release` 回执、PPTX、总览与 QA 相互对应；`presented` 的文件哈希与当前版本一致。
- 定稿时 `approved:true`、`approval_ref` 为用户原话、评审记录在初稿发出之后。
- 程序通过不等于用户确认；没有同版确认就不写 `final`。

## 退回条件
评审没有真实发生、版本对不上、或用户只说"看一下"：留在审阅稿状态，不定稿。
