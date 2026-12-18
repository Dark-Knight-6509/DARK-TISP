"""Build report/DARK-TISP-Report.pptx from the simulation evidence.

    .venv\\Scripts\\python.exe report\\simulate.py       # refresh evidence + screenshots
    .venv\\Scripts\\python.exe report\\build_report.py   # rebuild the deck

Numbers on the slides come from report/evidence/results.json. Requirement statuses
are in REQS below: update them when a gap is closed, and the totals follow.
"""
from __future__ import annotations

import copy
import io
import json
from pathlib import Path

from lxml import etree
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR as T
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from dark_tisp.security.anonymize import pseudonymize
from dark_tisp.seed import DEMO_USERS

HERE = Path(__file__).resolve().parent
EV = HERE / "evidence"
R = json.loads((EV / "results.json").read_text(encoding="utf-8"))

BG, PANEL, TEXT, MUTED = T.BACKGROUND_1, T.BACKGROUND_2, T.TEXT_1, T.TEXT_2
BLUE, PURPLE, GREEN, AMBER, RED, CYAN = (T.ACCENT_1, T.ACCENT_2, T.ACCENT_3, T.ACCENT_4, T.ACCENT_5, T.ACCENT_6)
BORDER = RGBColor(0x32, 0x3E, 0x66)
HEADROW = RGBColor(0x24, 0x2F, 0x54)
MONO = "Consolas"
DONE, PART, NOT = "Done", "Partly", "Not built"
STATUS = {DONE: GREEN, PART: AMBER, NOT: RED}

# (requirement from the brief, status, what is missing)
REQS = [
    ("Open-source platform", PART, "MISP and OpenCTI are not connected"),
    ("Scalable design", PART, "Container setup not tested"),
    ("Modular platform", DONE, ""),
    ("Data sharing agreements and privacy policy", DONE, ""),
    ("Trust model", PART, "Group score is not used yet"),
    ("User roles for access and sharing", DONE, ""),
    ("Indicators, malware samples, YARA rules", PART, "Samples and YARA rules"),
    ("Automated analysis", DONE, ""),
    ("Data cleaning and standard form", DONE, ""),
    ("STIX/TAXII", PART, "TAXII download is rejected"),
    ("SIEM, SOAR and IDS/IPS", PART, "Not tested in live tools"),
    ("AES-256 and TLS encryption", PART, "HTTPS is not running"),
    ("Anonymization", PART, "Emails stay in STIX and TAXII"),
    ("MFA for all accounts", DONE, ""),
    ("Roles for data and features", PART, "Users can see all data"),
    ("Connection to security tools", PART, "No tool is connected"),
    ("Forum, cases and coordination", NOT, "No forum or case page"),
    ("Monitoring of suspicious activity", DONE, ""),
    ("Dashboards", PART, "Trend and reliability charts"),
    ("GDPR, ISO 27001 and NIST mapping", DONE, ""),
    ("Governance documents for audits", DONE, ""),
]
COUNT = {s: sum(r[1] == s for r in REQS) for s in STATUS}

# ------------------------------------------------------------------ theme
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
master = prs.slide_master
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
theme_part = next(r.target_part for r in master.part.rels.values() if r.reltype.endswith("/theme"))
theme = etree.fromstring(theme_part.blob)
theme.set("name", "DARK-TISP")
for tag, hexv in dict(dk1="0B1020", lt1="EEF2FF", dk2="161E38", lt2="AEB9DA", accent1="5B8CFF", accent2="A07BFF",
                      accent3="37D39B", accent4="FFBF47", accent5="FF6B86", accent6="47C6FF",
                      hlink="47C6FF", folHlink="A07BFF").items():
    el = theme.find(f".//{{{A}}}clrScheme/{{{A}}}{tag}")
    for c in list(el):
        el.remove(c)
    etree.SubElement(el, f"{{{A}}}srgbClr").set("val", hexv)
for tag, face in (("majorFont", "Cambria"), ("minorFont", "Calibri")):
    theme.find(f".//{{{A}}}{tag}/{{{A}}}latin").set("typeface", face)
theme_part._blob = etree.tostring(theme, xml_declaration=True, encoding="UTF-8", standalone=True)
cm = master._element.find(qn("p:clrMap"))
for k, v in dict(bg1="dk1", tx1="lt1", bg2="dk2", tx2="lt2").items():
    cm.set(k, v)


def place(sp, x, y, w, h):
    sp.left, sp.top, sp.width, sp.height = Inches(x), Inches(y), Inches(w), Inches(h)


def style_ph(ph, size, color, bold=None, align="l", anchor="ctr", bullet=False):
    body = ph._element.txBody
    bp = body.find(qn("a:bodyPr"))
    for c in list(bp):
        bp.remove(c)
    for k, v in dict(lIns="0", rIns="0", tIns="0", bIns="0", anchor=anchor).items():
        bp.set(k, v)
    etree.SubElement(bp, qn("a:normAutofit"))
    ls = body.find(qn("a:lstStyle"))
    for c in list(ls):
        ls.remove(c)
    lvl = etree.SubElement(ls, qn("a:lvl1pPr"))
    for k, v in dict(marL="285750" if bullet else "0", indent="-285750" if bullet else "0", algn=align).items():
        lvl.set(k, v)
    if bullet:
        etree.SubElement(etree.SubElement(lvl, qn("a:spcBef")), qn("a:spcPts")).set("val", "0")
        etree.SubElement(etree.SubElement(lvl, qn("a:spcAft")), qn("a:spcPts")).set("val", "1400")
        etree.SubElement(lvl, qn("a:buFont")).set("typeface", "Arial")
        etree.SubElement(lvl, qn("a:buChar")).set("char", "\u2022")
    else:
        etree.SubElement(lvl, qn("a:buNone"))
    d = etree.SubElement(lvl, qn("a:defRPr"))
    d.set("sz", str(int(size * 100)))
    if bold is not None:
        d.set("b", "1" if bold else "0")
    etree.SubElement(etree.SubElement(d, qn("a:solidFill")), qn("a:schemeClr")).set("val", color)


L_TITLE, L_TEXT, L_DIV, L_CONTENT = (prs.slide_layouts[i] for i in (0, 1, 2, 5))
for lay in list(prs.slide_layouts):
    if lay not in (L_TITLE, L_TEXT, L_DIV, L_CONTENT):
        prs.slide_layouts.remove(lay)
for lay, nm in ((L_TITLE, "Report title"), (L_TEXT, "Title and text"), (L_DIV, "Section start"), (L_CONTENT, "Title and content area")):
    lay._element.cSld.set("name", nm)
for holder in (master, L_TITLE, L_TEXT, L_DIV, L_CONTENT):
    for ph in list(holder.placeholders):
        kind = str(ph.placeholder_format.type)
        if "DATE" in kind:
            ph._element.getparent().remove(ph._element)
        elif "FOOTER" in kind:
            place(ph, 0.6, 7.03, 8, 0.28); style_ph(ph, 10, "tx2")
            ph.text_frame.text = "DARK-TISP  |  Threat Intelligence Sharing Platform"
        elif "SLIDE_NUMBER" in kind:
            place(ph, 11.73, 7.03, 1.0, 0.28); style_ph(ph, 10, "tx2", align="r")
        elif "BODY" in kind:
            place(ph, 0.6, 1.6, 12.13, 5.1)
for ph in list(master.placeholders) + list(L_CONTENT.placeholders) + list(L_TEXT.placeholders):
    if "TITLE" in str(ph.placeholder_format.type):
        place(ph, 0.6, 0.5, 12.13, 0.8); style_ph(ph, 34, "tx1", True)
    elif "OBJECT" in str(ph.placeholder_format.type):
        place(ph, 0.6, 1.75, 12.13, 4.7); style_ph(ph, 22, "tx1", anchor="t", bullet=True)
for ph in list(L_TITLE.placeholders):
    kind = str(ph.placeholder_format.type)
    if "SUBTITLE" in kind:
        place(ph, 0.7, 3.15, 5.1, 1.5); style_ph(ph, 20, "tx2", anchor="t")
    elif "TITLE" in kind:
        place(ph, 0.7, 1.95, 5.1, 1.1); style_ph(ph, 54, "tx1", True, anchor="b")
    else:
        ph._element.getparent().remove(ph._element)

for ph in L_DIV.placeholders:
    kind = str(ph.placeholder_format.type)
    if "TITLE" in kind:
        place(ph, 0.8, 2.6, 11.7, 0.95); style_ph(ph, 42, "tx1", True)
    elif "BODY" in kind:
        place(ph, 0.8, 3.75, 11.7, 0.9); style_ph(ph, 24, "tx2", anchor="t")

sections: list[tuple[str, list[int]]] = []


# ------------------------------------------------------------- primitives
def color(target, c):
    if isinstance(c, RGBColor):
        target.rgb = c
    else:
        target.theme_color = c


def fill(sp, c):
    sp.fill.solid()
    color(sp.fill.fore_color, c)


def section(name):
    sections.append((name, []))


def new_slide(layout, title, note=None):
    s = prs.slides.add_slide(layout)
    s.shapes.title.text = title
    for ph in layout.placeholders:       # position and style are inherited from the layout
        if any(k in str(ph.placeholder_format.type) for k in ("FOOTER", "SLIDE_NUMBER")):
            el = copy.deepcopy(ph._element)
            el.nvSpPr.cNvPr.set("id", str(max(int(i) for i in s.shapes._spTree.xpath("//@id") if i.isdigit()) + 1))
            for parent in (el.spPr, el.txBody.find(qn("a:bodyPr")), el.txBody.find(qn("a:lstStyle"))):
                for child in list(parent):
                    parent.remove(child)
                parent.attrib.clear()
            s.shapes._spTree.append(el)
    if note:
        s.notes_slide.notes_text_frame.text = note
    sections[-1][1].append(s.slide_id)
    return s


def slide(title, items=None, at=None, note=None):
    """Content slide. items fill the layout's bullet list; at=(x, y, w, h) moves the list."""
    s = new_slide(L_TEXT if items else L_CONTENT, title, note)
    if items:
        ph = s.placeholders[1]
        if at:
            place(ph, *at)
        for i, it in enumerate(items):
            p = ph.text_frame.paragraphs[0] if i == 0 else ph.text_frame.add_paragraph()
            _runs(p, it, None, None, None, None)
    return s


def divider(label, title, what):
    """Page shown before each task or part of the report."""
    s = new_slide(L_DIV, title)
    s.placeholders[1].text = what
    text(s, 0.8, 1.85, 11.7, 0.55, label, 30, CYAN, bold=True, name="Part label")
    return s


def _runs(p, item, size, c, bold, font):
    for part in (item if isinstance(item, list) else [item]):
        t, o = part if isinstance(part, tuple) else (part, {})
        r = p.add_run()
        r.text = t
        if o.get("size", size):
            r.font.size = Pt(o.get("size", size))
        r.font.bold = o.get("bold", bold)
        if o.get("color", c) is not None:
            color(r.font.color, o.get("color", c))
        if o.get("font", font):
            r.font.name = o.get("font", font)


def text(s, x, y, w, h, paras, size=14, c=TEXT, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         font=None, gap=0, bullet=False, name=None):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    items = paras if isinstance(paras, list) else [paras]
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(gap if i < len(items) - 1 else 0)
        if bullet:
            pp = p._p.get_or_add_pPr()
            pp.set("marL", "228600")
            pp.set("indent", "-228600")
            etree.SubElement(pp, qn("a:buFont")).set("typeface", "Arial")
            etree.SubElement(pp, qn("a:buChar")).set("char", "\u2022")
        _runs(p, it, size, c, bold, font)
    return tb


def panel(s, x, y, w, h, c=PANEL, name="Panel"):
    sp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sp.adjustments[0] = min(0.1 / min(w, h), 0.5)
    fill(sp, c)
    sp.name = name
    sp.shadow.inherit = False
    color(sp.line.color, BORDER)
    sp.line.width = Pt(1)
    return sp


def box(s, x, y, w, h, head, sub, c=CYAN, size=15, sub_size=16):
    sp = panel(s, x, y, w, h, name=head)
    tf = sp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.12)
    tf.margin_top = tf.margin_bottom = Inches(0.05)
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    _runs(tf.paragraphs[0], head, size, c, True, None)
    if sub:
        p = tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        _runs(p, sub, sub_size, TEXT, False, None)
    return sp


def cards(s, items, cols, y=1.65, h=2.0, gap=0.3):
    """Grid of cards, each with a colored heading and one short line."""
    w = (12.13 - gap * (cols - 1)) / cols
    for i, (head, body, c) in enumerate(items):
        sp = panel(s, 0.6 + (i % cols) * (w + gap), y + (i // cols) * (h + gap), w, h, name=head)
        tf = sp.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.TOP
        tf.margin_left = tf.margin_right = Inches(0.3)
        tf.margin_top = Inches(0.4)
        tf.paragraphs[0].alignment = PP_ALIGN.LEFT
        tf.paragraphs[0].space_after = Pt(6)
        _runs(tf.paragraphs[0], head, 24, c, True, None)
        p = tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        _runs(p, body, 20, TEXT, False, None)


def arrow(s, x1, y1, x2, y2):
    cx = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    color(cx.line.color, MUTED)
    cx.line.width = Pt(1.75)
    cx.name = "Flow arrow"
    etree.SubElement(cx.line._get_or_add_ln(), qn("a:tailEnd")).set("type", "triangle")


def hide_dates(name, im):
    """Cover the dates in a copy of a screenshot (evidence/ keeps the originals). Positions are for the sizes checked here."""
    if name == "11-admin.png":  # drop "12/17/2026, " and keep the time
        assert im.size == (2100, 1290), "11-admin.png changed size: check the date positions"
        times = im.crop((304, 424, 412, 1290))
        im.paste(im.crop((460, 424, 461, 1290)).resize((227, 866)), (185, 424))
        im.paste(times, (191, 424))
    elif name == "13-stix-response.png":  # created, modified, valid_from
        assert im.size == (1931, 840), "13-stix-response.png changed size: check the date positions"
        d = ImageDraw.Draw(im)
        for left, right, mid in ((305, 587, 291), (315, 597, 312), (335, 617, 438)):
            d.rounded_rectangle((left - 1, mid - 9, right + 1, mid + 8), 4, fill=(92, 92, 92))


def pic(s, name, x, y, w, crop=None, alt=""):
    """Screenshot at width w; crop=(left, top, right, bottom) in image pixels. Returns height."""
    src = str(EV / name)
    iw, ih = Image.open(src).size
    l, t, r, b = crop or (0, 0, iw, ih)
    h = w * (b - t) / (r - l)
    if name in ("11-admin.png", "13-stix-response.png"):
        im = Image.open(src).convert("RGB")
        hide_dates(name, im)
        src = io.BytesIO()
        im.crop((l, t, r, b)).save(src, "PNG")  # cut for real: the part outside the crop has a date too
        l, t, r, b, iw, ih = 0, 0, r - l, b - t, r - l, b - t
    p = s.shapes.add_picture(src, Inches(x), Inches(y), Inches(w), Inches(h))
    p.crop_left, p.crop_top, p.crop_right, p.crop_bottom = l / iw, t / ih, 1 - r / iw, 1 - b / ih
    color(p.line.color, BORDER)
    p.line.width = Pt(1)
    p.name = "Screenshot " + name
    p._element.nvPicPr.cNvPr.set("descr", alt)
    return h


def caption(s, x, y, w, t):
    text(s, x, y, w, 0.3, t, 14, MUTED, name="Caption")


def table(s, x, y, widths, rows, size=13, row_h=0.4, head_h=0.38, status_col=None, mono_cols=(), center_cols=()):
    g = s.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)),
                           Inches(head_h + row_h * (len(rows) - 1)))
    g.name = "Table"
    tb = g.table
    tp = tb._tbl.tblPr
    tp.attrib.clear()
    tp.set("firstRow", "1")
    sid = tp.find(qn("a:tableStyleId"))
    if sid is not None:
        sid.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"
    for i, w in enumerate(widths):
        tb.columns[i].width = Inches(w)
    for ri, row in enumerate(rows):
        tb.rows[ri].height = Inches(head_h if ri == 0 else row_h)
        for ci, val in enumerate(row):
            c = tb.cell(ri, ci)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.margin_left = c.margin_right = Inches(0.1)
            c.margin_top = c.margin_bottom = Inches(0.03)
            c.fill.solid()
            color(c.fill.fore_color, HEADROW if ri == 0 else PANEL)
            ln = etree.Element(qn("a:lnB"))
            ln.set("w", "9525")
            etree.SubElement(etree.SubElement(ln, qn("a:solidFill")), qn("a:srgbClr")).set("val", str(BORDER))
            c._tc.get_or_add_tcPr().insert(0, ln)
            p = c.text_frame.paragraphs[0]
            if ci in center_cols:
                p.alignment = PP_ALIGN.CENTER
            if ri == 0:
                _runs(p, val, size, TEXT, True, None)
            elif ci == status_col:
                _runs(p, val, size, STATUS.get(val, TEXT), True, None)
            else:
                _runs(p, val, size, TEXT, ci == 0, MONO if ci in mono_cols else None)


def stat(s, x, y, w, num, label, c):
    panel(s, x, y, w, 1.9, name=label)
    text(s, x, y + 0.2, w, 1.0, str(num), 54, c, bold=True, font="+mj-lt", align=PP_ALIGN.CENTER)
    text(s, x, y + 1.25, w, 0.4, label, 20, TEXT, align=PP_ALIGN.CENTER)


FULL = (0, 0, 2100, 1290)
V, ST, AR, M, O = R["volume"], R["stats"], R["at_rest"], R["monitoring"], R["by_org"]
FIX = ("To fix: ", {"bold": True, "color": AMBER})
OK = [("Passed", {"color": GREEN, "bold": True})]
CARD = (765, 243, 1335, 1043)           # the sign-in card inside the login screenshots
TASKS = [
    ("Platform selection and architecture", "Choose open-source tools and design a platform that can grow."),
    ("Data sharing agreements and governance", "Set the rules for who can share, what they can share and how it is handled."),
    ("Threat data collection and analysis", "Collect threat data, clean it and find links automatically."),
    ("Standard formats and interoperability", "Use common formats so other security tools can read the data."),
    ("Data protection", "Keep data safe when it is stored, sent and shared."),
    ("Authentication and access control", "Make sure the right people can sign in and use the right features."),
    ("Integration and collaboration", "Connect security tools and help teams work together."),
    ("Monitoring and reporting", "Record activity, spot suspicious behavior and show the results."),
    ("Compliance and documentation", "Follow security and privacy standards, and prepare for audits."),
]


def state(t):
    good = {"Done", "Running", "Working", "Yes"}
    bad = {"Not built", "No", "Rejected"}
    return [(t, {"bold": True, "color": GREEN if t in good else RED if t in bad else AMBER})]


def task(n):
    name, what = TASKS[n - 1]
    section(f"Task {n}: {name}")
    s = divider(f"Task {n} of {len(TASKS)}", name, what)
    for i in range(1, len(TASKS) + 1):
        dot = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.8 + (i - 1) * 0.75), Inches(5.35), Inches(0.5), Inches(0.5))
        dot.name = f"Progress {i}"
        dot.shadow.inherit = False
        fill(dot, CYAN if i == n else PANEL)
        color(dot.line.color, CYAN if i == n else BORDER)
        tf = dot.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.paragraphs[0].alignment = PP_ALIGN.CENTER
        _runs(tf.paragraphs[0], str(i), 14, BG if i == n else MUTED, True, None)


def pic_left(title, name, crop, alt, items, w=7.5, note=None, cap=None):
    """Screenshot on the left, a few short points on the right."""
    s = slide(title, items, (0.6 + w + 0.45, 1.65, 12.13 - w - 0.45, 4.9), note)
    h = pic(s, name, 0.6, 1.65, w, crop, alt)
    if cap:
        caption(s, 0.6, 1.65 + h + 0.1, w, cap)
    return s


def code(s, y, lines, size=14):
    panel(s, 0.6, y, 12.13, 0.4 + 0.27 * len(lines), name="Sample")
    text(s, 0.85, y + 0.2, 11.65, 0.27 * len(lines), lines, size, GREEN, font=MONO)


# ================================================================== introduction
section("Introduction")
s = prs.slides.add_slide(L_TITLE)
s.shapes.title.text = "DARK-TISP"
s.placeholders[1].text = "Implementing Security Measures within a Threat Intelligence Sharing Platform"
sections[-1][1].append(s.slide_id)
text(s, 0.7, 4.95, 5.1, 0.9, ["Project report"], 16, CYAN, gap=4)
pic(s, "07-overview.png", 6.3, 1.65, 6.45, FULL, "DARK-TISP overview dashboard with counts and charts")

pic_left("What is DARK-TISP?", "01-login.png", (300, 200, 1800, 1100), "DARK-TISP sign-in page", [
    "A web platform for sharing threat data between organizations",
    "It collects signs of attacks, such as harmful IP addresses, domains and files",
    "It cleans, scores and links this data",
    "It shares the data in standard formats"], w=7.0)

s = slide("Project objectives")
cards(s, [("Scalable platform", "Modular design that can grow", BLUE), ("Trust and access", "Agreements, user roles and trust scores", PURPLE),
          ("Automated analysis", "Find and connect threats quickly", GREEN), ("Standard formats", "Work with common security tools", CYAN),
          ("Data protection", "Encryption, anonymization and compliance", AMBER), ("Monitoring", "Activity records, reports and teamwork", RED)], 3, h=2.2)

s = slide("The nine project tasks")
for i, (name, _) in enumerate(TASKS):
    x, y = 0.6 + (i % 3) * 4.14, 1.65 + (i // 3) * 1.65
    panel(s, x, y, 3.85, 1.35, name=name)
    text(s, x + 0.2, y, 0.6, 1.35, str(i + 1), 34, CYAN, bold=True, font="+mj-lt", anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.85, y, 2.85, 1.35, name, 18, anchor=MSO_ANCHOR.MIDDLE)

s = slide("Project result", note="The 21 requirements come from the nine tasks in the project brief. The lists at the end of this report show the status of each one.")
for i, (n, label, c) in enumerate([(COUNT[DONE], "requirements done", GREEN), (COUNT[PART], "partly done", AMBER), (COUNT[NOT], "not built", RED)]):
    stat(s, 0.6 + i * 4.14, 1.65, 3.85, n, label, c)
text(s, 0.6, 4.0, 12.1, 2.2, [
    f"The project brief has {len(REQS)} requirements",
    "DARK-TISP works as a test platform",
    "Some security gaps must be closed before real data is used"], 22, gap=12, bullet=True)

# ================================================================== task 1
task(1)
s = slide("Why a custom platform?")
cards(s, [("Open source", "Built with free, open-source software", GREEN), ("Simple setup", "Runs on one computer with no other services", CYAN),
          ("All in one place", "Submit, analyze and share in the same tool", BLUE), ("Can be extended", "Connectors are written for other tools, but not connected yet", AMBER)], 2, h=2.2)

s = slide("Recommended tools", note="TheHive 5 is a commercial product, so an open-source alternative should be chosen before connecting it. Yeti has no connector.")
table(s, 0.6, 1.65, [2.9, 6.1, 3.13], [
    ["Tool", "Purpose", "Status"],
    ["STIX/TAXII", "Share data in a standard format", state("Running")],
    ["MISP", "Share threat intelligence", state("Not connected")],
    ["OpenCTI", "Show links between threats", state("Not connected")],
    ["TheHive", "Manage security incidents", state("Not connected")],
    ["Elastic Stack", "Search and display data", state("Not connected")],
    ["Yeti", "Store threat intelligence", state("Not built")]], 18, row_h=0.62, head_h=0.55)

s = slide("Platform architecture", note="FastAPI and Uvicorn run the API and dashboard. SQLite is used on this PC; PostgreSQL is used in the container setup.")
box(s, 3.6, 1.6, 6.13, 0.85, "Users and partner systems", None, TEXT, 20)
arrow(s, 6.67, 2.45, 6.67, 2.85)
box(s, 0.6, 2.85, 12.13, 0.85, "Web dashboard and API", None, BLUE, 20)
for i, (h, c) in enumerate([("Security", PURPLE), ("Collection", CYAN), ("Analysis", GREEN), ("Sharing", AMBER)]):
    x = 0.6 + i * 3.11
    arrow(s, x + 1.4, 3.7, x + 1.4, 4.1)
    box(s, x, 4.1, 2.8, 0.95, h, None, c, 20)
    arrow(s, x + 1.4, 5.05, x + 1.4, 5.45)
box(s, 0.6, 5.45, 12.13, 0.85, "Database", None, BLUE, 20)

s = slide("The four main modules")
cards(s, [("Security", "Controls sign-in and roles, encrypts data and records activity", PURPLE), ("Collection", "Accepts threat data and puts it in a standard form", CYAN),
          ("Analysis", "Scores each threat and finds links between threats", GREEN), ("Sharing", "Checks the sharing level, then exports the data", AMBER)], 2, h=2.2)

s = slide("How data moves through the platform")
steps = [("1  Submit", "A user enters threat data", CYAN), ("2  Clean", "The format is corrected", CYAN), ("3  Score", "A threat score is given", GREEN),
         ("4  Store", "Sensitive fields are encrypted", PURPLE), ("5  Link", "Related threats are found", GREEN), ("6  Share", "Data is exported to partners", AMBER)]
for i, (h, d, c) in enumerate(steps):
    x, y = 0.6 + (i % 3) * 4.24, 1.75 + (i // 3) * 2.3
    box(s, x, y, 3.65, 1.75, h, d, c, 24, 18)
    if i % 3 < 2:
        arrow(s, x + 3.65, y + 0.875, x + 4.24, y + 0.875)

pic_left("Platform API", "12-api-docs.png", (0, 60, 2075, 1290), "DARK-TISP API documentation page", [
    "Other programs can connect through the API",
    "The platform creates this help page automatically",
    "Most actions need the user to sign in first"], w=7.5, cap="API help page at http://localhost:8080/docs")

s = slide("Deployment options", note="The container setup is in docker-compose.yml in the project folder. It still has to be started and tested.")
cards(s, [("Single computer", "For demos, training and testing", GREEN), ("Containers", "For a shared test environment, with PostgreSQL", AMBER),
          ("Containers with HTTPS", "For production, with Caddy", AMBER)], 3, h=2.2)
for i, t in enumerate(["Running", "Not tested yet", "Not tested yet"]):
    text(s, 0.6 + i * 4.14, 4.05, 3.85, 0.4, [state(t)], 20, align=PP_ALIGN.CENTER)

s = slide("Speed test", note="The analysis compares indicators in pairs, so its time grows much faster than the amount of data.")
for i, (n, label, c) in enumerate([(f"{V['ingest_s']} s", "to load 2,000 indicators", GREEN), (f"{V['search_ms']} ms", "to search them", GREEN), (f"{V['analysis_s']} s", "to analyze them", AMBER)]):
    stat(s, 0.6 + i * 4.14, 1.65, 3.85, n, label, c)
text(s, 0.6, 4.0, 12.1, 2, [
    "Loading and searching are fast",
    [FIX, "the analysis must be made faster before large amounts of data are used"]], 22, gap=12, bullet=True)

# ================================================================== task 2
task(2)
s = slide("Agreement templates")
cards(s, [("Terms of use", "How members may use and share the data", BLUE), ("Data processing terms", "Who is responsible for personal data", PURPLE),
          ("Privacy policy", "What is stored, why and for how long", CYAN), ("Governance rules", "How members join, decide and solve disputes", GREEN)], 2, h=1.95)
text(s, 0.6, 6.15, 12.1, 0.45, [[("Next step: ", {"bold": True, "color": AMBER}), "all organizations must review and sign these documents before real use."]], 18)

s = slide("Sharing levels (TLP)", note="TLP means Traffic Light Protocol. AMBER is currently published in the TAXII feed, and that feed does not check who is reading it.")
table(s, 0.6, 1.65, [1.8, 5.2, 2.75, 2.38], [
    ["Level", "Meaning", "In export files", "In TAXII feed"],
    [[("RED", {"bold": True, "color": RED})], "Named people only", "No", "No"],
    [[("AMBER", {"bold": True, "color": AMBER})], "Limited sharing", "No", "Yes"],
    [[("GREEN", {"bold": True, "color": GREEN})], "Shared with the community", "Yes", "Yes"],
    [[("WHITE", {"bold": True})], "Open to everyone", "Yes", "Yes"]], 18, row_h=0.7, head_h=0.6)
text(s, 0.6, 5.5, 12.1, 0.5, [[FIX, "AMBER data should not be in the TAXII feed."]], 20)

s = slide("User roles")
cards(s, [("Viewer", "Reads threat data", BLUE), ("Contributor", "Reads and submits threat data", CYAN),
          ("Analyst", "Also runs analysis and exports data", GREEN), ("Administrator", "Also manages users and reads the activity log", PURPLE)], 2, h=2.2)

s = slide("Trust model", [
    "Each sharing group has a trust score from 0 to 100",
    "The example group has a score of 80 and three organizations",
    [FIX, "new submissions do not use the group score yet"]], (6.0, 1.75, 6.73, 4.5),
    note="New submissions always use a fixed source trust of 50.")
panel(s, 0.6, 1.65, 4.85, 3.4, name="Example group")
text(s, 0.6, 1.95, 4.85, 1.6, "80", 88, GREEN, bold=True, font="+mj-lt", align=PP_ALIGN.CENTER)
text(s, 0.6, 3.75, 4.85, 0.9, ["Trusted Partners", [("example sharing group", {"color": MUTED, "size": 16})]], 22, bold=True, align=PP_ALIGN.CENTER)

# ================================================================== task 3
task(3)
pic_left("Submitting an indicator", "05-submit-before.png", (172, 128, 1057, 700), "Submit form with a phishing link entered", [
    "Enter the harmful link, IP address, domain or file hash",
    "Add a description and tags",
    "Choose the sharing level and confidence",
    "Click Add Indicator"], w=7.2, cap="An indicator is a sign of an attack, such as a harmful link")

s = slide("Automatic data cleaning", note="Security teams often write harmful links in a broken form so nobody clicks them by mistake. DARK-TISP restores the original form.")
table(s, 0.6, 1.65, [5.6, 5.0, 1.53], [
    ["What the user enters", "What DARK-TISP stores", "Type"],
    ["hxxp://invoice-portal[.]example/login", "http://invoice-portal.example/login", "Link"],
    ["185[.]220[.]101[.]45", "185.220.101.45", "IP"],
    ["MALICIOUS-Update.Example", "malicious-update.example", "Domain"],
    ["billing[@]invoice-portal.example", "billing@invoice-portal.example", "Email"]], 18, row_h=0.72, head_h=0.6)
text(s, 0.6, 5.55, 12.1, 0.8, "The type is found automatically. Many indicators can also be loaded at once from a file.", 20)

s = slide("Stored indicators")
h = pic(s, "08-indicators.png", 0.6, 1.65, 12.13, (172, 810, 1908, 1275), "Table of stored indicators with type, value, sharing level, score, tags and source")
text(s, 0.6, 1.65 + h + 0.3, 12.1, 1.0, "Each row shows the type, value, sharing level, confidence, threat score, tags and source.", 20)

s = slide("Threat score", note="Score = 60% of confidence + 40% of source trust + points for severe tags. The score then falls slowly over 90 days. Example: cdn.invoice-portal.example, confidence 45, trust 50, tag phishing.")
parts = [("27", "Confidence", "60% of 45", CYAN), ("20", "Source trust", "40% of 50", PURPLE), ("10", "Tag", "phishing", AMBER), ("57", "Threat score", "out of 100", GREEN)]
for i, (n, label, d, c) in enumerate(parts):
    x = 0.6 + i * 3.16
    panel(s, x, 1.65, 2.65, 2.4, name=label)
    text(s, x, 1.8, 2.65, 1.0, n, 54, c, bold=True, font="+mj-lt", align=PP_ALIGN.CENTER)
    text(s, x, 2.95, 2.65, 0.9, [[(label, {"bold": True})], [(d, {"color": MUTED, "size": 16})]], 20, align=PP_ALIGN.CENTER)
    if i < 3:
        text(s, x + 2.65, 2.35, 0.51, 0.8, "+" if i < 2 else "=", 32, TEXT, bold=True, align=PP_ALIGN.CENTER)
text(s, 0.6, 4.5, 12.1, 1.9, [
    "The score shows which threats need attention first",
    "A score of 70 or more means high threat",
    "The score goes down as the data gets older"], 20, gap=10, bullet=True)

pic_left("Finding related threats", "09-analysis.png", (163, 110, 1915, 1290), "Analysis page with counts and the list of linked indicators", [
    f"The analysis found {R['correlations']} links in the test data",
    "It links threats with the same tags, event, network or domain",
    "It also shows the most common tags and the highest threats"], w=7.2,
    note=f"In the test, {R['correlation_reasons']['shared tags']} links came from shared tags and {R['correlation_reasons']['same parent domain']} from the same parent domain.")

s = slide("Malware samples and YARA rules", note="A YARA rule describes patterns that identify a malware family.")
cards(s, [("File hashes", "MD5, SHA-1 and SHA-256 can be stored", GREEN), ("Malware samples", "Sample files cannot be uploaded yet", RED),
          ("YARA rules", "Rules cannot be stored yet", RED)], 3, h=2.0)
for i, t in enumerate(["Working", "Not built", "Not built"]):
    text(s, 0.6 + i * 4.14, 3.85, 3.85, 0.4, [state(t)], 20, align=PP_ALIGN.CENTER)
text(s, 0.6, 4.9, 12.1, 0.9, [[("Next step: ", {"bold": True, "color": AMBER}), "the brief asks for all three, so add safe sample storage and YARA rule upload."]], 20)

# ================================================================== task 4
task(4)
pic_left("STIX 2.1 export", "13-stix-response.png", (125, 103, 1000, 700), "STIX 2.1 data returned by DARK-TISP", [
    "STIX is a standard format for threat data",
    f"{R['stix_objects']} indicators were exported in the test",
    "RED and AMBER data was left out",
    "Each item keeps its TLP label"], w=7.3)

s = slide("TAXII feed", note=f"Downloads use the STIX content type, but TAXII 2.1 clients expect application/taxii+json;version=2.1. Without signing in, {R['taxii']['objects']} of the {ST['total_indicators']} test indicators could be read.")
table(s, 0.6, 1.65, [8.6, 3.53], [
    ["Test with a standard TAXII program", "Result"],
    ["Find the server", OK], ["List the collections", OK], ["Download the indicators", state("Rejected")]], 18, row_h=0.62, head_h=0.58)
text(s, 0.6, 4.5, 12.1, 2.0, [
    "TAXII lets partner systems collect data automatically",
    [FIX, "correct the download format"],
    [FIX, "require sign-in, because anyone who reaches the server can read the feed"]], 20, gap=10, bullet=True)

s = slide("Export for Splunk (SIEM)")
code(s, 1.65, R["splunk"]["sample"], 16)
text(s, 0.6, 3.6, 12.1, 2.4, [
    "A SIEM collects and searches security logs",
    f"DARK-TISP creates a CSV file, with {R['splunk']['rows']} indicators in the test",
    "Splunk can use this file to look for known threats",
    "Not yet tested in a live Splunk system"], 20, gap=10, bullet=True)

s = slide("Export for Suricata (IDS/IPS)")
r0, r1 = R["suricata"]["sample"][0].split("; ", 1)
code(s, 1.65, [r0 + ";", "    " + r1])
text(s, 0.6, 3.1, 12.1, 2.4, [
    "An IDS/IPS watches network traffic and can block attacks",
    f"DARK-TISP created {R['suricata']['rules']} detection rules in the test",
    "The rules cover IP addresses, domains and links",
    "Not yet tested in a live Suricata system"], 20, gap=10, bullet=True)

s = slide("Export for SOAR tools")
code(s, 1.65, ['{"source": "dark-tisp", "event": "Simulation", "indicator_count": %d,' % R["soar"]["indicator_count"],
               ' "indicators": [{"source_org": "%s",' % R["soar"]["sample_source"], '                 "is_anonymized": true, ...}]}'], 16)
text(s, 0.6, 3.4, 12.1, 2.4, [
    "A SOAR tool responds to threats automatically",
    "DARK-TISP creates a JSON file for it",
    "The name of the source organization is hidden",
    "Not yet tested in a live SOAR tool"], 20, gap=10, bullet=True)

# ================================================================== task 5
task(5)
s = slide("Encryption of stored data", note="DARK-TISP uses AES-256-GCM. The values on this slide were read directly from the test database.")
table(s, 0.6, 1.65, [3.4, 8.73], [["Field", "What is stored in the database"], ["Analyst notes", AR["sensitive_context"]], ["MFA secret", AR["mfa_secret"]]],
      18, row_h=0.7, head_h=0.58, mono_cols=(1,))
text(s, 0.6, 4.1, 12.1, 2.2, [
    "Sensitive fields are encrypted with AES-256",
    "The original text was not found in the database",
    "Other fields, such as the indicator value, are not encrypted"], 20, gap=10, bullet=True)

s = slide("Encryption during transfer")
for i, (h, d, c) in enumerate([("User", "Web browser", TEXT), ("Caddy", "Adds HTTPS", GREEN), ("DARK-TISP", "Handles the request", BLUE)]):
    x = 0.6 + i * 4.49
    box(s, x, 1.65, 3.15, 1.3, h, d, c, 22, 18)
    if i < 2:
        arrow(s, x + 3.15, 2.3, x + 4.49, 2.3)
text(s, 0.6, 3.6, 12.1, 2.6, [
    "HTTPS (TLS) protects data while it is sent",
    "The HTTPS setup is written but not running yet",
    "Today the platform uses HTTP and accepts connections from this computer only",
    [FIX, "turn on HTTPS before other people connect"]], 20, gap=10, bullet=True)

s = slide("Anonymization")
table(s, 0.6, 1.65, [2.6, 4.6, 4.93], [
    ["Field", "Before", "After"],
    ["Organization", "DEMO-SOC", pseudonymize("DEMO-SOC")],
    ["Description", "contact soc@demo-soc.org", "contact [redacted-email]"],
    ["Analyst notes", "Encrypted notes", "Removed"]], 18, row_h=0.72, head_h=0.6)
text(s, 0.6, 4.75, 12.1, 1.4, [
    "The name of the organization is replaced with a code",
    "Partners can use the data without knowing who sent it"], 20, gap=10, bullet=True)

s = slide("Where anonymization is used")
table(s, 0.6, 1.65, [5.4, 3.5, 3.23], [
    ["Output", "Organization hidden", "Emails removed"],
    ["SOAR export and connectors", state("Yes"), state("Yes")],
    ["STIX export", state("Yes"), state("No")],
    ["TAXII feed", state("Yes"), state("No")]], 18, row_h=0.72, head_h=0.6)
text(s, 0.6, 4.75, 12.1, 0.9, [[FIX, "remove email addresses from the STIX and TAXII descriptions."]], 20)

# ================================================================== task 6
task(6)


def login_slide(title, name, alt, items, note=None):
    s = slide(title, items, (4.9, 1.75, 7.83, 4.5), note)
    pic(s, name, 0.6, 1.65, 3.5, CARD, alt)


login_slide("Multi-factor authentication (MFA)", "02-mfa-prompt.png", "Sign-in form asking for an MFA code", [
    "The user enters a password and a 6-digit code",
    "The code comes from the Aegis app",
    "MFA is required for every account",
    "A stolen password alone is not enough"],
    note="The codes come from Aegis, a free and open-source app for Android. Any other TOTP app also works.")

s = slide("How MFA works", note="This is called TOTP. The phone and the server share a secret key and both work out the same code from the current time.")
for i, (h, d, c) in enumerate([("1  Password", "Something you know", CYAN), ("2  Aegis code", "Something you have", PURPLE), ("3  Access", "The dashboard opens", GREEN)]):
    x = 0.6 + i * 4.49
    box(s, x, 1.65, 3.15, 1.5, h, d, c, 24, 18)
    if i < 2:
        arrow(s, x + 3.15, 2.4, x + 4.49, 2.4)
text(s, 0.6, 3.8, 12.1, 2.4, [
    "Both steps are needed every time a user signs in",
    "The code changes every 30 seconds",
    "Aegis creates the code on the phone, without an internet connection",
    "An attacker who has only the password cannot get in"], 20, gap=10, bullet=True)

s = slide("MFA settings", note="The setting is DARKTISP_REQUIRE_MFA=true in the .env file. Restart the platform after changing it.")
table(s, 0.6, 1.65, [5.6, 6.53], [
    ["Setting", "Value"],
    ["Who must use MFA", "Every account and every role"],
    ["Phone app", "Aegis, free and open source (Android)"],
    ["Type of code", "Time-based code (TOTP)"],
    ["Code", "6 digits, new every 30 seconds"],
    ["Time allowed for setup", "10 minutes"],
    ["Wrong attempts allowed", "5 within ten minutes"]], 18, row_h=0.65, head_h=0.58)

s = slide("How MFA is protected")
cards(s, [("Cannot be skipped", "No data opens until MFA is set up", GREEN), ("Cannot be replaced", "Only a reset lets a user link a new phone", CYAN),
          ("Secret is encrypted", "The MFA key is stored with AES-256", PURPLE), ("Guessing is blocked", "Wrong codes lock the account and raise an alert", AMBER)], 2, h=2.2)

s = slide("MFA test results", note="A password alone only opens the MFA setup page. Once MFA is on, only an administrator can reset it.")
table(s, 0.6, 1.65, [8.4, 3.73], [
    ["Test", "Result"],
    ["New user signs in with only a password", "Must set up MFA first"],
    ["New user tries to open data before MFA setup", "Refused"],
    ["User signs in without a code", "Code is requested"],
    ["User enters a wrong code", "Refused"],
    ["User enters the correct code", "Signed in"],
    ["Someone tries to replace a user\u2019s MFA", "Refused"]], 18, row_h=0.58, head_h=0.58)
text(s, 0.6, 6.05, 12.1, 0.45, f"All {R['accounts']['with_mfa']} of {R['accounts']['total']} test accounts had MFA turned on.", 20)

login_slide("Account lockout", "03-lockout.png", "Sign-in form showing that the account is temporarily locked", [
    "Five wrong passwords or codes within ten minutes lock the account",
    "The next attempt is blocked",
    "An alert is added to the activity log",
    "This slows down password guessing attacks"])

s = slide("What each role can do")


def mark(status):
    return state("Yes") if status < 300 else state("No")


table(s, 0.6, 1.65, [4.13, 1.9, 2.2, 1.95, 1.95], [["Action", "Viewer", "Contributor", "Analyst", "Admin"]] +
      [[k] + [mark(v[r]) for r in ("viewer", "contributor", "analyst", "admin")] for k, v in R["rbac"].items()],
      18, row_h=0.6, head_h=0.58, center_cols=(1, 2, 3, 4))
text(s, 0.6, 6.1, 12.1, 0.4, "Tested by using the platform with each role.", 18, MUTED)

pic_left("Example: action refused", "04-viewer-denied.png", (172, 128, 1057, 789), "A viewer's submission is refused", [
    "A viewer tried to submit an indicator",
    "The platform refused it",
    "The message says that the contributor role or higher is needed"], w=6.4)

s = slide("Access to other organizations\u2019 data")
box(s, 0.6, 1.65, 4.6, 1.5, "Viewer", "from PARTNER-B", BLUE, 24, 18)
box(s, 8.13, 1.65, 4.6, 1.5, "RED indicator", "from DEMO-SOC", RED, 24, 18)
arrow(s, 5.2, 2.4, 8.13, 2.4)
text(s, 5.2, 1.95, 2.93, 0.4, "could read", 18, AMBER, bold=True, align=PP_ALIGN.CENTER)
text(s, 0.6, 3.8, 12.1, 2.2, [
    "RED data is meant for named people only",
    "Roles control features, but not whose data a user can see",
    [FIX, "show users only the data they are allowed to see"]], 20, gap=10, bullet=True)

# ================================================================== task 7
task(7)
pic_left("Sharing page", "10-sharing.png", (175, 140, 1925, 957), "Sharing page with export buttons and connector list", [
    "Analysts download export files here",
    "The page also lists the connectors",
    "No outside tool is connected yet"], w=8.0)

s = slide("Tools that can be connected", note="The connectors have not been tested with live systems. TheHive 5 is commercial, so an open-source alternative should be chosen.")
cards(s, [("MISP", "Send and receive threat data", BLUE), ("OpenCTI", "Send data to show links between threats", PURPLE),
          ("TheHive", "Create a case for an incident", AMBER), ("Elastic Stack", "Send data for search and charts", GREEN)], 2, h=1.95)
text(s, 0.6, 6.15, 12.1, 0.45, [[("Status: ", {"bold": True, "color": AMBER}), "the code is written, but not tested with these tools."]], 18)

s = slide("How to connect a tool")
for i, t in enumerate(["Install the connector packages", "Add the tool\u2019s address and key to the settings file", "Restart DARK-TISP", "Open the Sharing page and click Push"]):
    y = 1.65 + i * 1.2
    panel(s, 0.6, y, 12.13, 0.95, name=f"Step {i + 1}")
    text(s, 0.9, y, 0.6, 0.95, str(i + 1), 30, CYAN, bold=True, font="+mj-lt", anchor=MSO_ANCHOR.MIDDLE)
    text(s, 1.6, y, 10.8, 0.95, t, 20, anchor=MSO_ANCHOR.MIDDLE)

s = slide("Collaboration features")
table(s, 0.6, 1.65, [4.2, 5.2, 2.73], [
    ["Feature", "Today", "Status"],
    ["Sharing groups", "Organizations can be grouped", state("Partly")],
    ["Case management", "Needs a connected case tool", state("Not connected")],
    ["Incident coordination", "Needs a connected case tool", state("Not connected")],
    ["Discussion forum", "No forum in the platform", state("Not built")]], 18, row_h=0.75, head_h=0.6)

# ================================================================== task 8
task(8)
pic_left("Activity log", "11-admin.png", (163, 117, 1915, 1290), "Admin page with failed sign-in counts and the activity log", [
    "The log shows who did what, and when",
    "It records sign-ins, submissions, analysis and file exports",
    "Only administrators can read it",
    [FIX, "also record TAXII and SOAR reads"]], w=7.2)

s = slide("Password attack test")
for i, (h, d, c) in enumerate([(str(M["failed_logins"]), "wrong passwords", AMBER), ("Locked", "account blocked", RED), (str(M["alerts"]), "alert raised", RED)]):
    x = 0.6 + i * 4.49
    box(s, x, 1.65, 3.15, 1.9, h, d, c, 40, 20)
    if i < 2:
        arrow(s, x + 3.15, 2.6, x + 4.49, 2.6)
text(s, 0.6, 4.2, 12.1, 2, [
    "We simulated an attacker guessing a password",
    "The platform blocked the attack and raised an alert",
    "Other unusual behavior, such as large exports, is not detected yet"], 20, gap=10, bullet=True)

pic_left("Dashboard", "07-overview.png", FULL, "Overview dashboard with counts and four charts", [
    f"{ST['total_indicators']} indicators in the test",
    f"{ST['high_threat_count']} are high threat",
    "Charts show threat level, type, sharing level and top tags"], w=7.9)

s = slide("Dashboard reports")
table(s, 0.6, 1.65, [4.2, 5.2, 2.73], [
    ["Report", "Today", "Status"],
    ["Threat severity", "Low, medium and high chart", state("Done")],
    ["Report downloads", "STIX, Splunk and Suricata files", state("Done")],
    ["Sharing trends", "Current totals, no change over time", state("Partly")],
    ["Source reliability", "No chart yet", state("Not built")]], 18, row_h=0.75, head_h=0.6)

# ================================================================== task 9
task(9)
s = slide("GDPR")
table(s, 0.6, 1.65, [4.5, 4.1, 3.53], [
    ["Requirement", "DARK-TISP control", "Still needed"],
    ["Use less personal data (Art. 5)", "Anonymization", "Cover all exports"],
    ["Keep data secure (Art. 32)", "Roles, MFA, encryption", "Use HTTPS"],
    ["Keep records (Art. 30)", "Activity log", "Record all data reads"],
    ["Report breaches (Art. 33)", "Sign-in alerts, agreement terms", "Test the process"]], 18, row_h=0.75, head_h=0.6)

s = slide("ISO/IEC 27001")
table(s, 0.6, 1.65, [4.5, 4.1, 3.53], [
    ["Control", "DARK-TISP control", "Still needed"],
    ["Access control (A.5.15)", "Four user roles", "Limit data by organization"],
    ["Secure sign-in (A.8.5)", "MFA for all, account lockout", "Nothing open"],
    ["Encryption (A.8.24)", "AES-256 for sensitive fields", "Use HTTPS"],
    ["Logging (A.8.15, A.8.16)", "Activity log and alerts", "Record all data reads"],
    ["Agreements (A.5.19, A.5.20)", "Agreement templates", "Signatures"]], 18, row_h=0.7, head_h=0.6)

s = slide("NIST Cybersecurity Framework")
cards(s, [("Govern", "Agreements and roles", BLUE), ("Identify", "Shared threat data and scores", CYAN), ("Protect", "Roles, MFA and encryption", PURPLE),
          ("Detect", "Analysis and sign-in alerts", AMBER), ("Respond", "Exports for response tools", RED), ("Recover", "Written backup and setup steps", GREEN)], 3, h=2.0)
text(s, 0.6, 6.2, 12.1, 0.4, "This mapping is a self-assessment, not a certification.", 18, MUTED)

s = slide("Governance documents")
cards(s, [("Governance framework", "Roles, member approval and yearly review", BLUE), ("Privacy policy", "How personal data is handled", PURPLE),
          ("Compliance mapping", "GDPR, ISO 27001 and NIST", CYAN), ("Audit checklist", "Checks to complete before an audit", GREEN)], 2, h=2.2)

# ================================================================== testing
section("Testing")
divider("Testing", "Simulated test with three organizations", "The project brief asks for a test in a simulated environment.")
s = slide("Test organizations", note="The test ran on 17 December 2026 on a temporary server with its own database. No real data was used.")
for i, (org, d, c) in enumerate([("DEMO-SOC", "Administrator and analyst", BLUE), ("PARTNER-A", "Contributor and viewer", PURPLE), ("PARTNER-B", "Analyst and viewer", GREEN)]):
    x = 0.6 + i * 4.14
    panel(s, x, 1.65, 3.85, 3.0, name=org)
    text(s, x, 1.9, 3.85, 0.45, org, 22, c, bold=True, align=PP_ALIGN.CENTER)
    text(s, x, 2.4, 3.85, 0.95, str(O[org]), 54, TEXT, bold=True, font="+mj-lt", align=PP_ALIGN.CENTER)
    text(s, x, 3.45, 3.85, 0.9, ["indicators", [(d, {"color": MUTED, "size": 16})]], 18, align=PP_ALIGN.CENTER)
text(s, 0.6, 5.2, 12.1, 0.9, "All three organizations used the same test server. No real data was used.", 20)

s = slide("What worked")
table(s, 0.6, 1.65, [9.6, 2.53], [
    ["Test", "Result"],
    ["All users had to set up MFA", OK],
    [f"PARTNER-B loaded {R['bulk']['ingested']} indicators from a file", OK],
    ["Related threats from two organizations were linked", OK],
    ["The STIX export left out RED and AMBER data", OK],
    ["The password attack was blocked", OK],
    ["20 automatic software tests", OK]], 18, row_h=0.62, head_h=0.58)

s = slide("Problems found")
for i, (h, d) in enumerate([("Data is not separated", "Any signed-in user can see RED data from other organizations"),
                            ("The TAXII feed is open", "It can be read without signing in"),
                            ("TAXII downloads fail", "Standard TAXII programs reject the download format")]):
    y = 1.65 + i * 1.6
    panel(s, 0.6, y, 12.13, 1.3, name=h)
    text(s, 0.9, y + 0.2, 11.5, 0.95, [[(h, {"bold": True, "color": RED, "size": 22})], d], 18, gap=4)

# ================================================================== installation and user guide
section("Installation and user guide")
divider("User guide", "Installation and user training", "How to install, start and use DARK-TISP.")


s = slide("Installation", note="The package is DARK-TISP.zip. Run the installer from the extracted folder, not from inside the zip file. Python 3.10 or later is needed. Installation-Guide.pdf in the same folder shows every step with pictures, and also how to install by hand.")
for i, (h, d) in enumerate([("Extract the zip file", "Right-click DARK-TISP.zip and choose Extract All"),
                            ("Run the installer", "Open the DARK-TISP folder and double-click install.py"),
                            ("Sign in", "The sign-in page opens in the browser when the installer finishes")]):
    y = 1.65 + i * 1.4
    panel(s, 0.6, y, 12.13, 1.15, name=h)
    text(s, 0.9, y + 0.15, 11.5, 0.9, [[(f"{i + 1}  ", {"bold": True, "color": CYAN, "size": 22}), (h, {"bold": True, "size": 22})], d], 18, gap=4)
text(s, 0.6, 5.9, 12.1, 0.8, "Python 3.10 or later is needed. Installation-Guide.pdf shows each step with pictures.", 18, MUTED)

s = slide("What the installer does", note="The installer works only inside the DARK-TISP folder. It can be run again at any time and keeps the settings, accounts and data. If something is missing, it stops and says what to do.")
table(s, 0.6, 1.65, [1.5, 10.63], [["Step", "What happens"],
    ["1", "Checks that Python is installed"], ["2", "Creates a separate Python environment"], ["3", "Installs the packages the tool needs"],
    ["4", "Creates the settings file with new secret keys"], ["5", "Adds the default accounts and example data"]], 18, row_h=0.65, head_h=0.58)
text(s, 0.6, 5.85, 12.1, 0.8, "It can be run again. Settings, accounts and data are kept.", 18, MUTED)

s = slide("Default user names and passwords", note="These accounts are created by the installer. They are the same on every new installation, so anyone who reads this report knows them. The platform has no change-password feature yet. An administrator can create new accounts and disable old ones on the API help page (/docs).")
table(s, 0.6, 1.65, [3.0, 3.0, 3.9, 2.23], [["Role", "User name", "Password", "Organization"]] +
      [[{"admin": "Administrator"}.get(role.value, role.value.capitalize()), user, pw, org] for user, _, pw, role, org in DEMO_USERS],
      18, row_h=0.72, head_h=0.6, mono_cols=(1, 2))
text(s, 0.6, 5.5, 12.1, 1.0, [
    "The installer creates these four accounts. Each one sets up MFA at the first sign-in.",
    [("Important: ", {"bold": True, "color": RED}), "they are for testing only. Before real use, create new accounts and disable these."]], 20, gap=8)

s = slide("Starting and stopping DARK-TISP", note="Double-click dark-tisp.py to start the tool. For the other commands, open PowerShell in the DARK-TISP folder. After the computer restarts, start the server again.")
table(s, 0.6, 1.65, [5.0, 7.13], [
    ["Command", "What it does"], ["python dark-tisp.py start", "Starts the platform"], ["python dark-tisp.py open", "Opens it in the browser"],
    ["python dark-tisp.py status", "Shows if it is running"], ["python dark-tisp.py logs", "Shows recent messages"], ["python dark-tisp.py stop", "Stops the platform"]],
      18, row_h=0.65, head_h=0.58, mono_cols=(0,))
text(s, 0.6, 5.85, 12.1, 0.8, "Run the commands in the DARK-TISP folder. A double-click on dark-tisp.py also starts the platform.", 18, MUTED)

pic_left("Signing in", "01-login.png", (300, 200, 1800, 1100), "DARK-TISP sign-in page", [
    "Open http://localhost:8080/ui",
    "Enter a default user name and password from the list, or your own",
    "First time: set up MFA (next page)",
    "After that: enter the 6-digit code from Aegis",
    "Use new accounts, not the default ones, for real work"], w=7.0)

s = slide("MFA setup 1: prepare the phone")
for i, t in enumerate(["Install Aegis Authenticator from Google Play or F-Droid", "Open Aegis and set a password for the app", "Make a backup in Aegis after adding your accounts"]):
    y = 1.65 + i * 1.2
    panel(s, 0.6, y, 12.13, 0.95, name=f"Step {i + 1}")
    text(s, 0.9, y, 0.6, 0.95, str(i + 1), 30, CYAN, bold=True, font="+mj-lt", anchor=MSO_ANCHOR.MIDDLE)
    text(s, 1.6, y, 10.8, 0.95, t, 20, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.6, 5.5, 12.1, 0.45, "Aegis is for Android. Other phones can use any app that supports TOTP codes.", 18, MUTED)

s = slide("MFA setup 2: scan the QR code", [
    "Sign in to DARK-TISP with your user name and password",
    "A QR code appears on the screen",
    "In Aegis, tap + and choose Scan QR code",
    "Point the phone at the screen",
    "Save the entry in Aegis"], (6.1, 1.75, 6.63, 4.8),
    note="The QR code on this slide belongs to a deleted test account. Every account gets its own code.")
pic(s, "14-mfa-setup.png", 0.6, 1.65, 4.85, (775, 285, 1325, 845), "MFA setup page with a QR code for the Aegis app")

s = slide("MFA setup 3: enter the code", [
    "Aegis now shows a 6-digit code",
    "Type it in the box",
    "Click Turn on MFA",
    "The dashboard opens",
    "Repeat for each account"], (7.75, 1.75, 4.98, 4.8))
pic(s, "14-mfa-setup.png", 0.6, 1.65, 6.6, (775, 848, 1325, 1110), "Box for the 6-digit code and the Turn on MFA button")

s = slide("Signing in with MFA")
for i, (h, d, c) in enumerate([("1  Sign in", "Enter user name and password", CYAN), ("2  Open Aegis", "Find the entry for this account", PURPLE), ("3  Enter the code", "Type the 6 digits", GREEN)]):
    x = 0.6 + i * 4.24
    box(s, x, 1.65, 3.65, 1.6, h, d, c, 24, 18)
    if i < 2:
        arrow(s, x + 3.65, 2.45, x + 4.24, 2.45)
text(s, 0.6, 3.9, 12.1, 1.6, [
    "This is needed every time, for every account",
    "If the code changes while you type, use the new one",
    "Never share a code with anyone"], 20, gap=10, bullet=True)

s = slide("MFA problems and solutions")
table(s, 0.6, 1.65, [4.9, 7.23], [
    ["Problem", "What to do"],
    ["The camera cannot scan the code", "Type the key shown under the QR code into Aegis"],
    ["The code is not accepted", "Use the newest code, and set the phone time to automatic"],
    ["The page was closed too early", "Delete the Aegis entry, sign in again and scan the new code"],
    ["The account is locked", "Wait ten minutes and try again"],
    ["The phone is lost", "Ask an administrator to reset MFA"]], 18, row_h=0.75, head_h=0.6)

s = slide("Resetting MFA for a lost phone", note="An administrator can also reset MFA on the API help page: PATCH /admin/users/{user_id} with mfa_enabled set to false.")
code(s, 1.65, ["python dark-tisp.py reset-mfa analyst"], 16)
text(s, 0.6, 2.75, 12.1, 2.2, [
    "Run this on the DARK-TISP computer, with the user\u2019s name at the end",
    "The old phone stops working for this account",
    "The user sees a new QR code at the next sign-in",
    "The reset is recorded in the activity log"], 20, gap=10, bullet=True)
text(s, 0.6, 5.35, 12.1, 0.45, [[("Check all accounts: ", {"bold": True, "color": CYAN}), ("python dark-tisp.py status", {"font": MONO, "color": GREEN}), " shows who still has to set up MFA."]], 20)

s = slide("Everyday tasks for users")
table(s, 0.6, 1.65, [2.1, 7.0, 3.03], [
    ["Task", "What to do", "Who can do it"],
    ["Search", "Open Indicators and type in the search box", "Everyone"],
    ["Submit", "Open Indicators, fill in the form, click Add Indicator", "Contributor or higher"],
    ["Analyze", "Open Analysis, click Run Automated Analysis", "Analyst or higher"],
    ["Share", "Open Sharing and download a file", "Analyst or higher"],
    ["Monitor", "Open Admin and read the activity log", "Administrator"]], 18, row_h=0.72, head_h=0.6)

s = slide("Safe use")
for x, h, c, items in [(0.6, "Do", GREEN, ["Protect Aegis with a password", "Choose the correct sharing level", "Check data before you act on it", "Report anything suspicious"]),
                       (6.82, "Do not", RED, ["Share passwords or MFA codes", "Share data beyond its sharing level", "Try to find out who an anonymous source is", "Submit data you may not share"])]:
    panel(s, x, 1.65, 5.91, 4.0, name=h)
    text(s, x + 0.35, 1.9, 5.2, 0.5, h, 26, c, bold=True)
    text(s, x + 0.35, 2.7, 5.25, 2.8, items, 20, gap=12, bullet=True)

# ================================================================== results
section("Project results")
divider("Results", "Project results and next steps", "What was delivered, what is complete and what is left to do.")
s = slide("Project deliverables", note="The documents are in the docs folder of the project.")
table(s, 0.6, 1.6, [5.6, 6.53], [
    ["Deliverable", "What it contains"],
    ["Architecture and deployment documents", "Design, data flow and setup options"],
    ["Data sharing agreement templates", "Terms, privacy policy and governance"],
    ["Configuration guides", "Roles, MFA, STIX/TAXII and encryption"],
    ["Automated analysis tools", "Scoring, linking and trends"],
    ["Integration manuals", "MISP, OpenCTI, TheHive, Elastic, SIEM, SOAR, IDS"],
    ["Reporting dashboards", "Charts, monitoring and downloads"],
    ["Compliance documents", "GDPR, ISO 27001, NIST and audit checklist"],
    ["User training guides", "Submitting, searching and sharing"]], 18, row_h=0.54, head_h=0.54)

done = [r[0] for r in REQS if r[1] == DONE]
s = slide("Completed requirements")
for i, t in enumerate(done):
    x, y = 0.6 + (i % 2) * 6.22, 1.65 + (i // 2) * 1.0
    panel(s, x, y, 5.91, 0.78, name=t)
    text(s, x + 0.25, y, 5.45, 0.78, t, 20, anchor=MSO_ANCHOR.MIDDLE)

left = [r for r in REQS if r[1] != DONE]
for k, title in ((0, "Requirements still in progress"), (7, "Requirements still in progress (continued)")):
    s = slide(title)
    table(s, 0.6, 1.65, [4.9, 5.4, 1.83], [["Requirement", "What is missing", "Status"]] + [[a, c, state(b)] for a, b, c in left[k:k + 7]],
          18, row_h=0.62, head_h=0.58)

s = slide("Next steps")
for i, (h, c, items) in enumerate([
        ("1  Security", RED, ["Separate each organization\u2019s data", "Require sign-in for the TAXII feed", "Correct the TAXII format", "Turn on HTTPS"]),
        ("2  Features", AMBER, ["Add YARA rules and malware samples", "Add a forum and case management", "Add trend and reliability charts"]),
        ("3  Connections", GREEN, ["Connect MISP and OpenCTI", "Test with Splunk and Suricata", "Test with more data", "Sign the agreements"])]):
    x = 0.6 + i * 4.14
    panel(s, x, 1.65, 3.85, 4.3, name=h)
    text(s, x + 0.3, 1.9, 3.3, 0.45, h, 24, c, bold=True)
    text(s, x + 0.3, 2.7, 3.3, 3.1, items, 19, gap=11, bullet=True)

s = slide("Open-source tools used", note="Before connecting outside tools, check their licences. TheHive 5 is commercial, and ready-made Elasticsearch and Kibana downloads use the Elastic License, which is not an open-source licence.")
table(s, 0.6, 1.65, [4.3, 7.83], [
    ["Purpose", "Tools"],
    ["Website and API", "FastAPI, Uvicorn, Pydantic, Jinja2"],
    ["Database", "SQLite, SQLAlchemy"],
    ["Encryption and sign-in", "cryptography, PyJWT, Passlib, PyOTP, qrcode"],
    ["Threat data format", "stix2"],
    ["Charts", "Chart.js"],
    ["Phone app for MFA codes", "Aegis"],
    ["Testing and report", "pytest, HTTPX, python-pptx"]], 18, row_h=0.6, head_h=0.58)

s = slide("Conclusion")
for i, (h, d, c) in enumerate([("It works", "DARK-TISP collects, scores, links, protects and exports threat data", GREEN),
                               ("It was tested", "Three simulated organizations shared data on one server", CYAN),
                               ("It is not ready for real data", "Close the security gaps first, then connect the other tools", AMBER)]):
    y = 1.65 + i * 1.6
    panel(s, 0.6, y, 12.13, 1.3, name=h)
    text(s, 0.9, y + 0.2, 11.5, 0.95, [[(h, {"bold": True, "color": c, "size": 22})], d], 18, gap=4)

# -------------------------------------------------- sections, metadata, save
P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
root = prs.part._element
ext_lst = root.find(qn("p:extLst"))
if ext_lst is None:
    ext_lst = etree.SubElement(root, qn("p:extLst"))
ext = etree.SubElement(ext_lst, qn("p:ext"))
ext.set("uri", "{521415D9-36F7-43E2-AB2F-B90AF26B5E84}")
lst = etree.SubElement(ext, f"{{{P14}}}sectionLst", nsmap={"p14": P14})
for i, (name, ids) in enumerate(sections):
    se = etree.SubElement(lst, f"{{{P14}}}section")
    se.set("name", name)
    se.set("id", "{%08X-0000-4000-8000-000000000000}" % (i + 1))
    il = etree.SubElement(se, f"{{{P14}}}sldIdLst")
    for sid_ in ids:
        etree.SubElement(il, f"{{{P14}}}sldId").set("id", str(sid_))
cp = prs.core_properties
cp.title, cp.subject = "DARK-TISP project report", "Implementing Security Measures within a Threat Intelligence Sharing Platform"
cp.author, cp.keywords = "DARK-TISP Project Team", "threat intelligence, STIX, TAXII, RBAC"
out = HERE / "DARK-TISP-Report.pptx"
prs.save(out)
print(f"Saved {out} with {len(prs.slides)} slides; requirements {COUNT}")
