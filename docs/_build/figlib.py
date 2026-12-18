"""Native Word figure primitives: shape groups (wpg) and charts (c:chartSpace + embedded xlsx)."""
import io
from xml.sax.saxutils import escape

from openpyxl import Workbook

EMU = 914400
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS_WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
NS_WPS = "http://schemas.microsoft.com/office/word/2010/wordprocessingShape"
NS_WPG = "http://schemas.microsoft.com/office/word/2010/wordprocessingGroup"
NS_C15 = "http://schemas.microsoft.com/office/drawing/2012/chart"

NAVY, BLUE, ORANGE, GREEN, RED, GRAY = "1F3864", "2E75B6", "C87533", "2E8B57", "B03A3A", "6B7785"
FILL = {BLUE: "E8F0FA", ORANGE: "FBEFE4", GREEN: "E8F3EC", RED: "FAECEC", NAVY: "E7ECF4", GRAY: "F2F4F7"}


# ---------------------------------------------------------------------------
# Shape groups. Coordinates are given in the source image's pixel space and
# scaled to the requested width, so layouts can be transcribed directly.
# ---------------------------------------------------------------------------

def P(text, px, color="1A1A1A", bold=False, italic=False, mono=False, align="center"):
    """One or more paragraphs (split on newline) of a single run style."""
    return [dict(text=t, px=px, color=color, bold=bold, italic=italic, mono=mono, align=align)
            for t in text.split("\n")]


class Group:
    def __init__(self, w_px, h_px, width_in):
        self.w_px, self.h_px = w_px, h_px
        self.k = width_in * EMU / w_px              # EMU per source pixel
        self.pt = width_in * 72 / w_px              # points per source pixel
        self.width_in, self.height_in = width_in, h_px * width_in / w_px
        self.items, self.n = [], 1

    def _e(self, v):
        return int(round(v * self.k))

    def _ln(self, color, lw, dash=None, head=None, tail=None):
        if not color:
            return "<a:ln><a:noFill/></a:ln>"
        d = f'<a:prstDash val="{dash}"/>' if dash else ""
        h = f'<a:headEnd type="{head}" w="med" len="med"/>' if head else ""
        t = f'<a:tailEnd type="{tail}" w="med" len="med"/>' if tail else ""
        return (f'<a:ln w="{max(3175, int(lw * self.pt * 12700))}"><a:solidFill><a:srgbClr val="{color}"/>'
                f'</a:solidFill>{d}<a:round/>{h}{t}</a:ln>')

    def _paras(self, paras):
        out = []
        for p in paras:
            # source px are cap-height estimates; 1.4 converts them to em size
            sz = max(10, int(round(p["px"] * self.pt * 1.4 * 2)))      # half-points
            font = "Consolas" if p["mono"] else "Arial"
            rpr = (f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>' + ("<w:b/>" if p["bold"] else "")
                   + ("<w:i/>" if p["italic"] else "") + f'<w:color w:val="{p["color"]}"/><w:sz w:val="{sz}"/>'
                   + f'<w:szCs w:val="{sz}"/>')
            jc = {"center": "center", "left": "left", "right": "right"}[p["align"]]
            run = (f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{escape(p["text"])}</w:t></w:r>'
                   if p["text"] else "")
            out.append(f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
                       f'<w:jc w:val="{jc}"/><w:rPr>{rpr}</w:rPr></w:pPr>{run}</w:p>')
        return "".join(out)

    def shape(self, x, y, w, h, prst="rect", fill=None, line=None, lw=2.0, dash=None, paras=None,
              anchor="ctr", inset=4, vert="horz", radius=None):
        self.n += 1
        if prst == "rect" and paras:
            # LibreOffice shrinks text frames of plain rects to their content (text lands at the top)
            prst, radius = "roundRect", 0
        av = f'<a:gd name="adj" fmla="val {radius}"/>' if radius is not None else ""
        fill_xml = f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else "<a:noFill/>"
        sp = (f'<wps:wsp><wps:cNvPr id="{self.n}" name="Shape {self.n}"/><wps:cNvSpPr/>'
              f'<wps:spPr><a:xfrm><a:off x="{self._e(x)}" y="{self._e(y)}"/><a:ext cx="{self._e(w)}" cy="{self._e(h)}"/>'
              f'</a:xfrm><a:prstGeom prst="{prst}"><a:avLst>{av}</a:avLst></a:prstGeom>{fill_xml}'
              f'{self._ln(line, lw, dash)}</wps:spPr>')
        if paras:
            i = self._e(inset)
            sp += (f'<wps:txbx><w:txbxContent>{self._paras(paras)}</w:txbxContent></wps:txbx>'
                   f'<wps:bodyPr rot="0" vert="{vert}" wrap="square" lIns="{i}" tIns="{i}" rIns="{i}" bIns="{i}" '
                   f'anchor="{anchor}" anchorCtr="0"><a:noAutofit/></wps:bodyPr>')
        else:
            sp += '<wps:bodyPr/>'
        self.items.append(sp + "</wps:wsp>")

    def text(self, x, y, w, h, paras, anchor="ctr", **kw):
        self.shape(x, y, w, h, paras=paras, anchor=anchor, inset=0, **kw)

    def box(self, x0, y0, x1, y1, color, paras, fill=None, lw=3.0, radius=4000, anchor="ctr"):
        self.shape(x0, y0, x1 - x0, y1 - y0, prst="roundRect", fill=fill or FILL.get(color, "FFFFFF"),
                   line=color, lw=lw, paras=paras, radius=radius, anchor=anchor, inset=8)

    def line(self, x1, y1, x2, y2, color=NAVY, lw=2.5, dash=None, arrow=True):
        self.n += 1
        flip = (' flipH="1"' if x2 < x1 else "") + (' flipV="1"' if y2 < y1 else "")
        x, y = min(x1, x2), min(y1, y2)
        w, h = max(abs(x2 - x1), 0.01), max(abs(y2 - y1), 0.01)
        self.items.append(
            f'<wps:wsp><wps:cNvPr id="{self.n}" name="Connector {self.n}"/><wps:cNvCnPr/>'
            f'<wps:spPr><a:xfrm{flip}><a:off x="{self._e(x)}" y="{self._e(y)}"/><a:ext cx="{self._e(w)}" cy="{self._e(h)}"/>'
            f'</a:xfrm><a:prstGeom prst="line"><a:avLst/></a:prstGeom>'
            f'{self._ln(color, lw, dash, tail="triangle" if arrow else None)}</wps:spPr><wps:bodyPr/></wps:wsp>')

    def inline(self, doc_id, name):
        cx, cy = int(self.width_in * EMU), int(self.height_in * EMU)
        chx, chy = self._e(self.w_px), self._e(self.h_px)
        return (f'<wp:inline distT="0" distB="0" distL="0" distR="0" xmlns:wp="{NS_WP}" xmlns:a="{NS_A}" '
                f'xmlns:wpg="{NS_WPG}" xmlns:wps="{NS_WPS}"><wp:extent cx="{cx}" cy="{cy}"/>'
                f'<wp:effectExtent l="0" t="0" r="0" b="0"/><wp:docPr id="{doc_id}" name="{escape(name)}" '
                f'descr="{escape(name)}"/><wp:cNvGraphicFramePr/><a:graphic><a:graphicData uri="{NS_WPG}"><wpg:wgp>'
                f'<wpg:cNvGrpSpPr/><wpg:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/>'
                f'<a:chOff x="0" y="0"/><a:chExt cx="{chx}" cy="{chy}"/></a:xfrm></wpg:grpSpPr>'
                f'{"".join(self.items)}</wpg:wgp></a:graphicData></a:graphic></wp:inline>')


def _lerp(stops, t):
    t = max(0.0, min(1.0, t))
    seg = min(int(t * (len(stops) - 1)), len(stops) - 2)
    u = t * (len(stops) - 1) - seg
    a, b = stops[seg], stops[seg + 1]
    return "".join(f"{round(int(a[i:i + 2], 16) + (int(b[i:i + 2], 16) - int(a[i:i + 2], 16)) * u):02X}"
                   for i in (0, 2, 4))


CMAPS = {"Blues": ["F7FBFF", "6BAED6", "08306B"], "OrRd": ["FFF7EC", "FC8D59", "7F0000"]}


def confusion_matrix(cm, title, width_in, cmap="Blues", row_labels=("Actual\nstable", "Actual\nsurge"),
                     col_labels=("Predicted\nstable", "Predicted\nsurge"), corner=("TN", "FP", "FN", "TP")):
    # every child must stay inside the group extent, or LibreOffice re-anchors the group
    g = Group(600, 600, width_in)
    g.text(0, 0, 600, 70, P(title, 15, NAVY, bold=True))
    x0, y0, s = 130, 78, 225
    vmax = max(max(r) for r in cm) or 1
    for i in range(2):
        g.text(0, y0 + i * s, x0 - 10, s, P(row_labels[i], 17, "333333", align="right"))
        g.text(x0 + i * s, y0 + 2 * s + 5, s, 60, P(col_labels[i], 17, "333333"))
        for j in range(2):
            v = cm[i][j]
            fill = _lerp(CMAPS[cmap], v / vmax)
            dark = v / vmax > 0.55
            g.shape(x0 + j * s, y0 + i * s, s, s, fill=fill, line="FFFFFF", lw=1,
                    paras=P(str(v), 40, "FFFFFF" if dark else NAVY, bold=True))
            g.text(x0 + j * s + 10, y0 + i * s + 6, 60, 26, P(corner[2 * i + j], 15, "6B7785", bold=True, align="left"))
    g.shape(x0, y0, 2 * s, 2 * s, line="333333", lw=1.5)
    return g


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------

def _col(i):
    return chr(ord("A") + i)


def _txpr(px=900, color="404040", rot=None, bold=False, italic=False):
    r = f' rot="{rot}"' if rot is not None else ""
    b = ' b="1"' if bold else ""
    i = ' i="1"' if italic else ""
    return (f'<c:txPr><a:bodyPr{r}/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="{px}"{b}{i}><a:solidFill>'
            f'<a:srgbClr val="{color}"/></a:solidFill><a:latin typeface="Arial"/></a:defRPr></a:pPr>'
            '<a:endParaRPr lang="en-US"/></a:p></c:txPr>')


def _rich(text, sz=1100, color=NAVY, bold=True, rot=None):
    r = f' rot="{rot}" vert="horz"' if rot is not None else ""
    b = ' b="1"' if bold else ' b="0"'
    paras = "".join(
        f'<a:p><a:pPr><a:defRPr sz="{sz}"{b}/></a:pPr><a:r><a:rPr lang="en-US" sz="{sz}"{b}><a:solidFill>'
        f'<a:srgbClr val="{color}"/></a:solidFill><a:latin typeface="Arial"/></a:rPr><a:t>{escape(t)}</a:t></a:r></a:p>'
        for t in text.split("\n"))
    return f'<c:title><c:tx><c:rich><a:bodyPr{r}/><a:lstStyle/>{paras}</c:rich></c:tx><c:overlay val="0"/></c:title>'


def _str_ref(ref, vals):
    pts = "".join(f'<c:pt idx="{i}"><c:v>{escape(v)}</c:v></c:pt>' for i, v in enumerate(vals))
    return f'<c:strRef><c:f>{ref}</c:f><c:strCache><c:ptCount val="{len(vals)}"/>{pts}</c:strCache></c:strRef>'


def _num_ref(ref, vals, fmt="General"):
    pts = "".join(f'<c:pt idx="{i}"><c:v>{v}</c:v></c:pt>' for i, v in enumerate(vals) if v is not None)
    return (f'<c:numRef><c:f>{ref}</c:f><c:numCache><c:formatCode>{fmt}</c:formatCode>'
            f'<c:ptCount val="{len(vals)}"/>{pts}</c:numCache></c:numRef>')


class Series:
    def __init__(self, name, values, color, kind="bar", point_colors=None, labels=None, label_pos=None,
                 label_color="202020", label_bold=False, label_fmt="0.00", show_val=False, err=None,
                 marker="circle", dash=None, lw=2.25, hide_legend=False, label_italic=False, label_px=800):
        self.__dict__.update(locals())


class Chart:
    """Category chart combining bar and line series on one pair of axes."""

    def __init__(self, title, categories, series, *, bar_dir="col", grouping="clustered", y_title="",
                 y_min=0, y_max=1, major=None, y_fmt="General", legend="b", gap=60, cat_rot=None,
                 reverse_cats=False, title_px=1100, cat_px=850, x_title=None, grid=True):
        self.__dict__.update(locals())
        self.cols = {}   # series index -> dict(val=, lab=, plus=, minus=)
        c = 1
        for i, s in enumerate(series):
            d = {"val": c}
            c += 1
            if s.err is not None:
                d["plus"], d["minus"] = c, c + 1
                c += 2
            self.cols[i] = d

    def workbook(self):
        wb = Workbook()
        ws = wb.active
        ws.title = "Sheet1"
        ws.cell(1, 1, "Category")
        for r, cat in enumerate(self.categories, 2):
            ws.cell(r, 1, cat)
        for i, s in enumerate(self.series):
            d = self.cols[i]
            ws.cell(1, d["val"] + 1, s.name)
            for r, v in enumerate(s.values, 2):
                if v is not None:
                    ws.cell(r, d["val"] + 1, v)
            if "plus" in d:
                ws.cell(1, d["plus"] + 1, s.name + " (CI upper minus value)")
                ws.cell(1, d["minus"] + 1, s.name + " (value minus CI lower)")
                for r, (p, m) in enumerate(s.err, 2):
                    ws.cell(r, d["plus"] + 1, p)
                    ws.cell(r, d["minus"] + 1, m)
        ws.column_dimensions["A"].width = 28
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def _ser(self, i, s):
        n = len(self.categories)
        d = self.cols[i]
        vc = _col(d["val"])
        xml = f'<c:ser><c:idx val="{i}"/><c:order val="{i}"/><c:tx>{_str_ref(f"Sheet1!${vc}$1", [s.name])}</c:tx>'
        if s.kind == "bar":
            xml += (f'<c:spPr><a:solidFill><a:srgbClr val="{s.color}"/></a:solidFill>'
                    f'<a:ln w="9525"><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill></a:ln></c:spPr>'
                    '<c:invertIfNegative val="0"/>')
            for j, pc in enumerate(s.point_colors or []):
                xml += (f'<c:dPt><c:idx val="{j}"/><c:invertIfNegative val="0"/><c:bubble3D val="0"/><c:spPr>'
                        f'<a:solidFill><a:srgbClr val="{pc}"/></a:solidFill></c:spPr></c:dPt>')
        else:
            dash = f'<a:prstDash val="{s.dash}"/>' if s.dash else ""
            xml += (f'<c:spPr><a:ln w="{int(s.lw * 12700)}" cap="rnd"><a:solidFill><a:srgbClr val="{s.color}"/>'
                    f'</a:solidFill>{dash}<a:round/></a:ln></c:spPr>')
            if s.marker == "none":
                xml += '<c:marker><c:symbol val="none"/></c:marker>'
            else:
                xml += (f'<c:marker><c:symbol val="{s.marker}"/><c:size val="7"/><c:spPr><a:solidFill>'
                        f'<a:srgbClr val="{s.color}"/></a:solidFill><a:ln w="9525"><a:solidFill><a:srgbClr val="FFFFFF"/>'
                        '</a:solidFill></a:ln></c:spPr></c:marker>')
        if s.labels is not None or s.show_val:
            pos = f'<c:dLblPos val="{s.label_pos}"/>' if s.label_pos else ""
            nofill = '<c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>'
            flags = ('<c:showLegendKey val="0"/><c:showVal val="{v}"/><c:showCatName val="0"/><c:showSerName val="0"/>'
                     '<c:showPercent val="0"/><c:showBubbleSize val="0"/>')
            per_point = ""
            if s.labels is not None:
                b = ' b="1"' if s.label_bold else ' b="0"'
                it = ' i="1"' if s.label_italic else ""
                for j, t in enumerate(s.labels):
                    if not t:
                        per_point += f'<c:dLbl><c:idx val="{j}"/><c:delete val="1"/></c:dLbl>'
                        continue
                    per_point += (
                        f'<c:dLbl><c:idx val="{j}"/><c:tx><c:rich><a:bodyPr wrap="none"/><a:lstStyle/><a:p><a:pPr>'
                        f'<a:defRPr sz="{s.label_px}"{b}{it}/></a:pPr><a:r><a:rPr lang="en-US" sz="{s.label_px}"{b}{it}>'
                        f'<a:solidFill><a:srgbClr val="{s.label_color}"/></a:solidFill><a:latin typeface="Arial"/></a:rPr>'
                        f'<a:t>{escape(t)}</a:t></a:r></a:p></c:rich></c:tx>{nofill}{pos}{flags.format(v=1)}</c:dLbl>')
            xml += (f'<c:dLbls>{per_point}<c:numFmt formatCode="{s.label_fmt}" sourceLinked="0"/>{nofill}'
                    f'{_txpr(s.label_px, s.label_color, bold=s.label_bold, italic=s.label_italic)}'
                    f'{pos}{flags.format(v=0 if s.labels is not None else 1)}</c:dLbls>')
        if s.err is not None:
            pc, mc = _col(d["plus"]), _col(d["minus"])
            xml += ('<c:errBars><c:errDir val="y"/><c:errBarType val="both"/><c:errValType val="cust"/>'
                    '<c:noEndCap val="0"/>'
                    f'<c:plus>{_num_ref(f"Sheet1!${pc}$2:${pc}${n + 1}", [e[0] for e in s.err])}</c:plus>'
                    f'<c:minus>{_num_ref(f"Sheet1!${mc}$2:${mc}${n + 1}", [e[1] for e in s.err])}</c:minus>'
                    '<c:spPr><a:ln w="15875"><a:solidFill><a:srgbClr val="333333"/></a:solidFill></a:ln></c:spPr>'
                    '</c:errBars>')
        xml += f'<c:cat>{_str_ref(f"Sheet1!$A$2:$A${n + 1}", self.categories)}</c:cat>'
        xml += f'<c:val>{_num_ref(f"Sheet1!${vc}$2:${vc}${n + 1}", s.values)}</c:val>'
        if s.kind == "line":
            xml += '<c:smooth val="0"/>'
        return xml + "</c:ser>"

    def xml(self):
        bars = [(i, s) for i, s in enumerate(self.series) if s.kind == "bar"]
        lines = [(i, s) for i, s in enumerate(self.series) if s.kind == "line"]
        plot = ""
        if bars:
            overlap = 100 if self.grouping == "stacked" else (0 if len(bars) > 1 else 0)
            plot += (f'<c:barChart><c:barDir val="{self.bar_dir}"/><c:grouping val="{self.grouping}"/>'
                     '<c:varyColors val="0"/>' + "".join(self._ser(i, s) for i, s in bars)
                     + f'<c:gapWidth val="{self.gap}"/><c:overlap val="{overlap}"/>'
                     '<c:axId val="5001"/><c:axId val="5002"/></c:barChart>')
        if lines:
            plot += ('<c:lineChart><c:grouping val="standard"/><c:varyColors val="0"/>'
                     + "".join(self._ser(i, s) for i, s in lines)
                     + '<c:marker val="1"/><c:axId val="5001"/><c:axId val="5002"/></c:lineChart>')
        horiz = self.bar_dir == "bar"
        axis_ln = '<c:spPr><a:ln w="9525"><a:solidFill><a:srgbClr val="404040"/></a:solidFill></a:ln></c:spPr>'
        grid = ('<c:majorGridlines><c:spPr><a:ln w="6350"><a:solidFill><a:srgbClr val="E3E3E3"/></a:solidFill>'
                '</a:ln></c:spPr></c:majorGridlines>') if self.grid else ""
        cat_title = _rich(self.x_title, 900, NAVY, bold=False) if self.x_title else ""
        cat = (f'<c:catAx><c:axId val="5001"/><c:scaling><c:orientation val="{"maxMin" if self.reverse_cats else "minMax"}"/>'
               f'</c:scaling><c:delete val="0"/><c:axPos val="{"l" if horiz else "b"}"/>{cat_title}'
               '<c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="out"/><c:minorTickMark val="none"/>'
               f'<c:tickLblPos val="low"/>{axis_ln}{_txpr(self.cat_px, "333333", rot=self.cat_rot)}<c:crossAx val="5002"/>'
               '<c:crosses val="autoZero"/><c:auto val="1"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/>'
               '<c:noMultiLvlLbl val="0"/></c:catAx>')
        major = f'<c:majorUnit val="{self.major}"/>' if self.major else ""
        y_title = _rich(self.y_title, 900, NAVY, bold=False, rot=None if horiz else -5400000) if self.y_title else ""
        val = (f'<c:valAx><c:axId val="5002"/><c:scaling><c:orientation val="minMax"/><c:max val="{self.y_max}"/>'
               f'<c:min val="{self.y_min}"/></c:scaling><c:delete val="0"/><c:axPos val="{"b" if horiz else "l"}"/>'
               f'{grid}{y_title}<c:numFmt formatCode="{self.y_fmt}" sourceLinked="0"/><c:majorTickMark val="out"/>'
               f'<c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>{axis_ln}{_txpr(850, "333333")}'
               f'<c:crossAx val="5001"/><c:crosses val="{"max" if self.reverse_cats else "autoZero"}"/>'
               f'<c:crossBetween val="between"/>{major}</c:valAx>')
        legend = ""
        if self.legend:
            hidden = "".join(f'<c:legendEntry><c:idx val="{i}"/><c:delete val="1"/></c:legendEntry>'
                             for i, s in enumerate(self.series) if s.hide_legend)
            legend = (f'<c:legend><c:legendPos val="{self.legend}"/>{hidden}<c:overlay val="0"/>'
                      f'{_txpr(850, "333333")}</c:legend>')
        title = _rich(self.title, self.title_px) if self.title else ""
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f'<c:chartSpace xmlns:c="{NS_C}" xmlns:a="{NS_A}" xmlns:r="{NS_R}">'
                '<c:date1904 val="0"/><c:lang val="en-US"/><c:roundedCorners val="0"/>'
                f'<c:chart>{title}<c:autoTitleDeleted val="{0 if title else 1}"/><c:plotArea><c:layout/>{plot}{cat}{val}'
                f'</c:plotArea>{legend}<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart>'
                '<c:spPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:ln><a:noFill/></a:ln></c:spPr>'
                f'{_txpr(900)}<c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>')


def chart_inline(rid, doc_id, width_in, height_in, name):
    return (f'<wp:inline distT="0" distB="0" distL="0" distR="0" xmlns:wp="{NS_WP}" xmlns:a="{NS_A}" '
            f'xmlns:c="{NS_C}" xmlns:r="{NS_R}"><wp:extent cx="{int(width_in * EMU)}" cy="{int(height_in * EMU)}"/>'
            f'<wp:effectExtent l="0" t="0" r="0" b="0"/><wp:docPr id="{doc_id}" name="{escape(name)}" '
            f'descr="{escape(name)}"/><wp:cNvGraphicFramePr/><a:graphic>'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
            f'<c:chart r:id="{rid}"/></a:graphicData></a:graphic></wp:inline>')
