"""Generate order_to_cash.pbip (TMDL semantic model + PBIR report) from power_query.m, measures.dax and theme.json.

Run:  python build_pbip.py          (writes next to this script, then validates)
Needs only the standard library; schema validation also needs `jsonschema` (skipped with a note if missing).
Schemas are downloaded to <temp>/o2c_pbip_schemas on first run.
"""
import hashlib, json, os, re, shutil, sys, tempfile, urllib.request, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "order_to_cash"
SM_DIR, RP_DIR = HERE / f"{NAME}.SemanticModel", HERE / f"{NAME}.Report"
FOLDER_PATH = "C:\\o2c_powerbi\\data\\"  # neutral path, no username
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
S_REPORT = SCHEMA + "item/report/definition/report/3.1.0/schema.json"
S_PAGE = SCHEMA + "item/report/definition/page/2.0.0/schema.json"
S_PAGES = SCHEMA + "item/report/definition/pagesMetadata/1.0.0/schema.json"
S_VERSION = SCHEMA + "item/report/definition/versionMetadata/1.0.0/schema.json"
S_VISUAL = SCHEMA + "item/report/definition/visualContainer/2.5.0/schema.json"
S_PBIR = SCHEMA + "item/report/definitionProperties/2.0.0/schema.json"
S_PBISM = SCHEMA + "item/semanticModel/definitionProperties/1.0.0/schema.json"
S_PBIP = SCHEMA + "pbip/pbipProperties/1.0.0/schema.json"
S_PLATFORM = SCHEMA + "gitIntegration/platformProperties/2.0.0/schema.json"
THEME_FILE = "O2C_Accessible.json"


def gid(*parts):  # deterministic GUID so reruns give identical files
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "o2c/" + "/".join(parts)))


def hid(key):  # 20-char hex object name (PBIR naming convention)
    return hashlib.md5(key.encode()).hexdigest()[:20]


def lead_tabs(line):  # leading groups of 4 spaces -> tabs
    n = len(line) - len(line.lstrip(" "))
    return "\t" * (n // 4) + line.lstrip(" ")


def tq(n):  # TMDL name quoting
    return n if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", n) else "'" + n.replace("'", "''") + "'"


# ---------------------------------------------------------------- parse sources
def parse_m():
    """-> {query_name: [M lines]} from the '// ===== name =====' banners."""
    out, cur = {}, None
    for line in (HERE / "power_query.m").read_text(encoding="utf-8").splitlines():
        m = re.match(r"// ===== (\w+) =====", line)
        if m:
            cur = out.setdefault(m.group(1), [])
        elif cur is not None and not line.lstrip().startswith("//"):
            cur.append(line.rstrip())
    return {k: [l for l in "\n".join(v).strip("\n").split("\n")] for k, v in out.items()}


M_TYPES = {"type text": "string", "Int64.Type": "int64", "type number": "double",
           "type date": "date", "type datetime": "datetime"}


def m_columns(lines):
    txt = "\n".join(lines)
    cols = [(n, M_TYPES[t]) for n, t in re.findall(r'\{"(\w+)",\s*(type \w+|Int64\.Type)\}', txt)]
    for n, t in re.findall(r'Table\.AddColumn\([^"]*"(\w+)".*,\s*(Int64\.Type|type \w+)\)', txt):
        cols.append((n, M_TYPES[t]))
    return cols


def parse_dax():
    """-> list of dicts {home, name, lines} for every item in measures.dax."""
    items, home, block = [], None, []

    def flush():
        nonlocal block
        if block:
            first = block[0]
            name, _, rest = first.partition("=")
            lines = ([rest.strip()] if rest.strip() else []) + block[1:]
            items.append({"home": home, "name": name.strip(), "lines": lines})
        block = []

    for line in (HERE / "measures.dax").read_text(encoding="utf-8").splitlines():
        if line.startswith("//"):
            flush()
            m = re.match(r"// \[([^\]]+)\]", line)
            if m:
                home = m.group(1)
        elif not line.strip():
            flush()
        else:
            block.append(line.rstrip())
    flush()
    return items


TEXT_MEASURES = {"Bottleneck Stage", "Bottleneck Label", "Stage Flag", "H1 Result", "H3 Result",
                 "Verdict Text", "H1 Result Color", "H3 Result Color", "Verdict Headline", "Verdict Speed Line",
                 "Verdict Safety Line", "Verdict Stage Line", "Stage Color", "Real Intro Line", "Real Note"}


def measure_format(n):
    if n in TEXT_MEASURES:
        return None
    if n == "Real Percent":
        return "0.0%"
    if n == "Open Balance":
        return "\\$#,##0.00"
    if n in ("Orders Received", "Paid Orders in KPI Population", "Open Invoices", "Real Invoices"):
        return "#,0"
    if n.startswith(("KPI-03", "KPI-04", "KPI-05", "KPI-06", "KPI-07", "H3 Missed", "H3 Threshold",
                     "Auto-approved Share TO-BE")):
        return "0.0%"
    if n.startswith(("KPI-01", "Mean ", "H1 Days Saved", "H1 Threshold")):
        return "0.00"
    raise SystemExit(f"no format rule for measure {n!r}")


# ---------------------------------------------------------------- TMDL
def expr_lines(kind, name, lines, indent=1):
    head = "\t" * indent + f"{kind} {tq(name)}"
    if len(lines) == 1:
        return [head + " = " + lines[0]]
    return [head + " ="] + ["\t" * (indent + 2) + lead_tabs(l) if l else "" for l in lines]


def col_block(name, dtype, extra=(), calc=None, sort_by=None):
    out = []
    if calc:
        out += expr_lines("column", name, calc)
    else:
        out.append(f"\tcolumn {tq(name)}")
    tm = {"string": "string", "int64": "int64", "double": "double", "date": "dateTime", "datetime": "dateTime"}
    out.append(f"\t\tdataType: {tm[dtype]}")
    out += [f"\t\t{e}" for e in extra]
    if dtype == "date":
        out.append("\t\tformatString: Long Date")
    if dtype == "datetime":
        out.append("\t\tformatString: General Date")
    out.append(f"\t\tlineageTag: {gid('col', name, str(calc is not None))}")
    out.append("\t\tsummarizeBy: none")
    if not calc:
        out.append(f"\t\tsourceColumn: {name}")
    if sort_by:
        out.append(f"\t\tsortByColumn: {tq(sort_by)}")
    if dtype in ("date", "datetime"):
        out.append(f"\t\tannotation UnderlyingDateTimeDataType = {'Date' if dtype == 'date' else 'DateTime'}")
    return out


SORT_BY = {("dim_date", "YearMonth"): "YearMonthSort", ("fact_invoice", "AgingBucket"): "AgingOrder",
           ("scenario_results", "scenario"): "ScenarioOrder", ("scenario_results", "ScenarioLabel"): "ScenarioOrder",
           ("Stage", "Stage"): "StageOrder", ("real_compare", "step"): "step_order",
           ("real_facts", "label"): "label_order"}
# plain-English scenario labels (extra calculated column, not in measures.dax)
EXTRA_COLS = {
    "scenario_results": [("ScenarioLabel", "string", [
        'SWITCH ( scenario_results[scenario], "low", "Cautious", "medium", "Expected (the test)", "high", "Optimistic" )'],
        "ScenarioOrder")],
    # the source CSV writes blank segments as "Unknown"
    "dim_customer": [("SegmentLabel", "string", [
        'IF ( dim_customer[segment] = "Unknown", "Not recorded", dim_customer[segment] )'], None)]}


def build_model():
    m, dax = parse_m(), parse_dax()
    order = ["dim_customer", "dim_date", "fact_order", "fact_invoice", "fact_payment", "scenario_results",
             "real_compare", "real_facts"]
    assert set(order) | {"FolderPath"} == set(m), set(m)
    files, model = {}, {}  # model: table -> {"columns": set, "measures": set}

    # tables from M
    tables = {}
    for t in order:
        tables[t] = {"cols": [], "calc": [], "measures": [], "m": m[t]}
        for n, ty in m_columns(m[t]):
            tables[t]["cols"].append((n, ty))
    # calculated table + columns + measures from DAX
    stage = None
    for it in dax:
        h = it["home"]
        if h == "calculated table":
            stage = it
        elif h in tables and it["name"] in ("YearMonth", "YearMonthSort", "SlaBreach", "AgingBucket", "AgingOrder"):
            tables[h]["calc"].append(it)
        elif h in tables:
            tables[h]["measures"].append(it)
        else:
            raise SystemExit(f"unplaced DAX item {it['name']} home={h}")
    assert stage and stage["name"] == "Stage"
    calc_ty = {"YearMonth": "string", "YearMonthSort": "int64", "SlaBreach": "int64",
               "AgingBucket": "string", "AgingOrder": "int64"}

    ref = []
    for t in order + ["Stage"]:
        ref.append(f"ref table {t}")
        L = []
        if t == "Stage":
            L += [f"table Stage", f"\tlineageTag: {gid('table', t)}", ""]
            for n, ty in (("Stage", "string"), ("StageOrder", "int64"), ("Controllable", "int64")):
                L += col_block(n, ty, sort_by=SORT_BY.get((t, n))) + [""]
            L += ["\tpartition Stage = calculated", "\t\tmode: import"]
            L += ["\t\tsource ="] + ["\t\t\t" + lead_tabs(l) if l else "" for l in stage["lines"]]
            model[t] = {"columns": {"Stage", "StageOrder", "Controllable"}, "measures": set()}
        else:
            d = tables[t]
            L += [f"table {t}", f"\tlineageTag: {gid('table', t)}"]
            if t == "dim_date":
                L.append("\tdataCategory: Time")
            L.append("")
            cols = {n for n, _ in d["cols"]}
            for n, ty in d["cols"]:
                extra = ["isKey"] if (t, n) == ("dim_date", "date_key") else []
                L += col_block(n, ty, extra, sort_by=SORT_BY.get((t, n))) + [""]
            for it in d["calc"]:
                cols.add(it["name"])
                L += col_block(it["name"], calc_ty[it["name"]], calc=it["lines"], sort_by=SORT_BY.get((t, it["name"]))) + [""]
            for en, ety, eexpr, esort in EXTRA_COLS.get(t, []):
                cols.add(en)
                L += col_block(en, ety, calc=eexpr, sort_by=esort) + [""]
            for it in d["measures"]:
                fs = measure_format(it["name"])
                L += expr_lines("measure", it["name"], it["lines"])
                if fs:
                    L.append(f"\t\tformatString: {fs}")
                L += [f"\t\tlineageTag: {gid('measure', it['name'])}", ""]
            L += [f"\tpartition {t} = m", "\t\tmode: import", "\t\tsource ="]
            L += ["\t\t\t" + lead_tabs(l) if l else "" for l in d["m"]]
            model[t] = {"columns": cols, "measures": {it["name"] for it in d["measures"]}}
        L += ["", "\tannotation PBI_ResultType = Table"]
        files[f"definition/tables/{t}.tmdl"] = "\n".join(L) + "\n"

    # FolderPath parameter: first non-blank line of its block, with the neutral path
    fp = next(l for l in m["FolderPath"] if l.strip())
    assert "C:\\path\\to\\powerbi\\data\\" in fp
    fp = fp.replace("C:\\path\\to\\powerbi\\data\\", FOLDER_PATH)
    files["definition/expressions.tmdl"] = (
        f"expression FolderPath = {fp}\n\tlineageTag: {gid('expr', 'FolderPath')}\n\tannotation PBI_ResultType = Text\n")

    rels = [("fact_order", "customer_id", "dim_customer", "customer_id"),
            ("fact_order", "order_date", "dim_date", "date_key"),
            ("fact_invoice", "order_id", "fact_order", "order_id"),
            ("fact_payment", "invoice_id", "fact_invoice", "invoice_id")]
    files["definition/relationships.tmdl"] = "\n".join(
        f"relationship {gid('rel', a, b)}\n\tfromColumn: {a}.{b}\n\ttoColumn: {c}.{d}\n" for a, b, c, d in rels)

    qorder = json.dumps(["FolderPath"] + order)
    files["definition/model.tmdl"] = (
        "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tdiscourageImplicitMeasures\n"
        "\tsourceQueryCulture: en-US\n\n" + "\n".join(ref) + "\n\n"
        f"annotation PBI_QueryOrder = {qorder}\n\nannotation __PBI_TimeIntelligenceEnabled = 0\n")
    files["definition/database.tmdl"] = "database\n\tcompatibilityLevel: 1600\n"
    files["definition.pbism"] = jdump({"$schema": S_PBISM, "version": "4.0", "settings": {}})
    files[".platform"] = jdump({"$schema": S_PLATFORM, "metadata": {"type": "SemanticModel", "displayName": NAME},
                                "config": {"version": "2.0", "logicalId": gid("platform", "sm")}})
    return files, model


def jdump(o):
    return json.dumps(o, indent=2, ensure_ascii=False) + "\n"


# ---------------------------------------------------------------- report
def lit(v): return {"expr": {"Literal": {"Value": v}}}
def S(s): return lit("'" + s.replace("'", "''") + "'")
def N(x): return lit(f"{x}D")
def I(x): return lit(f"{x}L")
def B(b): return lit("true" if b else "false")
def C(h): return {"solid": {"color": S(h)}}
def O(**p): return [{"properties": p}]


class Report:
    def __init__(self, model):
        self.model, self.pages = model, []
        self.measure_home = {m: t for t, d in model.items() for m in d["measures"]}

    def field(self, ent, prop):
        kind = "Measure" if prop in self.model[ent]["measures"] else "Column"
        assert kind == "Measure" or prop in self.model[ent]["columns"], (ent, prop)
        return {kind: {"Expression": {"SourceRef": {"Entity": ent}}, "Property": prop}}

    def proj(self, ent, prop, display=None):
        d = {"field": self.field(ent, prop), "queryRef": f"{ent}.{prop}", "nativeQueryRef": prop}
        if display:
            d["displayName"] = display
        return d

    def m(self, prop):  # projection for a measure, found by name
        return self.proj(self.measure_home[prop], prop)

    def page(self, title):
        p = {"id": hid("page" + title), "title": title, "visuals": []}
        self.pages.append(p)
        return p

    def add(self, page, key, x, y, w, h, visual):
        z = 1000 * (len(page["visuals"]) + 1)
        page["visuals"].append({"$schema": S_VISUAL, "name": hid(page["id"] + key),
                                "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
                                "visual": visual})

    @staticmethod
    def vco(title=None, size=12, **extra):
        o = {}
        if title:
            o["title"] = O(show=B(True), text=S(title), fontSize=N(size), bold=B(True), titleWrap=B(True),
                           fontColor=C("#1F2933"), alignment=S("left"))
        o.update(extra)
        return o

    def text(self, page, key, x, y, w, h, text, pt, bold=False):
        style = {"fontSize": f"{pt}pt", "fontFamily": "Segoe UI Semibold" if bold else "Segoe UI"}
        if bold:
            style["fontWeight"] = "bold"
        self.add(page, key, x, y, w, h, {
            "visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": text, "textStyle": style}]}]}}]},
            "visualContainerObjects": {"background": O(show=B(False)), "border": O(show=B(False))},
            "drillFilterOtherVisuals": True})

    def slicer(self, page, key, x, w, ent, prop, title):
        self.add(page, key, x, 78, w, 70, {
            "visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [self.proj(ent, prop)]}}},
            "objects": {"data": O(mode=S("Dropdown")), "header": O(show=B(False)), "items": O(fontSize=N(12))},
            "visualContainerObjects": self.vco(title, 12),
            "drillFilterOtherVisuals": True})

    def card(self, page, key, x, y, w, h, measure, title, size=26, title_size=11, wrap=False, title_on=True,
             bold=False, tint=False):
        vco = self.vco(title if title_on else None, title_size)
        if not title_on:
            vco["title"] = O(show=B(False))
        if tint:
            vco["background"] = O(show=B(True), color=C("#EAF2FB"), transparency=N(0))
            vco["border"] = O(show=B(True), color=C("#0B5CAD"), width=N(2), radius=N(4))
        obj = {"labels": O(fontSize=N(size), color=C("#1F2933"), labelDisplayUnits=N(0), bold=B(bold)),
               "categoryLabels": O(show=B(False))}
        if wrap:
            obj["wordWrap"] = O(show=B(True))
        self.add(page, key, x, y, w, h, {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [self.m(measure)]}}},
            "objects": obj, "visualContainerObjects": vco, "drillFilterOtherVisuals": True})

    def chart(self, page, key, vtype, x, y, w, h, cat, ys, title, alt, sort_field, extra_objects,
              tooltip=None, filters=None, ydisp=None):
        qs = {"Category": {"projections": [self.proj(*cat)]},
              "Y": {"projections": [self.m(y) | ({"displayName": d} if d else {}) for y, d in zip(ys, ydisp or [None] * len(ys))]}}
        if tooltip:
            qs["Tooltips"] = {"projections": [self.proj(*t) for t in tooltip]}
        objs = {"labels": O(show=B(True), labelPrecision=I(2), fontSize=N(12)),
                "categoryAxis": O(showAxisTitle=B(False), fontSize=N(12)),
                "valueAxis": O(showAxisTitle=B(False), fontSize=N(12))}
        objs.update(extra_objects)
        vco = self.vco(title, 13, general=O(altText=S(alt)))
        v = {"visualType": vtype,
             "query": {"queryState": qs, "sortDefinition": {"sort": [{"field": self.field(*sort_field), "direction": "Ascending"}]}},
             "objects": objs, "visualContainerObjects": vco, "drillFilterOtherVisuals": True}
        self.add(page, key, x, y, w, h, v)
        if filters:
            page["visuals"][-1]["filterConfig"] = {"filters": filters}

    def table(self, page, key, x, y, w, h, cols, names, widths, title, size, conditional=(), right=()):
        projs = [self.proj(*c, display=n) for c, n in zip(cols, names)]
        vals = O(fontSize=N(size))
        for ent, prop, color_measure in conditional:
            vals.append({"properties": {"fontColor": {"solid": {"color": {"expr": {"Measure": {
                "Expression": {"SourceRef": {"Entity": ent}}, "Property": color_measure}}}}}},
                "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{ent}.{prop}"}})
        colw = [{"properties": {"value": N(wd)}, "selector": {"metadata": p["queryRef"]}} for p, wd in zip(projs, widths)]
        self.add(page, key, x, y, w, h, {
            "visualType": "tableEx",
            "query": {"queryState": {"Values": {"projections": projs}}},
            "objects": {"total": O(totals=B(False)), "values": vals, "columnWidth": colw,
                        "columnHeaders": O(fontSize=N(size), bold=B(True)) + [
                            {"properties": {"alignment": S("Right")}, "selector": {"metadata": projs[i]["queryRef"]}}
                            for i in right],
                        "grid": O(textSize=N(size), rowPadding=N(0))},
            "visualContainerObjects": self.vco(title, 13), "drillFilterOtherVisuals": True})


def ref_line(value, label):
    return O(show=B(True), value=N(value), displayName=S(label), lineColor=C("#B42318"), style=S("dashed"),
             dataLabelShow=B(True), dataLabelText=S("Name"), dataLabelColor=C("#B42318"),
             dataLabelHorizontalPosition=S("Right"), dataLabelVerticalPosition=S("Above"))[0] | {"selector": {"id": "1"}}


FOOTER = "Synthetic data; the verdict follows from our assumptions; it is not evidence about a real company."
BLUE, ORANGE, GREY = "#0B5CAD", "#D55E00", "#7F7F7F"


def stage_colors():  # bar colour from the measure Stage Color: blue, late payment orange, contractual terms grey
    return [{"properties": {"fill": {"solid": {"color": {"expr": {"Measure": {
        "Expression": {"SourceRef": {"Entity": "fact_order"}}, "Property": "Stage Color"}}}}}}}]


def build_report(model):
    r = Report(model)
    # ---- page 1 (outer margin 20 px: x 20..1260, y 20..700)
    p1 = r.page("Where does the time go?")
    r.text(p1, "title", 20, 20, 1240, 50, "Where does the time go? One simulated year, from order to cash", 20, True)
    r.slicer(p1, "s_seg", 20, 400, "dim_customer", "SegmentLabel", "Segment")
    r.slicer(p1, "s_reg", 440, 400, "dim_customer", "region", "Region")
    r.slicer(p1, "s_mon", 860, 400, "dim_date", "YearMonth", "Order month")
    for i, (meas, title) in enumerate([
            ("KPI-01 Mean O2C Days", "Mean order-to-cash days"), ("KPI-05 SLA Breach Rate", "Orders decided after 1 day"),
            ("KPI-06 Invoice Error Rate", "Invoice error rate"), ("KPI-07 On-time Payment Share", "Paid on time"),
            ("KPI-03x Rule-eligible Share", "Orders the rule would auto-approve"),
            ("KPI-04x Later-exception Rate (rule-eligible)", "Later exceptions among those")]):
        r.card(p1, f"k{i}", 20 + 208 * i, 156, 200, 90, meas, title)
    r.chart(p1, "stage", "clusteredBarChart", 20, 254, 620, 210, ("Stage", "Stage"), ["Mean Days per Stage"],
            "Mean days per stage (late payment is negative when paid early)",
            "Bar chart of mean days per order-to-cash stage", ("Stage", "StageOrder"),
            {"dataPoint": stage_colors(),
             "categoryAxis": O(showAxisTitle=B(False), fontSize=N(12), maxMarginFactor=N(45))},
            tooltip=[("fact_order", "Stage Flag"), ("Stage", "StageOrder", "Process step")])
    r.card(p1, "bottleneck", 660, 254, 600, 64, "Bottleneck Label", None, size=14, title_on=False, wrap=True)
    not_blank = {"name": hid("f_aging"), "field": r.field("fact_invoice", "AgingBucket"), "type": "Advanced",
                 "howCreated": "User",
                 "filter": {"Version": 2, "From": [{"Name": "f", "Entity": "fact_invoice", "Type": 0}],
                            "Where": [{"Condition": {"Not": {"Expression": {"Comparison": {
                                "ComparisonKind": 0,
                                "Left": {"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": "AgingBucket"}},
                                "Right": {"Literal": {"Value": "null"}}}}}}}]}}
    thousands = dict(labelDisplayUnits=N(1000), labelPrecision=I(0))
    r.chart(p1, "aging", "clusteredColumnChart", 660, 326, 600, 170, ("fact_invoice", "AgingBucket"), ["Open Balance"],
            "Open balance by days past due, at 2026-11-30", "Column chart of open balance by days past due",
            ("fact_invoice", "AgingBucket"),
            {"labels": O(show=B(True), fontSize=N(12), **thousands),
             "valueAxis": O(showAxisTitle=B(False), fontSize=N(12), **thousands)}, filters=[not_blank])
    r.table(p1, "seg", 20, 472, 620, 184, [
        ("dim_customer", "SegmentLabel"), ("fact_order", "Mean Approval Days"), ("fact_order", "Mean Fulfilment Days"),
        ("fact_order", "Mean Invoicing Days"), ("fact_order", "Mean Terms Days"),
        ("fact_order", "Mean Late Payment Days"), ("fact_order", "KPI-01 Mean O2C Days")],
        ["Segment", "Approval", "Fulfilment", "Invoicing", "Terms", "Late", "Total"],
        [122, 76, 80, 76, 66, 86, 76], "Mean days by customer segment", 10)
    r.card(p1, "bal", 660, 504, 292, 70, "Open Balance", "Open balance", size=24)
    r.card(p1, "inv", 968, 504, 292, 70, "Open Invoices", "Open invoices", size=24)
    r.text(p1, "note", 660, 582, 600, 74,
           "Numbers on this page come from one simulated year: 2,500 orders, as of 2026-11-30. "
           "Page 2 shows the average of 30 simulated years.", 11)
    r.text(p1, "footer", 20, 664, 1240, 36, FOOTER, 10)

    # ---- page 2
    p2 = r.page("Is the approval rule worth it?")
    r.text(p2, "title", 20, 20, 1240, 50,
           "Is the approval rule worth it? Three scenarios against the 2.0 days needed", 20, True)
    r.card(p2, "headline", 20, 78, 1240, 60, "Verdict Headline", None, size=20, bold=True, tint=True, title_on=False,
           wrap=True)
    for i, (meas, title) in enumerate([("Verdict Speed Line", "Is it fast enough?"), ("Verdict Safety Line", "Is it safe enough?"),
                                       ("Verdict Stage Line", "What the model found")]):
        r.card(p2, f"v{i}", 20 + 416 * i, 146, 408, 100, meas, title, size=13, title_size=12, wrap=True)
    lab = ("scenario_results", "ScenarioLabel")
    pad = dict(innerPadding=N(50))
    r.chart(p2, "h1", "clusteredColumnChart", 20, 254, 620, 190, lab, ["H1 Days Saved (30-seed mean)"],
            "Days saved per order vs the 2.0 needed (average of 30 simulated years)",
            "Column chart of days saved per scenario against the 2.0-day threshold", lab,
            {"legend": O(show=B(False)), "categoryAxis": O(showAxisTitle=B(False), fontSize=N(12), **pad),
             "valueAxis": O(showAxisTitle=B(False), fontSize=N(12), start=N(0), end=N(2.5)),
             "y1AxisReferenceLine": [ref_line(2, "Need 2.0")]}, ydisp=["Days saved"])
    r.chart(p2, "h3", "clusteredColumnChart", 660, 254, 600, 190, lab, ["H3 Missed-exception Rate (30-seed mean)"],
            "Approved orders that later had a problem (average of 30 simulated years)",
            "Column chart of missed-exception rate per scenario against the 1% limit", lab,
            {"legend": O(show=B(False)), "labels": O(show=B(True), labelPrecision=I(1), fontSize=N(12)),
             "categoryAxis": O(showAxisTitle=B(False), fontSize=N(12), **pad),
             "valueAxis": O(showAxisTitle=B(False), fontSize=N(12), start=N(0), end=N(0.04)),
             "y1AxisReferenceLine": [ref_line(0.01, "Limit 1%")]}, ydisp=["Later problems"])
    r.table(p2, "sum", 20, 452, 1240, 150, [
        lab, ("scenario_results", "H1 Days Saved (30-seed mean)"), ("scenario_results", "H1 Result"),
        ("scenario_results", "H3 Missed-exception Rate (30-seed mean)"), ("scenario_results", "H3 Result"),
        ("scenario_results", "Auto-approved Share TO-BE (30-seed mean)")],
        ["Scenario", "Days saved", "Speed result", "Later problems", "Safety result", "Auto-approved"],
        [220, 200, 130, 250, 130, 270], "Scenario summary (average of 30 simulated years)", 12, right=(1, 3, 5),
        conditional=[("scenario_results", "H1 Result", "H1 Result Color"),
                     ("scenario_results", "H3 Result", "H3 Result Color")])
    r.text(p2, "note", 20, 610, 1240, 52,
           "Each result is the average of 30 simulated years. Only the Expected scenario is the test (speed and safety); "
           "Cautious and Optimistic are for context. The scenario settings were fixed before the new process was "
           "simulated; results for the current process had already been seen.", 11)
    r.text(p2, "footer", 20, 664, 1240, 36, FOOTER, 10)

    # ---- page 3: real City of Los Angeles records
    p3 = r.page("What do real records show?")
    r.text(p3, "title", 20, 20, 1240, 50, "What do real records show?", 20, True)
    r.card(p3, "intro", 20, 78, 1240, 50, "Real Intro Line", None, size=14, title_on=False, wrap=True)
    r.table(p3, "cmp", 20, 140, 620, 160, [("real_compare", "step"), ("real_compare", "my_model"),
                                           ("real_compare", "los_angeles")],
            ["Average days", "My model", "Los Angeles"], [300, 150, 150],
            "Average days: my model against real Los Angeles invoices", 12, right=(1, 2))

    def only(chart):  # visual filter: keep the real_facts rows of one chart group
        return [{"name": hid("f_" + chart), "field": r.field("real_facts", "chart"), "type": "Categorical",
                 "howCreated": "User",
                 "filter": {"Version": 2, "From": [{"Name": "r", "Entity": "real_facts", "Type": 0}],
                            "Where": [{"Condition": {"In": {"Expressions": [{"Column": {
                                "Expression": {"SourceRef": {"Source": "r"}}, "Property": "chart"}}],
                                "Values": [[{"Literal": {"Value": "'" + chart + "'"}}]]}}}]}}]
    fact = ("real_facts", "label")
    order = [("real_facts", "label_order", "Order")]
    pct = {"legend": O(show=B(False)), "labels": O(show=B(True), labelPrecision=I(1), fontSize=N(12)),
           "categoryAxis": O(showAxisTitle=B(False), fontSize=N(12), innerPadding=N(50)),
           "valueAxis": O(showAxisTitle=B(False), fontSize=N(12), start=N(0), end=N(1))}
    r.chart(p3, "size", "clusteredColumnChart", 660, 140, 600, 368, fact, ["Real Percent"],
            "Invoices up to $2,500: share of invoices against share of money",
            "Column chart: invoices up to 2,500 dollars are 64.2 percent of invoices but 7.0 percent of the money",
            ("real_facts", "label_order"), pct, tooltip=order, filters=only("size"), ydisp=["Share"])
    r.chart(p3, "paid", "clusteredBarChart", 20, 308, 620, 200, fact, ["Real Percent"],
            "Real invoices paid on time and paid late", "Bar chart of the share of real invoices paid on time and late",
            ("real_facts", "label_order"), pct, tooltip=order, filters=only("paid"), ydisp=["Share"])
    r.card(p3, "note", 20, 516, 1240, 90, "Real Note", None, size=14, title_on=False, wrap=True)
    r.text(p3, "footer", 20, 664, 1240, 36, "Source: City of Los Angeles open data, fiscal year 2026 (CC BY 4.0)", 10)
    return r


def build_report_files(model):
    r = build_report(model)
    files = {"definition.pbir": jdump({"$schema": S_PBIR, "version": "4.0",
                                       "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}}),
             ".platform": jdump({"$schema": S_PLATFORM, "metadata": {"type": "Report", "displayName": NAME},
                                 "config": {"version": "2.0", "logicalId": gid("platform", "rp")}}),
             "definition/version.json": jdump({"$schema": S_VERSION, "version": "2.0.0"}),
             "definition/pages/pages.json": jdump({"$schema": S_PAGES, "pageOrder": [p["id"] for p in r.pages],
                                                   "activePageName": r.pages[0]["id"]}),
             f"StaticResources/RegisteredResources/{THEME_FILE}": (HERE / "theme.json").read_text(encoding="utf-8")}
    ver = {"visual": "2.5.0", "report": "3.1.0", "page": "2.0.0"}
    theme_name = THEME_FILE  # must equal the file name, or Desktop loses the theme when saving a .pbix
    files["definition/report.json"] = jdump({
        "$schema": S_REPORT,
        "themeCollection": {"customTheme": {"name": theme_name, "reportVersionAtImport": ver, "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": theme_name, "path": THEME_FILE, "type": "CustomTheme"}]}],
        "settings": {"defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True, "useEnhancedTooltips": True}})
    for p in r.pages:
        base = f"definition/pages/{p['id']}"
        files[f"{base}/page.json"] = jdump({"$schema": S_PAGE, "name": p["id"], "displayName": p["title"],
                                            "displayOption": "FitToPage", "height": 720, "width": 1280})
        for v in p["visuals"]:
            files[f"{base}/visuals/{v['name']}/visual.json"] = jdump(v)
    return files, r


def write_tree(root, files):
    if root.exists():
        shutil.rmtree(root)
    for rel, txt in files.items():
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(txt.encode("utf-8"))  # UTF-8, no BOM, LF


# ---------------------------------------------------------------- validation
def fetch_schema(uri, cache):
    f = cache / hashlib.md5(uri.encode()).hexdigest()
    if not f.exists():
        with urllib.request.urlopen(uri, timeout=60) as r:
            f.write_bytes(r.read())
    return json.loads(f.read_text(encoding="utf-8"))


def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def validate(model, dax_names):
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    paths = [p for root in (SM_DIR, RP_DIR) for p in root.rglob("*") if p.is_file()] + [HERE / f"{NAME}.pbip"]
    jsons = {}
    bad = []
    for p in paths:
        if p.suffix in (".json", ".pbir", ".pbism", ".pbip") or p.name == ".platform":
            try:
                jsons[p] = json.loads(p.read_text(encoding="utf-8"))
            except Exception as e:
                bad.append((p.name, e))
    check(not bad, f"all {len(jsons)} JSON files parse {bad or ''}")

    # schemas
    try:
        import jsonschema
        from referencing import Registry, Resource
        from referencing.jsonschema import DRAFT7
        cache = Path(tempfile.gettempdir()) / "o2c_pbip_schemas"
        cache.mkdir(exist_ok=True)
        reg = Registry(retrieve=lambda uri: Resource.from_contents(fetch_schema(uri, cache), default_specification=DRAFT7))
        errs, n = [], 0
        for p, j in jsons.items():
            if "$schema" in j and j["$schema"].startswith(SCHEMA) and "localSettings" not in p.name:
                n += 1
                v = jsonschema.Draft7Validator(fetch_schema(j["$schema"], cache), registry=reg)
                errs += [f"{p.name}: {'/'.join(map(str, e.absolute_path))}: {e.message[:150]}" for e in v.iter_errors(j)]
        check(not errs, f"{n} JSON files validate against their published schema {errs[:5]}")
        theme = jsons.get(RP_DIR / "StaticResources/RegisteredResources" / THEME_FILE)
        check(theme is not None, "theme registered file present")
    except ImportError as e:
        print("SKIP schema validation:", e)

    # TMDL tabs + content
    tm = {p: p.read_text(encoding="utf-8") for p in SM_DIR.rglob("*.tmdl")}
    spaces = [f"{p.name}:{i+1}" for p, t in tm.items() for i, l in enumerate(t.split("\n"))
              if re.match(r"\s* ", l) and l.strip()]
    check(not spaces, f"{len(tm)} TMDL files: indentation is tabs only {spaces[:3]}")
    # model contents re-read from the files (not from the in-memory model)
    tmodel = {}
    for p, t in tm.items():
        if p.parent.name == "tables":
            tb = re.match(r"table (\S+)", t).group(1)
            tmodel[tb] = {"columns": set(), "measures": set()}
            for kind, nm in re.findall(r"^\t(column|measure) ('(?:[^']|'')+'|\S+?)(?: =|$)", t, re.M):
                tmodel[tb]["columns" if kind == "column" else "measures"].add(nm.strip("'").replace("''", "'"))
    missing = [n for n in dax_names if not any(n in d["measures"] | d["columns"] or n == t for t, d in tmodel.items())]
    check(not missing, f"all {len(dax_names)} items of measures.dax present in TMDL {missing}")
    rel = tm[SM_DIR / "definition/relationships.tmdl"]
    check(rel.count("relationship ") == 4 and "crossFilteringBehavior" not in rel, "4 relationships, single direction")
    check("dataCategory: Time" in tm[SM_DIR / "definition/tables/dim_date.tmdl"]
          and "isKey" in tm[SM_DIR / "definition/tables/dim_date.tmdl"], "dim_date marked as date table")
    check("__PBI_TimeIntelligenceEnabled = 0" in tm[SM_DIR / "definition/model.tmdl"], "auto date/time off")
    sorts = re.findall(r"sortByColumn: (\S+)", "".join(tm.values()))
    check(len(sorts) == 7, f"sort-by columns set: {sorted(sorts)}")

    # fields used in visuals exist in TMDL
    used, alias_bad = set(), []
    for p, j in jsons.items():
        if p.name == "visual.json":
            ents = {f["Name"]: f["Entity"] for o in walk(j) for f in (o.get("From") or []) if isinstance(f, dict)}
            for o in walk(j):
                for k in ("Column", "Measure"):
                    if k in o and isinstance(o[k], dict) and "Property" in o[k]:
                        sr = o[k]["Expression"]["SourceRef"]
                        e = sr.get("Entity") or ents.get(sr.get("Source"))
                        used.add((e, k, o[k]["Property"]))
    wrong = [u for u in used if u[2] not in tmodel.get(u[0], {}).get("columns" if u[1] == "Column" else "measures", ())]
    check(used and not wrong, f"{len(used)} distinct fields used in visuals exist in TMDL {wrong}")

    # personal data
    hits = [p.name for p in paths if re.search(r"\b" + re.escape(Path.home().name) + r"\b|C:\\Users|/Users/|Desktop[\\/]|OneDrive",
                                               p.read_text(encoding="utf-8", errors="ignore"), re.I)
            and p.suffix != ".py"]
    check(not hits, f"no username or personal path in any generated file {hits}")

    # geometry
    for pg in sorted((RP_DIR / "definition/pages").glob("*/page.json")):
        pj = jsons[pg]
        rects = [(v.parent.name, *[jsons[v]["position"][k] for k in ("x", "y", "width", "height")])
                 for v in (pg.parent / "visuals").glob("*/visual.json")]
        inside = all(x >= 0 and y >= 0 and x + w <= pj["width"] and y + h <= pj["height"] for _, x, y, w, h in rects)
        ov = [(a[0][:4], b[0][:4]) for i, a in enumerate(rects) for b in rects[i + 1:]
              if a[1] < b[1] + b[3] and b[1] < a[1] + a[3] and a[2] < b[2] + b[4] and b[2] < a[2] + a[4]]
        check(inside and not ov, f"page '{pj['displayName']}': {len(rects)} visuals inside {pj['width']}x{pj['height']}, overlaps {ov}")
    return ok


def main():
    sm_files, model = build_model()
    rp_files, _ = build_report_files(model)
    write_tree(SM_DIR, sm_files)
    write_tree(RP_DIR, rp_files)
    (HERE / f"{NAME}.pbip").write_bytes(jdump({"$schema": S_PBIP, "version": "1.0",
                                               "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                               "settings": {"enableAutoRecovery": True}}).encode())
    (HERE / ".gitignore").write_text("**/.pbi/localSettings.json\n**/.pbi/cache.abf\n", encoding="utf-8")
    print(f"wrote {len(sm_files)} semantic model files, {len(rp_files)} report files")
    names = [it["name"] for it in parse_dax()]
    sys.exit(0 if validate(model, names) else 1)


if __name__ == "__main__":
    main()
