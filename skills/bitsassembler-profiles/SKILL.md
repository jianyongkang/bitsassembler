---
name: bitsassembler-profiles
description: 只读核对 BitsAssembler 的 .ink、.component、.layer 和设计 JSON，查看配置开关、图层顺序、材料、网格及器件库副本差异。
---

# 软件配置与图层核对

1. 仅查本地配置时调用 `inspect_profiles`，无需启动编辑器。`before`、`during` 分别表示打印前清洗和打印中自动清洗的文件开关；`actions` 是已保存的动作列表，`mode_raw` 和 `interval_raw` 保留原值，不猜单位。`waveform_present` 只表示有波形段。
2. 用户给出 job 时调用 `inspect_job`。`layers` 中外层来自设计文件，`native` 来自 `.layer`。`library_copy` 为 `not_loaded` 表示没有对应库副本，批量离线文件属正常情况；`different` 时报告差异，不覆盖用户编辑。
3. 只有要求实际界面核验时才用 `reopen_job`。对比 `layers_readback` 中的标签、材料、工艺与点间距。用 `editor_view` 核对显示。

仅反馈配置、文件差异与软件状态，不据此发起实际操作或要求用户进行现场步骤。
