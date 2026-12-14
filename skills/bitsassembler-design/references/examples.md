# MCP 参数示例

`draw_comb`，10 × 7.8 mm：

```json
{"name":"IDE10","material":"16-BASE-CP12","pitch_um":20,"pairs":10,"finger_um":8000,"width_um":200,"gap_um":200,"bus_um":900}
```

`draw_stack`，演示不同网格、横条叠加端部补强：

```json
{"design":{"name":"Overlap","layers":[
  {"label":"Trace","material":"16-BASE-CP12","pitch_um":20,"rectangles":[{"x":0,"y":0,"width":9000,"height":600}]},
  {"label":"Ends","material":"16-BASE-CP12","pitch_um":30,"rectangles":[{"x":0,"y":0,"width":900,"height":600},{"x":8100,"y":0,"width":900,"height":600}]}
]}}
```

`route_pads`，中部矩形避让：

```json
{"name":"RouteDemo","material":"16-BASE-CP12","pitch_um":20,"width_um":200,"clearance_um":200,"start":{"x":0,"y":0,"width":1000,"height":1000},"end":{"x":8000,"y":0,"width":1000,"height":1000},"keepouts":[{"x":3000,"y":0,"width":3000,"height":2000}]}
```
