# 深度登记 · AI/ML

## 功能模块

| 模块 ID | 职责 | 算法与约束 | 核心实现 | 独立测试 |
| --- | --- | --- | --- | --- |
| M1 | volume_index · 单据规范校验、同版冲突隔离和来源对账 | 卷宗重扫单 | `src/scanproof/volume_index/service.py` | `tests/test_volume_index.py` |
| M2 | scanning_log · 按收件与标签成熟时点分别回放三套时间窗 | 卷宗重扫单 | `src/scanproof/scanning_log/service.py` | `tests/test_scanning_log.py` |
| M3 | page_probes · 按工艺派生指标、锁定训练窗口尺度和异常边界 | 卷宗重扫单 | `src/scanproof/page_probes/service.py` | `tests/test_page_probes.py` |
| M4 | missing_boost · 训练主模型、逐单推断并留存可追溯参数 | 卷宗重扫单 | `src/scanproof/missing_boost/service.py` | `tests/test_missing_boost.py` |
| M5 | scan_scorecard · 使用独立校准与留出窗，报告区间覆盖和历史基线，按留出评测放行分区校准 | 卷宗重扫单 | `src/scanproof/scan_scorecard/service.py`、`release.py` | `tests/test_scan_scorecard.py`、`test_release.py` |
| M6 | scanner_shift · 按历史分桶和工位构成报告分布变化 | 卷宗重扫单 | `src/scanproof/scanner_shift/service.py` | `tests/test_scanner_shift.py` |
| M7 | rescan_assignment · 按多条状态约束和可用容量形成处置单 | 卷宗重扫单 | `src/scanproof/rescan_assignment/service.py` | `tests/test_rescan_assignment.py` |
| M8 | accession_log · 原子签发、并发拦截和 CSV 守恒导出 | 卷宗重扫单 | `src/scanproof/accession_log/service.py` | `tests/test_accession_log.py` |

## 陷阱登记

| TRAP | 输入情况 | 设计 | 实现 | 测试锚点 |
| --- | --- | --- | --- | --- |
| TRAP-14 | 同修订版本冲突 | 显式边界验证与可定位回执 | `src/scanproof/volume_index/service.py` | `tests/test_volume_index.py::test_revision_collision_quarantines_both` |
| TRAP-19 | 异常证据优先于容量条件 | 显式边界验证与可定位回执 | `src/scanproof/rescan_assignment/service.py` | `tests/test_rescan_assignment.py::test_rule_order_is_explicit_when_failures_overlap` |
| TRAP-23 | 迟到记录只有收件后才可见 | 显式边界验证与可定位回执 | `src/scanproof/scanning_log/service.py` | `tests/test_scanning_log.py::test_event_and_receipt_must_both_be_visible` |
| TRAP-24 | 分配总量与剩余容量守恒 | 显式边界验证与可定位回执 | `src/scanproof/rescan_assignment/service.py` | `tests/test_rescan_assignment.py::test_default_reservation_reconciles` |
| TRAP-32 | 恒定观测列稳健缩放 | 显式边界验证与可定位回执 | `src/scanproof/page_probes/service.py` | `tests/test_page_probes.py::test_zero_spread_is_well_defined` |
| TRAP-42 | 未来修订隔离 | 显式边界验证与可定位回执 | `src/scanproof/scanning_log/service.py` | `tests/test_scanning_log.py::test_future_correction_cannot_reach_training` |
| TRAP-43 | 空正例平均精确率 | 显式边界验证与可定位回执 | `src/scanproof/scan_scorecard/service.py` | `tests/test_scan_scorecard.py::test_class_prior_never_explodes` |
| TRAP-44 | 分布外警戒转人工 | 显式边界验证与可定位回执 | `src/scanproof/page_probes/service.py` | `tests/test_page_probes.py::test_ood_can_veto_a_high_point_forecast` |
| TRAP-53 | 逐笔与批量推断一致 | 显式边界验证与可定位回执 | `src/scanproof/missing_boost/service.py` | `tests/test_missing_boost.py::test_batch_and_singleton_agree` |
| TRAP-54 | 上游变化更新预览指纹 | 显式边界验证与可定位回执 | `src/scanproof/accession_log/service.py` | `tests/test_accession_log.py::test_changed_input_rejects_old_preview` |
| TRAP-57 | 同批留出漏判变多的分区回退全馆校准 | 显式边界验证与可定位回执 | `src/scanproof/scan_scorecard/release.py` | `tests/test_release.py::test_miss_increase_keeps_global_despite_library_gain` |
| TRAP-58 | 留出批次无确认漏页的分区转人工复核 | 显式边界验证与可定位回执 | `src/scanproof/scan_scorecard/release.py` | `tests/test_release.py::test_no_confirmed_positives_routes_area_to_manual` |

## 对账与不变量规则

- 扫描台分钟 = 已预留量 + 剩余量。
- 预览绑定输入数据、建模结果和容量参数。签发凭当前版本比较并返回可回放快照。
- 原始交付数量等于接收笔数和隔离笔数之和。
