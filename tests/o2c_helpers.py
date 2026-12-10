"""Shared helpers: a tiny raw-data builder that runs the REAL sql/*.sql, and requirements parsing."""
import csv
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_COLS = {
    "customers": "customer_id customer_name segment region terms_days payment_run credit_limit",
    "orders": "order_id customer_id customer_name po_number order_ts order_value credit_limit entry_flag flag_reason sales_rep",
    "approvals": "approval_id order_id queue_entered_ts decision_ts approver decision reason step",
    "shipments": "shipment_id order_id shipped_ts carrier",
    "invoices": "invoice_id order_id invoice_ts due_ts terms_days amount original_amount corrected corrected_ts",
    "payments": "payment_id order_id invoice_id payment_ts amount payment_run",
    "exceptions": "exception_id order_id exception_type known_at_entry recorded_ts resolved_ts",
    "event_log": "case_id activity timestamp resource",
}
APPROVER = "M. Alvarez (Order Desk)"


class World:
    """Build raw_* tables from order specs, then run sql/01..03 (or another sql dir)."""

    def __init__(self):
        self.t = {k: [] for k in RAW_COLS}
        self.custs = set()

    def order(self, oid, ts, value, cust="CUS-001", po=None, credit="25000", flag="N", decision_ts=None,
              decision="approved", approver=APPROVER, reason="Standard review", ship=None, inv=None, due=None,
              paid=None, amount=None, paid_amount=None):
        self.custs.add(cust)
        self.t["orders"].append([oid, cust, "Test Co", po or f"PO-{oid}", ts, str(value), credit, flag,
                                 "credit_review" if flag == "Y" else "", "R. Kim"])
        if decision_ts is not None:
            n = len(self.t["approvals"]) + 1
            self.t["approvals"].append([f"APP-{n}", oid, ts, decision_ts, approver, decision, reason, "initial"])
        if ship:
            self.t["shipments"].append([f"SHP-{oid}", oid, ship, "ParcelCo"])
        if inv:
            amt = str(value if amount is None else amount)
            self.t["invoices"].append([f"INV-{oid}", oid, inv, due, "30", amt, amt, "N", ""])
            if paid:
                self.t["payments"].append([f"PAY-{oid}", oid, f"INV-{oid}", paid,
                                           str(amt if paid_amount is None else paid_amount), "weekly_fri"])
        return self

    def build(self, sql_dir=None):
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE param (name TEXT, scenario TEXT, value TEXT)")
        with open(ROOT / "config" / "parameters.csv", newline="", encoding="utf-8") as f:
            con.executemany("INSERT INTO param VALUES (?,?,?)", [(r["name"], r["scenario"], r["value"]) for r in csv.DictReader(f)])
        self.t["customers"] = [[c, "Test Co", "Plumbing", "IL", "30", "weekly_fri", "25000"] for c in sorted(self.custs)]
        for k, cols in RAW_COLS.items():
            cs = cols.split()
            con.execute(f"CREATE TABLE raw_{k} ({', '.join(c + ' TEXT' for c in cs)})")
            con.executemany(f"INSERT INTO raw_{k} VALUES ({','.join('?' * len(cs))})", self.t[k])
        for f in sorted((Path(sql_dir) if sql_dir else ROOT / "sql").glob("0*.sql")):
            con.executescript(f.read_text(encoding="utf-8"))
        return con


def q(con, sql):
    return con.execute(sql).fetchall()


def parse_requirements():
    """{US-xx: [AC-xx, ...]} parsed from docs/requirements.md section 7; ACs before any US go under None."""
    text = (ROOT / "docs" / "requirements.md").read_text(encoding="utf-8")
    sec = text.split("## 7.")[1].split("## 8.")[0]
    out, cur = {}, None
    for line in sec.splitlines():
        m = re.match(r"\*\*(US-\d+)\s", line)
        if m:
            cur = m.group(1)
            out[cur] = []
            continue
        m = re.match(r"- (AC-\d+):", line)
        if m:
            out.setdefault(cur, []).append(m.group(1))
    return out
