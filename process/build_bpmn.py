"""Build the as-is, to-be and duplicate-hold BPMN 2.0 files and PNG images from one model, then verify the XML.

Run: python process/build_bpmn.py
Writes as-is/to-be .bpmn, full-map PNGs and README-size approval-phase PNGs.
"""
import copy
import sys
import textwrap
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle

OUT = Path(__file__).resolve().parent
NS = {"bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL",
      "bpmndi": "http://www.omg.org/spec/BPMN/20100524/DI",
      "dc": "http://www.omg.org/spec/DD/20100524/DC",
      "di": "http://www.omg.org/spec/DD/20100524/DI",
      "bioc": "http://bpmn.io/schema/bpmn/biocolor/1.0",
      "xsi": "http://www.w3.org/2001/XMLSchema-instance"}
for k, v in NS.items():
    ET.register_namespace(k, v)
Q = lambda p, t: "{%s}%s" % (NS[p], t)

# geometry (BPMN pixels; y grows downward). set_geo() switches to the compact README layout.
EV, GW = 36, 44
POOL_X, POOL_Y, HDR = 20, 20, 34          # pool header 30 wide, lane header HDR
COL0 = POOL_X + 30 + HDR + 10
EXC_FILL, EXC_LINE = "#fde8d0", "#c2540a"
ROWH = CW = TW = TH = FONT = WRAPT = WRAPL = None
def set_geo(rowh=110, cw=140, tw=120, th=72, font=8.3, wrapt=17, wrapl=22):
    global ROWH, CW, TW, TH, FONT, WRAPT, WRAPL
    ROWH, CW, TW, TH, FONT, WRAPT, WRAPL = rowh, cw, tw, th, font, wrapt, wrapl
set_geo()

# ---------------------------------------------------------------- models
# flow: (src, tgt, label, mode[, dx])  mode: auto hv vh hvh vhv.
# dx: x of the vertical segment in hvh, in column widths from the source centre, or "n" = just past the source.
def N(kind, name, lane, col, row=0, **o):
    return dict(kind=kind, name=name, lane=lane, col=col, row=row, **o)

OD = "Order Desk"
CC = "Credit Controller / Finance Controller"

ASIS = dict(
    id="AsIs", title="AS-IS: order-to-cash today (manual approval of every order)",
    lanes=[("customer", "Customer", 1), ("sales", "Sales", 1), ("od", OD, 2), ("credit", CC, 2),
           ("wh", "Warehouse", 1), ("ar", "AR / Finance", 1)],
    nodes=dict(
        start=N("start", "Order placed", "customer", 0),
        enter=N("task", "Enter order; note any known exception flag", "sales", 0),
        gwf=N("gw", "Flagged at entry?", "od", 1),
        odrev=N("task", "Review order (one queue)", "od", 2),
        ccrev=N("task", "Review flagged order", "credit", 2),
        m0=N("merge", "", "od", 3),
        gw1=N("gw", "Duplicate caught?", "od", 4),
        reject=N("task", "Reject duplicate; record in log", "od", 5, 1),
        rend=N("end", "Order rejected", "od", 6, 1),
        gw2=N("gw", "Credit hold after approval?", "od", 7),
        reapp=N("task", "Credit Controller re-approves after hold", "credit", 8, 1, exc=True),
        pick=N("task", "Pick, pack and ship order", "wh", 8),
        inv=N("task", "Prepare and send invoice (twice-weekly batch)", "ar", 9),
        gw3=N("gw", "Invoice disputed?", "customer", 10),
        note=N("task", "Finance Controller approves credit note", "credit", 11, 1, exc=True),
        corr=N("task", "Issue corrected invoice", "ar", 12, exc=True),
        pay=N("task", "Pay invoice (customer payment run)", "customer", 12),
        apply=N("task", "Apply payment and close order", "ar", 13),
        end=N("end", "Cash received", "ar", 14)),
    flows=[("start", "enter", "", "auto"), ("enter", "gwf", "", "hvh", "n"), ("gwf", "odrev", "No", "auto"),
           ("gwf", "ccrev", "Yes", "vh"), ("odrev", "m0", "", "auto"), ("ccrev", "m0", "", "hv"),
           ("m0", "gw1", "", "auto"), ("gw1", "reject", "Yes", "vh"), ("gw1", "gw2", "No: approve", "auto"),
           ("reject", "rend", "", "auto"), ("gw2", "reapp", "Yes", "hv"), ("gw2", "pick", "No", "vh"),
           ("reapp", "pick", "", "auto"), ("pick", "inv", "", "hvh"), ("inv", "gw3", "", "hvh"),
           ("gw3", "pay", "No", "auto"), ("gw3", "note", "Yes", "vh"), ("note", "corr", "", "hvh"),
           ("corr", "pay", "", "auto"), ("pay", "apply", "", "hvh"), ("apply", "end", "", "auto")],
    short=dict(enter="Enter order + flag", gwf="Flagged?", odrev="Order Desk review (one queue)",
               ccrev="Credit Controller review", gw1="Duplicate caught?", reject="Reject duplicate, log"),
    keep={"start", "enter", "gwf", "odrev", "ccrev", "m0", "gw1", "reject", "rend"},
    stub=dict(key="stub", name="Approved: fulfilment follows (full map)", lane="od", col=6, row=0),
    stub_flow=("gw1", "stub", "No: approve", "auto"),
    sub_title="Approval today")

TOBE = dict(
    id="ToBe", title="TO-BE: order-to-cash with rule-based approval (proposed, not built)",
    lanes=[("customer", "Customer", 1), ("sales", "Sales", 1), ("system", "Approval system", 2),
           ("od", OD, 1), ("credit", CC, 2), ("wh", "Warehouse", 1), ("ar", "AR / Finance", 1)],
    nodes=dict(
        start=N("start", "Order placed", "customer", 0),
        enter=N("task", "Enter order; record any known exception flag", "sales", 0),
        check=N("task", "Check value, flag, credit data and duplicate", "system", 1),
        gw1=N("gw", "All four conditions met?", "system", 2),
        auto=N("task", "Auto-approve and log decision", "system", 3),
        queue=N("task", "Queue for manual review, start 1-day timer, log", "system", 3, 1),
        gw2=N("gw", "Flagged at entry?", "od", 4),
        ccrev=N("task", "Credit Controller decides, using the checklist", "credit", 5, exc=True),
        odrev=N("task", "Order Desk decides; rejects duplicates", "od", 6),
        tmrc=N("timer", "1 working day", "credit", 5, on="ccrev"),
        tmro=N("timer", "1 working day", "od", 6, on="odrev"),
        esc=N("task", "Escalate: Finance Controller decides", "credit", 7, 1, exc=True),
        log=N("task", "Log decision: time, approver, reason", "system", 8, 1),
        gw3=N("gw", "Approved?", "system", 9, 1, lab="below"),
        rend=N("end", "Order rejected", "system", 10, 1),
        m1=N("merge", "", "system", 10),
        gw4=N("gw", "Credit hold after approval?", "credit", 11),
        reapp=N("task", "Re-approve after credit hold; log", "credit", 12, 1, exc=True),
        pick=N("task", "Pick, pack and ship order", "wh", 12),
        inv=N("task", "Prepare and send invoice (twice-weekly batch)", "ar", 13),
        gw5=N("gw", "Invoice disputed?", "customer", 14),
        note=N("task", "Finance Controller approves credit note; log", "credit", 15, 1, exc=True),
        corr=N("task", "Issue corrected invoice", "ar", 16, exc=True),
        pay=N("task", "Pay invoice", "customer", 16),
        apply=N("task", "Apply payment and close order", "ar", 17),
        end=N("end", "Cash received", "ar", 18)),
    flows=[("start", "enter", "", "auto"), ("enter", "check", "", "hvh"), ("check", "gw1", "", "auto"),
           ("gw1", "auto", "Yes", "auto"), ("gw1", "queue", "No", "vh"), ("auto", "m1", "", "auto"),
           ("queue", "gw2", "", "hvh", "n"), ("gw2", "odrev", "No", "auto"), ("gw2", "ccrev", "Yes", "vh"),
           ("odrev", "log", "", "hvh", 0.5), ("ccrev", "log", "", "hvh", 1.75),
           ("tmro", "esc", "", "vh"), ("tmrc", "esc", "", "vh"), ("esc", "log", "", "hvh", 0.43),
           ("log", "gw3", "", "auto"), ("gw3", "m1", "Yes", "vhv"), ("gw3", "rend", "No", "auto"),
           ("m1", "gw4", "", "hvh"), ("gw4", "reapp", "Yes", "hv"), ("gw4", "pick", "No", "vh"),
           ("reapp", "pick", "", "auto"), ("pick", "inv", "", "hvh"), ("inv", "gw5", "", "hvh"),
           ("gw5", "pay", "No", "auto"), ("gw5", "note", "Yes", "vh"), ("note", "corr", "", "hvh"),
           ("corr", "pay", "", "auto"), ("pay", "apply", "", "hvh"), ("apply", "end", "", "auto")],
    short=dict(enter="Enter order + flag", check="Check four conditions", gw1="All 4 met?",
               auto="Auto-approve and log", queue="Queue, 1-day timer, log", gw2="Flagged?",
               ccrev="Credit Controller decides", odrev="Order Desk decides",
               esc="Finance Controller decides", log="Log decision"),
    keep={"start", "enter", "check", "gw1", "auto", "queue", "gw2", "ccrev", "odrev", "tmrc", "tmro", "esc",
          "log", "gw3", "rend", "m1"},
    stub=dict(key="stub", name="Approved: fulfilment follows (full map)", lane="system", col=11, row=0),
    stub_flow=("m1", "stub", "", "auto"),
    sub_title="Approval as proposed")

# Later improvement (CR-01): a standalone map, kept apart from the as-is and to-be maps above.
DUP = dict(
    id="DupHold", title="Duplicate hold (later improvement)",
    lanes=[("system", "Approval system", 2), ("od", "Order Desk (Credit Controller if flagged)", 2),
           ("fc", "Finance Controller", 1)],
    nodes=dict(
        start=N("start", "Order received", "system", 0, 1),
        gw1=N("gw", "Same customer, PO, value as earlier?", "system", 1, 1, lab="below"),
        normal=N("end", "Normal approval rule", "system", 2),
        inv=N("task", "Duplicate investigation: order held", "system", 2, 1),
        decide=N("task", "Person decides; name, reason and time recorded", "od", 3),
        tmr=N("timer", "1 working day", "od", 3, on="decide"),
        esc=N("task", "Escalate; hold stays until a decision is recorded", "fc", 4, exc=True),
        gw2=N("gw", "Duplicate?", "od", 5),
        rej=N("end", "Rejected after review", "od", 6),
        pend=N("end", "Pending review", "od", 6, 1)),
    flows=[("start", "gw1", "", "auto"), ("gw1", "normal", "No", "vh"), ("gw1", "inv", "Yes", "auto"),
           ("inv", "decide", "", "hvh"), ("decide", "gw2", "", "auto"), ("tmr", "esc", "", "vh"),
           ("esc", "gw2", "", "hvh"), ("gw2", "rej", "Yes", "auto"), ("gw2", "pend", "No", "vh")])

def approval_model(m):
    """README-size subset: nodes up to the approval decision plus a stub that points to the full map."""
    keep = m["keep"] | {"stub"}
    nodes = {k: copy.deepcopy(n) for k, n in m["nodes"].items() if k in keep - {"stub"}}
    for k, n in nodes.items():
        n["name"] = m["short"].get(k, n["name"])
    st = dict(m["stub"]); key = st.pop("key")
    nodes[key] = N("task", st["name"], st["lane"], st["col"], st["row"], stub=True)
    lanes = []
    for lk, ln, _ in m["lanes"]:
        ln = "Credit / Finance Controller" if lk == "credit" else ln
        rows = [n["row"] + 1 for n in nodes.values() if n["lane"] == lk]
        if rows:
            lanes.append((lk, ln, max(rows)))
    flows = [f for f in m["flows"] if f[0] in nodes and f[1] in nodes and f[1] != "stub"]
    flows = [f for f in flows if not (f[0] == m["stub_flow"][0] and f[1] == "gw2")] + [m["stub_flow"]]
    return dict(id=m["id"], title=m["sub_title"], lanes=lanes, nodes=nodes, flows=flows)

# ---------------------------------------------------------------- layout
def layout(m):
    lane_y, y = {}, POOL_Y
    for k, _, rows in m["lanes"]:
        lane_y[k] = (y, rows * ROWH)
        y += rows * ROWH
    ncols = max(n["col"] for n in m["nodes"].values()) + 1
    m["lane_y"], m["H"] = lane_y, y - POOL_Y
    m["W"] = COL0 + ncols * CW + 20 - POOL_X
    for n in m["nodes"].values():
        ly, _ = lane_y[n["lane"]]
        n["cx"] = COL0 + n["col"] * CW + CW / 2
        n["cy"] = ly + n["row"] * ROWH + ROWH / 2
        n["w"], n["h"] = {"task": (TW, TH), "gw": (GW, GW), "merge": (GW, GW)}.get(n["kind"], (EV, EV))
    for n in m["nodes"].values():
        if n["kind"] == "timer":
            p = m["nodes"][n["on"]]
            n["cx"], n["cy"] = p["cx"], p["cy"] + TH / 2
    m["flows"] = [(tuple(f) + (None,))[:5] for f in m["flows"]]
    m["pts"] = {}
    for f in m["flows"]:
        f_route(m, f)

def anchor(n, side):
    cx, cy, hw, hh = n["cx"], n["cy"], n["w"] / 2, n["h"] / 2
    return {"l": (cx - hw, cy), "r": (cx + hw, cy), "t": (cx, cy - hh), "b": (cx, cy + hh)}[side]

def f_route(m, f):
    s, t, label, mode, dx = f
    a, b = m["nodes"][s], m["nodes"][t]
    down = b["cy"] > a["cy"]
    if mode == "auto":
        mode = "straight" if abs(a["cy"] - b["cy"]) < 1 or abs(a["cx"] - b["cx"]) < 1 else "hvh"
    if mode == "straight":
        if abs(a["cy"] - b["cy"]) < 1:
            fwd = b["cx"] > a["cx"]
            p = [anchor(a, "r" if fwd else "l"), anchor(b, "l" if fwd else "r")]
        else:
            p = [anchor(a, "b" if down else "t"), anchor(b, "t" if down else "b")]
    elif mode == "hv":      # right, then vertical into top/bottom of target
        p0 = anchor(a, "r")
        p = [p0, (b["cx"], p0[1]), anchor(b, "t" if down else "b")]
    elif mode == "vh":      # vertical out of top/bottom, then right into target left
        p0 = anchor(a, "b" if down else "t")
        p = [p0, (p0[0], b["cy"]), anchor(b, "l")]
    elif mode == "vhv":     # vertical, across, vertical into the target's near edge
        p0, p2 = anchor(a, "b" if down else "t"), anchor(b, "t" if down else "b")
        my = (p0[1] + p2[1]) / 2
        p = [p0, (p0[0], my), (p2[0], my), p2]
    else:                   # hvh
        p0, p2 = anchor(a, "r"), anchor(b, "l")
        mx = (p0[0] + p2[0]) / 2 if dx is None else (p0[0] + 12 if dx == "n" else a["cx"] + dx * CW)
        p = [p0, (mx, p0[1]), (mx, p2[1]), p2]
    m["pts"][(s, t)] = [pt for i, pt in enumerate(p) if i == 0 or pt != p[i - 1]]

# ---------------------------------------------------------------- shared label geometry
def wrap(s, w):
    return "\n".join(textwrap.wrap(s, w))

def lines_h(text, w):
    return len(textwrap.wrap(text, w)) * FONT * 1.39 * 1.15 + 3

def label_box(n):
    k = n["kind"]
    if k in ("start", "end"):
        h = lines_h(n["name"], WRAPL)
        return n["cx"] - 55, (n["cy"] - EV / 2 - 3 - h) if k == "start" else n["cy"] + EV / 2 + 3, 110, h
    if k == "timer":
        return n["cx"] - 126, n["cy"] - 2, 90, 14
    if k == "gw":
        h = lines_h(n["name"], WRAPL)
        y = n["cy"] - GW / 2 - 4 - h if n.get("lab") != "below" else n["cy"] + GW / 2 + 3
        return n["cx"] - 55, y, 110, h
    return None

def flow_label(pts, text=""):
    (x0, y0), (x1, y1) = pts[0], pts[1]
    if abs(y1 - y0) < 1:
        return (x0 + 6 if x1 > x0 else x0 - 30), y0 - 16, max(28, 6 * len(text)), 14
    return x0 + 5, (y0 + 6 if y1 > y0 else y0 - 20), max(28, 6 * len(text)), 14

# ---------------------------------------------------------------- BPMN XML
def nid(key, n):
    return {"start": "Event_", "end": "Event_", "timer": "Event_", "task": "Activity_",
            "gw": "Gateway_", "merge": "Gateway_"}[n["kind"]] + key

def bounds(parent, x, y, w, h):
    ET.SubElement(parent, Q("dc", "Bounds"), x=str(round(x)), y=str(round(y)), width=str(round(w)), height=str(round(h)))

TIMER_TEXT = "1 working day (Mon-Fri, same clock time; weekend orders start 00:00 Monday)"

def build_xml(m):
    nodes, pid = m["nodes"], m["id"]
    root = ET.Element(Q("bpmn", "definitions"), id=f"Definitions_{pid}", targetNamespace="http://example.org/o2c/bpmn")
    collab = ET.SubElement(root, Q("bpmn", "collaboration"), id=f"Collaboration_{pid}")
    ET.SubElement(collab, Q("bpmn", "participant"), id=f"Participant_{pid}", name=m["title"], processRef=f"Process_{pid}")
    proc = ET.SubElement(root, Q("bpmn", "process"), id=f"Process_{pid}", isExecutable="false")
    ls = ET.SubElement(proc, Q("bpmn", "laneSet"), id=f"LaneSet_{pid}")
    for lk, lname, _ in m["lanes"]:
        ln = ET.SubElement(ls, Q("bpmn", "lane"), id=f"Lane_{pid}_{lk}", name=lname)
        for k, n in nodes.items():
            if n["lane"] == lk:
                ET.SubElement(ln, Q("bpmn", "flowNodeRef")).text = nid(k, n)
    inc, out = {k: [] for k in nodes}, {k: [] for k in nodes}
    for s, t, *_ in m["flows"]:
        out[s].append(f"Flow_{s}_{t}"); inc[t].append(f"Flow_{s}_{t}")
    tag = {"start": "startEvent", "end": "endEvent", "task": "task", "gw": "exclusiveGateway",
           "merge": "exclusiveGateway", "timer": "boundaryEvent"}
    for k, n in nodes.items():
        a = dict(id=nid(k, n))
        if n["name"]:
            a["name"] = n["name"]
        if n["kind"] == "timer":
            a.update(attachedToRef=nid(n["on"], nodes[n["on"]]), cancelActivity="true")
        e = ET.SubElement(proc, Q("bpmn", tag[n["kind"]]), **a)
        if n["kind"] == "timer":
            ET.SubElement(e, Q("bpmn", "documentation")).text = TIMER_TEXT + ". Breach escalates to the Finance Controller."
        for fid in inc[k]:
            ET.SubElement(e, Q("bpmn", "incoming")).text = fid
        for fid in out[k]:
            ET.SubElement(e, Q("bpmn", "outgoing")).text = fid
        if n["kind"] == "timer":
            td = ET.SubElement(e, Q("bpmn", "timerEventDefinition"))
            ET.SubElement(td, Q("bpmn", "timeDuration"), {Q("xsi", "type"): "bpmn:tFormalExpression"}).text = TIMER_TEXT
    for s, t, label, *_ in m["flows"]:
        a = dict(id=f"Flow_{s}_{t}", sourceRef=nid(s, nodes[s]), targetRef=nid(t, nodes[t]))
        if label:
            a["name"] = label
        ET.SubElement(proc, Q("bpmn", "sequenceFlow"), **a)
    dg = ET.SubElement(root, Q("bpmndi", "BPMNDiagram"), id=f"Diagram_{pid}")
    pl = ET.SubElement(dg, Q("bpmndi", "BPMNPlane"), id=f"Plane_{pid}", bpmnElement=f"Collaboration_{pid}")
    sh = ET.SubElement(pl, Q("bpmndi", "BPMNShape"), id=f"Participant_{pid}_di", bpmnElement=f"Participant_{pid}", isHorizontal="true")
    bounds(sh, POOL_X, POOL_Y, m["W"], m["H"])
    for lk, _, _ in m["lanes"]:
        ly, lh = m["lane_y"][lk]
        sh = ET.SubElement(pl, Q("bpmndi", "BPMNShape"), id=f"Lane_{pid}_{lk}_di", bpmnElement=f"Lane_{pid}_{lk}", isHorizontal="true")
        bounds(sh, POOL_X + 30, ly, m["W"] - 30, lh)
    for k, n in nodes.items():
        a = dict(id=nid(k, n) + "_di", bpmnElement=nid(k, n))
        if n.get("exc"):
            a.update({Q("bioc", "fill"): EXC_FILL, Q("bioc", "stroke"): EXC_LINE})
        sh = ET.SubElement(pl, Q("bpmndi", "BPMNShape"), **a)
        bounds(sh, n["cx"] - n["w"] / 2, n["cy"] - n["h"] / 2, n["w"], n["h"])
        lb = label_box(n)
        if lb and n["name"]:
            bounds(ET.SubElement(sh, Q("bpmndi", "BPMNLabel")), *lb)
    for s, t, label, *_ in m["flows"]:
        ed = ET.SubElement(pl, Q("bpmndi", "BPMNEdge"), id=f"Flow_{s}_{t}_di", bpmnElement=f"Flow_{s}_{t}")
        for x, y in m["pts"][(s, t)]:
            ET.SubElement(ed, Q("di", "waypoint"), x=str(round(x)), y=str(round(y)))
        if label:
            bounds(ET.SubElement(ed, Q("bpmndi", "BPMNLabel")), *flow_label(m["pts"][(s, t)], label))
    ET.indent(root, space="  ")
    return ET.ElementTree(root)

# ---------------------------------------------------------------- PNG
INK = "#1f2a37"

def draw_png(m, path, note):
    W, H = m["W"] + 2 * POOL_X, m["H"] + 2 * POOL_Y + 40
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=110)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis("off")
    ax.add_patch(Rectangle((POOL_X, POOL_Y), m["W"], m["H"], fc="white", ec=INK, lw=1.6))
    ax.add_patch(Rectangle((POOL_X, POOL_Y), 30, m["H"], fc="#e3e8ee", ec=INK, lw=1.6))
    ax.text(POOL_X + 15, POOL_Y + m["H"] / 2, m["title"], rotation=90, ha="center", va="center",
            fontsize=FONT + 2.2, weight="bold", color=INK)
    for i, (lk, lname, _) in enumerate(m["lanes"]):
        ly, lh = m["lane_y"][lk]
        ax.add_patch(Rectangle((POOL_X + 30, ly), m["W"] - 30, lh, fc="#f7f9fb" if i % 2 else "white", ec=INK, lw=1.0))
        ax.add_patch(Rectangle((POOL_X + 30, ly), HDR, lh, fc="#eef1f5", ec=INK, lw=1.0))
        ax.text(POOL_X + 30 + HDR / 2, ly + lh / 2, wrap(lname, int(lh / (FONT * 0.8))), rotation=90,
                ha="center", va="center", fontsize=FONT + 0.2, weight="bold", color=INK, linespacing=1.15)
    nodes = m["nodes"]
    for (s, t), pts in m["pts"].items():
        xs, ys = zip(*pts)
        if len(pts) > 2:
            ax.plot(xs[:-1], ys[:-1], color=INK, lw=1.3, solid_capstyle="butt", zorder=2)
        ax.plot(xs[-2:], ys[-2:], color=INK, lw=1.3, solid_capstyle="butt", zorder=2)
        ax.annotate("", xy=pts[-1], xytext=pts[-2], zorder=3,
                    arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.3, shrinkA=0, shrinkB=0, mutation_scale=11))
    for s, t, label, *_ in m["flows"]:
        if label:
            x, y, w, h = flow_label(m["pts"][(s, t)], label)
            ax.text(x, y + h / 2, label, fontsize=FONT + 0.2, weight="bold", color=INK, va="center", ha="left", zorder=6,
                    bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))
    for k, n in nodes.items():
        cx, cy, kind = n["cx"], n["cy"], n["kind"]
        if kind == "task":
            exc, stub = n.get("exc"), n.get("stub")
            ax.add_patch(FancyBboxPatch((cx - TW / 2, cy - TH / 2), TW, TH, boxstyle="round,pad=0,rounding_size=7",
                         fc="#eceff3" if stub else EXC_FILL if exc else "white", ec=EXC_LINE if exc else INK,
                         lw=1.5, ls="--" if stub else "-", zorder=4))
            hosted = any(o.get("on") == k for o in nodes.values())   # leave room for the boundary timer
            ax.text(cx, cy - (8 if hosted else 0), wrap(n["name"], WRAPT), ha="center", va="center", fontsize=FONT, color=INK,
                    zorder=5, linespacing=1.15, style="italic" if stub else "normal")
        elif kind in ("gw", "merge"):
            r = GW / 2
            ax.add_patch(Polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fc="#fff6cf", ec=INK, lw=1.5, zorder=4))
            ax.plot([cx - 8, cx + 8], [cy - 8, cy + 8], color=INK, lw=1.8, zorder=5)
            ax.plot([cx - 8, cx + 8], [cy + 8, cy - 8], color=INK, lw=1.8, zorder=5)
        elif kind == "timer":
            for rr in (EV / 2, EV / 2 - 4):
                ax.add_patch(Circle((cx, cy), rr, fc="white", ec=INK, lw=1.3, zorder=4))
            ax.plot([cx, cx], [cy, cy - 8], color=INK, lw=1.2, zorder=5); ax.plot([cx, cx + 6], [cy, cy], color=INK, lw=1.2, zorder=5)
        else:
            end = kind == "end"
            ax.add_patch(Circle((cx, cy), EV / 2, fc="#e6f4ea" if not end else "#fbe3e1", ec="#1e7a3c" if not end else "#b3261e",
                                lw=4.2 if end else 1.6, zorder=4))
        lb = label_box(n)
        if lb and n["name"]:
            x, y, w, h = lb
            if kind == "timer":
                ax.text(x + w, y + h / 2, n["name"], fontsize=FONT, style="italic", va="center", ha="right", zorder=6)
            else:
                below = (kind != "gw" and kind != "start") or n.get("lab") == "below"
                ax.text(x + w / 2, y if below else y + h, wrap(n["name"], WRAPL), fontsize=FONT, ha="center",
                        va="top" if below else "bottom", color=INK, zorder=6, linespacing=1.1)
    ly = POOL_Y + m["H"] + 24
    ax.add_patch(FancyBboxPatch((POOL_X + 30, ly - 9), 26, 16, boxstyle="round,pad=0,rounding_size=4", fc=EXC_FILL, ec=EXC_LINE, lw=1.4))
    ax.text(POOL_X + 64, ly, "Exception, checklist or escalation step", fontsize=FONT + 0.2, va="center", color=INK)
    if note:
        ax.text(W - POOL_X, ly, note, fontsize=FONT + 0.2, va="center", ha="right", color=INK, style="italic")
    fig.savefig(path, dpi=110, facecolor="white")
    plt.close(fig)

# ---------------------------------------------------------------- verification (reads files back)
def verify(path):
    root = ET.parse(path).getroot()           # also proves the XML parses
    B = lambda t: "{%s}%s" % (NS["bpmn"], t)
    proc = root.find(B("process"))
    types = ("startEvent", "endEvent", "task", "exclusiveGateway", "boundaryEvent")
    nodes = {e.get("id"): e for e in proc if e.tag.split("}")[1] in types}
    flows = proc.findall(B("sequenceFlow"))
    bad = []
    for f in flows:
        if f.get("sourceRef") not in nodes or f.get("targetRef") not in nodes:
            bad.append("dangling flow " + f.get("id"))
    lane_of = {}
    for ln in proc.iter(B("lane")):
        for r in ln.findall(B("flowNodeRef")):
            lane_of.setdefault(r.text, []).append(ln.get("id"))
    bad += [f"{i} in {len(lane_of.get(i, []))} lanes" for i in nodes if len(lane_of.get(i, [])) != 1]
    di = {e.get("bpmnElement") for e in root.iter("{%s}BPMNShape" % NS["bpmndi"])}
    ed = {e.get("bpmnElement"): e for e in root.iter("{%s}BPMNEdge" % NS["bpmndi"])}
    bad += ["no shape " + i for i in nodes if i not in di]
    bad += ["no edge " + f.get("id") for f in flows if f.get("id") not in ed or len(ed[f.get("id")]) < 2]
    adj, radj = {i: [] for i in nodes}, {i: [] for i in nodes}
    for f in flows:
        adj[f.get("sourceRef")].append(f.get("targetRef")); radj[f.get("targetRef")].append(f.get("sourceRef"))
    for i, e in nodes.items():                # a boundary event is entered from its host task
        if e.tag.endswith("boundaryEvent"):
            adj[e.get("attachedToRef")].append(i); radj[i].append(e.get("attachedToRef"))
    def reach(seeds, g):
        seen, st = set(seeds), list(seeds)
        while st:
            for j in g[st.pop()]:
                if j not in seen:
                    seen.add(j); st.append(j)
        return seen
    starts = [i for i, e in nodes.items() if e.tag.endswith("startEvent")]
    ends = [i for i, e in nodes.items() if e.tag.endswith("endEvent")]
    bad += ["unreachable " + i for i in nodes if i not in reach(starts, adj)]
    bad += ["cannot reach end " + i for i in nodes if i not in reach(ends, radj)]
    splits = [i for i, e in nodes.items() if e.tag.endswith("exclusiveGateway") and len(adj[i]) > 1]
    for i in splits:
        bad += ["unlabelled split flow " + f.get("id") for f in flows if f.get("sourceRef") == i and not f.get("name")]
    print(f"{path.name}: nodes={len(nodes)} flows={len(flows)} lanes={len(set(sum(lane_of.values(), [])))} "
          f"starts={len(starts)} ends={len(ends)} splitting_gateways={len(splits)} problems={len(bad)}")
    for b in bad:
        print("  FAIL", b)
    return not bad

if __name__ == "__main__":
    ok = True
    for m, stem in ((ASIS, "as-is"), (TOBE, "to-be")):
        small = approval_model(m)
        set_geo()
        layout(m)
        build_xml(m).write(OUT / f"{stem}.bpmn", encoding="UTF-8", xml_declaration=True)
        draw_png(m, OUT / f"{stem}.png", "")
        ok &= verify(OUT / f"{stem}.bpmn")
        set_geo(rowh=124, cw=106, tw=94, th=84, font=9.6, wrapt=12, wrapl=14)
        layout(small)
        draw_png(small, OUT / f"{stem}-approval.png", "Approval phase only; later steps are in the full map")
    set_geo()
    layout(DUP)
    build_xml(DUP).write(OUT / "duplicate-hold.bpmn", encoding="UTF-8", xml_declaration=True)
    draw_png(DUP, OUT / "duplicate-hold.png", "")
    ok &= verify(OUT / "duplicate-hold.bpmn")
    sys.exit(0 if ok else 1)
