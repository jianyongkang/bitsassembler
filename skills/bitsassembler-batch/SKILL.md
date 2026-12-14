---
name: bitsassembler-batch
description: 为 BitsAssembler 批量准备实验任务、参数扫描、线宽间距矩阵或多层设计对照，建立条件与 job 编号的对应表，按需逐个载入原厂软件。
---

# 批量实验

1. 明确变量、单位、固定条件和重复数。区分“每个设计的独立样本数”和“同一层重复打印次数”。未指定时不把参数列表擅自扩成全组合。
2. 使用 `inspect_profiles` 选本机完整材料名称。构建 `prepare_batch(designs)`，一次 1–20 个 Stack；每个对象含 `name`、`layers`。每层含 `label,material,pitch_um,rectangles`，矩形为 `x,y,width,height`，均为整数微米。不同网格共享原点。取 [多层示例](../bitsassembler-design/references/examples.md) 中的 `design` 对象放入 `designs`，不要多嵌一层。
3. 先验算变量能否落在网格上。例如 30 μm 网格不能精确表达 200 μm 线宽，应列出冲突，不偷偷改尺寸。每个样本用不同名称，如 `W180_G120_R01`。
4. `prepare_batch` 只生成文件，保留每个 `job` 和 `masks`。交付表：`样本 / 变量 / 固定条件 / 层数 / job / 核验状态 / 作业单`。需要逐个打开时串行调用 `reopen_job`，记录 `layers_readback`。弹窗或不匹配时停在该条，按编号恢复，不重新生成整批。
5. 对需要现场核对的样本调用 `plan_workflow`。跨材料、跨喷头、跨网格须重新检查清洗、对齐与配置；不把独立 job 直接当成硬件队列。
