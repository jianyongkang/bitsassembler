"""Read-only comparison of BitsAssembler files."""
from pathlib import Path
import re

import libconf
from win32com.shell import shell, shellcon

from design import JOBS, Stack, read_job


DOCUMENTS = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_PERSONAL, 0, 0)) / "Bluuprint/BitsAssembler"
FILE_ERRORS = (ValueError, KeyError, AttributeError, TypeError, OSError, libconf.ConfigParseError)


def load(path):
    return libconf.loads(path.read_text(encoding="utf-8-sig"))


def profiles():
    inks = {}
    errors = []
    for path in sorted((DOCUMENTS / "ink").glob("*.ink")):
        try:
            data = load(path)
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
        except FILE_ERRORS as exc:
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


def inspect_files(job: str) -> dict:
    stack = read_job(job)
    folder = JOBS / job
    library = DOCUMENTS / "OtherPrintLib.pretty"
    inks = profiles()["inks"]
    issues = []
    layers = []
    index = folder / f"{job}.component"
    labels = ["Display", "Pin", *(layer.label for layer in stack.layers)]
    try:
        component = load(index)
        if component.name != job or [ref.name for ref in component.Layers] != labels:
            issues.append("器件名称或图层顺序与 design.json 不一致")
    except FILE_ERRORS as exc:
        issues.append(f"{index.name}: {exc}")
    for layer in stack.layers:
        path = folder / job / f"{layer.label}.layer"
        entry = {"label": layer.label, "material": layer.material, "pitch_um": layer.pitch_um}
        try:
            native = load(path)
            params = native.PrintingParams
            if (native.name, params.Material, params.DropSpacing) != (layer.label, layer.material, layer.pitch_um):
                issues.append(f"{layer.label}: 图层文件名称、材料或网格与设计不一致")
            entry["native"] = {"material": params.Material, "pitch_um": params.DropSpacing,
                               "process": params.PrintHead}
        except FILE_ERRORS as exc:
            issues.append(f"{path.name}: {exc}")
        if layer.material not in inks:
            issues.append(f"{layer.label}: 未找到同名墨水配置 {layer.material}")
        elif not inks[layer.material]["waveform_present"]:
            issues.append(f"{layer.label}: 配置缺少波形段")
        layers.append(entry)
    state = "not_loaded"
    if (library / index.name).exists() or (library / job).exists():
        files = [index, *(folder / job / f"{label}.layer" for label in labels)]
        state = "matched"
        for src in files:
            dst = library / src.relative_to(folder)
            if not src.is_file() or not dst.is_file() or src.read_bytes() != dst.read_bytes():
                state = "different"
                issues.append(f"{src.name}: 软件库与任务副本不同或文件缺失")
    return {"job": job, "library_copy": state, "layers": layers, "issues": issues,
            "size_mm": [v / 1000 for v in stack.size], "component": str(index)}
