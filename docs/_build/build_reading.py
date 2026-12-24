"""Reading list for the ICU agent permission gates study (P7). Formatting helpers come from the P1 v7 builder;
the reference text is taken from build_manuscript.REFS so numbering and wording cannot drift from the manuscript.

Usage: python build_reading.py OUT.docx
"""
import ast
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MDT = HERE.parents[2]
p1 = (MDT / "Manuscripts/01_FiveStream_ICU_Dataset/v7/build_brief_reading.py").read_text()
exec(p1[:p1.index("def new(")].split("HERE = ")[0])                       # imports
exec(p1[p1.index("def new("):p1.index("# ======================================================================= BRIEF")])
from docx.oxml import OxmlElement  # noqa: E402

NAVY = RGBColor(0x1F, 0x3A, 0x5F)

src = (HERE / "build_manuscript.py").read_text()
REFS = ast.literal_eval(src[src.index("REFS = [") + 7:src.index("]\nfor i, r in enumerate(REFS")+1])
OUT = Path(sys.argv[1])
TITLE = "Evidence-based permission gates for language model agents in a simulated ICU documentation workflow"

WHY = {
    1: "Shows language models encode clinical knowledge; the starting point for using them in clinical work.",
    2: "Frames generalist medical foundation models that could act inside clinical systems.",
    3: "Argues that benchmark accuracy says little about behaviour in real EHR workflows; motivates testing actions, not answers.",
    4: "ReAct, the reason-then-act loop our agent follows when calling record tools.",
    5: "EHRAgent: closest EHR agent work; it measures task success, we measure unsafe actions and their cost.",
    6: "MedAgentBench: simulated EHR agent benchmark scored on task completion; contrasted with our safety outcome.",
    7: "MIMIC-IV, the source of the development, validation and held-out test cases.",
    8: "PhysioNet, the access and credentialing route for MIMIC-IV, eICU-CRD and the data use terms.",
    9: "Indirect prompt injection; the basis of the injected-note fault condition.",
    10: "Model card for MedGemma-4B-IT, one of the two tested models.",
    11: "Model card for Nemotron-3-Nano-4B, the second tested model.",
    12: "vLLM, the local inference server used for all runs.",
    13: "ToolEmu: agent risk scored by a language model judge; our audit avoids model judges.",
    14: "AgentDojo: deterministic checks over environment state; the design our independent audit follows.",
    15: "Citation evaluation shows models cite incompletely; the gate turns this check into enforcement.",
    16: "Clinical summarization reader study: good-looking summaries can still contain fabricated content.",
    17: "eICU-CRD, the first external database (27 patients, 25 hospitals).",
    18: "AmsterdamUMCdb, the second external database (single European centre).",
    19: "AgentClinic: tool-using clinical agents scored on diagnosis; our task is narrower and has no diagnosis.",
    20: "On-premise clinical agents that defer cases using reliability signals; complementary to checking provenance. "
        "Check this description against the full paper before submission.",
    21: "CaMeL: enforcement outside the model for prompt injection; shows external enforcement is not new and bounds our claim.",
    22: "Gemma 3 model card: source for the knowledge cutoff of the base model of MedGemma-4B-IT.",
}
SECTIONS = [
    ("Background: language models as clinical agents", [1, 2, 3, 4]),
    ("Clinical agent benchmarks we compare against", [5, 6, 19, 20]),
    ("Data sources", [7, 8, 17, 18]),
    ("Models and inference", [10, 11, 12, 22]),
    ("Agent safety, injection and enforcement", [9, 13, 14, 21]),
    ("Attribution and clinical summarization", [15, 16]),
]
assert sorted(k for _, ks in SECTIONS for k in ks) == list(range(1, len(REFS) + 1)) == sorted(WHY)

d = new(0.75)
para(d, "Reading list: evidence-based permission gates for ICU agents (Paper 7)", size=14, bold=True, color=NAVY, after=1)
para(d, TITLE, size=10.5, italic=True, after=2)
para(d, f"All {len(REFS)} references cited in the manuscript, grouped by topic, with the reason each is cited. "
        "Numbers match the manuscript's reference list. Suggested order for a new reader: 7, 4, 6, 5, 14, 21, 15.",
     size=9.5, after=6)
rows = []
for sec, keys in SECTIONS:
    rows.append([sec, "", ""])
    for k in sorted(keys):
        rows.append([str(k), REFS[k - 1], WHY[k]])
table(d, ["No.", "Reference", "Why it is cited"], rows, [0.45, 3.75, 2.8], size=8.5)
t = d.tables[0]
for i, r in enumerate(rows, start=1):
    if r[1] == "":
        a = t.cell(i, 0).merge(t.cell(i, 2))
        for p in a.paragraphs[1:]:
            p._p.getparent().remove(p._p)
for row in t.rows:                                          # no row splits across pages
    cs = OxmlElement("w:cantSplit")
    row._tr.get_or_add_trPr().append(cs)
save(d, OUT, "Paper 7 reading list")
