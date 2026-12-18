"""Fill the outline form from the blank in docs/archive and embed native figures and Word tables.

Usage: python build_outline.py OUT.docx
"""
import subprocess, sys, tempfile, zipfile, shutil, os
from pathlib import Path
import docxkit as K
from data import load, load_aumc, load_eicu
from figures import figure1, figure2, figure3, figure4, figure5, figure6

HERE = Path(__file__).resolve().parent
BLANK = HERE.parent / "archive" / "Manuscript_Outline_icu-agent-permission_blank.docx"
OUT = sys.argv[1]
tmp = Path(tempfile.mkdtemp())
zipfile.ZipFile(BLANK).extractall(tmp)
subprocess.run([sys.executable, str(HERE / "fill_outline.py"), str(tmp / "word" / "document.xml")], check=True, cwd=HERE)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(tmp / "[Content_Types].xml", "[Content_Types].xml")
    for p in sorted(tmp.rglob("*")):
        if p.is_file() and p.name != "[Content_Types].xml":
            z.write(p, p.relative_to(tmp).as_posix())
shutil.rmtree(tmp)
D = load()
W = 5.6   # text width of the outline's right-hand cell
K.inject(OUT, {"fig1": figure1(W), "fig2": figure2(D, W), "fig3": figure3(D, W), "fig4": figure4(D, W),
               "fig5": figure5(D, W), "fig6": figure6(D, load_eicu(), load_aumc(), W)})
print("wrote", OUT)
