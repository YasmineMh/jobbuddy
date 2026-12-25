"""Your application history, read from your own spreadsheet, outcome included.

The profile's `history_file` points at an .xlsx or .csv file. It is read in place and never copied:
only company, role, link, dates, outcome and the first line of the decision go into the local database.

Columns are found by their header (English, French or Spanish names); a sheet whose header isn't
recognised falls back to the fixed layout A company, B applied on, D link, E role, G notes,
I decision, J decided on. The outcome is the company cell's fill colour, or else the outcome/decision text:

    red     rejected
    orange  interviewed, then not hired
    green   offer
    none    applied, no answer recorded

Colour is read by hue, so a slightly different red still counts.
"""
import colorsys
import csv
import datetime
import collections
import os
import re
import zipfile
from xml.etree import ElementTree as ET

from . import db
from .store import same_company
from .text import company_key

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
OUTCOMES = ("offer", "interviewed", "rejected", "applied")
LABEL = {"offer": "Offer", "interviewed": "Interviewed, not hired", "rejected": "Rejected",
         "applied": "Applied, no answer"}
# When one company has several applications, the latest decides the badge; on equal dates the
# further-along stage wins.
STAGE = {"applied": 0, "rejected": 1, "interviewed": 2, "offer": 3}
THEME_ORDER = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5",
               "accent6", "hlink", "folHlink"]


HEADERS = {
    "company": r"company|entreprise|empresa|soci[ée]t[ée]|employer", "role": r"role|title|position|poste|puesto|job",
    "url": r"url|link|lien|enlace", "applied_on": r"applied|application date|date|fecha|candidature",
    "outcome": r"outcome|status|statut|result|r[ée]sultat|estado", "decision": r"decision|d[ée]cision|answer|r[ée]ponse",
    "decided_on": r"decided|decision date|date (?:de )?(?:d[ée]cision|r[ée]ponse)", "notes": r"notes?|comment\w*",
}
FIXED = {"company": "A", "applied_on": "B", "url": "D", "role": "E", "notes": "G", "decision": "I", "decided_on": "J"}


def columns(header):
    """{field: key} from a header row {key: text}, or None when it isn't recognisable."""
    out = {}
    for name in ("decided_on", "company", "url", "outcome", "decision", "applied_on", "role", "notes"):
        for key, label in header.items():
            if key not in out.values() and re.fullmatch(rf"(?:{HEADERS[name]})(?:[ _].*)?", (label or "").strip(), re.I):
                out[name] = key
                break
    return out if "company" in out and len(out) >= 3 else None


# ---------------------------------------------------------------- colours
def colour_outcome(rgb):
    """'FFFF0000' -> 'rejected'. None for no fill, white/grey, header blue, yellow, etc."""
    if not rgb or len(rgb) < 6:
        return None
    r, g, b = (int(rgb[-6:][i:i + 2], 16) / 255 for i in (0, 2, 4))
    hue, light, sat = colorsys.rgb_to_hls(r, g, b)
    if sat < 0.35 or light > 0.85 or light < 0.15:
        return None
    deg = hue * 360
    if deg < 15 or deg >= 340:
        return "rejected"
    if deg < 45:
        return "interviewed"
    if 75 <= deg < 170:
        return "offer"
    return None


def text_outcome(decision):
    t = (decision or "").lower()
    if re.search(r"accept|offer|signed", t):
        return "offer"
    if re.search(r"withdr|stopped|interview", t):
        return "interviewed"
    if re.search(r"refus|reject|not (?:moving|selected)|no longer accept|unfortunately", t):
        return "rejected"
    return None


def excel_date(v):
    """Serial number, ISO date, or dd/mm/yy(yy) text -> ISO date. Typos give None, not a guess."""
    v = (v or "").strip()
    if not v:
        return None
    try:
        f = float(v)
        if 30000 < f < 60000:
            return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(f))).isoformat()
        return None
    except ValueError:
        pass
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", v)
    if m:
        return m.group(0)
    m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})\b", v)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y += 2000 if y < 100 else 0
        try:
            return datetime.date(y, mo, d).isoformat()
        except ValueError:
            return None
    return None


# ---------------------------------------------------------------- xlsx
def read_xlsx(path):
    """Rows of the first sheet, as dicts with company/role/url/applied_on/outcome/..."""
    with zipfile.ZipFile(path) as z:
        return _read(z)


def _read(z):
    names = z.namelist()
    shared = []
    if "xl/sharedStrings.xml" in names:
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            shared.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
    theme = {}
    if "xl/theme/theme1.xml" in names:
        scheme = ET.fromstring(z.read("xl/theme/theme1.xml")).find(".//a:clrScheme", NS)
        for el in scheme if scheme is not None else []:
            tag = el.tag.split("}")[1]
            c = el.find("a:srgbClr", NS)
            s = el.find("a:sysClr", NS)
            theme[tag] = c.get("val") if c is not None else (s.get("lastClr") if s is not None else None)
    styles = ET.fromstring(z.read("xl/styles.xml"))
    fills = []
    for f in styles.find("m:fills", NS):
        p = f.find("m:patternFill", NS)
        fg = p.find("m:fgColor", NS) if p is not None and p.get("patternType") == "solid" else None
        rgb = None
        if fg is not None:
            if fg.get("rgb"):
                rgb = fg.get("rgb")
            elif fg.get("theme") is not None and int(fg.get("theme")) < len(THEME_ORDER):
                rgb = theme.get(THEME_ORDER[int(fg.get("theme"))])
        fills.append(rgb)
    xf_fill = [fills[int(x.get("fillId", 0))] for x in styles.find("m:cellXfs", NS)]

    rows = []
    sheet = "xl/worksheets/sheet1.xml"
    if sheet not in names:
        sheet = min(n for n in names if re.match(r"xl/worksheets/[^/]+\.xml$", n))
    for row in ET.fromstring(z.read(sheet)).iter("{%s}row" % NS["m"]):
        cells, fill = {}, {}
        for i, c in enumerate(row.findall("m:c", NS)):
            ref = re.match(r"[A-Z]+", c.get("r") or "")
            col = ref.group(0) if ref else chr(65 + min(i, 25))
            v, t = c.find("m:v", NS), c.get("t")
            if v is None:
                isel = c.find("m:is", NS)
                val = "".join(x.text or "" for x in isel.iter("{%s}t" % NS["m"])) if isel is not None else ""
            else:
                val = shared[int(v.text)] if t == "s" and (v.text or "").isdigit() else (v.text or "")
            cells[col] = val
            style = int(c.get("s", 0))
            fill[col] = xf_fill[style] if style < len(xf_fill) else None
        rows.append((cells, fill))
    if not rows:
        return []
    cols = columns(rows[0][0])
    body = rows[1:] if cols else rows
    cols = cols or FIXED
    return [r for r in (_record(cells, cols, "xlsx", colour_outcome(fill.get(cols["company"]))) for cells, fill in body) if r]


def _record(cells, cols, source, colour=None):
    get = lambda k: str(cells.get(cols.get(k)) or "").strip()  # noqa: E731
    company = get("company")
    if not company or company.lower() in ("entreprise", "company", "empresa"):
        return None
    decision = get("decision")
    return {"company": company[:200], "role": get("role")[:300], "url": get("url"),
            "applied_on": excel_date(get("applied_on")),
            "decided_on": excel_date(get("decided_on")) or excel_date(decision),
            "decision": decision.splitlines()[0][:160] if decision else "", "notes": get("notes")[:300],
            "outcome": colour or text_outcome(get("outcome")) or text_outcome(decision) or "applied", "source": source}


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    cols = columns({k: k for k in rows[0] if k}) if rows else None
    return [r for r in (_record(row, cols, "csv") for row in rows) if r] if cols else []


# ---------------------------------------------------------------- into the database
def load(con, path):
    """Replace the stored applications with the file's, and mark the companies. Returns the count."""
    rows = read_csv(path) if path.lower().endswith(".csv") else read_xlsx(path)
    with db.tx(con):
        con.execute("DELETE FROM applications")
        for r in rows:
            con.execute("INSERT INTO applications(company, company_key, role, url, applied_on, notes, outcome, "
                        "decided_on, decision, source) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (r["company"], company_key(r["company"]), r["role"], r["url"], r["applied_on"], r["notes"],
                         r["outcome"], r["decided_on"], r["decision"], r["source"]))
        mark_companies(con)
    return len(rows)


def refresh(con, profile, force=False):
    """Re-read the file when it changed. Cheap to call. Returns a message when it can't be read."""
    path = os.path.expanduser(profile.history_file or "")
    if not path:
        return None
    try:
        stamp = f"{path}:{os.path.getmtime(path)}"
        row = con.execute("SELECT value FROM meta WHERE key = 'history_source'").fetchone()
        if not force and row and row[0] == stamp:
            return None
        load(con, path)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, ET.ParseError) as e:
        return f"Could not read {path}: {e}"
    with db.tx(con):
        con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('history_source', ?)", (stamp,))
    return None


def mark_companies(con):
    """Flag every company you applied to, with the outcome of your latest application there."""
    apps = collections.defaultdict(list)
    for a in con.execute("SELECT company_key, outcome, applied_on, decided_on, url FROM applications"):
        if a["company_key"]:
            apps[a["company_key"]].append(a)
    con.execute("UPDATE companies SET applied_before = 0, history = NULL, history_on = NULL")
    for cid, key in con.execute("SELECT id, key FROM companies").fetchall():
        mine = apps.get(key) or [a for k, rows in apps.items() if same_company(k, key) for a in rows]
        if mine:
            last = max(mine, key=lambda a: ((a["decided_on"] or a["applied_on"] or ""), STAGE.get(a["outcome"], 0)))
            con.execute("UPDATE companies SET applied_before = 1, history = ?, history_on = ? WHERE id = ?",
                        (last["outcome"] or "applied", last["decided_on"] or last["applied_on"], cid))
    for rows in apps.values():
        for a in rows:
            if (a["url"] or "").startswith("http"):
                con.execute("UPDATE postings SET user_state = 'applied' WHERE url = ? AND user_state = ''",
                            (a["url"].strip(),))
