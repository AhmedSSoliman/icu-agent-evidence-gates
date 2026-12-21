"""python-docx helpers plus injection of native figures (charts with embedded workbooks, shape groups)."""
import re
import zipfile
from datetime import datetime, timezone

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Inches

from figlib import EMU, chart_inline

BODY_FONT, HEAD_FONT = "Times New Roman", "Arial"
NAVY = RGBColor(0x1F, 0x38, 0x64)


def new_document():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Inches(1))
    st = doc.styles["Normal"]
    st.font.name, st.font.size = BODY_FONT, Pt(12)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    st.paragraph_format.space_after = Pt(6)
    st.paragraph_format.line_spacing = 1.5
    for lvl, size in ((1, 15), (2, 12.5), (3, 12)):
        h = doc.styles[f"Heading {lvl}"]
        h.font.name, h.font.size, h.font.bold, h.font.color.rgb = HEAD_FONT, Pt(size), True, NAVY
        rf = h.element.rPr.rFonts
        for a in ("w:ascii", "w:hAnsi", "w:cs"):
            rf.set(qn(a), HEAD_FONT)
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if rf.get(qn(a)) is not None:
                del rf.attrib[qn(a)]
        h.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
        h.paragraph_format.space_after = Pt(6)
        h.paragraph_format.keep_with_next = True
    return doc


def heading(doc, text, level=1):
    return doc.add_heading(text, level=level)


def para(doc, parts, align=None, size=None, after=None, indent_first=False, italic=False, keep_next=False):
    """parts: str or list of (text, style) where style is a set like {"b"} or {"i"}."""
    p = doc.add_paragraph()
    if isinstance(parts, str):
        parts = [(parts, set())]
    for text, style in parts:
        r = p.add_run(text)
        r.bold = "b" in style
        r.italic = ("i" in style) or italic
        if "sup" in style:
            r.font.superscript = True
        if size:
            r.font.size = Pt(size)
    if align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "justify":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    if indent_first:
        p.paragraph_format.first_line_indent = Inches(0.3)
    if keep_next:
        p.paragraph_format.keep_with_next = True
    return p


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def caption(doc, label, text, keep_next=False):
    p = para(doc, [(label + ". ", {"b"}), (text, set())], size=10, after=10, keep_next=keep_next)
    p.paragraph_format.line_spacing = 1.15
    if label.startswith("Table"):
        p.paragraph_format.space_before = Pt(10)
    return p


def note(doc, text):
    p = para(doc, text, size=9, italic=True, after=12)
    p.paragraph_format.line_spacing = 1.0
    return p


def _shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def table(doc, headers, rows, widths_in, bold_first_col=False, size=9):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold, r.font.size, r.font.name = True, Pt(size), HEAD_FONT
        _shade(c, "D9E2F3")
    for k, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size, r.font.name = Pt(size), HEAD_FONT
            r.bold = bold_first_col and i == 0
            if i > 0:
                cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            if k % 2:
                _shade(cells[i], "F5F7FA")
    for col, w in zip(t.columns, widths_in):    # grid widths too: fixed layout follows the grid, not the cells
        col.width = Inches(w)
    together = len(rows) <= 18                  # short tables stay on one page with their caption and note
    for n, row in enumerate(t.rows):
        cs = OxmlElement("w:cantSplit")
        cs.set(qn("w:val"), "true")
        row._tr.get_or_add_trPr().append(cs)
        for i, w in enumerate(widths_in):
            row.cells[i].width = Inches(w)
            p0 = row.cells[i].paragraphs[0]
            if p0.alignment is None:            # do not inherit justified text from the template
                p0.alignment = WD_ALIGN_PARAGRAPH.CENTER if (n == 0 and i > 0) else WD_ALIGN_PARAGRAPH.LEFT
            p0.paragraph_format.keep_with_next = together
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.line_spacing = 1.0
    hdr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader")
    th.set(qn("w:val"), "true")
    hdr.append(th)
    return t


def marker(doc, key):
    p = doc.add_paragraph(f"[[FIG:{key}]]")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    return p


def fix_settings(path):
    """python-docx's template writes <w:zoom> without the required percent attribute."""
    zin = zipfile.ZipFile(path)
    files = {n: zin.read(n) for n in zin.namelist() if not n.endswith("/")}
    zin.close()
    s = files["word/settings.xml"].decode("utf8")
    s = re.sub(r"<w:zoom(?![^>]*w:percent)([^>]*)/>", r'<w:zoom\1 w:percent="100"/>', s)
    files["word/settings.xml"] = s.encode("utf8")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", files["[Content_Types].xml"])
        for k, v in files.items():
            if k != "[Content_Types].xml":
                z.writestr(k, v)


# ---------------------------------------------------------------------------
def inject(path, figures):
    """figures: {key: (layout, parts)}; replaces each [[FIG:key]] paragraph with native drawings."""
    zin = zipfile.ZipFile(path)
    files = {n: zin.read(n) for n in zin.namelist() if not n.endswith("/")}
    zin.close()
    doc = files["word/document.xml"].decode("utf8")
    rels = files["word/_rels/document.xml.rels"].decode("utf8")
    next_id = max([int(x) for x in re.findall(r'<wp:docPr[^>]*\bid="(\d+)"', doc)] + [0]) + 100
    chart_no = 0
    new_rels = []
    for key, (layout, parts) in figures.items():
        if layout == "row" and len(parts) > 1:
            tallest = max(p[1].height_in if p[0] == "group" else p[3] for p in parts)
            for i, p in enumerate(parts):
                if p[0] == "group":
                    p[1].h_px = tallest / (p[1].width_in / p[1].w_px)
                    p[1].height_in = tallest
                else:
                    parts[i] = (p[0], p[1], p[2], tallest, p[4])
        runs = []
        for part in parts:
            next_id += 1
            if part[0] == "group":
                _, g, name = part
                runs.append(f"<w:r><w:drawing>{g.inline(next_id, name)}</w:drawing></w:r>")
            else:
                _, ch, w, h, name = part
                chart_no += 1
                rid = f"rIdNativeChart{chart_no}"
                files[f"word/charts/chart{chart_no}.xml"] = ch.xml().encode("utf8")
                files[f"word/charts/_rels/chart{chart_no}.xml.rels"] = (
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/package" '
                    f'Target="../embeddings/Microsoft_Excel_Worksheet{chart_no}.xlsx"/></Relationships>').encode("utf8")
                files[f"word/embeddings/Microsoft_Excel_Worksheet{chart_no}.xlsx"] = ch.workbook()
                new_rels.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                                f'relationships/chart" Target="charts/chart{chart_no}.xml"/>')
                runs.append(f"<w:r><w:drawing>{chart_inline(rid, next_id, w, h, name)}</w:drawing></w:r>")
        sep = "<w:r><w:br/></w:r>" if layout == "stack" else ""
        new_p = ('<w:p><w:pPr><w:keepNext/><w:spacing w:before="120" w:after="60" w:line="240" w:lineRule="auto"/>'
                 '<w:jc w:val="center"/></w:pPr>' + sep.join(runs) + "</w:p>")
        pat = re.compile(r"<w:p\b(?:(?!<w:p\b).)*?\[\[FIG:%s\]\](?:(?!<w:p\b).)*?</w:p>" % re.escape(key), re.S)
        doc, n = pat.subn(lambda _: new_p, doc)
        assert n == 1, f"marker {key} found {n} times"
    assert "[[FIG:" not in doc
    files["word/document.xml"] = doc.encode("utf8")
    files["word/_rels/document.xml.rels"] = rels.replace("</Relationships>", "".join(new_rels) + "</Relationships>").encode("utf8")
    ct = files["[Content_Types].xml"].decode("utf8")
    if chart_no:
        if 'Extension="xlsx"' not in ct:
            ct = ct.replace("<Default ", '<Default Extension="xlsx" ContentType="application/vnd.openxmlformats-'
                                          'officedocument.spreadsheetml.sheet"/><Default ', 1)
        ct = ct.replace("</Types>", "".join(
            f'<Override PartName="/word/charts/chart{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>'
            for i in range(1, chart_no + 1)) + "</Types>")
    files["[Content_Types].xml"] = ct.encode("utf8")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", files["[Content_Types].xml"])
        for k, v in files.items():
            if k != "[Content_Types].xml":
                z.writestr(k, v)


def template_document(path, stop_at="ABSTRACT"):
    """Open a journal template and keep only its front matter (everything before the `stop_at` heading)."""
    doc = Document(path)
    body = doc.element.body
    drop = False
    for el in list(body):
        if el.tag == qn("w:sectPr"):
            continue
        if stop_at is None:
            drop = True
        if el.tag == qn("w:p") and "".join(t.text or "" for t in el.iter(qn("w:t"))).strip() == stop_at:
            drop = True
        if drop:
            body.remove(el)
    for lvl in (1, 2):
        pf = doc.styles[f"Heading {lvl}"].paragraph_format
        pf.keep_with_next, pf.space_before = True, Pt(8)
    cp = doc.core_properties                    # do not carry over the template's author and dates
    cp.author = cp.last_modified_by = "Ahmed Soliman"
    cp.title = cp.comments = cp.keywords = ""
    cp.created = cp.modified = datetime.now(timezone.utc).replace(tzinfo=None)
    return doc


def set_runs(p, parts):
    """Replace a paragraph's runs with (text, style) parts, keeping its paragraph properties."""
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    for text, style in parts:
        r = p.add_run(text)
        r.bold = True if "b" in style else None
        r.italic = True if "i" in style else None
        if "sup" in style:
            r.font.superscript = True
    return p
