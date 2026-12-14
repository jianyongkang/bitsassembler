---
name: bitsassembler
description: 幂方 BitsAssembler 1.7.0 / MP1100 微电子喷墨打印全过程入口。用于 Codex 操作原厂软件、逐步带做、人工换件后确认、暂停和恢复实验、规划一次打印。
---

# BitsAssembler 全流程

使用本机 `bitsassembler` MCP。运行环境为 Windows，当前接入范围是原厂器件设计与离线作业规划。不要用鼠标脚本、网络或宏代替缺少的硬件接口。连接本身会触发运动。手册是 `D:\谷歌下载\BitsAssembler_V9.9.pdf`；ZIP 内的 MP1000/DB100 属于另一套软件。

先识别用户正在做设计、准备实验还是处理异常。已有 `job` 时沿用；只咨询流程时不生成器件。调用 `editor_status` 看窗口与弹窗，`inspect_profiles` 获取当前墨水库。工具缺失时查 `codex mcp get bitsassembler`，入口是 `D:\orca\battary\bitsassembler_bridge\server.py`，重启会话后重新发现工具。

## 人机协作：每次只交接一项

Codex 负责软件内的设计、读取配置、对照图层、提示、记录；用户负责换墨盒、换棉芯、装基底、取样、现场判断和所有实机动作。用户仅要浏览作业单时用 `plan_workflow`，不启动人工流程。

1. 用户要求逐步带做，调用 `operator_start(job,long_idle)`；续接时用 `operator_status(job)`。未给编号用 `operator_status()` 查找，多个候选先问清。不能把当前弹窗或文件当成人工确认。
2. 只说当前层、材料、`current.action`、可回复的词。隐去内部 token。**说完结束本轮，等用户下一条消息。** 例如：“第 2 层换用 16-Test。现在请更换清洁棉芯。装好后回复‘换好了’，遇到问题回复‘异常’。”
3. 仅在收到当前项的明确答复后，用该提示对应的 `job, token` 调用 `operator_reply`，原样提交用户答复。禁止自行构造确认、批量确认或用一次答复连过两项。`继续`、`还没换好`、咨询和沉默都不表示完成。过期 token 只查进度，不把旧答复用于新项。
4. `专用墨盒`、`复用墨路`、`同墨续用` 只是选择分支，不表示已换。发生材料切换要重新选；同材料下一层不强制换件。确认本层结束必须回复 `本层完成`。`暂停`、`异常`、`异常：具体情况`、`取消流程` 仅改变记录，不控制实机；现场异常先由用户按现场规程处理。`恢复` 后仍需确认原项。
5. `completed` 仅代表人工报告已记录完毕，不能解释为传感器验证成功。未连接打印机时只进行离线准备，不要求用户真的更换耗材。

按需阅读同级目录下对应 `SKILL.md`：

1. [器件与走线](../bitsassembler-design/SKILL.md) 或 [批量实验](../bitsassembler-batch/SKILL.md)：获取 job。`offline_only` 仅为文件，`opened_in_editor` 才有逐层回读。
2. [启动](../bitsassembler-startup/SKILL.md) → [清洗](../bitsassembler-clean/SKILL.md) → [校准](../bitsassembler-align/SKILL.md) → [作业核对](../bitsassembler-print/SKILL.md) → [结束保存](../bitsassembler-finish/SKILL.md)。报错时优先走 [诊断](../bitsassembler-diagnose/SKILL.md)。
3. 有 job 且需要全流程时调用 `plan_workflow(job,change,long_idle)`，返回 Markdown 路径、待处理项及对应页码。未说明是否复用墨路时传 `unknown`。按实际情况在叙述中区分换墨与同墨，避免将所有分支串行执行。

汇报：作业号、设计及软件实测值、作业单链接、下一项需要现场判断的动作。现场动作只有用户确认或有实测记录才标记完成。未连接时不声称已完成喷洗、归零、校准、出墨、打印或关机。
