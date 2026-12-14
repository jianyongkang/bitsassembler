"""Ink profile inspection and offline run sheets. No machine commands."""
from datetime import datetime
from pathlib import Path
import re
from typing import Literal

import libconf
from win32com.shell import shell, shellcon

from design import JOBS, Stack, read_job


DOCUMENTS = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_PERSONAL, 0, 0)) / "Bluuprint/BitsAssembler"
Change = Literal["unknown", "same", "dedicated", "reuse"]


def profiles():
    inks = {}
    errors = []
    for path in sorted((DOCUMENTS/"ink").glob("*.ink")):
        try:
            data = libconf.loads(path.read_text(encoding="utf-8-sig"))
            if data.name != path.stem:
                raise ValueError("配置内名称与文件名不符")
            params = data.PrintingParameters
            clean = params.Clean
            inks[path.stem] = {
                "head": params.NozzleType,
                "before": clean.BeforePrinting,
                "during": clean.AutoInPrinting,
                "mode_raw": clean.Mode,
                "interval_raw": clean.Interval,
                "actions": [a.action for a in clean.Actions],
                "waveform_present": bool(data.get("Waveform", {}).get("Segments")),
                "file": str(path),
            }
        except (ValueError, KeyError, AttributeError, TypeError, OSError, libconf.ConfigParseError) as exc:
            errors.append(f"{path.name}: {exc}")
    return {"inks": inks, "errors": errors,
            "substrates": sorted(p.stem for p in (DOCUMENTS/"base").glob("*.base"))}


def resolve(material, inks):
    if material in inks:
        return material
    matches = [key for key in inks if re.sub(r"^(?:12|16B?)-", "", key) == material]
    if len(matches) != 1:
        raise ValueError(f"墨水 {material!r} 未匹配或不唯一，请指定完整名称：{list(inks)}")
    return matches[0]


def normalize(stack: Stack) -> Stack:
    inks = profiles()["inks"]
    data = stack.model_dump()
    for layer in data["layers"]:
        layer["material"] = resolve(layer["material"], inks)
    return Stack.model_validate(data)


def run_sheet(job: str, change: Change = "unknown", long_idle: bool = False) -> dict:
    stack = read_job(job)
    inks = profiles()["inks"]
    issues = []
    lines = [f"# {job} · 喷墨离线作业单", "",
             "依据 BitsAssembler V9.9。方框为待核实事项；本文档不代表设备状态或已执行记录。",
             f"生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}。换墨情景：{change}。", "",
             "## 1 · 开始前（第 6–13、18–20 页）",
             "- [ ] 核对本机初始化参数、喷头类型、墨盒库配置和台面空间。连接即触发三轴与转盘初始化。",
             "- [ ] 核对接地、气路、油水分离器积水、托架触点干燥、清洁棉吸液情况、接墨件和基底。",
             "## 2 · 墨路与清洗（第 12、47–54 页）"]
    if change == "unknown":
        lines.append("- [ ] 先辨别同墨续用、换专用墨盒或复用原墨路换墨。未确定时不安排溶剂冲洗。")
    elif change == "same":
        lines.append("- [ ] 同墨续用：检查余墨、气泡和喷孔状态，按需单独清洗；不默认做换墨冲洗。")
    elif change == "dedicated":
        lines.append("- [ ] 更换专用墨盒：旧喷头按原墨水要求保存，更换清洁棉芯，重新核对校准。")
    elif change == "reuse":
        lines += ["- [ ] 复用原墨路换墨：优先一墨一头。先核实原、新墨水指定溶剂及相容性。",
                  "- [ ] 按第 48 页分别处理墨囊和喷头：各自先用原墨溶剂，再用新墨溶剂。墨囊人工抽洗；喷头阶段用全孔清洗。换清洁棉芯。"]
    lines += ["- [ ] 核对过滤、装墨、排泡及安装。首用或擦拭异常时核对本机清洁位置、Z 高度和对应波形。",
              "- [ ] 机器控制的单独清洗与墨水设置的自动清洗不同。单独清洗后检查喷孔效果。",
              "## 3 · 测试与对齐（第 32–33、54–66 页）",
              "- [ ] 打印测试或墨滴观测，记录可用连续喷孔。异常先处理，不能把清洗次数当作合格依据。",
              "- [ ] 需要对齐时先喷孔校准，再相机校准。换墨盒、换喷孔、改点间距、移动基底后复核对应校准。",
              "## 4 · 逐层计划（第 28–33、51–53、70–74 页）",
              "下列开关来自本机 .ink 文件，非实时设备回读。循环模式数字不推定为秒或往返次数。"]
    previous = None
    for i, layer in enumerate(stack.layers, 1):
        key = layer.material
        lines.append(f"### {i}. {layer.label} · {key} · {layer.pitch_um} μm")
        if previous and previous.material != key:
            lines.append("- [ ] 跨层材料变化：重新判断换墨方式，确认墨盒、清洁棉和对齐；无墨盒库时分层处理。")
        if previous and previous.pitch_um != layer.pitch_um:
            lines.append("- [ ] 点间距变化，复核喷孔与相机对齐。")
        previous = layer
        if key not in inks:
            issues.append(f"{layer.label}: {key} 不是本机完整墨水名，需要重新生成并回读")
            lines.append("- [ ] 材料无法精确匹配，勿采用下拉框默认值。")
            continue
        profile = inks[key]
        if not profile["waveform_present"]:
            issues.append(f"{key} 未读取到波形段")
        flags = ["开" if profile[k] else "关" for k in ("before", "during")]
        lines.append(f"- {profile['head']}；打印前清洗：{flags[0]}；打印中循环清洗：{flags[1]}；动作：{' → '.join(profile['actions'])}。")
        if profile["during"]:
            lines.append(f"- [ ] 在软件核实循环单位与间隔，文件原值 Mode={profile['mode_raw']}，Interval={profile['interval_raw']}。")
        lines.append("- [ ] 核对图层顺序、次数、连续喷孔、波形、基底实际厚度和位置、前后处理。")
    if len({inks[l.material]["head"] for l in stack.layers if l.material in inks}) > 1:
        issues.append("不同层要求不同喷头类型，不能作为同一喷头任务")
    lines += ["## 5 · 结束与保存（第 6–7、11–14、47–49、96、99–100 页）",
              "- [ ] 区分完成、停止和报错，记录最后一层和已完成次数。异常时保留提示，不盲目重发。",
              "- [ ] 核实运动和热处理状态，按现场规程取样。清理残墨、接墨件和废液；用过的紫外灯取出。",
              "- [ ] 无尘材料清理残墨，避免碰触喷孔硅片，按墨水说明避光、保湿或分装冷藏。",
              "- [ ] 电源、气源、吸附与加热的停机顺序按本机现场规程。设备清洁或长期停用时按第 6 页拔电源插头。"]
    if long_idle:
        lines.append("- [ ] 长停：记录停用日期、墨水批号、保存方式；复用前重新检查喷孔和清洁状态。")
    if issues:
        lines[3:3] = ["**待处理**：" + "；".join(issues), ""]
    path = JOBS / job / f"workflow_{change}_{'idle' if long_idle else 'normal'}_{datetime.now():%Y%m%d_%H%M%S_%f}.md"
    text = "\n\n".join(lines)
    path.write_text(text, encoding="utf-8")
    return {"status": "offline_plan", "issues": issues, "path": str(path), "sheet": text}
