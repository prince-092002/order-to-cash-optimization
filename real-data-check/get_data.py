"""Downloads the City of Los Angeles "Checkbook L.A." extract (dataset pggv-e4fn, CC BY 4.0),
keeps fiscal year 2026 paid goods lines, replaces supplier / invoice / PO identifiers with
anonymous codes, and saves data/la_invoices.csv. Supplier names are never requested.
Run once online: python get_data.py. Everything else runs offline from the saved CSV."""
import json
import random
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
API = "https://controllerdata.lacity.org/resource/pggv-e4fn.json"

# Goods a distributor sells. Generic category names only; the long tail of ~7,500 rarer names
# (mostly vehicle-part SKUs and one-off descriptions) is left out on purpose.
GROUPS = {
    "Plumbing and pipe": ["PLUMBING HARDWARE AND FITTINGS", "MISC PLUMBING HARDWARE AND FITTINGS",
        "PLUMBING, HEATING AND AIR-CONDITIONING", "PIPE", "BRASS PIPE", "PIPE FITTINGS", "VALVES", "BALL VALVES",
        "GATE VALVES", "CHECK VALVES", "CONTROL VALVES", "PLUMBING NIPPLES", "PLUMBING FIXTURES",
        "PLUMBING HANGERS", "HOSES", "GASKETS"],
    "Electrical": ["LIGHTING AND ELECTRICAL  ACCESSORIES AND SUPPLIES", "ELECTRICAL EQUIPMENT AND COMPONENTS AND SUPPLIES",
        "ELECTRICAL HARDWARE AND SUPPLIES", "ELECTRICAL CONDUIT", "MISC CONDUITS AND RACEWAYS", "BUILDING CABLE",
        "ELECTRICAL CABLE", "CABLE, POWER", "WIRE CONNECTORS", "WIRE,CONNECTOR", "OUTLET BOXES", "ELECTRICAL BOXES",
        "ELECTRICAL RECEPTACLES", "ELECTRICAL HANGERS", "ELECTRICAL BUSHINGS", "LIQUID TIGHT CONNECTORS",
        "ELECTRICAL COMPONENT", "ELECTRICAL TAPE", "WALLPLATES", "TIME DELAY FUSES", "LIGHTING, FIXTURES & ACCESSORIES"],
    "Heating and cooling": ["HEATING, VENTILATION AND AIR CIRCULATION", "AIR EXHAUSTERS", "HEATERS"],
    "Hardware": ["HARDWARE", "MISCELLANEOUS HARDWARE", "MISCELLANEOUS FASTENERS", "FASTENING SUPPLIES", "SCREWS",
        "MISC SCREWS", "MACHINE SCREWS", "CAP SCREWS", "BOLTS", "NUTS", "HEXAGONAL NUTS", "WASHERS", "MISC WASHERS",
        "LOCKS AND SECURITY HARDWARE", "PADLOCKS", "WEDGE ANCHORS"],
    "Tools": ["TOOLS AND GENERAL MACHINERY", "HAND TOOLS", "POWER SAWS", "MISC POWER TOOLS", "POWER DRILLS", "DRILL BITS",
        "SAW BLADES", "SOCKET SETS", "SOCKETS", "IMPACT WRENCHES", "SCREWDRIVERS", "SCREWDRIVER BITS", "HOLE SAWS",
        "POWER GRINDERS", "POWER TRIMMERS", "DEMOLITION HAMMERS", "UTILITY KNIVES", "LEVELS", "GRINDING WHEELS",
        "ABRASIVE DISCS"],
}
GROUP_OF = {n: g for g, names in GROUPS.items() for n in names}
BASE = ("fiscal_year='2026' AND po_date IS NOT NULL AND inv_date IS NOT NULL AND invoice_due_date IS NOT NULL "
        "AND item_code_name in ({names})")
q = lambda s: "'" + s.replace("'", "''") + "'"


def get(params):
    url = API + "?" + urllib.parse.urlencode(params)
    return json.load(urllib.request.urlopen(url, timeout=180))


def pages(select, where, group=None, order=":id", size=50000):
    out, off = [], 0
    while True:
        p = {"$select": select, "$where": where, "$order": order, "$limit": size, "$offset": off}
        if group:
            p["$group"] = group
        r = get(p)
        out += r
        off += size
        if len(r) < size:
            return out


def chunks(xs, n):
    return [xs[i:i + n] for i in range(0, len(xs), n)]


def main():
    names = ",".join(q(n) for n in GROUP_OF)
    base = BASE.format(names=names)
    # counts of in-category rows the filters drop, for the notes
    cat = "fiscal_year='2026' AND item_code_name in (" + names + ")"
    dropped = {}
    for label, extra in [("all_lines_in_categories", ""),
                         ("cancelled_or_negative_lines", " AND (upper(payment_status)='CANCELLED' OR dollar_amount<=0)"),
                         ("paid_lines_without_po_date", " AND po_date IS NULL AND dollar_amount>0 AND upper(payment_status)='PAID'")]:
        dropped[label] = int(get({"$select": "count(*) as n", "$where": cat + extra})[0]["n"])

    fields = ("vendor_id,inv_num,po_num,po_date,inv_date,invoice_due_date,transaction_date,dollar_amount,"
              "payment_method,item_code_name,inv_line,inv_dist_line")
    rows = pages(fields, base + " AND dollar_amount>0 AND upper(payment_status)='PAID'")
    df = pd.DataFrame(rows)
    df["dollar_amount"] = df.dollar_amount.astype(float)
    print("lines downloaded:", len(df))

    # how many invoices each PO has in the whole dataset (all years): separates one-off from long-running orders
    po_n = []
    for ch in chunks(sorted(df.po_num.unique()), 300):
        po_n += get({"$select": "po_num,count(distinct inv_num) as n", "$group": "po_num", "$limit": 5000,
                     "$where": "po_num in (" + ",".join(q(p) for p in ch) + ")"})
    df = df.merge(pd.DataFrame(po_n).astype({"n": int}).rename(columns={"n": "po_invoice_count"}), on="po_num")

    # true invoice total: every line of the invoice in fiscal year 2026, any category, credits included
    tot = []
    for ch in chunks(sorted(df.vendor_id.unique()), 40):
        tot += pages("vendor_id,inv_num,sum(dollar_amount) as t",
                     "fiscal_year='2026' AND vendor_id in (" + ",".join(q(v) for v in ch) + ")",
                     group="vendor_id,inv_num", order="vendor_id,inv_num")
    tot = pd.DataFrame(tot).astype({"t": float}).rename(columns={"t": "inv_total_all"})
    df = df.merge(tot, on=["vendor_id", "inv_num"], how="left")

    # anonymise: random codes (fixed seed); invoice number is only unique within a supplier
    def code(series, prefix):
        u = sorted(series.unique())
        random.Random(2026).shuffle(u)
        return series.map({v: f"{prefix}{i + 1:05d}" for i, v in enumerate(u)})
    df["po_prefix"] = df.po_num.str.extract(r"^([A-Za-z]+)")[0]
    df["inv_id"] = code(df.vendor_id + "|" + df.inv_num, "I")
    df["po_id"] = code(df.po_num, "P")
    df["supplier_id"] = code(df.vendor_id, "S")
    df["category"] = df.item_code_name
    df["category_group"] = df.item_code_name.map(GROUP_OF)
    for src, dst in [("po_date", "po_date"), ("inv_date", "inv_date"), ("invoice_due_date", "due_date"),
                     ("transaction_date", "paid_date")]:
        df[dst] = pd.to_datetime(df[src]).dt.strftime("%Y-%m-%d")
    out = df.rename(columns={"dollar_amount": "amount", "inv_line": "inv_line", "inv_dist_line": "inv_dist_line"})
    out = out[["inv_id", "po_id", "supplier_id", "po_prefix", "category_group", "category", "po_date", "inv_date",
               "due_date", "paid_date", "amount", "inv_total_all", "po_invoice_count", "payment_method",
               "inv_line", "inv_dist_line"]].sort_values(["inv_id", "inv_line", "inv_dist_line"])
    (HERE / "data").mkdir(exist_ok=True)
    out.to_csv(HERE / "data" / "la_invoices.csv", index=False)
    info = {"downloaded_on": date.today().isoformat(), "source": "https://controllerdata.lacity.org/resource/pggv-e4fn",
            "lines_saved": len(out), "dropped_by_filter": dropped, "categories_used": GROUPS}
    (HERE / "data" / "download_info.json").write_text(json.dumps(info, indent=1))
    print(info["downloaded_on"], len(out), dropped, round((HERE / "data" / "la_invoices.csv").stat().st_size / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
