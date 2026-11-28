# 散装车回皮单来源

本地合成交付文件包含历史成熟样本、当前班次待办、迟到修订与隔离异常。没有个人信息。

`label-corrections.example.json` 是已签回执错标复核的纠错清单样例：每项含训练窗单据号 `reference`、纠错标签 `corrected_target`（0/1）和入账时间 `received`。`received` 晚于复核时点的记录入账前隔离，不参与重训。

```sh
python -m tareproof.cli label-review sample_data/label-corrections.example.json --retrain-budget 6
```
