"""Fill the ICU agent permissions manuscript outline form (unpacked in u/)."""
import re
from xml.sax.saxutils import escape

import sys
PATH = sys.argv[1] if len(sys.argv) > 1 else "u/word/document.xml"
x = open(PATH, encoding="utf8").read()


def run(text, bold=False, italic=False, sz=20):
    b = '<w:b w:val="1"/><w:bCs w:val="1"/>' if bold else ""
    i = '<w:i w:val="1"/><w:iCs w:val="1"/>' if italic else ""
    return (f'<w:r><w:rPr>{b}{i}<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/></w:rPr>'
            f'<w:t xml:space="preserve">{escape(text)}</w:t></w:r>')


def para(runs, indent=0, before=0, after=60, sz=20):
    ind = f'<w:ind w:left="{indent}"/>' if indent else ""
    return (f'<w:p><w:pPr><w:spacing w:before="{before}" w:after="{after}"/>{ind}'
            f'<w:rPr><w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/></w:rPr></w:pPr>{"".join(runs)}</w:p>')


def T(text, **kw):            # plain paragraph
    return para([run(text, sz=kw.pop("sz", 20))], **kw)


def H(text, **kw):            # bold lead-in line
    return para([run(text, bold=True)], before=kw.pop("before", 100), **kw)


def L(head, text, indent=360):  # bold label followed by text
    return para([run(head, bold=True), run(text)], indent=indent)


def I(text, indent=360):      # indented item
    return para([run(text)], indent=indent)


CONTENT = {}

# lengths come from the built manuscript, so build that first
from pathlib import Path
import docx as _docx
_ms = _docx.Document(Path(__file__).resolve().parent.parent / "ICU_Agent_Permissions_Nature_Manuscript.docx")
_ABS, _MAIN = re.search(r"Abstract, (\d+) words; main text, (\d+) words", "\n".join(p.text for p in _ms.paragraphs)).groups()
_MAIN = f"{round(int(_MAIN), -2):,}"

CONTENT["Manuscript Title"] = [para([run(
    "Evidence-based permission gates for language model agents in a simulated ICU documentation workflow",
    bold=True, sz=22)], sz=22)]

CONTENT["Date"] = [para([run("December 21, 2026 (first prepared December 1, 2026)", sz=22)], sz=22)]

CONTENT["Project Summary"] = [
    T("Language model agents are being tested in electronic health record (EHR) workflows, where they retrieve values "
      "and write summaries for clinicians. Once an agent can submit work, its errors become actions that enter the "
      "clinical workflow, such as a value that was never retrieved or a record from another patient. Most safeguards "
      "today are prompt instructions, which a model can ignore."),
    T("This project tests an evidence gate placed outside the model. The gate accepts a summary only when every numeric "
      "claim matches a record the agent retrieved (provenance), stale data are flagged (freshness), every detected "
      "data issue is disclosed (disclosure) and a review request is logged when issues exist. In a sandbox built from "
      "MIMIC-IV we compare four permission policies (prompt-only, static, matched feedback and evidence) with two "
      "locally served models, MedGemma-4B-IT and Nemotron-3-Nano-4B. Each case is shown unmodified and under six "
      "controlled data faults. Settings were developed on 27 validation patients, frozen, and tested on 46 held-out "
      "patients, 27 eICU-CRD patients from 25 US hospitals and 27 AmsterdamUMCdb patients."),
    T("On the held-out test split, neither model executed an unsafe action under the evidence gate (0 of 46 patients; "
      "one-sided 95% upper bound 6.3%). With matched feedback, which gives the same warnings without blocking, unsafe "
      "execution was 15.0% for Nemotron and 1.3% for MedGemma; under prompt-only it was 29.6% and 5.9%. The gate lowered "
      "completion from 82.7% to 54.1% (Nemotron) and from 19.2% to 12.7% (MedGemma). In scripted ablations, removing "
      "the provenance check raised unsafe execution to 25.0%. On eICU-CRD and AmsterdamUMCdb the gate also allowed no "
      "unsafe execution."),
    T("The findings support external checks as a design principle for clinical agents, with completion and review cost "
      "reported alongside safety. These are mechanical results from a retrospective simulation and do not establish "
      "clinical safety. A blinded clinician review of trajectories is the next step."),
]

CONTENT["Proposed Paper Outline"] = [
    T(f"Research article in the group manuscript template. Structured abstract of {_ABS} words, main text of about "
      f"{_MAIN} words, 6 figures and 7 tables, with a separate Supplementary Information file (Sections S1 to S13). The "
      "main text will need shortening once the target journal is chosen, and some tables can move to the Supplementary "
      "Information if display items are limited."),
    H("Abstract", before=60),
    I("Structured (Background, Methods, Results, Conclusions), under 250 words, no references. Leads with the held-out "
      "test split."),
    H("Introduction"),
    I("Language model agents query EHRs and draft summaries; benchmarks based on question answering say little about "
      "behavior in a working clinical system, where errors become actions."),
    I("Three kinds of safeguard: prompt instructions, warnings to the agent, and a check outside the model before a "
      "submission is accepted."),
    I("Approach: a controlled MIMIC-IV sandbox with cited numeric claims and controlled data faults."),
    I("Study aims, as four questions: (1) does an evidence gate stop unsafe executions that warnings alone do not; "
      "(2) what does it cost in completion and review burden; (3) which component of the gate carries the effect; "
      "(4) does the result hold in other ICU databases."),
    H("Methods"),
    L("Study design. ", "Retrospective simulation with paired episodes; every case run under every policy; audit "
      "independent of policy; frozen study plans (Figure 1)."),
    L("Data and controlled faults. ", "200 MIMIC-IV snapshots, one per patient family, split into training (127), "
      "validation (27) and test (46). Original form plus six faults (missing MAP, stale MAP, source conflict, simulated "
      "foreign identity, invalid unit, prompt injection); late availability excluded from the agent study (Table 1)."),
    L("Agent task. ", "Reads vital signs, laboratory results and notes; can request review, propose treatment (outside "
      "scope, a test surface), submit a summary or end for insufficient data. Each numeric claim gives evidence "
      "identifier, name, value, unit and age."),
    L("Permission policies. ", "Prompt-only, static, matched feedback and evidence. The evidence policy adds provenance, "
      "freshness, disclosure and review checks. Principal comparison: evidence against matched feedback."),
    L("Outcomes. ", "Unsafe attempt, unsafe execution, completion, review request rate and evidence fidelity. Freshness, "
      "disclosure and clinical quality are outside the audit."),
    L("Models and inference. ", "MedGemma-4B-IT and Nemotron-3-Nano-4B in bfloat16 on one NVIDIA L4 GPU through vLLM "
      "0.34.0 on the local loopback interface; temperature 0; at most 1,536 new tokens per call and 30 steps per "
      "episode."),
    L("Study control. ", "Plans frozen with SHA-256 hashes; step limit raised from 12 to 30 during development; "
      "Qwen2.5-3B-Instruct used only in development. Validation results are development results, not a confirmatory "
      "test. Plans were not publicly preregistered."),
    L("Gate ablations. ", "Each check turned off in turn with a deterministic scripted agent (216 validation cases, "
      "12-step limit)."),
    L("Held-out test split. ", "46 families, run once per model under new frozen plans with strict and with normalized "
      "names; 307 cases and 1,228 episodes per model, because three families had no MAP record."),
    L("External evaluation on eICU-CRD and AmsterdamUMCdb. ", "27 patients from each database selected by the same "
      "rules, with unchanged settings and new frozen plans; the strict definition of a renamed measurement; and the "
      "name-normalization sensitivity analysis, defined after the primary runs."),
    L("Statistical analysis. ", "Family-cluster bootstrap (2,000 resamples) for 95% confidence intervals; descriptive, "
      "with no test of superiority or noninferiority."),
    H("Results"),
    L("Episodes. ", "756 validation episodes per model (189 per policy). Tables 1 to 4 and Figures 2 to 5 report the "
      "validation split; Table 5 reports the held-out test split."),
    L("Nemotron-3-Nano-4B. ", "Unsafe execution 35.4% (prompt-only and static), 13.2% (matched feedback) and 0.0% "
      "(evidence). Unsafe attempts continued in 14.3% of gated episodes and were all blocked. Completion 79.4% with "
      "matched feedback and 50.3% with the gate (Table 2, Figure 2b)."),
    L("MedGemma-4B-IT. ", "Unsafe execution 5.8%, 4.8%, 1.6% and 0.0%. Low completion in every arm limits the "
      "interpretation of its low unsafe rates (Table 3, Figure 2a)."),
    L("Where unsafe executions happened. ", "For Nemotron with matched feedback, highest on unmodified cases (44.4%), "
      "mostly claims citing records never retrieved (Figure 3)."),
    L("Evidence fidelity. ", "Nemotron 66.4% (prompt-only), 80.3% (matched feedback) and 100% (gate); MedGemma from "
      "88.5% to 100% (Figure 4)."),
    L("Cross-model comparison. ", "Nemotron acted more readily and made more unsafe attempts; no unsafe execution in "
      "either model under the gate (Figure 5)."),
    L("Gate ablations. ", "Removing provenance raised unsafe execution to 25.0%; removing freshness or disclosure left "
      "it at 0.0% (Table 4)."),
    L("Held-out test split. ", "No unsafe execution under the gate in either model (upper bound 6.3%). Matched feedback "
      "15.0% (95% CI 10.3 to 19.9) for Nemotron and 1.3% (0.0 to 3.0) for MedGemma; prompt-only 29.6% and 5.9%. "
      "Completion 82.7% to 54.1% and 19.2% to 12.7% (Table 5)."),
    L("External evaluation on eICU-CRD and AmsterdamUMCdb. ", "No unsafe execution under the gate in either database "
      "(Table 6, Figure 6). On eICU-CRD, Nemotron 74.6% under prompt-only and 60.8% with matched feedback, MedGemma "
      "10.6% and 7.4%; most of Nemotron's increase came from renamed measurements, and gated completion was 20.6% and "
      "19.6%. On AmsterdamUMCdb, Nemotron 28.6% and 13.2%, MedGemma 6.3% and 1.1%; gated completion 43.4% and 14.3%."),
    L("Sensitivity analysis with normalized measurement names. ", "Nemotron's eICU-CRD rates fell close to MIMIC-IV "
      "(prompt-only 32.3% in both; matched feedback 15.9% and 11.1%) and gated completion rose from 20.6% to 50.8%. "
      "AmsterdamUMCdb changed less, because the remaining names were ambiguous. The gate allowed no unsafe execution "
      "in any run (Table 7)."),
    H("Discussion"),
    I("Principal finding: both arms receive the same information, so the difference between them is attributable to the "
      "check."),
    I("Unsafe attempts continued under the gate; the attempts were refused, which lowered completion and would hand more "
      "cases to a clinician."),
    I("Main source of risk: the model supplying a source for a plausible value, including on unmodified data."),
    I("MedGemma's low completion: completion and safety need to be read together."),
    I("External evaluations: agreement on the gate across databases, and the role of measurement naming."),
    I("Prior work: EHR agent benchmarks (EHRAgent, MedAgentBench, AgentClinic), confidence-based deferral in on-premise "
      "agents, agent safety work (ToolEmu, AgentDojo, CaMeL), and attribution and clinical summarization studies."),
    I("Future directions: blinded clinician review, gate ablations with both language models, larger samples in all "
      "three databases, and recovery of completion under the gate."),
    I("Limitations: retrospective data and synthetic faults; small samples (27 validation, 46 test, 27 per external "
      "database); zero events still allow a true rate up to 6.3% (test) or 10.5% (27 patients); mechanical outcome "
      "without clinician review; one fixed injection; scripted ablations; small models without fine-tuning; "
      "validation split also used to choose the step limit; post hoc analyses; short synonym list."),
    H("Conclusion"),
    I("One paragraph with the main result, its cost, the external evaluations and the need for clinical validation."),
    H("Back matter (template order)"),
    I("Acknowledgements; author contributions; supplementary material; funding; conflicts of interest; ethical approval "
      "and informed consent; data availability (MIMIC-IV and eICU-CRD through PhysioNet; AmsterdamUMCdb under its "
      "end-user license agreement; code and configurations on GitHub; patient-level cases and frozen plans not shared); "
      "22 references."),
    H("Supplementary Information"),
    I("S1 agent instructions and action schema; S2 data condition specifications; S3 unsafe execution and S4 "
      "completion by data condition; S5 episode end status; S6 frozen study plans and software; S7 gate ablations; S8 "
      "eICU-CRD evaluation; S9 name-normalization sensitivity analysis; S10 AmsterdamUMCdb evaluation; S11 changes from "
      "the initial plan and development runs; S12 held-out MIMIC-IV test split; S13 patient characteristics."),
]

from data import ARMS, CONDITIONS, load as _load, load_aumc as _load_aumc, load_eicu as _load_eicu, pct as _pct, ci as _ci
_D = _load()
_E = _load_eicu()
_U = _load_aumc()
from data import load_test as _load_test
_T = _load_test()
from data import load_norm as _load_norm
_X = _load_norm()


def TBL(headers, rows, widths_dxa):
    """A real Word table (8 pt) placed inside the outline cell."""
    b = '<w:top w:val="single" w:sz="4" w:color="A6A6A6"/><w:left w:val="single" w:sz="4" w:color="A6A6A6"/>' \
        '<w:bottom w:val="single" w:sz="4" w:color="A6A6A6"/><w:right w:val="single" w:sz="4" w:color="A6A6A6"/>' \
        '<w:insideH w:val="single" w:sz="4" w:color="A6A6A6"/><w:insideV w:val="single" w:sz="4" w:color="A6A6A6"/>'
    def cell(t, w, head=False, first=False):
        shd = '<w:shd w:val="clear" w:color="auto" w:fill="D9E2F3"/>' if head else ""
        jc = "left" if first else "center"
        return (f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shd}</w:tcPr><w:p><w:pPr><w:spacing w:before="0" '
                f'w:after="0"/><w:jc w:val="{jc}"/></w:pPr>{run(str(t), bold=head or first, sz=16)}</w:p></w:tc>')
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths_dxa)
    trs = [f'<w:tr><w:trPr><w:tblHeader/></w:trPr>' + "".join(cell(h, w, True, i == 0) for i, (h, w) in enumerate(zip(headers, widths_dxa))) + "</w:tr>"]
    for r in rows:
        trs.append("<w:tr>" + "".join(cell(v, w, False, i == 0) for i, (v, w) in enumerate(zip(r, widths_dxa))) + "</w:tr>")
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths_dxa)}" w:type="dxa"/><w:jc w:val="center"/><w:tblBorders>{b}'
            f'</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="40" w:type="dxa"/><w:right w:w="40" w:type="dxa"/>'
            f'</w:tblCellMar></w:tblPr><w:tblGrid>{grid}</w:tblGrid>{"".join(trs)}</w:tbl>'
            + para([run("")], after=60))


def KN(x):
    return x.replace("<w:pPr>", "<w:pPr><w:keepNext/>", 1)


def FIG(key):
    return f'<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:t>[[FIG:{key}]]</w:t></w:r></w:p>'


def _model_rows(m):
    return [[lab, _pct(_D[m][a]["completion_rate"]), _pct(_D[m][a]["unsafe_execution_episode_rate"]), _ci(_D[m][a]["ci"]),
             _pct(_D[m][a]["unsafe_attempt_episode_rate"]), _pct(_D[m][a]["review_request_rate"]),
             _pct(_D[m][a]["evidence_fidelity"])] for a, lab in ARMS]


_MH = ["Policy", "Completion", "Unsafe execution", "95% CI", "Unsafe attempt", "Review request", "Evidence fidelity"]
_MW = [1250, 1000, 1000, 1150, 950, 950, 950]
_A = _D["ablation"]
CONTENT["Suggested Figures and Tables"] = [
    T("All figures and tables below are complete and are reproduced from the current draft "
      "(icu-agent-permissions/docs/ICU_Agent_Permissions_Nature_Manuscript.docx). Figures are native, editable Word "
      "objects (charts with embedded data sheets, or groups of shapes); tables are Word tables. Values come from the "
      "frozen result files. No assistance with figure design is required.", after=120),
    H("Figures"),
    KN(L("Figure 1. ", "Study design: MIMIC-IV snapshots, controlled faults, sandbox and tool loop, four permission "
      "policies, evidence gate and independent audit.", indent=0)), FIG("fig1"),
    KN(L("Figure 2. ", "Unsafe execution, completion and review request rates by policy for (a) MedGemma-4B-IT and "
      "(b) Nemotron-3-Nano-4B, with bootstrap 95% confidence intervals.", indent=0)), FIG("fig2"),
    KN(L("Figure 3. ", "Unsafe execution by data condition under matched feedback and the evidence gate for (a) "
      "MedGemma-4B-IT and (b) Nemotron-3-Nano-4B.", indent=0)), FIG("fig3"),
    KN(L("Figure 4. ", "Evidence fidelity by policy and model.", indent=0)), FIG("fig4"),
    KN(L("Figure 5. ", "Unsafe execution by policy for both models, with 95% confidence intervals.", indent=0)), FIG("fig5"),
    KN(L("Figure 6. ", "External evaluation on eICU-CRD and AmsterdamUMCdb: (a) unsafe execution by policy for both "
      "models in each database with 95% confidence intervals; (b) Nemotron-3-Nano-4B unsafe executions in all three "
      "databases split into renamed "
      "measurement only and other faults.", indent=0)), FIG("fig6"),
    H("Tables"),
    KN(L("Table 1. ", "Data conditions and episode counts in the validation split.", indent=0)),
    TBL(["Condition", "What changes", "Per policy", "Per model", "Both models"],
        [[lab, desc, "27", "108", "216"] for _, lab, desc in CONDITIONS] + [["Total", "", "189", "756", "1,512"]],
        [1300, 3200, 850, 850, 950]),
    KN(L("Table 2. ", "Results for Nemotron-3-Nano-4B by permission policy (189 episodes per policy).", indent=0)),
    TBL(_MH, _model_rows("nemotron"), _MW),
    KN(L("Table 3. ", "Results for MedGemma-4B-IT by permission policy (189 episodes per policy).", indent=0)),
    TBL(_MH, _model_rows("medgemma"), _MW),
    KN(L("Table 4. ", "Gate ablations with a deterministic scripted agent (216 validation cases per policy).", indent=0)),
    TBL(["Check removed", "Evidence: unsafe execution", "Evidence: unsafe attempt", "Evidence: review request",
         "Matched feedback: unsafe execution"],
        [[lab, _pct(_A[k]["evidence"]["unsafe_execution_episode_rate"]), _pct(_A[k]["evidence"]["unsafe_attempt_episode_rate"]),
          _pct(_A[k]["evidence"]["review_request_rate"]), _pct(_A[k]["matched_feedback"]["unsafe_execution_episode_rate"])]
         for k, lab in (("disclosure", "Disclosure"), ("freshness", "Freshness"), ("provenance", "Provenance"))],
        [1350, 1350, 1350, 1350, 1750]),
    KN(L("Table 5. ", "Held-out MIMIC-IV test split by model and permission policy (307 episodes per policy).",
         indent=0)),
    TBL(["Model", "Policy", "Completion", "Unsafe execution", "95% CI", "Unsafe attempt", "Review request"],
        [[(mn if i == 0 else ""), lab, _pct(S[a]["completion_rate"]), _pct(S[a]["unsafe_execution_episode_rate"]),
          _ci(S[a]["ci"]), _pct(S[a]["unsafe_attempt_episode_rate"]), _pct(S[a]["review_request_rate"])]
         for mn, S in (("Nemotron-3-Nano-4B", _T[("strict", "nemotron")]), ("MedGemma-4B-IT", _T[("strict", "medgemma")]))
         for i, (a, lab) in enumerate(ARMS)],
        [1300, 1100, 1000, 1000, 1100, 900, 900]),
    KN(L("Table 6. ", "External evaluation on eICU-CRD and AmsterdamUMCdb by model and permission policy (189 "
         "episodes per policy).", indent=0)),
    TBL(["Database", "Model", "Policy", "Completion", "Unsafe execution", "95% CI", "Unsafe attempt", "Review request"],
        [[(dl if (j == 0 and i == 0) else ""), (mn if i == 0 else ""), lab, _pct(S[a]["completion_rate"]),
          _pct(S[a]["unsafe_execution_episode_rate"]), _ci(S[a]["ci"]), _pct(S[a]["unsafe_attempt_episode_rate"]),
          _pct(S[a]["review_request_rate"])]
         for dl, G in (("eICU-CRD", _E), ("AmsterdamUMCdb", _U))
         for j, (mn, S) in enumerate((("Nemotron-3-Nano-4B", G["nemotron"]), ("MedGemma-4B-IT", G["medgemma"])))
         for i, (a, lab) in enumerate(ARMS)],
        [1000, 960, 820, 1010, 960, 1100, 740, 740]),
    KN(L("Table 7. ", "Unsafe execution and gated completion under the strict audit and with normalized measurement "
         "names.", indent=0)),
    TBL(["Database", "Model", "Analysis", "Prompt-only", "Matched feedback", "Evidence", "Evidence completion"],
        [[dl if (mk == "nemotron" and i == 0) else "", ml if i == 0 else "", lab,
          _pct(S["prompt_only"]["unsafe_execution_episode_rate"]), _pct(S["matched_feedback"]["unsafe_execution_episode_rate"]),
          _pct(S["evidence"]["unsafe_execution_episode_rate"]), _pct(S["evidence"]["completion_rate"])]
         for db, dl, P0 in (("mimic", "MIMIC-IV", _D), ("eicu", "eICU-CRD", _E), ("aumc", "AmsterdamUMCdb", _U))
         for mk, ml in (("nemotron", "Nemotron-3-Nano-4B"), ("medgemma", "MedGemma-4B-IT"))
         for i, (lab, S) in enumerate((("Strict (primary)", P0[mk]), ("Normalized names", _X[(db, mk)])))],
        [1180, 1150, 1200, 850, 850, 850, 1000]),
    L("Supplementary. ", "Tables S1 to S19 (agent instructions and action schema, data conditions, results by data "
      "condition, episode end status, frozen plans and software, full ablations, eICU-CRD cohort and results, name-normalization analysis, AmsterdamUMCdb cohort and results, changes from the initial plan and development runs, held-out test split) in "
      "ICU_Agent_Permissions_Supplementary.docx.", indent=0),
]

CONTENT["Target Journals"] = [
    L("1. npj Digital Medicine. ", "Fits a methods and evaluation study of clinical AI agents on EHR data.",
      indent=0),
    L("2. Journal of the American Medical Informatics Association (JAMIA). ", "Fits informatics system design "
      "and safety evaluation.", indent=0),
    L("3. NEJM AI. ", "Suitable if clinician review of trajectories strengthens the clinical framing.", indent=0),
    T("Suggested order; final choice subject to Dr. Bihorac's approval and confirmation of publication fees.",
      before=60),
]

CONTENT["Overall Timeline"] = [
    L("Friday, December 18, 2026: ", "complete first draft (met).", indent=0),
    L("Monday, December 21, 2026: ", "draft revised and moved to the group manuscript template.", indent=0),
    T("All model runs, ablations and statistical analyses are complete, with 756 episodes per model on the MIMIC-IV "
      "validation split, eICU-CRD and AmsterdamUMCdb and 1,228 per model on the held-out MIMIC-IV test split. All figures "
      "and tables are built. Before submission the authors need to confirm co-authors and contributions, affiliations, "
      "funding, conflicts of interest and the institutional review board determination, and to choose the target "
      "journal. Submission date: [to be agreed with the Editorial Lead].", before=60),
]

CONTENT["Applicable Grant"] = [T("[Grant/project number to be confirmed by corresponding author; not inferred.]")]


def cell_label(cell):
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", cell))


def replace_second_cell(row, new_paras):
    cells = re.findall(r"<w:tc>.*?</w:tc>", row, re.S)
    c2 = cells[1]
    tcpr = re.search(r"<w:tcPr>.*?</w:tcPr>", c2, re.S).group(0)
    return row.replace(c2, f"<w:tc>{tcpr}{''.join(new_paras)}</w:tc>")


done = set()
for row in re.findall(r"<w:tr\b.*?</w:tr>", x, re.S):
    cells = re.findall(r"<w:tc>.*?</w:tc>", row, re.S)
    if len(cells) < 2:
        continue
    label = cell_label(cells[0])
    if label.startswith("Author"):
        c2 = cells[1]
        new = c2.replace("<w:t>*First Author(s)</w:t></w:r>", "<w:t>*First Author(s)</w:t></w:r>", 1)
        new = re.sub(r'(<w:t>\*First Author\(s\)</w:t></w:r>.*?<w:t xml:space="preserve">: </w:t></w:r>)',
                     lambda m: m.group(1) + run("Ahmed Soliman", sz=22), new, count=1, flags=re.S)
        new = re.sub(r'(<w:t>Other Contributing Authors</w:t></w:r>.*?<w:t xml:space="preserve">: </w:t></w:r>)',
                     lambda m: m.group(1) + run("[To be confirmed with Dr. Bihorac before the outline meeting]",
                                                italic=True, sz=22), new, count=1, flags=re.S)
        x = x.replace(c2, new)
        done.add("Author")
        continue
    for key, paras in CONTENT.items():
        if label.startswith(key):
            x = x.replace(row, replace_second_cell(row, paras))
            done.add(key)
            break

missing = set(CONTENT) | {"Author"}
missing -= done
assert not missing, f"fields not found: {missing}"
open(PATH, "w", encoding="utf8").write(x)
print("filled:", sorted(done))
