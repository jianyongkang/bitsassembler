---
name: bitsassembler-design
description: 在 BitsAssembler 实际窗口绘制叉指电极、焊盘、单层直角自动布线、测试图和多层喷墨器件，核对层属性、库中墨水和网格；适用于 Codex 离线绘图。
---

# 原厂编辑器设计

先用 `editor_status`、`inspect_profiles`。本机支持 `bitsassembler` MCP。材料用完整名，例如 `16-BASE-CP12`；`Test` 会匹配多个喷头，不能猜。用户只要求演示可用示例，但说明演示配置。

几何统一整数 μm，x 向右、y 向下，总包围框左上角 (0,0)。每层坐标和尺寸须是该层网格的整数倍。不要静默舍入；图层网格不等于实际印刷线宽。只支持单次操作一个原厂主窗口。

| 请求 | 工具及要点 |
|---|---|
| 叉指 | `draw_comb`：总宽 = 2×汇流条宽 + 指长 + 间隙；总高 = 2×对数×(指宽+间隙) − 间隙。指长须大于间隙。 |
| 自定义 | `draw_rectangles`：实心正极性矩形组合；不能把描边轮廓误当实心。 |
| 布线 | `route_pads`：两矩形焊盘单网直角连接，给出 `width_um`、`clearance_um`、矩形 `keepouts`。禁布区不绘制。无需禁布区时传空列表。不是多网 PCB 验证。 |
| 多层 | `draw_stack`：1–6 个物理层，共用坐标原点，按列表顺序。图形示例见 [examples.md](references/examples.md)。 |
| 重开 | `reopen_job` 用完整编号。旧任务墨水简称有误时，经用户要求用 `rebuild_job` 从原始设计建新副本，保留旧文件；不替代后来在软件内手改的内容。 |

结果需核对 `layers_readback` 的层名、材料、工艺、网格，并用 `editor_view` 观察遗漏与方向。图层重叠可查看每层 `masks`；不得声称截图能证明实际尺寸精度。回报 job、尺寸、截图路径和任何偏差。控制范围止于器件设计。
