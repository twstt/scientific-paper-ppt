# 第 1 步：原文证据与读序

**目标**：把每页的结论、主证、对照和讲述顺序锁到原文；本步不选版、不画图。
适用规则：STYLE-01/04/05/09/15/17/18/25（定义见 `references/user-style-library.md`）。

## 输入
- 原论文 PDF（`deck.json` 的 `paper`）、听众与页数。
- 若为改版：基线 PPTX 与获准修改页。

## 动作
1. 读结论、图注与方法，先核尺度、读数与对照；每页写一句不强于作者证据的主张。
2. 为每页定主证据（`priority:"primary"`）、辅助证据与比较对象；结果页至少一个主图。
3. 用 `pd.py figure` 从原页裁图（坐标取 PDF 点坐标），逐张核对组名、图例、轴、单位、
   统计标记，把 `crop_review` 写成实际看到的结论。
4. 逐条登记 `on_screen`：`label` 只放章名、页码、原图号；其余写 `quote/translation/
   paraphrase` + `pdf_page` + 可检索的 `source_fragment`（≥12 个非空字符）+ `review:"pass"`。
5. 封面按 STYLE-15 记录正式发表日期与两年 IF：期刊全名/ISSN、数值、JCR 指标年份、
   直接来源链接、核查日期；查不到写"暂无官方 IF"或"IF 待核实"。

## 命令
```text
python -X utf8 scripts/pd.py figure --page 3 --panel "Fig. 2c" --pdf-page 4 --box 120 410 430 700 --out assets/fig2c.png --write
python -X utf8 scripts/pd.py check --step 1
python -X utf8 scripts/pd.py pass 1 --review "逐页主证、对照、读序与上屏文字均已核原文"
```

## 片段字段（pages/pNN.json）
`page, kind, chapter, claim, source, reading_order, source_review, on_screen, figures`

- `kind` 取 `cover/toc/background/methods/result/discussion/backup`；
  `chapter` 必须是四章名之一（封面/目录/附录不填）。
- `source_review`：`{status:"pass", pdf_page, source_fragment, supports, comparison}`，
  且 `supports` 与 `claim` 语义一致。
- `figures[]`：`panel, priority, asset, pdf_page, pdf_box, crop_review, role, comparison`。

## 通过判据
- `pd.py check --step 1` 通过：短引能在对应 PDF 页检索到；裁图与登记坐标同源、比例相符；
  结果页有主图；正文页 `on_screen` 每条都有出处。
- 本步不做构图判断；只看"说法有没有原文、图是不是原图"。

## 退回条件
缺主证据、缺关键对照、或原文只支持更弱的说法：补原图、拆页或收窄结论，不要用装饰和图量代替。
