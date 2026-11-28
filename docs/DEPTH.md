# 深度登记 · AI/ML

## 功能模块

| 模块 ID | 职责 | 算法与约束 | 核心实现 | 独立测试 |
| --- | --- | --- | --- | --- |
| M1 | weigh_ticket · 单据规范校验、同版冲突隔离和来源对账 | 散装车回皮单 | `src/tareproof/weigh_ticket/service.py` | `tests/test_weigh_ticket.py` |
| M2 | axle_snap · 按收件与标签成熟时点分别回放三套时间窗 | 散装车回皮单 | `src/tareproof/axle_snap/service.py` | `tests/test_axle_snap.py` |
| M3 | tare_features · 按工艺派生指标、锁定训练窗口尺度和异常边界 | 散装车回皮单 | `src/tareproof/tare_features/service.py` | `tests/test_tare_features.py` |
| M4 | fraud_forest · 训练主模型、逐单推断并留存可追溯参数 | 散装车回皮单 | `src/tareproof/fraud_forest/service.py` | `tests/test_fraud_forest.py` |
| M5 | tare_evaluation · 使用独立校准与留出窗，报告区间覆盖和历史基线 | 散装车回皮单 | `src/tareproof/tare_evaluation/service.py` | `tests/test_tare_evaluation.py` |
| M6 | lane_drift · 按历史分桶和工位构成报告分布变化 | 散装车回皮单 | `src/tareproof/lane_drift/service.py` | `tests/test_lane_drift.py` |
| M7 | dispatch_review · 按多条状态约束和可用容量形成处置单 | 散装车回皮单 | `src/tareproof/dispatch_review/service.py` | `tests/test_dispatch_review.py` |
| M8 | weigh_revisions · 原子签发、并发拦截和 CSV 守恒导出 | 散装车回皮单 | `src/tareproof/weigh_revisions/service.py` | `tests/test_weigh_revisions.py` |
| M9 | label_review · 已签回执错标复核，在重训次数上限内回放换位影响 | 散装车回皮单 | `src/tareproof/label_review/service.py` | `tests/test_label_review.py` |

## 陷阱登记

| TRAP | 输入情况 | 设计 | 实现 | 测试锚点 |
| --- | --- | --- | --- | --- |
| TRAP-14 | 同修订版本冲突 | 显式边界验证与可定位回执 | `src/tareproof/weigh_ticket/service.py` | `tests/test_weigh_ticket.py::test_revision_collision_quarantines_both` |
| TRAP-19 | 异常证据优先于容量条件 | 显式边界验证与可定位回执 | `src/tareproof/dispatch_review/service.py` | `tests/test_dispatch_review.py::test_rule_order_is_explicit_when_failures_overlap` |
| TRAP-23 | 迟到记录只有收件后才可见 | 显式边界验证与可定位回执 | `src/tareproof/axle_snap/service.py` | `tests/test_axle_snap.py::test_event_and_receipt_must_both_be_visible` |
| TRAP-24 | 分配总量与剩余容量守恒 | 显式边界验证与可定位回执 | `src/tareproof/dispatch_review/service.py` | `tests/test_dispatch_review.py::test_default_reservation_reconciles` |
| TRAP-32 | 恒定观测列稳健缩放 | 显式边界验证与可定位回执 | `src/tareproof/tare_features/service.py` | `tests/test_tare_features.py::test_zero_spread_is_well_defined` |
| TRAP-42 | 未来修订隔离 | 显式边界验证与可定位回执 | `src/tareproof/axle_snap/service.py` | `tests/test_axle_snap.py::test_future_correction_cannot_reach_training` |
| TRAP-43 | 空正例平均精确率 | 显式边界验证与可定位回执 | `src/tareproof/tare_evaluation/service.py` | `tests/test_tare_evaluation.py::test_class_prior_never_explodes` |
| TRAP-44 | 分布外警戒转人工 | 显式边界验证与可定位回执 | `src/tareproof/tare_features/service.py` | `tests/test_tare_features.py::test_ood_can_veto_a_high_point_forecast` |
| TRAP-53 | 逐笔与批量推断一致 | 显式边界验证与可定位回执 | `src/tareproof/fraud_forest/service.py` | `tests/test_fraud_forest.py::test_batch_and_singleton_agree` |
| TRAP-54 | 上游变化更新预览指纹 | 显式边界验证与可定位回执 | `src/tareproof/weigh_revisions/service.py` | `tests/test_weigh_revisions.py::test_changed_input_rejects_old_preview` |
| TRAP-61 | 同批重训让错标影响相互抵消 | 单笔重训优先归因，仅合并重训出现的换位留待核 | `src/tareproof/label_review/service.py` | `tests/test_label_review.py::test_batch_retrain_can_cancel_singleton_effects` |
| TRAP-62 | 原名单重算不可复现时误下换位结论 | 基线模型、校准与已签队列三重复现核验，失败即阻断 | `src/tareproof/label_review/service.py` | `tests/test_label_review.py::test_non_reproducible_baseline_blocks_all_conclusions` |
| TRAP-63 | 晚到纠错在入账前参与复核 | 按入账时点隔离 NOT_YET_BOOKED | `src/tareproof/label_review/service.py` | `tests/test_label_review.py::test_late_correction_is_quarantined_before_booking` |

## 对账与不变量规则

- 双秤复称分钟 = 已预留量 + 剩余量。
- 预览绑定输入数据、建模结果和容量参数。签发凭当前版本比较并返回可回放快照。
- 原始交付数量等于接收笔数和隔离笔数之和。
