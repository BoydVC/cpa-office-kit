"""Chart of accounts: the standard starter chart or an office's own, mapped to roles the rules understand."""
import csv
import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STANDARD = os.path.join(HERE, "config", "chart_standard.json")


class Chart:
    def __init__(self, accounts, name="chart"):
        self.name = name
        self.accounts = [dict(a) for a in accounts]
        self.by_code = {a["code"]: a for a in self.accounts}
        self.by_role = {}
        for a in self.accounts:
            if a.get("role"):
                self.by_role.setdefault(a["role"], a["code"])

    def code_for(self, role):
        return self.by_role.get(role) or self.by_role.get("ask")

    def role(self, code):
        return (self.by_code.get(code) or {}).get("role")

    def name_of(self, code):
        a = self.by_code.get(code)
        return a["name"] if a else "?"

    def label(self, code):
        return f"{code} {self.name_of(code)}" if code else ""

    def kind(self, code):
        return (self.by_code.get(code) or {}).get("type")

    def is_business_expense(self, code):
        return self.kind(code) in ("expense", "cogs") and self.role(code) not in ("ask",)

    def as_list(self):
        return self.accounts


def load(path=None):
    path = path or STANDARD
    if path.lower().endswith(".json"):
        d = json.load(open(path))
        return Chart(d["accounts"], d.get("name", os.path.basename(path)))
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8-sig")))  # code,name,type,role
    accts = [{"code": r.get("code") or r.get("Code") or r.get("Account #"), "name": r.get("name") or r.get("Name"),
              "type": (r.get("type") or r.get("Type") or "expense").lower(), "role": r.get("role") or r.get("Role") or ""}
             for r in rows]
    return Chart([a for a in accts if a["code"]], os.path.basename(path))
