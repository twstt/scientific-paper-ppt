# 个人视觉风格库（备份）

本目录是**备份**，不是运行时读取的位置。`scripts/style_library.py` 只读写库根目录（默认 `%LOCALAPPDATA%\scientific-paper-ppt\style-library`，macOS/Linux 为 `~/.local/share/scientific-paper-ppt/style-library`，可用 `SCIENTIFIC_PPT_STYLE_HOME` 覆盖）。

之所以放在仓库里：个人库默认在 Skill 目录之外、不随 Skill 发布，重装不丢但**换电脑会丢**。所以把 13 条样式随 Skill 一起备份，克隆本仓库即可恢复。

## 恢复

```powershell
# Windows：把仓库里的备份还原到默认库位置
$lib = "$env:LOCALAPPDATA\scientific-paper-ppt\style-library"
New-Item -ItemType Directory -Force $lib | Out-Null
Copy-Item .\style-library\SL-* -Destination $lib -Recurse -Force
Copy-Item .\style-library\index.json -Destination $lib -Force
```

```bash
# macOS / Linux
lib=~/.local/share/scientific-paper-ppt/style-library
mkdir -p "$lib"
cp -r ./style-library/SL-* ./style-library/index.json "$lib"/
```

也可以直接把 `SCIENTIFIC_PPT_STYLE_HOME` 指向本目录（只读使用），但入库时仍应写回个人库，避免把仓库当工作区。

## 结构

```
style-library/
├── index.json          # 索引，可用 style_library.py index 重建，不手改
└── SL-XX/
    ├── style.json      # 唯一真源：色板令牌、11 级字号、组件几何
    ├── refs/           # 来源整页截图
    └── previews/montage.png
```

## 现有样式

| 编号 | 名称 |
|---|---|
| SL-01 | 答辩汇报·深蓝单色 |
| SL-02 | 组会文献汇报·墨绿双导航 |
| SL-03 | 答辩·灰蓝左导航 |
| SL-04 | 组会汇报·深蓝页眉带（占位符版） |
| SL-05 | 组会文献汇报·宝蓝左导航 |
| SL-06 | 答辩·紫灰左导航 |
| SL-07 | 答辩·学术蓝右导航 |
| SL-08 | 答辩·蓝灰渐变左导航 |
| SL-09 | 答辩·深蓝顶部双导航（金标签） |
| SL-10 | 答辩·紫罗兰顶部导航 |
| SL-11 | 答辩·清华紫底部导航 |
| SL-12 | 答辩·酒紫顶部导航 |
| SL-13 | 答辩·紫韵渐变风顶部导航 |

规则与用法见 [references/visual-style-library.md](../references/visual-style-library.md)；风格基线 STYLE-01–24 见 [references/user-style-library.md](../references/user-style-library.md)。

反馈记忆（`feedback.sqlite3`）**不在本仓库**，仍留在各人本机。
