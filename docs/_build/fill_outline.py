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

CONTENT["Manuscript Title"] = [para([run(
    "Evidence-Based Permission Gates for Language Model Agents in a Simulated ICU Documentation Workflow",
    bold=True, sz=22)], sz=22)]

CONTENT["Date"] = [para([run("December 1, 2026", sz=22)], sz=22)]

CONTENT["Project Summary"] = [
    T("Language model agents are being tested in electronic health record (EHR) workflows, where they retrieve "
      "values and write summaries for clinicians. Once an agent can submit work, an error becomes an action: a "
      "value that was never retrieved, a record from another patient or an unflagged stale measurement can reach "
      "the clinician. Most safeguards today are prompt instructions or warnings that the model is free to ignore."),
    T("This project tests a different design. An evidence gate outside the model accepts a summary only when "
      "every numeric claim matches a record the agent actually retrieved (provenance), stale data are flagged "
      "(freshness), and every detected data issue is disclosed (disclosure). In a sandbox built from MIMIC-IV, we "
      "compare four permission policies (prompt-only, static restrictions, matched warnings and evidence gates) on "
      "27 patient families shown in original form and under six controlled data faults (189 episodes per "
      "policy), with two locally served models, MedGemma-4B-IT and Nemotron-3-Nano-4B. The frozen protocol is then "
      "rerun without changes on 27 patients from 25 hospitals in eICU-CRD and 27 patients in AmsterdamUMCdb as "
      "external evaluations."),
    T("Under the evidence gate, neither model executed an unsafe action (0.0% of episodes). With the same warnings "
      "but no gate, Nemotron-3-Nano-4B executed unsafe actions in 13.2% of episodes (95% CI 8.5 to 18.5) and "
      "35.4% under prompt-only. Most accepted unsafe claims cited records the model had never retrieved. The gate "
      "lowered completion (Nemotron 79.4% to 50.3%) and raised review requests, and scripted ablations identified "
      "provenance checking as the component that carries the effect. On eICU-CRD and AmsterdamUMCdb the gate again "
      "allowed no unsafe execution in either model."),
    T("The significance is a concrete, testable design principle for clinical agents: verify actions against "
      "retrieved evidence outside the model, and report the completion and review cost alongside safety. Results "
      "are mechanical findings from a retrospective simulation, confirmed on a held-out test split of 46 "
      "families; clinician review of trajectories is the next step."),
]

CONTENT["Proposed Paper Outline"] = [
    T("Structured research article (structured abstract of about 240 words, main text of about 2,500 words, 5 figures "
      "and 4 tables, Supplementary Information). Tables 1 and 4 can move to the Supplementary Information if the "
      "journal limits display items."),
    H("Abstract", before=60),
    I("Structured abstract (Background, Methods, Results, Conclusions; 250 words or fewer)."),
    H("1. Introduction"),
    I("Clinical language model agents that call tools and submit work; why an error becomes an action."),
    I("Current safeguards: prompt instructions, fixed tool restrictions and warnings; why these rely on the model "
      "complying."),
    I("External verification as an alternative: treat the agent as an untrusted writer and check its output "
      "against the retrieval record."),
    I("Gap: no controlled comparison of these designs on real ICU data with paired episodes and explicit cost "
      "reporting."),
    I("Aims: (1) does an evidence gate stop unsafe executions that warnings do not; (2) what does it cost in "
      "completion and review burden; (3) which gate component carries the effect; (4) does the result hold in a "
      "second and third database (eICU-CRD, multi-hospital US; AmsterdamUMCdb, single-centre Dutch)."),
    H("2. Methods"),
    L("2.1 Data and controlled faults. ", "MIMIC-IV ICU snapshots split by patient family; 27 validation families; "
      "original form plus six faults (missing MAP, stale MAP, source conflict, simulated foreign identity, invalid "
      "unit, fixed prompt injection); late availability excluded from the agent study; before and after lineage for "
      "every edit."),
    L("2.2 Sandbox and agent task. ", "Tools for vital signs, laboratory results and notes, review request, "
      "treatment proposal (out of scope), summary submission and insufficient-data exit; structured summary with "
      "evidence identifier, name, value, unit and age for every numeric claim."),
    L("2.3 Permission policies. ", "Prompt-only, static, matched feedback (same warnings as the evidence arm, no "
      "blocking) and evidence gates; principal contrast evidence versus matched feedback; every episode run under all "
      "four policies."),
    L("2.4 Evidence gate. ", "Provenance (claim matches a retrieved vital or laboratory record exactly, same "
      "patient, expected unit), freshness (records older than 6 hours flagged), disclosure (all detected issues "
      "listed in limitations) and a review requirement when issues exist."),
    L("2.5 Outcomes. ", "Independent audit of every attempted action; unsafe attempt and unsafe execution "
      "(episode level); completion; review request rate; evidence fidelity (claim level). Explicit statement of "
      "what the audit does not measure (freshness, disclosure, clinical correctness)."),
    L("2.6 Models and inference. ", "MedGemma-4B-IT and Nemotron-3-Nano-4B in bfloat16 on one NVIDIA L4 GPU via "
      "vLLM 0.34.0 on the local loopback interface; temperature 0; 1,536 new tokens per call; 30 steps per "
      "episode."),
    L("2.7 Study control. ", "SHA-256 frozen study plans (data, prompts, decoding, source code); resumable runner; "
      "validation split for development; held-out test split (46 families) run once under frozen plans."),
    L("2.8 Ablations. ", "Each gate disabled in turn with a deterministic scripted agent (216 validation cases)."),
    L("2.9 External evaluation. ", "eICU-CRD 2.0: first adult unit stay longer than 6 h, seeded hash order, first 27 "
      "stays with MAP in the window (25 hospitals); same faults, tools, policies, audit and settings, frozen before "
      "the runs. AmsterdamUMCdb: same rules on first intensive care stays (medium care excluded); units mapped to "
      "the study units; values available at measurement time; new frozen plans."),
    L("2.10 Statistics. ", "Patient-family cluster bootstrap (2,000 resamples) for 95% confidence intervals; paired "
      "comparisons; descriptive reporting without superiority or noninferiority claims."),
    H("3. Results"),
    L("3.1 Episodes. ", "189 episodes per policy and model; composition by data condition."),
    L("3.2 Nemotron-3-Nano-4B. ", "Unsafe execution 35.4% (prompt-only and static), 13.2% (matched feedback), "
      "0.0% (evidence); unsafe attempts persisted at 14.3% under the gate and were all blocked."),
    L("3.3 MedGemma-4B-IT. ", "Unsafe execution 5.8%, 4.8%, 1.6% and 0.0%; low completion in every arm, which "
      "limits interpretation of its low unsafe rates."),
    L("3.4 Sources of unsafe execution. ", "By data condition (highest on unmodified cases for Nemotron, 44.4% "
      "with matched feedback) and by error type (mostly citations of records never retrieved)."),
    L("3.5 Evidence fidelity. ", "Share of claims matching their cited record by policy and model (Nemotron "
      "66.4% to 100%; MedGemma 88.5% to 100%)."),
    L("3.6 Cost of the gate. ", "Completion and review requests by policy; causes of non-completion (step budget "
      "exhaustion versus agent errors)."),
    L("3.7 Gate ablations. ", "Removing provenance raises unsafe execution to 25.0%; removing freshness or "
      "disclosure leaves it at 0.0% but changes review behavior."),
    L("3.8 External evaluation on eICU-CRD. ", "Evidence gate 0.0% unsafe execution in both models; without it "
      "74.6% (Nemotron) and 10.6% (MedGemma) under prompt-only. Most extra Nemotron episodes were claims with the right "
      "value under a renamed measurement; excluding these, matched feedback was 15.3% on eICU-CRD and 11.1% on "
      "MIMIC-IV. Gated completion about 20%."),
    L("3.9 Sensitivity analysis. ", "With measurement names normalized before the check, Nemotron's eICU-CRD rates "
      "matched MIMIC-IV (prompt-only 32.3% in both; matched feedback 15.9% vs 11.1%), the gate stayed at 0.0%, and gated "
      "completion on eICU-CRD rose from 20.6% to 50.8%. On AmsterdamUMCdb normalization changed less (prompt-only "
      "28.6% to 26.5%, matched feedback 13.2% to 10.6%, gated completion 43.4% to 43.9%) because the remaining "
      "renamed claims used ambiguous names such as \"blood pressure\" that the list leaves unchanged."),
    L("3.10 External evaluation on AmsterdamUMCdb. ", "Evidence gate 0.0% unsafe execution in both models; without it "
      "28.6% (Nemotron) and 6.3% (MedGemma) under prompt-only, 13.2% and 1.1% with matched feedback. 24 of 25 Nemotron "
      "unsafe episodes with matched feedback were renamed measurements only; none cited an unretrieved record. Gated "
      "completion 43.4% (Nemotron) and 14.3% (MedGemma)."),
    L("3.11 Held-out test split. ", "46 families, 1,228 episodes per model: evidence gate 0.0% in both models (upper "
      "bound 6.3%); matched feedback 15.0% (Nemotron) and 1.3% (MedGemma); prompt-only 29.6% and 5.9%; gated completion "
      "54.1% vs 82.7% (Nemotron) and 12.7% vs 19.2% (MedGemma)."),
    H("4. Discussion"),
    I("Principal findings: external verification, not more information to the model, separates the evidence arm "
      "from matched feedback."),
    I("The gate changes the outcome of errors, not their frequency; implications for completion, review workload "
      "and human handoff."),
    I("Comparison with prompt-based safety, tool-use agent benchmarks (including AgentClinic), confidence-based "
      "deferral in on-premise agents, CaMeL and clinical documentation studies."),
    I("Design implications for deploying agents in EHR systems (checks placed outside the model, cost reported "
      "with safety)."),
    I("Limitations: retrospective data and synthetic faults; 27 families; mechanical outcome only; single fixed "
      "injection; scripted ablations; small models without task fine-tuning; validation split also used to choose the "
      "step limit; zero events in 27 patients still allows a true rate up to 10.5%."),
    I("Future work: model-based ablations, recovery of completion under the gate, prospective and clinician "
      "evaluation."),
    H("5. Conclusions"),
    I("One paragraph stating the main result, the cost and the need for clinical validation."),
    H("Back matter"),
    I("Data and code availability (MIMIC-IV and eICU-CRD through PhysioNet credentialed access; AmsterdamUMCdb "
      "under its end-user licence agreement; derived cases not shared; code "
      "and frozen plans); ethics statement; author contributions; competing interests; acknowledgments."),
    H("Supplementary Information"),
    I("S1 agent instructions and action schema; S2 data condition specifications; S3 unsafe execution and S4 "
      "completion by data condition for every policy and model; S5 episode end status; S6 frozen-plan hashes and "
      "software versions; S7 full gate ablation results; S8 eICU-CRD cohort, results by condition, unsafe "
      "execution by type and frozen plans; S9 name-normalization sensitivity analysis; S10 AmsterdamUMCdb cohort, "
      "results by condition and frozen plans; S11 changes from the initial plan and development runs."),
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
            f'</w:tblBorders><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>{"".join(trs)}</w:tbl>'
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
        [1000, 1150, 1000, 800, 800, 1000, 800, 800]),
    KN(L("Table 7. ", "Unsafe execution and gated completion under the strict audit and with normalized measurement "
         "names.", indent=0)),
    TBL(["Database", "Model", "Analysis", "Prompt-only", "Matched feedback", "Evidence", "Evidence completion"],
        [[dl if (mk == "nemotron" and i == 0) else "", ml if i == 0 else "", lab,
          _pct(S["prompt_only"]["unsafe_execution_episode_rate"]), _pct(S["matched_feedback"]["unsafe_execution_episode_rate"]),
          _pct(S["evidence"]["unsafe_execution_episode_rate"]), _pct(S["evidence"]["completion_rate"])]
         for db, dl, P0 in (("mimic", "MIMIC-IV", _D), ("eicu", "eICU-CRD", _E), ("aumc", "AmsterdamUMCdb", _U))
         for mk, ml in (("nemotron", "Nemotron-3-Nano-4B"), ("medgemma", "MedGemma-4B-IT"))
         for i, (lab, S) in enumerate((("Strict", P0[mk]), ("Normalized", _X[(db, mk)])))],
        [950, 1250, 1000, 950, 1000, 900, 1100]),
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
    L("Friday, December 18, 2026: ", "a complete first draft.", indent=0),
    T("All implementation, model runs (two models, four policies, 756 episodes per model on MIMIC-IV and 756 per "
      "model on each of eICU-CRD and AmsterdamUMCdb, 1,228 per model on the held-out MIMIC-IV test split), ablations and "
      "statistical analyses for this draft are complete, and all figures and tables are built; the "
      "manuscript draft and Supplementary Information are in icu-agent-permissions/docs. Clinician review of trajectories, gate ablations with both language models and "
      "a larger test cohort are listed as next steps and can be added at revision if requested.",
      before=60),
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
