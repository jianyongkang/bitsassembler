"""Two-terminal Manhattan routing. Vertices denote the trace square's top left."""
from heapq import heappop, heappush

from design import Design, Rect


def route(name: str, material: str, pitch_um: int, start: Rect, end: Rect,
          width_um: int, clearance_um: int, keepouts: list[Rect]) -> Design:
    p, w, gap = pitch_um, width_um, clearance_um
    if p < 1 or w < p or gap < 0 or w % p or gap % p or len(keepouts) > 32:
        raise ValueError("线宽、间隙须对齐正网格；最多 32 个禁布区")
    def anchor(pad):
        if min(pad.width, pad.height) < w:
            raise ValueError("焊盘不能比走线窄")
        return pad.x + (pad.width-w)//(2*p)*p, pad.y + (pad.height-w)//(2*p)*p
    def clear(x, y, width, height):
        return all(x+width+gap <= r.x or r.x+r.width+gap <= x or
                   y+height+gap <= r.y or r.y+r.height+gap <= y for r in keepouts)
    if not all(clear(r.x, r.y, r.width, r.height) for r in (start, end)):
        raise ValueError("焊盘与禁布区或其间隙冲突")
    a, b = anchor(start), anchor(end)
    xs, ys = {a[0], b[0]}, {a[1], b[1]}
    for r in keepouts:
        xs.update(((r.x-gap-w)//p*p, (r.x+r.width+gap+p-1)//p*p))
        ys.update(((r.y-gap-w)//p*p, (r.y+r.height+gap+p-1)//p*p))
    xs = sorted(x for x in xs if 0 <= x <= 148000-w)
    ys = sorted(y for y in ys if 0 <= y <= 210000-w)
    def segment(u, v):
        return (min(u[0], v[0]), min(u[1], v[1]), abs(u[0]-v[0])+w, abs(u[1]-v[1])+w)
    distance, parent, queue = {a: 0}, {}, [(0, a)]
    while queue:
        cost, u = heappop(queue)
        if u == b:
            break
        if cost != distance[u]:
            continue
        x, y = u
        for v in [(xx, y) for xx in xs] + [(x, yy) for yy in ys]:
            d = cost + abs(x-v[0]) + abs(y-v[1])
            if d < distance.get(v, float("inf")) and clear(*segment(u,v)):
                distance[v], parent[v] = d, u
                heappush(queue, (d,v))
    else:
        raise ValueError("禁布区约束下无可用单层直角路径")
    rects = [start, end]
    while b != a:
        x,y,width,height = segment(parent[b], b)
        rects.append(Rect(x=x, y=y, width=width, height=height))
        b = parent[b]
    return Design(name=name, material=material, pitch_um=p, rectangles=rects)
