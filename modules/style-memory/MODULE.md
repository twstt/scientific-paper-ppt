# 独立反馈记忆模块

这不是 Dot 的聊天记忆，不读取聊天平台，也不改其他 Skill。输入是制作者从用户当轮消息提取的简洁修改要求、实际来源 ID 与适用范围。代码负责入库、版本保留、按范围召回和执行门校验。必须在收到反馈时调用，不等到改完才补记。用户未授权的猜测不能入生效库；一般规则与局部指令并存时，先按用户明确范围执行。

## 接入顺序

1. 开工先读 [随包风格基线](../../references/user-style-library.md)，其规则无需导入数据库即可生效。执行 `python scripts/style_memory.py init` 为新增反馈建空库。反馈保存到用户的数据目录；同一账号多人使用时各自设置 SCIENTIFIC_PPT_MEMORY_HOME。
2. 收到明确修改，立即 `capture` 再改稿。举例：`python scripts/style_memory.py capture --scope page --project my-paper-deck --page 5 --topic evidence-size --source-ref USER_MESSAGE_ID --rule "放大第 5 页右侧对照" --check "投影核读右侧原图组名和单位"`。同一演示的后续版本继续用相同 `--project`，不同演示即使 DOI 相同也用不同项目号。明确跨稿适用的用 `global`，不带项目号；具体到当前稿件用 `project`，指定页面用 `page`。用同一主题键登记同范围的纠正，之后自动采用较新登记；明确撤回用 `--withdraw`，用真实撤回消息 ID。不要把操作请求本身、论文数据、个人信息或整段对话记进库。
3. **开工先召回。** 读基础风格库，然后 `python scripts/style_memory.py snapshot --project my-paper-deck --source DOI_OR_SOURCE PROJECT_DIRECTORY/style-memory.snapshot.json`。命令输出仅此项目的有效记录。范围不清先按目前的稿件记，不能误升为长期偏好。仅修改其他项目的反馈不会使本项目快照过期。本项目新反馈或基础风格库更新后，重新生成快照，更新受影响计划；重要版式变更按七步规则回退。
4. **绘制前计划必须有记忆回执。** PLAN 示例（示例 ID 仅展示填写方式）：`"style_memory":{"project":"my-paper-deck","snapshot_sha256":"本版快照实际 SHA-256","applications":{"MEM-0001":{"status":"applied","pages":[5],"detail":"右侧对照放大，保留单位"}}}`。确实没有新记忆时 `applications:{ }`；全局规则与本稿无关可标 `not_applicable` 并写理由，项目或指定页规则不能以此跳过。程序校范围、版本和条目是否齐，不替代审美判断。
5. **交付前再核。** QA 加 `"style_memory":{"snapshot_sha256":"同版快照 SHA-256","reviews":{"MEM-0001":{"status":"pass","detail":"P5 放映中组名与单位可读"}}}`。不适用要和计划一致。没有登记、约束已更新、漏项或缺放映复核不放行。程序不会监听人在浏览器或聊天里说了什么；制作者收到真实反馈须先调用第 2 步，不能宣称程序能发现从来没输入过的反馈。

给其他人打包 Skill 时，代码和说明可迁移，**默认排除活动的反馈数据库与项目快照**；新环境用 init 开新库。用户另行明确要迁移自己的长期记录时，先审核内容与接收范围。
