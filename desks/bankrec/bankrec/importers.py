"""Read bank and credit-card activity from CSV, OFX/QFX, QIF, XLSX and text-layer PDF statements.

Every transaction comes out with the amount signed from the client's side: money out of a bank account or a charge on
a card is negative; a deposit, a card payment or a refund is positive. Each file also reports what it says about the
statement (account last four, period, beginning and ending balance) so the desk can tie it out.
"""
import csv
import io
import os
import re
import subprocess
from datetime import date

from bankrec.parse import cents, to_date


class ImportProblem(Exception):
    pass


# One record type for everything a reader did to the file beyond reading it as written (round 11). Readers never
# keep their own damage or note lists: they call report(), and read_any() derives the lists the desk uses from these
# events, so a repair, recovery, guess or skip cannot go unreported. Every event reaches the problems list.
#   damage    a part of the file did not read (holds the account)
#   skipped   a line or sheet that looks like a transaction was left out (holds the account)
#   recovered an amount rebuilt from other evidence (the line goes to review; the file is named)
#   repaired  a value read other than as printed (an overdrawn balance without its minus)
#   guessed   a direction or value the file does not state (signs inferred, 'read as money out')
EVENT_KINDS = {"damage": "hold", "skipped": "hold", "recovered": "notice", "repaired": "notice", "guessed": "notice"}
META_KEYS = {"file", "path", "format", "last4", "acct_hint", "kind_hint", "period", "begin", "end", "info", "events",
             "sign_basis"}


def report(meta, kind, where, what):
    if kind not in EVENT_KINDS:
        raise ValueError(f"unknown event kind {kind!r}")
    meta["events"].append({"kind": kind, "where": where, "what": what})


INCOMPLETE = "statement not fully read"


def incomplete(meta, where, detail):
    """Every reader reports a cut, empty or truncated file through this one function, so a partial
    statement cannot go unreported. The wording is stable so the problems list can key on it."""
    report(meta, "damage", where, f"{INCOMPLETE}: {detail}")


def incomplete_file(name, detail):
    return ImportProblem(f"{name}: {INCOMPLETE}: {detail}; ask for the file again")


def new_meta(path, fmt):
    return {"file": os.path.basename(path), "path": path, "format": fmt, "last4": None, "acct_hint": None,
            "kind_hint": None, "period": None, "begin": None, "end": None, "info": [], "events": []}


def txn(meta, i, d, amount, desc, memo="", checknum="", fitid="", balance=None, typ=""):
    return {"date": d.isoformat() if d else None, "amount": amount, "desc": " ".join(str(desc or "").split()),
            "memo": " ".join(str(memo or "").split()), "checknum": str(checknum or "").strip(),
            "fitid": str(fitid or "").strip(), "balance": balance, "type": str(typ or "").strip(),
            "source": meta["file"], "line": i, "format": meta["format"]}


# ----------------------------------------------------------------------------------------------------------------- table
HEAD = {
    "date": ["transaction date", "trans. date", "trans date", "txn date", "date", "posting date", "posted date",
             "post date", "date posted", "posted", "effective date", "value date"],
    "desc": ["description", "payee", "merchant", "merchant name", "name", "details", "transaction description",
             "transaction", "narrative", "particulars", "description 1", "original description"],
    "memo": ["memo", "description 2", "extended description", "reference", "notes", "additional info"],
    "amount": ["amount usd", "amount in usd", "usd amount", "settled amount", "amount ($)", "amount",
               "transaction amount", "amt", "net amount", "value"],
    "foreign": ["foreign amount", "original amount", "orig. amount", "source amount", "fx amount",
                "foreign currency amount"],
    "debit": ["debit", "debits", "withdrawal", "withdrawals", "withdrawal amount", "charges", "charge", "money out",
              "payments out", "debit amount", "outflow", "spent", "charges/debits", "purchases",
              "purchases and adjustments", "debits/charges"],
    "credit": ["credit", "credits", "deposit", "deposits", "deposit amount", "payments", "money in", "credit amount",
               "inflow", "received", "payments/credits", "payments credits", "payments and credits",
               "credits/payments", "credits payments"],
    "balance": ["balance", "running balance", "running bal.", "ledger balance", "available balance"],
    "checknum": ["check number", "check #", "check no", "check no.", "chk #", "check", "cheque number", "ref #"],
    "type": ["type", "transaction type", "trans type", "dr/cr", "debit/credit", "cr/dr"],
    "account": ["account", "account number", "card no.", "card number", "card", "card member", "account #",
                "acct", "last 4"],
}
_WORD = re.compile(r"[^a-z0-9$#/() .]+")


def _norm_head(h):
    return " ".join(_WORD.sub(" ", str(h or "").lower()).split())


def map_headers(row):
    """Return {field: column index} for a header row, or None if it lacks a date and an amount."""
    heads = [_norm_head(h) for h in row]
    got = {}
    for field, names in HEAD.items():
        for name in names:  # first alias that appears wins
            for j, h in enumerate(heads):
                if j in got.values():
                    continue
                if h == name or (len(name) > 4 and h.startswith(name + " ")):
                    got.setdefault(field, j)
            if field in got:
                break
    if "date" not in got:
        return None
    if "amount" not in got and not ("debit" in got or "credit" in got):
        return None
    if "desc" not in got:
        for j, h in enumerate(heads):  # widest leftover text column is usually the description
            if j not in got.values() and h:
                got["desc"] = j
                break
    return got


CARD_CREDIT_WORDS = re.compile(r"\b(PAYMENT|THANK YOU|AUTOPAY|AUTO PAY|REFUND|RETURN|CREDIT|REVERSAL|CASHBACK|"
                               r"CASH BACK|STATEMENT CREDIT|ADJUSTMENT)\b", re.I)
TYPE_IN = re.compile(r"^(credit|cr|deposit|payment|return|refund|dep|in|incoming|credit memo)$", re.I)
TYPE_OUT = re.compile(r"^(debit|dr|sale|purchase|withdrawal|fee|check|out|outgoing|charge|pos|ach debit)$", re.I)


BLANK = {"", "-", "--", "\u2014", "n/a", "na", "null", "none"}


def rows_to_txns(meta, rows, start, cols, kind):
    out = []
    one_col = "amount" in cols
    has_digit = lambda v: v is not None and any(ch.isdigit() for ch in str(v))
    blank = lambda v: v is None or str(v).strip().lower() in BLANK
    width = len(rows[start - 1]) if start > 0 else 0
    for i, row in enumerate(rows[start:], start=start + 1):
        cell = lambda f: (row[cols[f]] if f in cols and cols[f] < len(row) else None)
        if width and len(row) > width and any(str(c).strip() for c in row[width:] if c is not None) \
                and to_date(cell("date")):
            # more filled cells than the header: an unquoted '1,234.56' split in two would shift every column
            report(meta, "damage", f"row {i}", "has more cells than the header (an amount with an unquoted comma?)")
            continue
        money = [cell(f) for f in (("amount",) if one_col else ("debit", "credit"))]
        d = to_date(cell("date"))
        if d is None:
            # a row with a date-like cell and an amount is a damaged line, not a footer ('Total' rows have no
            # digits in the date column)
            if has_digit(cell("date")) and any(not blank(v) for v in money):
                report(meta, "damage", f"row {i}", f"date '{cell('date')}' does not read")
            continue
        bad = [str(v).strip() for v in money if not blank(v) and cents(v) is None]
        if bad:
            # any amount cell that is not a number and not blank ('#VALUE!', '1,2O4.55') is damage, digits or not
            bal = cents(cell("balance"))
            if bal is not None and kind != "card":
                t = txn(meta, i, d, None, cell("desc"), cell("memo"), cell("checknum"), balance=bal)
                t["recover"] = f"amount '{bad[0]}' did not read"
                out.append(t)
            else:
                report(meta, "damage", f"row {i}", f"amount '{bad[0]}' does not read")
            continue
        if one_col:
            a = cents(cell("amount"))
        else:
            dr, cr = cents(cell("debit")), cents(cell("credit"))
            a = None if dr is None and cr is None else (abs(cr) if cr else 0) - (abs(dr) if dr else 0)
        if a is None:
            # a dated row with wording but no amount at all: a transaction whose amount is missing, unless it is a
            # balance line ('Beginning balance as of ...')
            if str(cell("desc") or "").strip() and not BAL_WORDS.search(str(cell("desc"))):
                report(meta, "skipped", f"row {i}", "has a date and a description but no amount")
            continue
        typ = str(cell("type") or "").strip()
        out.append(txn(meta, i, d, a, cell("desc"), cell("memo"), cell("checknum"), balance=cents(cell("balance")),
                       typ=typ))
        acc = cell("account")
        if acc and not meta["last4"]:
            m = re.search(r"(\d{4})\D*$", str(acc))
            if m:
                meta["last4"] = m.group(1)
    out = _recover_from_balances(out, meta)
    if one_col:
        _fix_single_column_signs(out, kind, meta)
    return out


def _recover_from_balances(out, meta):
    """A line whose amount did not read, in a file with a running balance: its amount is the step in the balance
    from the line before, if that line's own step also agrees with its amount. Recovered lines are marked and never
    post themselves; a line that cannot be recovered is damage."""
    if not any("recover" in t for t in out):
        return out
    seq = sorted(out, key=lambda t: t["line"])
    if seq and seq[0]["date"] > seq[-1]["date"]:
        seq = seq[::-1]  # newest first in the file
    keep = []
    for k, t in enumerate(seq):
        if "recover" not in t:
            keep.append(t)
            continue
        why = t.pop("recover")
        prev = seq[k - 1] if k > 0 else None
        nxt = seq[k + 1] if k + 1 < len(seq) else None
        ok_prev = prev is not None and prev["balance"] is not None and "recover" not in prev and prev["amount"] is not None
        ok_next = nxt is None or (nxt["balance"] is not None and nxt.get("amount") is not None
                                  and nxt["balance"] - t["balance"] == nxt["amount"])
        if ok_prev and ok_next and t["balance"] != prev["balance"]:
            t["amount"] = t["balance"] - prev["balance"]
            t["recovered"] = f"{why}; taken from the running balance ({t['amount'] / 100:,.2f})"
            report(meta, "recovered", f"line {t['line']}", f"{why}; recovered from the running balance")
            keep.append(t)
        else:
            report(meta, "damage", f"line {t['line']}", why)
    return sorted(keep, key=lambda t: t["line"])


def _fix_single_column_signs(out, kind, meta):
    if not out:
        return
    typed = [t for t in out if t["type"]]
    if typed and all(t["amount"] >= 0 for t in out):  # unsigned amounts with a Type column
        for t in out:
            if TYPE_OUT.match(t["type"]):
                t["amount"] = -t["amount"]
        meta["info"].append("signs taken from the Type column")
        return
    if kind != "card":
        return
    meta["sign_basis"] = "inferred"  # one unsigned-or-signed amount column on a card: direction is a guess
    report(meta, "guessed", "all lines", "the card file does not say which sign is a charge; signs read from the mix of lines")
    cr = [t for t in out if CARD_CREDIT_WORDS.search(t["desc"])]
    other = [t for t in out if not CARD_CREDIT_WORDS.search(t["desc"])]
    pos_other = sum(t["amount"] > 0 for t in other)
    neg_cr = sum(t["amount"] < 0 for t in cr)
    flip = False
    pos_all = sum(t["amount"] > 0 for t in out)
    if len(out) >= 8 and pos_all >= 0.75 * len(out):
        flip = True  # charges far outnumber payments and credits on a card; the bank's own wording can't outvote that
    elif len(out) >= 8 and pos_all <= 0.25 * len(out):
        flip = False
    elif cr and other:
        flip = neg_cr > len(cr) / 2 and pos_other > len(other) / 2
    elif other:
        flip = pos_other > 0.7 * len(other)
    if flip:
        for t in out:
            t["amount"] = -t["amount"]
        report(meta, "guessed", "all lines", "charges appear to be listed as positive; every sign was flipped")


def find_header(rows, limit=25):
    for i, row in enumerate(rows[:limit]):
        cols = map_headers(row)
        if cols:
            return i, cols
    return None, None


def _scan_title_rows(meta, rows, upto):
    text = " ".join(" ".join(str(c) for c in r if c is not None) for r in rows[:max(upto, 0)])
    _statement_facts(meta, text)


def read_csv(path, kind=None):
    meta = new_meta(path, "csv")
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    h, cols = find_header(rows)
    for delim in ("\t", ",", ";", "|"):  # a label/value preamble can fool the sniffer: try each delimiter for a header
        if h is not None:
            break
        rows = list(csv.reader(io.StringIO(text), delimiter=delim))
        h, cols = find_header(rows)
    if h is None:
        rows, cols = _headerless(text)
        if cols is None:
            raise ImportProblem(f"{meta['file']}: no header row with a date and an amount in the first 25 rows")
        report(meta, "guessed", "columns", "the file has no header row; date, amount and description columns read "
               "from their contents")
        rows = [[""] * len(rows[0])] + rows  # a blank stand-in header: rows_to_txns reads from row h + 1
        h = 0
    _scan_title_rows(meta, rows, h)
    _hint_from_name(meta)
    body = [r for r in rows[h + 1:] if any(str(c).strip() for c in r)]
    if text.strip() and body:
        last = body[-1]
        dec = lambda v: (len(v.split(".")[-1].rstrip(")- CRDcrd")) if re.fullmatch(r"\(?-?\$?[\d,]*\.\d*\)?-?( ?(CR|DR))?", v)
                         else 0 if re.fullmatch(r"\(?-?\$?\d[\d,]*", v) else None)
        short = len(last) < len(rows[h])
        cell = str(last[-1]).strip() if last else ""
        others = [dec(str(r[len(last) - 1]).strip()) for r in body[:-1] if len(r) >= len(last)]
        others = [x for x in others if x is not None]
        if not short and dec(cell) is not None and others and min(others) == 2 and dec(cell) < 2:
            short = True  # '-13.5' where every other amount has cents: the number itself was cut
        if short:
            incomplete(meta, "last line", "the file ends part-way through its last line")
        elif text.count('"') % 2 == 1:
            # pass 9 B22: cut inside a quoted cell ('"$44,852.03' with no closing quote): the digits may look whole
            incomplete(meta, "last line", "the file ends inside a quoted cell (the download stopped early)")
        elif not text.endswith(("\n", "\r")) and re.search(r"\r?\n", text.rstrip("\r\n")):
            incomplete(meta, "last line", "the file ends without a final line break; the download may have "
                       "stopped early (later lines may be missing)")
    return meta, rows_to_txns(meta, rows, h + 1, cols, kind or meta["kind_hint"])


def _headerless(text):
    """A CSV with no header row ("01/02/2026","-45.00","*","","PURCHASE ..."): every row the same width, one column
    that is a date in every row, one that is an amount in every row, and one text column. Anything less certain is
    not read (None)."""
    rows = [r for r in csv.reader(io.StringIO(text)) if any(c.strip() for c in r)]
    if len(rows) < 2 or len({len(r) for r in rows}) != 1:
        return rows, None
    n = len(rows[0])
    date_c = [j for j in range(n) if all(to_date(r[j]) for r in rows)]
    amt_c = [j for j in range(n) if j not in date_c and all(cents(r[j]) is not None and re.search(r"\d\.\d{2}\b", r[j])
                                                             for r in rows)]
    text_c = [j for j in range(n) if j not in date_c + amt_c and
              sum(len(re.findall(r"[A-Za-z]", r[j])) >= 3 for r in rows) >= 0.9 * len(rows)]
    if len(date_c) != 1 or len(amt_c) != 1 or len(text_c) != 1:
        return rows, None
    return rows, {"date": date_c[0], "amount": amt_c[0], "desc": text_c[0]}


def read_xlsx(path, kind=None):
    import openpyxl
    meta = new_meta(path, "xlsx")
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as e:
        raise incomplete_file(meta["file"], f"the spreadsheet is cut or unreadable ({type(e).__name__})")
    sheet_text = []
    for ws in wb.worksheets:  # a summary sheet may carry the balances: read every sheet's label/value pairs as text
        for r in ws.iter_rows(values_only=True):
            cells = [f"{c:,.2f}" if isinstance(c, (int, float)) and not isinstance(c, bool) else str(c) for c in r if c is not None]
            if cells:
                sheet_text.append(" ".join(cells))
    _statement_facts(meta, "\n".join(sheet_text))
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        h, cols = find_header(rows)
        if h is None:
            continue
        _scan_title_rows(meta, rows, h)
        _hint_from_name(meta)
        meta["info"].append(f"sheet '{ws.title}'")
        out = rows_to_txns(meta, rows, h + 1, cols, kind or meta["kind_hint"])
        for other in wb.worksheets[wb.worksheets.index(ws) + 1:]:  # only one sheet is read: say so if another has lines
            orows = [list(r) for r in other.iter_rows(values_only=True)]
            oh, ocols = find_header(orows)
            if oh is not None and any(to_date(r[ocols["date"]]) for r in orows[oh + 1:] if ocols["date"] < len(r)):
                report(meta, "skipped", f"sheet '{other.title}'", "also lists dated lines and was not read")
        return meta, out
    raise ImportProblem(f"{meta['file']}: no sheet has a date and an amount column")


# ------------------------------------------------------------------------------------------------------------------ OFX
def _ofx_tag(block, tag):
    m = re.search(rf"<{tag}>\s*([^<\r\n]*)", block, re.I)
    return m.group(1).strip() if m else None


def read_ofx(path, kind=None):
    meta = new_meta(path, "qfx" if path.lower().endswith(".qfx") else "ofx")
    text = open(path, "rb").read().decode("latin-1")
    if "<OFX" not in text.upper():
        raise ImportProblem(f"{meta['file']}: not an OFX/QFX file")
    if not text.rstrip().endswith(">") and re.search(r"<[A-Z]", text, re.I):
        incomplete(meta, "end of file", "the file ends mid-tag or mid-row (the download stopped early)")
    is_card = re.search(r"<CCACCTFROM>", text, re.I) is not None
    meta["kind_hint"] = "card" if is_card else "bank"
    acct = _ofx_tag(text, "ACCTID")
    if acct:
        meta["last4"] = re.sub(r"\D", "", acct)[-4:] or None
    s, e = to_date(_ofx_tag(text, "DTSTART")), to_date(_ofx_tag(text, "DTEND"))
    if s and e:
        meta["period"] = [s.isoformat(), e.isoformat()]
    lb = re.search(r"<LEDGERBAL>(.*?)(</LEDGERBAL>|<AVAILBAL>|</STMTRS>|</CCSTMTRS>)", text, re.I | re.S)
    if lb:
        bal = cents(_ofx_tag(lb.group(1), "BALAMT"))
        if bal is not None:
            # A card's ledger balance is what the client owes; OFX writes it negative. Store owed as positive.
            meta["end"] = -bal if is_card and bal <= 0 else bal
    n_stmt = len(re.findall(r"<(?:STMTRS|CCSTMTRS)>", text, re.I))
    if n_stmt > 1:
        # one download holding several accounts' statements: reading them as one account would mix their lines
        report(meta, "skipped", "whole file", f"holds {n_stmt} account statements; the desk reads one per file")
    if not re.search(r"</BANKTRANLIST>|</OFX>", text, re.I):
        incomplete(meta, "end of file", "the file ends before the transaction list closes (cut short)")
    opens = len(re.findall(r"<STMTTRN>", text, re.I))
    # SGML OFX often leaves STMTTRN unclosed; a cut mid-row still leaves a trailing open tag without DTPOSTED/TRNAMT
    last_open = text.upper().rfind("<STMTTRN>")
    # DOTALL: SGML writers put DTPOSTED and TRNAMT on separate lines
    if last_open >= 0 and not re.search(r"(?is)<DTPOSTED>.+<TRNAMT>|<TRNAMT>.+<DTPOSTED>", text[last_open:]):
        incomplete(meta, "end of file", "the last transaction is cut off mid-row")
    out = []
    for i, m in enumerate(re.finditer(r"<STMTTRN>(.*?)(?=</STMTTRN>|<STMTTRN>|</BANKTRANLIST>)", text, re.I | re.S), 1):
        b = m.group(1)
        d = to_date(_ofx_tag(b, "DTPOSTED"))
        a = cents(_ofx_tag(b, "TRNAMT"))
        if d is None or a is None:
            report(meta, "damage", f"transaction {i}", "has no readable date or amount")
            continue
        name = _ofx_tag(b, "NAME") or _ofx_tag(b, "PAYEE") or ""
        memo = _ofx_tag(b, "MEMO") or ""
        name, memo = name.replace("&amp;", "&"), memo.replace("&amp;", "&")
        if memo and " ".join(memo.upper().split()).startswith(" ".join(name.upper().split())):
            name, memo = memo, ""  # NAME is cut at 32 characters; the bank put the whole line in MEMO
        elif memo and len(name) >= 22 and len(name) in range(22, 33) and not re.match(r"^(ref|id|conf|memo)\b", memo, re.I):
            name, memo = f"{name} {memo}", ""  # NAME hit the bank's length cap and the rest of the line continues in MEMO
        out.append(txn(meta, i, d, a, name, memo, _ofx_tag(b, "CHECKNUM") or "",
                       _ofx_tag(b, "FITID") or "", typ=_ofx_tag(b, "TRNTYPE") or ""))
    return meta, out


# ------------------------------------------------------------------------------------------------------------------ PDF
SECTION_IN = re.compile(r"^\s*(deposits?( and (other )?(additions|credits))?|additions|other credits|credits|"
                        r"payments(,)? (and|&) (other )?credits|payments and credits|electronic deposits|"
                        r"interest (earned|paid)|refunds?)\b", re.I)
SECTION_OUT = re.compile(r"^\s*(withdrawals?( and (other )?(subtractions|debits))?|subtractions|other debits|debits|"
                         r"checks?( paid)?|electronic (withdrawals|payments)|atm (and|&) debit card withdrawals|"
                         r"card purchases|purchases( and (other )?(charges|debits))?|new charges|fees( charged)?|"
                         r"interest charged|service charges?)\b", re.I)
SECTION_ANY = re.compile(r"^\s*(transactions?|account activity|activity|transaction detail|daily activity)\b", re.I)
_AMT_TOK = r"\(?-?\$?\d{1,3}(?:,\d{3})*\.\d{2}\)?-?(?:\s?(?:CR|DR))?"
LINE = re.compile(rf"^\s*(?P<d1>\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?|[A-Z][a-z]{{2}}\.? \d{{1,2}})\s+"
                  rf"(?:(?P<d2>\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?|[A-Z][a-z]{{2}}\.? \d{{1,2}})\s+)?"
                  rf"(?P<desc>.*?\S)\s+(?P<a1>{_AMT_TOK})(?:\s+(?P<a2>{_AMT_TOK}))?\s*$")


def pdf_text(path):
    try:
        r = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, timeout=60)
        text = r.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.TimeoutExpired):
        text = ""
    if not text.strip():
        from pypdf import PdfReader
        text = "\f".join((p.extract_text() or "") for p in PdfReader(path).pages)
    return text


def _pdf_incomplete_pages(meta, text):
    """A file that prints 'Page N of M' but never shows page M, or whose last text line starts a
    transaction and then stops, was not fully read."""
    claims = [(int(a), int(b)) for a, b in re.findall(r"\bpage\s+(\d+)\s+of\s+(\d+)\b", text, re.I)]
    if claims:
        seen, claimed = max(n for n, _ in claims), max(m for _, m in claims)
        if claimed > seen:
            incomplete(meta, "pages", f"the file prints page {seen} of {claimed} but later pages are missing")
    # a text line at the end that starts with a date and has no complete money amount: mid-row cut of extracted text
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if lines:
        last = lines[-1]
        if (LOOKS_LIKE_LINE.match(last) or DATE_ANY.search(last)) and not re.search(r"\d\.\d{2}", last) \
                and not re.search(r"page\s+\d", last, re.I):
            incomplete(meta, "last line", "the text ends mid-row (a date with no complete amount)")


BAL_PATTERNS = {
    "begin": re.compile(r"(?:(beginning|opening|previous|starting|prior)\s+(statement\s+)?balance|balance\s+(?:last|previous|prior)\s+statement)(?:\s+(?:on|as of)\s+[A-Za-z]{0,9}\.?\s*[\d/]{1,10}(?:,? \d{4})?)?[^\d(\-$]*(?P<amt>" + _AMT_TOK + ")",
                        re.I),
    "end": re.compile(r"(?:(?<!previous )(?<!prior )(?<!last )(ending|closing|new|statement)\s+balance|balance\s+this\s+statement)(?:\s+(?:on|as of)\s+[A-Za-z]{0,9}\.?\s*[\d/]{1,10}(?:,? \d{4})?)?[^\d(\-$]*(?P<amt>" + _AMT_TOK + ")", re.I),
}


def _statement_facts(meta, text):
    m = re.search(r"(?:account|card)(?:\s+(?:number|no\.?|#))?[^\n\d]{0,30}?(?:x{2,}|\*{2,}|ending in\s*|-)\s*(\d{4})\b",
                  text, re.I)
    if m and not meta["last4"]:
        meta["last4"] = m.group(1)
    p = re.search(r"(\w{3,9}\.? \d{1,2},? \d{4}|\d{1,2}/\d{1,2}/\d{2,4})\s*(?:-|–|to|through|thru)\s*"
                  r"(\w{3,9}\.? \d{1,2},? \d{4}|\d{1,2}/\d{1,2}/\d{2,4})", text, re.I)
    if p:
        s, e = to_date(p.group(1).replace(",", ", ").replace(",  ", ", ")), to_date(p.group(2).replace(",", ", ").replace(",  ", ", "))
        if s and e and not meta["period"]:
            meta["period"] = [s.isoformat(), e.isoformat()]
    for k, rx in BAL_PATTERNS.items():
        mm = rx.search(text)
        if mm and meta[k] is None:
            meta[k] = cents(mm.group("amt"))
    if re.search(r"credit card|card ?member|minimum payment|credit limit|new balance", text, re.I):
        meta["kind_hint"] = meta["kind_hint"] or "card"


def read_pdf(path, kind=None):
    meta = new_meta(path, "pdf")
    if b"%%EOF" not in open(path, "rb").read()[-2048:]:
        raise incomplete_file(meta["file"], "the PDF is cut short (no end-of-file marker)")
    text = pdf_text(path)
    if len(re.sub(r"\s", "", text)) < 40:
        raise ImportProblem(f"{meta['file']}: no text layer (a scanned statement); v1 reads text-layer PDFs only")
    _statement_facts(meta, text)
    _pdf_incomplete_pages(meta, text)
    _hint_from_name(meta)
    kind = kind or meta["kind_hint"] or "bank"
    per = None
    if meta["period"]:
        per = (date.fromisoformat(meta["period"][0]), date.fromisoformat(meta["period"][1]))
    out, section, prev_bal, desc_col, n_by_balance, gaps = [], 0, meta["begin"], -9, 0, []
    cols = {}  # right edges of the Debits / Credits header words, when the layout has amount columns
    lines = text.splitlines()
    for i, ln in enumerate(lines, 1):
        bare = ln.strip()
        if not bare:
            continue
        if re.fullmatch(r"page\s+\d+(\s+of\s+\d+)?|\(continued\)|continued on (the )?next page", bare, re.I):
            continue
        fx = FX_LINE.match(bare)
        if fx and out:
            # a conversion line under a foreign purchase: memo only; never a second transaction
            fxa, cc, rate, usd = fx.group("fx"), fx.group("ccy"), fx.group("rate"), fx.group("usd")
            bits = [fxa, cc]
            if rate:
                bits.append("@ " + rate)
            if usd:
                bits.append("USD " + usd)
            out[-1]["memo"] = (out[-1]["memo"] + " " + " ".join(bits)).strip()
            if usd and cents(usd) is not None and fxa and cents(fxa) is not None \
                    and abs(out[-1]["amount"]) == abs(cents(fxa)):
                # the purchase line printed the foreign amount; the settled amount is on this line
                settled = abs(cents(usd))
                out[-1]["amount"] = settled if out[-1]["amount"] > 0 else -settled
            continue
        m = LINE.match(ln)
        if not m:
            im = IMAGE_CHK.match(bare)
            if im:
                dd, aa = to_date(im.group("d1"), period=per), cents(im.group("a1"))
                if dd is not None and aa is not None:
                    out.append(txn(meta, i, dd, -abs(aa), f"CHECK {im.group('num')} SEE IMAGE",
                                   checknum=im.group("num")))
                    continue
        trip = CHECK_TRIPLE.findall(ln) if not m else []
        if trip and CHECK_ROW.fullmatch(ln.strip()):
            # a 'Checks Paid' table: number, date and amount, several to a line; a paid check is money out
            for k, (n1, d1, a1, d2, n2, a2) in enumerate(trip):
                num, ds, amt = (n1, d1, a1) if n1 else (n2, d2, a2)
                dd, aa = to_date(ds, period=per), cents(amt)
                if dd is None or aa is None:
                    report(meta, "damage", f"line {i}", f"check {num} does not read")
                    continue
                out.append(txn(meta, i, dd, -abs(aa) if kind != "card" else -abs(aa), f"CHECK {num}", checknum=num))
                out[-1]["line"] = i + k / 10
            continue
        if not m and (LOOKS_LIKE_LINE.match(ln) or DATE_ANY.search(ln) and re.search(_AMT_TOK + r"\s*$", ln)) \
                and not BAL_WORDS.search(ln) and not TOTAL_WORDS.search(ln):
            # starts with a date and carries a money amount, but is not a transaction line the reader knows
            report(meta, "skipped", f"line {i}", f"looks like a transaction but did not read: '{bare[:60]}'")
            continue
        if not m:
            hd = {k: rx.search(ln) for k, rx in COL_HEADS.items()}
            if hd["debit"] and hd["credit"] and len(bare) < 140:
                cols = {k: v.end() for k, v in hd.items() if v}
                continue
            if SECTION_IN.match(bare) and len(bare) < 70:
                section = 1
            elif SECTION_OUT.match(bare) and len(bare) < 70:
                section = -1
            elif SECTION_ANY.match(bare) and len(bare) < 60:
                section = 0
            elif out and re.match(r"^\s{12,}\S", ln) and not re.search(r"\d+\.\d{2}\s*$", ln) and len(bare) < 60 \
                    and not re.search(r"(total|balance|page \d|continued)", bare, re.I):
                indent = len(ln) - len(ln.lstrip())
                if abs(indent - desc_col) <= 1 and not out[-1]["memo"] and len(out[-1]["desc"]) >= 30:
                    out[-1]["desc"] = (out[-1]["desc"] + " " + bare).strip()  # the description itself wrapped
                else:
                    out[-1]["memo"] = (out[-1]["memo"] + " " + bare).strip()  # a second description line
            continue
        desc = m.group("desc")
        desc_col = m.start("desc")
        if re.search(rf"(?:^|\s){_AMT_TOK}$", desc):
            # three amounts on one line: the reader knows amount and balance only, so one of them would be taken as
            # wording and the others misplaced (round 11 reader review)
            report(meta, "skipped", f"line {i}", f"more amount columns than the reader knows: '{bare[:60]}'")
            continue
        ref = re.match(r"^([A-Z0-9]*\d[A-Z0-9]{5,})\s{2,}(?=\S)", desc) or re.match(r"^(\d{4,5})\s{3,}(?=\S)", desc)
        if ref and not re.match(r"^(?:check|chk|ck)\b", desc, re.I):  # a reference-number column, not the payee
            desc = desc[ref.end():]
            desc_col += ref.end()
        if re.search(r"\b(total|subtotal|balance (forward|brought))\b", desc, re.I) or BAL_PATTERNS["begin"].search(ln):
            continue
        d = to_date(m.group("d1"), period=per)
        if d is None:
            report(meta, "damage", f"line {i}", f"date '{m.group('d1')}' does not read")
            continue
        a, bal = cents(m.group("a1")), cents(m.group("a2")) if m.group("a2") else None
        signed_text = bool(re.search(r"-|\(|CR|DR", m.group("a1")))
        col = _column(cols, m.end("a1")) if not signed_text else None
        by_balance = False
        if bal is not None and m.group("a2") and not re.search(r"-|\(|CR|DR", m.group("a2")) and bal > 0 \
                and prev_bal is not None:
            # an overdrawn balance printed without its minus sign: keep the reading the line's amount agrees with
            fits = [c for c in (bal, -bal) if abs(abs(c - prev_bal) - abs(a)) <= 1]
            if len(fits) == 1:
                bal = fits[0]
            elif col and fits:
                want = 1 if col == "credit" else -1
                bal = next((c for c in fits if (c - prev_bal) * want * (1 if kind != "card" else -1) > 0), fits[0])
            if bal < 0:
                report(meta, "repaired", f"line {i}", "a balance printed without a minus sign was read as overdrawn")
        if col:
            # the amount sits under the Debits or Credits heading: the layout itself says which way it runs
            a = abs(a) if col == "credit" else -abs(a)
            signed_text = True
            if bal is not None and prev_bal is not None and abs((bal - prev_bal) - (a if kind != "card" else -a)) > 1:
                # may be explained by checks the statement lists apart (a Checks Paid table): settled at the end
                gaps.append((i, out[-1]["date"] if out else None, d.isoformat(),
                             (bal - prev_bal) - (a if kind != "card" else -a)))
        elif bal is not None and prev_bal is not None:
            delta = bal - prev_bal
            if abs(abs(delta) - abs(a)) <= 1:
                a = delta if kind != "card" else -delta
                signed_text = by_balance = True
        if not signed_text:
            if section:
                a = abs(a) * section
            elif kind == "card":
                a = abs(a) if CARD_CREDIT_WORDS.search(desc) else -abs(a)
            else:
                report(meta, "guessed", f"line {i}", "no section, column or sign; read as money out")
                a = -abs(a)
        elif kind == "card" and re.search(r"-|\(|CR", m.group("a1")) and bal is None:
            a = abs(a)  # a card statement marks payments and credits with '-' or 'CR'
        elif kind == "card" and bal is None:
            a = -abs(a)
        ck = re.match(r"^(?:check|chk|ck)\s*#?\s*(\d{3,6})\b", desc, re.I)
        img = re.search(r"\b(see image|image only|check image|\*image\*)\b", desc, re.I)
        if not ck and img:
            ck = re.search(r"\b(\d{3,6})\b", desc)
            if ck:
                desc = f"CHECK {ck.group(1)} SEE IMAGE"
        out.append(txn(meta, i, d, a, desc, checknum=ck.group(1) if ck else "", balance=bal))
        if by_balance:
            out[-1]["sign_by_balance"] = True  # only the balance step says which way: cannot vouch for itself
            n_by_balance += 1
        if bal is not None:
            prev_bal = bal
    if not out:
        raise ImportProblem(f"{meta['file']}: text layer found but no transaction lines were recognized")
    checks = [t for t in out if t["checknum"] and t["desc"].startswith("CHECK ") and t["balance"] is None]
    for ln_i, d0, d1, gap in gaps:
        windows = [(d0, d1, True), (d0, d1, False)] if d0 else [(d1, d1, True)]
        ok = any(sum(t["amount"] for t in checks if (d0w <= t["date"] if incl else d0w < t["date"]) and t["date"] <= d1w)
                 == gap and gap != 0 for d0w, d1w, incl in windows)
        if not ok:
            report(meta, "damage", f"line {ln_i}", "the running balance does not move by this amount")
    if n_by_balance:
        report(meta, "guessed", f"{n_by_balance} lines", "no sign or amount column printed; direction read from the running balance step")
    return meta, out


_TRIPLE = rf"(?:(\d{{3,6}})\*?\s+(\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?)\s+({_AMT_TOK})|(\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?)\s+(\d{{3,6}})\*?\s+({_AMT_TOK}))"
CHECK_TRIPLE = re.compile(_TRIPLE)
CHECK_ROW = re.compile(rf"(?:{_TRIPLE}\s*)+")
FX_CCY = r"EUR|GBP|CAD|MXN|JPY|CHF|AUD|NZD|CNY|HKD|SEK|NOK|DKK|INR|BRL|ZAR|KRW|SGD|THB|PLN|ILS|AED"
FX_LINE = re.compile(rf"^(?:foreign(?:\s+(?:spend|currency|amount))?|currency|fx)?\s*"
                     rf"(?P<fx>{_AMT_TOK})\s*(?P<ccy>{FX_CCY})\s*(?:@|x|×|at)?\s*(?P<rate>\d+\.\d{{2,6}})?"
                     rf"(?:\s*(?:USD|in USD|=)\s*(?P<usd>{_AMT_TOK}))?\s*$", re.I)
IMAGE_CHK = re.compile(
    rf"^(?P<d1>\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?|[A-Z][a-z]{{2}}\.? \d{{1,2}})\s+"
    rf"(?:(?:check|chk|ck)\s*#?\s*)?(?P<num>\d{{3,6}})\s+.*?\b(see image|image only|check image|\*image\*)\b.*?"
    rf"(?P<a1>{_AMT_TOK})$", re.I)
DATE_ANY = re.compile(r"(?<![\d/])\d{1,2}/\d{1,2}(?:/\d{2,4})?(?![\d/])")
LOOKS_LIKE_LINE = re.compile(rf"^\s*(\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?|[A-Z][a-z]{{2}}\.? \d{{1,2}})\b.*\d\.\d{{2}}\b")
BAL_WORDS = re.compile(r"\b(beginning|opening|ending|closing|previous|new|statement|daily|ledger|available|average)\s+"
                       r"(balance|bal)\b|\bbalance (forward|brought|as of|on)\b", re.I)
TOTAL_WORDS = re.compile(r"\b(total|subtotal|minimum payment|payment due|credit limit|annual percentage|page \d)", re.I)


COL_HEADS = {"debit": re.compile(r"\b(debits?|withdrawals?|charges|money out|subtractions)\b", re.I),
             "credit": re.compile(r"\b(credits?|deposits?|payments(?:/credits)?|money in|additions)\b", re.I),
             "balance": re.compile(r"\bbalance\b", re.I)}


def _column(cols, end):
    """Which amount column a right-aligned number ending at `end` sits in: 'debit', 'credit' or None."""
    if "debit" not in cols or "credit" not in cols:
        return None
    dd, dc = abs(end - cols["debit"]), abs(end - cols["credit"])
    db = abs(end - cols["balance"]) if "balance" in cols else 99
    best = min(dd, dc)
    if best > 4 or db < best or abs(dd - dc) < 4:
        return None
    return "debit" if dd < dc else "credit"


def _hint_from_name(meta):
    m = re.search(r"(?<!\d)(\d{4})(?!\d)", re.sub(r"20\d\d[-_]?\d\d", "", meta["file"]))
    if m and not meta["last4"]:
        meta["acct_hint"] = m.group(1)


def _qif_date(s):
    s = (s or "").strip()
    d = to_date(s)
    if d:
        return d
    # Quicken often uses M/D/YY or M/D'YY
    s = s.replace("'", "/")
    d = to_date(s)
    return d


def read_qif(path, kind=None):
    """Quicken Interchange (QIF): !Type:Bank or !Type:CCard records, fields D/T/P/M/N/^, and optional
    comment headers for the account last four, period, and beginning and ending balances."""
    meta = new_meta(path, "qif")
    raw = open(path, "r", encoding="utf-8", errors="replace").read()
    if raw.lstrip().upper().startswith("!TYPE:CCARD") or raw.lstrip().upper().startswith("!TYPE:CCard".upper()):
        meta["kind_hint"] = "card"
    elif "CCARD" in raw[:80].upper() or "CASH" in raw[:80].upper():
        if "CCARD" in raw[:80].upper():
            meta["kind_hint"] = "card"
    text = raw
    # header comments
    for ln in text.splitlines():
        if ln.startswith("!"):
            continue
        if not ln.startswith("#") and not ln.lower().startswith("naccount"):
            if ln[:1] in "DPTMNSCL^" or ln.startswith("!Type"):
                break
        low = ln.lower()
        # # Account ending 1111  /  # Statement Period 09/01/2026 - 09/30/2026
        m = re.search(r"(?:account|ending|last4).*?(\d{4})\b", ln, re.I)
        if m and not meta["last4"]:
            meta["last4"] = m.group(1)
        m = re.search(r"beginning balance.*?([\($-]?[\d,]+\.\d{2}\)?-?)", ln, re.I)
        if m and meta["begin"] is None:
            meta["begin"] = cents(m.group(1))
        m = re.search(r"ending balance.*?([\($-]?[\d,]+\.\d{2}\)?-?)", ln, re.I)
        if m and meta["end"] is None:
            meta["end"] = cents(m.group(1))
        ds = re.findall(r"\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{2}-\d{2}", ln)
        if "period" in low and len(ds) >= 2:
            a, b = _qif_date(ds[0]), _qif_date(ds[1])
            if a and b:
                meta["period"] = [a.isoformat(), b.isoformat()]

    # records
    if "^" not in text and re.search(r"^D", text, re.M):
        incomplete(meta, "end of file", "the last QIF record has no closing ^")
    chunks = re.split(r"(?m)^\^\s*$", text)
    # if the file ends with ^, the last chunk is empty or header-only
    rows = []
    for i, ch in enumerate(chunks, 1):
        fields = {}
        for ln in ch.splitlines():
            if not ln or ln.startswith("!") or ln.startswith("#"):
                continue
            fields[ln[0]] = ln[1:]
        if not fields:
            continue
        if "D" in fields and "T" not in fields:
            incomplete(meta, f"record {i}", "the last transaction is cut off mid-record")
            continue
        if "T" not in fields or "D" not in fields:
            continue
        d = _qif_date(fields["D"])
        amt = cents(fields["T"])
        if d is None or amt is None:
            if "D" in fields or "T" in fields:
                incomplete(meta, f"record {i}", "the last transaction is cut off mid-record")
            continue
        desc = fields.get("P") or fields.get("M") or fields.get("N") or "QIF line"
        memo = fields.get("M") or ""
        chk = fields.get("N") or ""
        if chk and not re.fullmatch(r"\d+", chk.strip()):
            chk = ""
        rows.append(txn(meta, i, d, amt, desc, memo=memo, checknum=chk, typ=fields.get("L") or ""))
    if meta["kind_hint"] == "card" and rows and all(t["amount"] <= 0 for t in rows) is False:
        # many card QIFs list charges as positive; if every amount is positive, flip (same as unsigned card CSV)
        pass
    if not rows and not any(e["kind"] == "damage" for e in meta["events"]):
        raise ImportProblem(f"{meta['file']}: no QIF transactions read")
    # period from lines if not in headers
    if rows and not meta["period"]:
        meta["period"] = [min(t["date"] for t in rows), max(t["date"] for t in rows)]
    # card sign: if kind is card and all amounts positive, they are charges
    if (kind == "card" or meta.get("kind_hint") == "card") and rows and all(t["amount"] > 0 for t in rows):
        for t in rows:
            t["amount"] = -t["amount"]
        report(meta, "guessed", "all lines", "charges appear to be listed as positive; every sign was flipped")
        meta["sign_basis"] = "inferred"
    return meta, rows



def _bai_date(s):
    """BAI2 dates are often MMDDYY, MMDDYYYY or YYYYMMDD."""
    s = (s or "").strip()
    if re.fullmatch(r"\d{8}", s):
        if int(s[:2]) > 12:  # YYYYMMDD
            return to_date(f"{s[0:4]}-{s[4:6]}-{s[6:8]}")
        return to_date(f"{s[0:2]}/{s[2:4]}/{s[4:8]}")
    if re.fullmatch(r"\d{6}", s):
        return to_date(f"{s[0:2]}/{s[2:4]}/{s[4:6]}")
    return to_date(s) if s else None


def _bai_date_in(text):
    m = re.search(r"(\d{1,2}/\d{1,2}/\d{2,4}|\d{8})", text or "")
    return _bai_date(m.group(1)) if m else None


def read_bai2(path, kind=None):
    """BAI2 cash-management balance report (a thirteenth statement method). Type 01/02/03
    headers, type 16 detail (amount sign from the type code: 100-399 credit, 400-699 debit),
    type 88 continuation, type 03/49 opening and ending ledger balances, and the last four
    digits of the account field. A trailing incomplete record (no closing /) is damage."""
    meta = new_meta(path, "bai2")
    raw = open(path, "r", encoding="utf-8", errors="replace").read()
    if not raw.strip():
        raise ImportProblem(f"{meta['file']}: the file is empty")
    parts, buf = [], []
    for ln in raw.splitlines():
        buf.append(ln.rstrip())
        if ln.rstrip().endswith("/"):
            parts.append("".join(buf))
            buf = []
    if buf:
        incomplete(meta, "end of file", "the last BAI2 record has no closing /")
        maybe = "".join(buf)
        if maybe.startswith("16") and _bai_date_in(maybe):
            parts.append(maybe)
    rows = []
    file_date = None
    pending_text = None  # type 88 continuation belongs to the previous 16
    for rec in parts:
        rec = rec.rstrip("/").strip()
        fields = [f.strip() for f in rec.split(",")]
        if not fields:
            continue
        typ = fields[0]
        if typ == "88" and "PERIOD" in rec.upper():
            ds = re.findall(r"\d{1,2}/\d{1,2}/\d{2,4}|\d{8}", rec)
            if len(ds) >= 2:
                a, b = _bai_date(ds[0]), _bai_date(ds[1])
                if a and b:
                    meta["period"] = [a.isoformat(), b.isoformat()]
            continue
        if typ == "88" and rows and pending_text is not None:
            extra = ",".join(fields[1:])
            d = _bai_date_in(extra)
            if d and not rows[-1]["date"]:
                rows[-1]["date"] = d.isoformat() if hasattr(d, "isoformat") else d
            desc = (rows[-1]["desc"] + " " + extra).strip()
            desc = re.sub(r"\s*\d{1,2}/\d{1,2}/\d{2,4}\s*", " ", desc)
            desc = re.sub(r"\s*\d{8}\s*", " ", desc).strip()
            if desc:
                rows[-1]["desc"] = desc
            continue
        pending_text = None
        if typ == "01" and len(fields) >= 4:
            file_date = _bai_date(fields[3]) or file_date
        elif typ == "02" and len(fields) >= 5:
            file_date = _bai_date(fields[4]) or file_date
        elif typ == "03":
            acct = fields[1] if len(fields) > 1 else ""
            digits = re.sub(r"\D", "", acct)
            if len(digits) >= 4:
                meta["last4"] = digits[-4:]
            i = 3
            while i + 1 < len(fields):
                code, raw_amt = fields[i], fields[i + 1]
                amt = cents(raw_amt) if raw_amt else None
                if code == "010" and amt is not None and meta["begin"] is None:
                    meta["begin"] = amt
                if code in ("015", "045", "049") and amt is not None and meta["end"] is None:
                    meta["end"] = amt
                i += 2
        elif typ == "49" and len(fields) >= 2 and meta["end"] is None:
            amt = cents(fields[1])
            if amt is not None:
                meta["end"] = amt
        elif typ == "16":
            tcode = fields[1] if len(fields) > 1 else ""
            amt = cents(fields[2]) if len(fields) > 2 else None
            text = ",".join(fields[6:]) if len(fields) > 6 else ",".join(fields[3:])
            d = _bai_date_in(text) or _bai_date(fields[5] if len(fields) > 5 else "") or file_date
            if amt is None or d is None:
                incomplete(meta, f"record {len(rows) + 1}", "a BAI2 transaction is missing a date or an amount")
                continue
            try:
                code_n = int(re.sub(r"\D", "", tcode) or "0")
            except ValueError:
                code_n = 0
            if 400 <= code_n <= 699:
                amt = -abs(amt)
            else:
                amt = abs(amt)
            desc = text.strip() or f"BAI2 {tcode}"
            desc = re.sub(r"\s*\d{1,2}/\d{1,2}/\d{2,4}\s*", " ", desc)
            desc = re.sub(r"\s*\d{8}\s*", " ", desc).strip() or f"BAI2 {tcode}"
            # d may be a date object
            rows.append(txn(meta, len(rows) + 1, d, amt, desc, typ=tcode))
            pending_text = desc
    if rows and not meta["period"]:
        meta["period"] = [min(t["date"] for t in rows), max(t["date"] for t in rows)]
    if not rows and not any(e["kind"] == "damage" for e in meta["events"]):
        raise ImportProblem(f"{meta['file']}: no BAI2 transactions read")
    return meta, rows


READERS = {".csv": read_csv, ".txt": read_csv, ".tsv": read_csv, ".ofx": read_ofx, ".qfx": read_ofx,
           ".qbo": read_ofx, ".qif": read_qif, ".bai": read_bai2, ".bai2": read_bai2,
           ".xlsx": read_xlsx, ".xlsm": read_xlsx, ".pdf": read_pdf}


def read_any(path, kind=None):
    """Read one file. The damage and recovered lists the desk uses are derived here from the reader's events; a
    reader that keeps state of its own outside META_KEYS, or leaves a line with no amount, is a reader fault and the
    file is reported as unread rather than trusted. A zero-byte or tiny file is 'statement not fully read' for every
    format, before the format reader runs."""
    ext = os.path.splitext(path)[1].lower()
    name = os.path.basename(path)
    if ext not in READERS:
        raise ImportProblem(f"{name}: unsupported file type {ext}")
    n = os.path.getsize(path)
    if n == 0:
        raise incomplete_file(name, "the file is empty")
    if n < 16:
        raise incomplete_file(name, f"the file is only {n} bytes")
    meta, rows = READERS[ext](path, kind)
    stray = set(meta) - META_KEYS
    if stray:
        raise ImportProblem(f"{meta['file']}: reader fault (unreported state {sorted(stray)}); not trusted")
    if any(t["amount"] is None or t["date"] is None for t in rows):
        raise ImportProblem(f"{meta['file']}: reader fault (a line with no amount or date); not trusted")
    meta["damage"] = [f"{e['where']}: {e['what']}" for e in meta["events"] if EVENT_KINDS[e["kind"]] == "hold"]
    meta["notices"] = [e for e in meta["events"] if EVENT_KINDS[e["kind"]] == "notice"]
    return meta, rows
