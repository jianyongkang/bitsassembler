"""Native inkjet designs. Coordinates are integer micrometres, in a shared frame."""
import json
import re
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageDraw
from pydantic import BaseModel, ConfigDict, Field, model_validator


JOBS = Path(__file__).resolve().parent / "jobs"


class Rect(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class Geometry(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    material: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_. -]{0,63}$")
    pitch_um: int = Field(gt=0)
    rectangles: list[Rect] = Field(min_length=1, max_length=2000)

    @property
    def size(self):
        return (max(r.x + r.width for r in self.rectangles),
                max(r.y + r.height for r in self.rectangles))

    @model_validator(mode="after")
    def check_geometry(self):
        w, h = self.size
        if w > 148000 or h > 210000:
            raise ValueError("超出手册第 8 页基底上限 148 × 210 mm")
        for r in self.rectangles:
            if any(n % self.pitch_um for n in (r.x, r.y, r.width, r.height)):
                raise ValueError("坐标、尺寸必须是点间距的整数倍，拒绝静默缩放")
        if w * h // self.pitch_um**2 > 32_000_000:
            raise ValueError("预览超过 3200 万像素，请拆分图形")
        return self


NAME = r"^[A-Za-z][A-Za-z0-9_-]{0,39}$"


class Layer(Geometry):
    label: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,23}$")

    @model_validator(mode="after")
    def valid_label(self):
        if re.fullmatch(r"display|pin|con|aux|nul|prn|com[1-9]|lpt[1-9]", self.label, re.I):
            raise ValueError("图层名与系统或内置图层冲突")
        return self


class Stack(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    name: str = Field(pattern=NAME)
    layers: list[Layer] = Field(min_length=1, max_length=6)

    @property
    def size(self):
        return tuple(max(layer.size[i] for layer in self.layers) for i in (0, 1))

    @model_validator(mode="after")
    def validate_stack(self):
        if len({layer.label.lower() for layer in self.layers}) != len(self.layers):
            raise ValueError("图层名不能重复")
        for axis in ("x", "y"):
            if min(getattr(r, axis) for layer in self.layers for r in layer.rectangles):
                raise ValueError("整体包围框须从 (0,0) 起，各层可有偏移")
        w, h = self.size
        if any(((w+p-1)//p)*((h+p-1)//p) > 32_000_000 for p in (l.pitch_um for l in self.layers)):
            raise ValueError("共用画布超过单层 3200 万像素限制")
        return self


class Design(Geometry):
    name: str = Field(pattern=NAME)

    def stack(self):
        return Stack(name=self.name, layers=[Layer(label="1", **self.model_dump(exclude={"name"}))])


def read_job(job: str) -> Stack:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,39}_[0-9a-f]{10}", job):
        raise ValueError("需要本工具返回的 job 名称")
    raw = json.loads((JOBS / job / "design.json").read_bytes())
    return Stack.model_validate(raw) if "layers" in raw else Design.model_validate(raw).stack()


def comb(name: str, material: str, pitch_um: int, pairs: int, finger_um: int,
         width_um: int, gap_um: int, bus_um: int) -> Design:
    if not 1 <= pairs <= 999 or finger_um <= gap_um or gap_um <= 0:
        raise ValueError("需要 1–999 对指，指长 > 间隙 > 0")
    height = 2 * pairs * (width_um + gap_um) - gap_um
    right = bus_um + finger_um + gap_um
    parts = [Rect(x=x, y=0, width=bus_um, height=height) for x in (0, right)]
    for i in range(2 * pairs):
        parts.append(Rect(x=bus_um + (i % 2) * gap_um, y=i * (width_um + gap_um),
                          width=finger_um, height=width_um))
    return Design(name=name, material=material, pitch_um=pitch_um, rectangles=parts)


def box(x, y, w, h):
    return (f"position : {{ x = {x/1000:.3f}; y = {y/1000:.3f}; }}; "
            f"size : {{ width = {w/1000:.3f}; height = {h/1000:.3f}; }};")


def write_native(folder: Path, name: str, design: Stack):
    # File layout and field names from the v1.7.0 FootPrintLib.pretty samples.
    bounds = box(0, 0, *design.size)
    layers = [(49, "Display", "Display Layer"), (30, "Pin", "Pin Layer")]
    layers.extend((29-i, l.label, "Physical Layer") for i, l in enumerate(design.layers))
    layer_dir = folder / name
    layer_dir.mkdir()
    refs = []
    for number, label, kind in layers:
        layer = design.layers[max(0, 29-number)]
        rects = layer.rectangles if number < 30 else []
        x = min((r.x for r in rects), default=0)
        y = min((r.y for r in rects), default=0)
        w, h = layer.size if rects else (0, 0)
        extent = box(x, y, w-x, h-y)
        params = f'''PrintingParams : {{
  PrintHead = "Inkjet printing"; Material = "{layer.material}";
  DropSpacing = {layer.pitch_um}; Step = 0.0; DispenseDirection = "Dispense_horizontal";
}};'''
        pads = ",\n".join(
            '{ shape = "GS_Rect"; polarity = "positive"; excellon = false; '
            'orient = 0.0; lineWidth = 0.0; ' + box(r.x, r.y, r.width, r.height)
            + ' type = "Pad_image"; id = 6; }' for r in rects)
        info = f'id = {number}; name = "{label}"; type = "{kind}"; source = "Origin";'
        refs.append(f"{{ {info} {extent} }}")
        text = f'''/* */
{info}
uid = "{uuid4().hex}";
{params if number != 49 else ""}
Graphs : {{
  Property : {{ {extent} }};
  Items = ( {pads if number == 29 else ""} );
}};
'''
        (layer_dir / f"{label}.layer").write_text(text, encoding="ascii")
    component = f'''/* Offline geometry */
name = "{name}";
uid = "{uuid4().hex}";
LastEditTime = "{datetime.now():%Y-%m-%d %H:%M:%S}";
LayerInfo : {{
  {bounds}
  type = {json.dumps([kind for _, _, kind in layers])};
}};
Layers = ( {", ".join(refs)} );
'''
    (folder / f"{name}.component").write_text(component, encoding="ascii")


def create(design: Stack) -> dict:
    name = f"{design.name}_{uuid4().hex[:10]}"
    folder = JOBS / name
    folder.mkdir(parents=True)
    write_native(folder, name, design)
    w, h = design.size
    masks = []
    for layer in design.layers:
        p = layer.pitch_um
        image = Image.new("1", ((w+p-1)//p, (h+p-1)//p), 1)
        draw = ImageDraw.Draw(image)
        for r in layer.rectangles:
            draw.rectangle((r.x // p, r.y // p, (r.x+r.width) // p-1, (r.y+r.height) // p-1), fill=0)
        path = folder / ("mask.bmp" if len(design.layers)==1 else f"mask_{layer.label}.bmp")
        image.save(path, dpi=(25400/p, 25400/p))
        masks.append({"label": layer.label, "bitmap": str(path), "pixels": image.size,
                      "pitch_um": p, "material": layer.material})
    (folder / "design.json").write_text(design.model_dump_json(indent=2), encoding="utf-8")
    return {"job": name, "component": str(folder / f"{name}.component"),
            "size_mm": [w/1000, h/1000], "masks": masks, **(masks[0] if len(masks)==1 else {}),
            "status": "offline_only"}
