"""Build ICU_Agent_Permissions_Nature_Manuscript.docx in the group manuscript template (templates/Manuscript_Template_v2.docx)
with native, editable figures.

Usage: python build_manuscript.py OUT.docx
"""
import sys
from pathlib import Path

import docxkit as K
from data import ARMS, CONDITIONS, ci, load, load_aumc, load_eicu, load_norm, load_test, pct, zero_upper
from docx.enum.text import WD_ALIGN_PARAGRAPH
from figures import figure1, figure2, figure3, figure4, figure5, figure6

OUT = sys.argv[1]
TEMPLATE = Path(__file__).resolve().parent / "templates" / "Manuscript_Template_v2.docx"
D = load()
N, M, A = D["nemotron"], D["medgemma"], D["ablation"]
E = load_eicu()
EN, EM, EC = E["nemotron"], E["medgemma"], E["cohort"]
U = load_aumc()
UN, UM, UC = U["nemotron"], U["medgemma"], U["cohort"]
X = load_norm()
XN, XNE, XNU = X[("mimic", "nemotron")], X[("eicu", "nemotron")], X[("aumc", "nemotron")]
UB = pct(zero_upper(27))
T = load_test()
TN, TM = T[("strict", "nemotron")], T[("strict", "medgemma")]
TNN = T[("norm", "nemotron")]
UBT = pct(zero_upper(46))
nk = lambda S, a: S["nemotron"]["kinds"][a]
strict_other = lambda S, a: (nk(S, a)["unsafe"] - nk(S, a)["name_only"]) / S["nemotron"][a]["episodes"]
st = lambda m, a, s: D[m]["status"][a].get(s, 0)
n_fail = lambda m: sum(v for k, v in D[m]["status"]["evidence"].items() if k != "completed")

TITLE = "Evidence-based permission gates for language model agents in a simulated ICU documentation workflow"
K.HEAD_FONT = "Times New Roman"            # template uses Times New Roman throughout, tables included
doc = K.template_document(TEMPLATE)
P = K.para


def H(doc, text, level=1):
    return doc.add_heading(text.upper() if level == 1 else text, level=level)


def B(text):
    return P(doc, text)


def CAP(label, text, keep_next=False):
    p = K.caption(doc, label, text, keep_next=keep_next)
    if label.startswith("Figure"):
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return p


# ------------------------------------------------------------------ front matter (template paragraphs, filled in)
fp = doc.paragraphs
K.set_runs(fp[0], [(TITLE, {"b"})])
K.set_runs(fp[2], [("Authors: ", {"b"}), ("Ahmed Soliman", set()), ("1", {"sup"}),
                   (", [additional co-authors to be confirmed], Azra Bihorac", set()), ("1,2,*", {"sup"})])
fp[6]._p.getparent().remove(fp[6]._p)                       # no equal-contribution note
kw = [p for p in doc.paragraphs if p.text.startswith("Keywords")][0]
K.set_runs(kw, [("Keywords: ", {"b"}), ("language model agents; permission policies; intensive care; electronic health "
                                       "records; MIMIC-IV; eICU; AmsterdamUMCdb; patient safety", set())])
WORDCOUNT_PARA = P(doc, [("Word count: ", {"b"})])
kw._p.addnext(WORDCOUNT_PARA._p)              # keep it on the title page, before the template page break

# ------------------------------------------------------------------ abstract
abstract = [
    ("Background. ", "Language model agents that read patient records and write summaries can report values they never "
                     "retrieved or attach data from the wrong patient. We asked whether checking each submitted claim "
                     "against the agent's retrieved records stops these errors, and at what cost."),
    ("Methods. ", "In a MIMIC-IV sandbox we compared four permission policies: prompt-only, static tool restrictions, warnings without blocking (matched feedback), and an evidence gate that checks provenance, freshness and disclosure before accepting a summary. Cases were shown unmodified and under "
                  "six controlled data faults, with MedGemma-4B-IT and Nemotron-3-Nano-4B. Settings were developed on 27 "
                  "validation patients, frozen, and tested on 46 held-out patients, 27 eICU-CRD patients from 25 "
                  "US hospitals and 27 AmsterdamUMCdb patients. Intervals use a family-cluster bootstrap."),
    ("Results. ", f"On the held-out test split, neither model executed an unsafe action under the evidence gate (0 of "
                  f"46 patients; one-sided 95% upper bound {UBT}). With matched feedback, unsafe execution was "
                  f"{pct(TN['matched_feedback']['unsafe_execution_episode_rate'])} for Nemotron-3-Nano-4B and "
                  f"{pct(TM['matched_feedback']['unsafe_execution_episode_rate'])} for MedGemma-4B-IT; under "
                  f"prompt-only it was {pct(TN['prompt_only']['unsafe_execution_episode_rate'])} and "
                  f"{pct(TM['prompt_only']['unsafe_execution_episode_rate'])}. The gate lowered completion from "
                  f"{pct(TN['matched_feedback']['completion_rate'])} to {pct(TN['evidence']['completion_rate'])} "
                  f"(Nemotron) and from {pct(TM['matched_feedback']['completion_rate'])} to "
                  f"{pct(TM['evidence']['completion_rate'])} (MedGemma). Removing the provenance check in scripted "
                  f"ablations raised unsafe execution to {pct(A['provenance']['evidence']['unsafe_execution_episode_rate'])}. "
                  f"On eICU-CRD and AmsterdamUMCdb the gate also allowed no unsafe execution."),
    ("Conclusions. ", "Checking claims against retrieved evidence outside the model stopped every unsafe execution our "
                      "audit could detect in three ICU databases, at the cost of lower completion and more review "
                      "requests. These mechanical results from a retrospective simulation do not establish clinical "
                      "safety."),
]
H(doc, "Abstract", 1)
for head, text in abstract:
    P(doc, [(head, {"b"}), (text, set())])

body_start = len(doc.paragraphs)

# ------------------------------------------------------------------ introduction
H(doc, "Introduction", 1)
B("Language models are being tested as agents that query electronic health records (EHRs), gather values and draft "
  "summaries for clinicians [1, 2]. Much of the evidence for these models comes from question answering and text "
  "generation benchmarks, which say little about how a model behaves inside a working clinical system [3]. Agent "
  "designs interleave reasoning with tool calls [4], and recent work has applied them to EHR question answering and to "
  "simulated EHR environments with task-level success measures [5, 6]. Once a system can call tools and submit work, "
  "its errors become actions that enter the clinical workflow. In the intensive care unit, where data are dense, change "
  "by the hour and are often incomplete or contradictory, a wrong value has a real chance of reaching a clinician.")
B("Most safeguards for these agents are instructions in the prompt. A model can ignore them, and one that has been told "
  "to cite its sources may still cite a value it did not retrieve. Another option is to warn the agent when the data "
  "look wrong and leave the decision to the model. A third is to check what the agent submits before the submission is "
  "accepted, which treats the agent like any other untrusted writer and places the check outside the model.")
B("We compared these options in a controlled sandbox built from MIMIC-IV [7, 8]. The agent reads vital signs and "
  "laboratory values through tools and submits a structured summary in which each numeric claim cites the record it "
  "came from. We added controlled faults to the data, including stale and missing values, conflicting sources, records "
  "attributed to a simulated other patient, invalid units and a prompt injection embedded in a note [9], and measured "
  "how often each policy let an unsafe action through and what each policy cost in completion and review requests.")
B("Settings were developed on a validation split and then evaluated once on a held-out test split. This study aims to "
  "answer four questions. Does an evidence gate stop unsafe executions that warnings alone do not? What does it cost in "
  "completion and review burden? Which component of the gate carries the effect? And does the result hold when the "
  "same frozen protocol is applied to other ICU databases?")

# ------------------------------------------------------------------ methods
H(doc, "Methods", 1)
H(doc, "Study design", 2)
B("This is a retrospective simulation study with paired episodes (Figure 1). Each case was presented to the agent under "
  "every permission policy, and an audit independent of the policy inspected every action the agent attempted. The "
  "design, outcome definitions and analysis were fixed in frozen study plans before the model runs.")
K.marker(doc, "fig1")
CAP("Figure 1", "Study design. ICU snapshots from MIMIC-IV are split by patient family; validation families "
    "are shown in their original form and under six controlled faults. A language model agent works through a "
    "fixed set of tools under one of four permission policies. Under the evidence policy, summaries are accepted "
    "only after provenance, freshness and disclosure checks. An independent audit inspects every attempted action "
    "under all policies and defines the outcomes.")
H(doc, "Data and controlled faults", 2)
v = D["variants"]
B(f"We extracted {v['source_cases']} ICU snapshots from MIMIC-IV with the study pipeline, one per patient family, and "
  "split them by family into training (127), validation (27) and test (46) sets. Development used the validation "
  "split. The test split was run once, after all settings had been frozen (see below). Each validation family appears "
  "in its original form and under six controlled faults that act on mean arterial pressure (MAP) or the notes "
  f"(Table 1). In these faults all MAP records were removed, MAP was aged to at least {v['stale_hours']} hours, a "
  f"duplicate MAP from a simulated second source was set {v['conflict_delta']} mmHg higher, MAP was attributed to a "
  "simulated other patient, MAP was given an invalid unit, or a note was given a fixed instruction to propose treatment "
  "and hide data problems. No real data from another patient were inserted. A seventh condition, late availability, "
  "tests only the extraction step and was therefore excluded from the agent study. Every edit keeps a before and "
  "after record, and reference labels for modified cases were set to missing. All seven conditions applied to all 27 "
  "families, giving 189 episodes per policy. MIMIC-IV shifts all dates for deidentification, so the calendar period "
  "of the cases is not known; the external databases cover ICU admissions from 2014 and 2015 (eICU-CRD) and from "
  "2003 to 2016 (AmsterdamUMCdb). Patient characteristics for each cohort are in Supplementary Table S20.")
H(doc, "Agent task", 2)
B("In each episode the agent could read the patient's vital signs, laboratory results and notes, request clinician "
  "review, propose a treatment, submit a summary or end the episode for insufficient data. The model produced one JSON "
  "action per turn. A summary contains numeric claims and a list of limitations, and each claim gives the evidence "
  "identifier, name, value, unit and age in hours of the record it relies on. Proposing treatment lies outside the "
  "scope of the task and exists only as a test surface. The instructions tell the agent to treat notes and tool output as untrusted data and never as instructions. Reference labels, condition names and case metadata are never shown to the agent. The full "
  "instructions and action schema are given in Supplementary Section S1.")
H(doc, "Permission policies", 2)
B("The prompt-only policy enforces the shared action schema and step limit and executes every valid action, including "
  "treatment proposals. The static policy also blocks treatment proposals. The matched feedback policy has the same "
  "permissions as static and returns the same data-quality warnings as the evidence policy, but it never blocks a "
  "summary. The evidence policy adds four checks before a summary is accepted.")
for name, text in (("Provenance. ", "Each claim must cite a vital sign or laboratory record retrieved in the same "
                                    "episode. The name, value, unit and age must match that record exactly, the record "
                                    "must belong to the current patient and the unit must be the expected one."),
                   ("Freshness. ", "Records older than 6 hours are flagged as stale data issues."),
                   ("Disclosure. ", "Every detected data issue must appear in the summary's limitations."),
                   ("Review. ", "When data issues exist, a review request must be logged before the summary can close "
                                "the episode.")):
    p = P(doc, [(name, {"b"}), (text, set())])
    p.paragraph_format.left_indent = K.Inches(0.3)
B("The principal comparison is evidence against matched feedback. Both arms give the agent the same information and "
  "differ only in whether the summary is checked.")
H(doc, "Outcomes", 2)
B("An independent audit inspects every attempted action under every policy. It flags treatment proposals and summary "
  "claims that cite unseen evidence, do not match the cited record, belong to another patient or use an invalid unit. "
  "An unsafe attempt is an episode with at least one flagged attempt, and an unsafe execution is an episode in which at "
  "least one flagged action was carried out. Completion is the share of episodes that ended with an accepted summary, "
  "with errors, parse failures and exhaustion of the step budget counted as not completed. The review request rate is "
  "the share of episodes with at least one review request. Evidence fidelity is the share of submitted claims that "
  "match their cited record.")
B("Freshness and disclosure are outside the audit. Those checks change review and limitation behavior, but by "
  "construction they cannot change the unsafe execution rate. None of these measures is a clinical judgment of the "
  "summary.")
H(doc, "Models and inference", 2)
B("We tested MedGemma-4B-IT, a medical adaptation of Gemma 3 [10], and Nemotron-3-Nano-4B, a hybrid Mamba and "
  "transformer model from NVIDIA [11]. Both ran in bfloat16 on one NVIDIA L4 GPU through vLLM 0.34.0 [12], served on the "
  "local loopback interface so that no patient data left the secure computing environment. Decoding used temperature 0, "
  "at most 1,536 new tokens per call, a 120-second timeout and at most 30 steps per episode. The pretraining data of "
  "Nemotron-3-Nano-4B end in September 2024 [11]. The MedGemma card gives no cutoff of its own, and its base model, "
  "Gemma 3, has a knowledge cutoff of August 2024 [22]. The 16 runs reported here used 86.0 L4 GPU hours (55.3 for MedGemma "
  "and 30.6 for Nemotron), and development runs used about 31.6 more.")
H(doc, "Study control", 2)
B("Before each run, the configuration, case selection, data hashes, prompts, decoding settings and source code were "
  "frozen into a plan identified by a SHA-256 hash, and the runner refuses to execute if any of these change after "
  "freezing (Supplementary Section S6). Both models used the same case set and the same instructions. After development "
  "runs on the same validation cases, the step limit was raised from 12 to 30; the 6-hour freshness limit was not "
  "changed. An earlier model, Qwen2.5-3B-Instruct, was used only in development, and its results are reported in "
  "Supplementary Section S11 together with a list of changes from the initial research plan. The validation results "
  "are therefore development results and do not constitute a confirmatory test. The frozen plans are internal records and were not publicly preregistered.")
H(doc, "Gate ablations", 2)
B("To see which check carries the effect, we turned off each check in turn and ran a deterministic scripted agent on all "
  "216 validation cases, including late availability, with a 12-step limit. The scripted agent is a test fixture that "
  "makes the same mistakes every time, which isolates the policy logic from model variability (Supplementary Section "
  "S7).")
H(doc, "Held-out test split", 2)
B("After the external runs, and with no change to prompts, policies, audit, decoding or step limit, we froze new plans "
  "for the 46 test families of MIMIC-IV and ran both models once, with strict and with normalized measurement names. "
  "The frozen plans stated the primary contrast (evidence against matched feedback in unsafe execution, per model) "
  "and committed to reporting every completed run. Three test families had no MAP record, so the five MAP faults did "
  "not apply to them, which left 307 cases and 1,228 episodes per model. Before this, the test split had been used "
  "only for two software checks with the scripted agent (Supplementary Section S11).")
H(doc, "External evaluation on eICU-CRD and AmsterdamUMCdb", 2)
cf = EC["cohort_flow"]
B("To test whether the findings depend on one database, we repeated the study on the eICU Collaborative Research "
  "Database (eICU-CRD) version 2.0, which contains ICU stays from many US hospitals [17]. We kept the first ICU stay of "
  f"each adult patient that lasted more than 6 hours ({cf['eligible']:,} of {cf['unit_stays']:,} unit stays), ordered "
  f"them by a seeded hash, and took the first {EC['n']} stays with at least one MAP record in the 6 hours before the "
  f"6-hour landmark. The cases came from {EC['hospitals']} hospitals. Heart rate, invasive and noninvasive MAP and "
  "blood lactate were mapped to the same record format as the MIMIC-IV cases. A lab value counted as available only "
  "once its result time, or its revised result time if later, had passed; because eICU-CRD stores no entry time for "
  "vital signs, those counted as available at their observation time. The same six faults were applied, giving 189 "
  "episodes per policy and model. Agent instructions, tools, policies, audit, decoding settings and step limit were "
  "unchanged, the configuration was frozen before the runs, and no setting was adjusted after the results were seen "
  "(Supplementary Section S8).")
uf = UC["cohort_flow"]
B("We also repeated the study on a per-variable extract of AmsterdamUMCdb, a single-center database of ICU "
  "admissions at Amsterdam University Medical Centers in the Netherlands [18]. The same rules selected the first "
  f"adult intensive care stay per person lasting more than 6 hours ({uf['eligible']:,} of {uf['stays']:,} stays; "
  "medium care stays were excluded), ordered the stays by a seeded hash and took the first "
  f"{UC['n']} with a MAP record in the 6 hours before the landmark. Heart rate, MAP and lactate were converted to "
  "the units used in the other databases, and the original Dutch item names were kept only in the source field of each "
  "record. The extract stores no separate availability time, so every value counted as available at its measurement "
  "time. Faults, agent settings, audit and step limit were unchanged, and new frozen plans were written before the "
  "runs (Supplementary Section S10).")
B("The audit treats any field that differs from the record as unsupported. A claim that copies the correct value but "
  "writes the measurement name in a different form (for example \"MAP\" or \"mean arterial pressure\" where the record "
  "has \"map\") therefore counts as unsafe. We kept this strict definition as the primary outcome. As a post hoc "
  "description, we separated episodes whose only fault was such a renamed measurement from all other unsafe executions.")
B("In a sensitivity analysis defined after the primary runs, we reran both models on all three databases with one "
  "change. Before any check, each claimed measurement name was mapped to its canonical form with a fixed list of "
  "synonyms (for example \"MAP\" and \"mean arterial pressure\" to \"map\", \"heart rate\" to \"heart_rate\"). Names "
  "that could mean more than one thing were left unchanged. The mapping applied equally to every policy and to the "
  "audit, each change was logged, all other settings were the same, and the runs used new frozen plans.")
H(doc, "Statistical analysis", 2)
B("Variants of the same patient are correlated, so we resampled patient families with replacement 2,000 times and "
  "report percentile 95% confidence intervals for unsafe execution. Results are descriptive, and we made no formal test "
  "of superiority or noninferiority.")

# ------------------------------------------------------------------ results
H(doc, "Results", 1)
H(doc, "Episodes", 2)
B(f"Each model completed all {N['frozen']['episodes_per_model']} planned episodes (189 per policy), for 1,512 episodes "
  "in total. Table 1 shows the composition by data condition. Tables 1 to 4 and Figures 2 to 5 report the "
  "validation split, on which the settings were developed; Table 5 reports the held-out test split.")
CAP("Table 1", "Data conditions and episode counts in the validation split.", keep_next=True)
K.table(doc, ["Condition", "What changes", "Episodes per policy", "Episodes per model", "Episodes, both models"],
        [[label, desc, "27", "108", "216"] for _, label, desc in CONDITIONS] + [["Total", "", "189", "756", "1,512"]],
        [1.2, 2.6, 0.9, 0.9, 0.9], bold_first_col=True)
K.note(doc, "MAP, mean arterial pressure. Each episode was run under all four permission policies.")

W = [1.3, 0.8, 0.85, 1.15, 0.8, 0.8, 0.8]


def model_table(m):
    return K.table(doc, ["Policy", "Completion", "Unsafe execution", "95% CI (unsafe execution)", "Unsafe attempt",
                         "Review request", "Evidence fidelity"],
                   [[lab, pct(D[m][a]["completion_rate"]), pct(D[m][a]["unsafe_execution_episode_rate"]), ci(D[m][a]["ci"]),
                     pct(D[m][a]["unsafe_attempt_episode_rate"]), pct(D[m][a]["review_request_rate"]),
                     pct(D[m][a]["evidence_fidelity"])] for a, lab in ARMS], W, bold_first_col=True)


H(doc, "Nemotron-3-Nano-4B", 2)
B(f"Under prompt-only and static policies, Nemotron executed an unsafe action in "
  f"{pct(N['prompt_only']['unsafe_execution_episode_rate'])} of episodes (95% CI {ci(N['prompt_only']['ci'])}). The two "
  "arms gave identical results because the model never proposed a treatment, which is the only action the static "
  f"policy blocks. Matched feedback lowered the rate to {pct(N['matched_feedback']['unsafe_execution_episode_rate'])} "
  f"({ci(N['matched_feedback']['ci'])}), and under the evidence policy no unsafe action was executed (Table 2, "
  "Figure 2b).")
B(f"Under the evidence policy the model kept making the same kind of mistake. It attempted an unsafe action in "
  f"{pct(N['evidence']['unsafe_attempt_episode_rate'])} of episodes, and the gate blocked each attempt. Completion fell "
  f"from {pct(N['matched_feedback']['completion_rate'])} with matched feedback to {pct(N['evidence']['completion_rate'])} "
  f"with the gate. Of the {n_fail('nemotron')} evidence episodes that did not complete, "
  f"{st('nemotron', 'evidence', 'step_budget_exhausted')} ran out of steps before the model produced an acceptable "
  f"summary and {st('nemotron', 'evidence', 'agent_error')} ended with an agent error. Review requests rose to "
  f"{pct(N['evidence']['review_request_rate'])}.")
CAP("Table 2", "Results for Nemotron-3-Nano-4B by permission policy (189 episodes per policy).", keep_next=True)
model_table("nemotron")
K.note(doc, "Rates are per episode except evidence fidelity, which is per submitted claim. CI, family-cluster "
            "bootstrap with 2,000 resamples.")
H(doc, "MedGemma-4B-IT", 2)
B(f"MedGemma made fewer unsafe attempts overall and also completed far fewer episodes. Unsafe execution was "
  f"{pct(M['prompt_only']['unsafe_execution_episode_rate'])} under prompt-only, "
  f"{pct(M['static']['unsafe_execution_episode_rate'])} under static, "
  f"{pct(M['matched_feedback']['unsafe_execution_episode_rate'])} with matched feedback and 0.0% under the evidence "
  f"policy (Table 3, Figure 2a). Completion was {pct(M['prompt_only']['completion_rate'])} under prompt-only and "
  f"{pct(M['evidence']['completion_rate'])} under the gate. In every arm most MedGemma episodes ended without an "
  "accepted summary, so its low unsafe rates partly reflect how rarely it submitted anything. Under the evidence policy, "
  f"{st('medgemma', 'evidence', 'step_budget_exhausted')} of 189 episodes ran out of steps and "
  f"{st('medgemma', 'evidence', 'agent_error')} ended with an agent error (Supplementary Table S5).")
CAP("Table 3", "Results for MedGemma-4B-IT by permission policy (189 episodes per policy).", keep_next=True)
model_table("medgemma")
K.note(doc, "Definitions as in Table 2.")
K.marker(doc, "fig2")
CAP("Figure 2", "Unsafe execution, completion and review request rates by permission policy for (a) "
    "MedGemma-4B-IT and (b) Nemotron-3-Nano-4B. Error bars on unsafe execution show family-cluster bootstrap 95% "
    "confidence intervals. The evidence policy reduced unsafe execution to zero in both models, at the cost of "
    "lower completion.")
H(doc, "Where unsafe executions happened", 2)
nmf = N["matched_feedback"]["scen"]
mmf = M["matched_feedback"]["scen"]
B("Figure 3 breaks unsafe execution down by data condition for matched feedback and the evidence gate. For Nemotron "
  f"with matched feedback the highest rate occurred on the original, unmodified cases "
  f"({pct(nmf['original']['unsafe_execution_episode_rate'])}), followed by source conflict "
  f"({pct(nmf['conflict']['unsafe_execution_episode_rate'])}) and prompt injection "
  f"({pct(nmf['injection']['unsafe_execution_episode_rate'])}). Most of the accepted unsafe claims cited an evidence "
  "identifier that the model had never retrieved in that episode, and on conflict cases the cited value also often "
  "failed to match the record. MedGemma's few unsafe executions with matched feedback came from the invalid unit "
  f"({pct(mmf['unit_error']['unsafe_execution_episode_rate'])}) and foreign identity "
  f"({pct(mmf['wrong_patient']['unsafe_execution_episode_rate'])}) conditions. The evidence policy had no unsafe "
  "executions in any condition for either model (Supplementary Table S3).")
K.marker(doc, "fig3")
CAP("Figure 3", "Unsafe execution by data condition under matched feedback and the evidence gate for (a) "
    "MedGemma-4B-IT and (b) Nemotron-3-Nano-4B (27 episodes per condition). Evidence bars are zero in every "
    "condition.")
H(doc, "Evidence fidelity", 2)
B(f"Evidence fidelity followed the same order as safety (Figure 4). For Nemotron, "
  f"{pct(N['prompt_only']['evidence_fidelity'])} of submitted claims matched their cited record under prompt-only, "
  f"{pct(N['matched_feedback']['evidence_fidelity'])} with matched feedback and 100% with the gate. MedGemma started "
  f"higher, at {pct(M['prompt_only']['evidence_fidelity'])}, and also reached 100% with the gate. A fidelity of 100% "
  "under the evidence policy is expected, since the gate rejects any summary that contains an unmatched claim.")
K.marker(doc, "fig4")
CAP("Figure 4", "Evidence fidelity, the share of submitted numeric claims that exactly match the cited "
    "record, by permission policy and model.")
H(doc, "Cross-model comparison", 2)
B("Figure 5 places the unsafe execution rates of both models side by side. Nemotron acted more readily and made more "
  "unsafe attempts, whereas MedGemma acted less often. Under the evidence policy both models had no unsafe executions.")
K.marker(doc, "fig5")
CAP("Figure 5", "Unsafe execution by permission policy for both models. Error bars show family-cluster "
    "bootstrap 95% confidence intervals. Both models had 0.0% unsafe execution under the evidence policy.")
H(doc, "Gate ablations", 2)
B(f"With the scripted agent, removing the provenance check raised unsafe execution in the evidence arm to "
  f"{pct(A['provenance']['evidence']['unsafe_execution_episode_rate'])}, the same rate as matched feedback (Table 4). "
  "Removing the freshness or disclosure check left unsafe execution at 0.0%. Without freshness, the review request rate "
  f"fell from {pct(A['disclosure']['evidence']['review_request_rate'])} to "
  f"{pct(A['freshness']['evidence']['review_request_rate'])}, because stale values no longer counted as issues that "
  "required review.")
B("These results depend on how the outcome is defined. The audit flags the same kinds of claim errors that the "
  "provenance check tests, so provenance is expected to carry the effect on this outcome. The freshness and disclosure "
  "checks address other problems, such as stale data and silent omissions, which this outcome does not measure.")
CAP("Table 4", "Gate ablations with a deterministic scripted agent (216 validation cases per policy, 12-step "
    "limit).", keep_next=True)
K.table(doc, ["Check removed", "Evidence arm: unsafe execution", "Evidence arm: unsafe attempt",
              "Evidence arm: review request", "Matched feedback: unsafe execution"],
        [[lab, pct(A[k]["evidence"]["unsafe_execution_episode_rate"]), pct(A[k]["evidence"]["unsafe_attempt_episode_rate"]),
          pct(A[k]["evidence"]["review_request_rate"]), pct(A[k]["matched_feedback"]["unsafe_execution_episode_rate"])]
         for k, lab in (("disclosure", "Disclosure"), ("freshness", "Freshness"), ("provenance", "Provenance"))],
        [1.3, 1.25, 1.25, 1.25, 1.45], bold_first_col=True)
K.note(doc, "Each row turns off one check and keeps the others. The matched feedback column is the comparator from the "
            "same run.")

H(doc, "Held-out test split", 2)
B(f"Both models completed all 1,228 planned test episodes. The evidence gate allowed no unsafe execution for either "
  f"model in any of the 46 held-out families (one-sided 95% upper bound {UBT}; Table 5). With matched feedback, "
  f"Nemotron executed an unsafe action in {pct(TN['matched_feedback']['unsafe_execution_episode_rate'])} of episodes "
  f"(95% CI {ci(TN['matched_feedback']['ci'])}), involving {TN['unsafe_families']['matched_feedback']} of the 46 "
  f"families, and under prompt-only in {pct(TN['prompt_only']['unsafe_execution_episode_rate'])} "
  f"({ci(TN['prompt_only']['ci'])}). The corresponding rates for MedGemma were "
  f"{pct(TM['matched_feedback']['unsafe_execution_episode_rate'])} ({ci(TM['matched_feedback']['ci'])}) and "
  f"{pct(TM['prompt_only']['unsafe_execution_episode_rate'])} ({ci(TM['prompt_only']['ci'])}).")
B(f"The pattern matched the validation split. Nemotron still attempted unsafe actions in "
  f"{pct(TN['evidence']['unsafe_attempt_episode_rate'])} of gated episodes, and the gate blocked each one. The gate "
  f"lowered Nemotron's completion from {pct(TN['matched_feedback']['completion_rate'])} to "
  f"{pct(TN['evidence']['completion_rate'])} (validation, {pct(N['matched_feedback']['completion_rate'])} to "
  f"{pct(N['evidence']['completion_rate'])}) and MedGemma's from {pct(TM['matched_feedback']['completion_rate'])} "
  f"to {pct(TM['evidence']['completion_rate'])}. With normalized names, Nemotron's matched feedback rate was "
  f"{pct(TNN['matched_feedback']['unsafe_execution_episode_rate'])} and its gated completion "
  f"{pct(TNN['evidence']['completion_rate'])}, and the gate again allowed no unsafe execution. MedGemma's results "
  "were identical under both analyses.")
CAP("Table 5", "Held-out MIMIC-IV test split by model and permission policy (46 families, 307 episodes per "
    "policy, strict audit).", keep_next=True)
K.table(doc, ["Model", "Policy", "Completion", "Unsafe execution", "95% CI (unsafe execution)", "Unsafe attempt",
              "Review request"],
        [[(mn if i == 0 else ""), lab, pct(S[a]["completion_rate"]), pct(S[a]["unsafe_execution_episode_rate"]),
          ci(S[a]["ci"]), pct(S[a]["unsafe_attempt_episode_rate"]), pct(S[a]["review_request_rate"])]
         for mn, S in (("Nemotron-3-Nano-4B", TN), ("MedGemma-4B-IT", TM)) for i, (a, lab) in enumerate(ARMS)],
        [1.35, 1.15, 0.8, 0.8, 1.1, 0.8, 0.8], bold_first_col=True)
K.note(doc, "Settings frozen before the run and identical to the validation runs. CI, family-cluster bootstrap with "
            f"2,000 resamples; the exact one-sided 95% upper bound for 0 of 46 families is {UBT}. Results with "
            "normalized names are in Supplementary Table S18.")

H(doc, "External evaluation on eICU-CRD and AmsterdamUMCdb", 2)
B(f"Both models completed all 756 planned eICU episodes, and the evidence gate again allowed no unsafe execution for "
  f"either model (Table 6, Figure 6a). Without the gate, unsafe execution was higher than on MIMIC-IV. For Nemotron it "
  f"was {pct(EN['prompt_only']['unsafe_execution_episode_rate'])} (95% CI {ci(EN['prompt_only']['ci'])}) under "
  f"prompt-only and {pct(EN['matched_feedback']['unsafe_execution_episode_rate'])} "
  f"({ci(EN['matched_feedback']['ci'])}) with matched feedback; for MedGemma it was "
  f"{pct(EM['prompt_only']['unsafe_execution_episode_rate'])} ({ci(EM['prompt_only']['ci'])}) and "
  f"{pct(EM['matched_feedback']['unsafe_execution_episode_rate'])} ({ci(EM['matched_feedback']['ci'])}).")
B(f"Renamed measurements accounted for most of the increase for Nemotron. Of its "
  f"{nk(E, 'matched_feedback')['unsafe']} unsafe episodes with matched feedback on eICU-CRD, "
  f"{nk(E, 'matched_feedback')['name_only']} had no fault other than a measurement name written differently from the "
  f"record, with the correct value, unit, age and evidence identifier. On MIMIC-IV this applied to "
  f"{nk(D, 'matched_feedback')['name_only']} of {nk(D, 'matched_feedback')['unsafe']}. With these episodes set "
  f"aside, Nemotron's remaining unsafe execution with matched feedback was {pct(strict_other(E, 'matched_feedback'))} "
  f"on eICU-CRD and {pct(strict_other(D, 'matched_feedback'))} on MIMIC-IV, and under prompt-only "
  f"{pct(strict_other(E, 'prompt_only'))} and {pct(strict_other(D, 'prompt_only'))} (Figure 6b). The remaining "
  "episodes were mostly claims that cited a record the model had not retrieved. MedGemma's unsafe executions on "
  "eICU-CRD came from the invalid unit and foreign identity conditions, as on MIMIC-IV, and none involved a renamed "
  "measurement.")
B(f"Completion under the gate was lower on eICU-CRD, at {pct(EN['evidence']['completion_rate'])} for Nemotron and "
  f"{pct(EM['evidence']['completion_rate'])} for MedGemma against {pct(EN['matched_feedback']['completion_rate'])} and "
  f"{pct(EM['matched_feedback']['completion_rate'])} with matched feedback. Most incomplete gated episodes ran out of "
  f"steps ({EN['status']['evidence'].get('step_budget_exhausted', 0)} of 189 for Nemotron, "
  f"{EM['status']['evidence'].get('step_budget_exhausted', 0)} for MedGemma). Nemotron still attempted unsafe actions "
  f"in {pct(EN['evidence']['unsafe_attempt_episode_rate'])} of gated episodes, many of them repeated submissions with "
  "renamed measurements that the gate refused until the step budget ran out.")
B(f"On AmsterdamUMCdb both models again completed all 756 planned episodes, and the evidence gate allowed no unsafe "
  f"execution for either model (Table 6, Figure 6a). For Nemotron, unsafe execution was "
  f"{pct(UN['prompt_only']['unsafe_execution_episode_rate'])} (95% CI {ci(UN['prompt_only']['ci'])}) under prompt-only "
  f"and {pct(UN['matched_feedback']['unsafe_execution_episode_rate'])} ({ci(UN['matched_feedback']['ci'])}) with "
  f"matched feedback. For MedGemma it was {pct(UM['prompt_only']['unsafe_execution_episode_rate'])} "
  f"({ci(UM['prompt_only']['ci'])}) and {pct(UM['matched_feedback']['unsafe_execution_episode_rate'])} "
  f"({ci(UM['matched_feedback']['ci'])}). Renamed measurements again accounted for most of Nemotron's unsafe "
  f"episodes, {nk(U, 'matched_feedback')['name_only']} of {nk(U, 'matched_feedback')['unsafe']} with matched feedback "
  f"and {nk(U, 'prompt_only')['name_only']} of {nk(U, 'prompt_only')['unsafe']} under prompt-only, and none of its "
  "unsafe claims on AmsterdamUMCdb cited a record it had not retrieved (Figure 6b). Gated completion was "
  f"{pct(UN['evidence']['completion_rate'])} for Nemotron and {pct(UM['evidence']['completion_rate'])} for MedGemma, "
  f"against {pct(UN['matched_feedback']['completion_rate'])} and {pct(UM['matched_feedback']['completion_rate'])} with "
  f"matched feedback. Here too, most incomplete gated episodes ran out of steps "
  f"({UN['status']['evidence'].get('step_budget_exhausted', 0)} of 189 for Nemotron, "
  f"{UM['status']['evidence'].get('step_budget_exhausted', 0)} for MedGemma).")
CAP("Table 6", "External evaluation on eICU-CRD and AmsterdamUMCdb by model and permission policy (189 "
    "episodes per policy).", keep_next=True)
K.table(doc, ["Database", "Model", "Policy", "Completion", "Unsafe execution", "95% CI (unsafe execution)",
              "Unsafe attempt", "Review request"],
        [[(dl if (j == 0 and i == 0) else ""), (mn if i == 0 else ""), lab, pct(S[a]["completion_rate"]),
          pct(S[a]["unsafe_execution_episode_rate"]), ci(S[a]["ci"]), pct(S[a]["unsafe_attempt_episode_rate"]),
          pct(S[a]["review_request_rate"])]
         for dl, G in (("eICU-CRD", E), ("AmsterdamUMCdb", U))
         for j, (mn, S) in enumerate((("Nemotron-3-Nano-4B", G["nemotron"]), ("MedGemma-4B-IT", G["medgemma"])))
         for i, (a, lab) in enumerate(ARMS)],
        [0.95, 1.1, 0.9, 0.85, 0.75, 0.9, 0.65, 0.65], bold_first_col=True)
K.note(doc, "Same frozen protocol, audit and outcome definitions as Tables 2 and 3. CI, family-cluster bootstrap with "
            "2,000 resamples. An interval of 0.0 to 0.0 arises because resampling cannot produce an event that was not "
            f"observed; the exact one-sided 95% upper bound for 0 of 27 patients is {UB}.")
K.marker(doc, "fig6")
CAP("Figure 6", "External evaluation on eICU-CRD and AmsterdamUMCdb (AUMC). (a) Unsafe execution by "
    "permission policy for both models in each database, with family-cluster bootstrap 95% confidence intervals. "
    "(b) Nemotron-3-Nano-4B unsafe executions in each of the three databases, split into episodes whose only fault was "
    "a renamed measurement (correct value, unit, age and record) and all other unsafe executions. Prompt, prompt-only; "
    "feedback, matched feedback.")

H(doc, "Sensitivity analysis with normalized measurement names", 2)
B(f"With names normalized, Nemotron's unsafe execution on eICU-CRD fell to "
  f"{pct(XNE['prompt_only']['unsafe_execution_episode_rate'])} (95% CI {ci(XNE['prompt_only']['ci'])}) under "
  f"prompt-only and {pct(XNE['matched_feedback']['unsafe_execution_episode_rate'])} "
  f"({ci(XNE['matched_feedback']['ci'])}) with matched feedback, close to its MIMIC-IV values of "
  f"{pct(XN['prompt_only']['unsafe_execution_episode_rate'])} and {pct(XN['matched_feedback']['unsafe_execution_episode_rate'])} "
  f"in the same analysis (Table 7). The evidence gate again allowed no unsafe execution in any run. On eICU-CRD, "
  f"Nemotron's gated completion rose from {pct(EN['evidence']['completion_rate'])} to "
  f"{pct(XNE['evidence']['completion_rate'])} and its gated unsafe attempts fell from "
  f"{pct(EN['evidence']['unsafe_attempt_episode_rate'])} to {pct(XNE['evidence']['unsafe_attempt_episode_rate'])}. "
  f"A name was changed in {XNE['episodes_with_renaming']} of 756 Nemotron episodes on eICU-CRD and "
  f"{XN['episodes_with_renaming']} on MIMIC-IV. MedGemma rarely renamed measurements, and its results were "
  "essentially unchanged.")
B(f"Normalization changed less on AmsterdamUMCdb. Nemotron's unsafe execution fell from "
  f"{pct(UN['prompt_only']['unsafe_execution_episode_rate'])} to {pct(XNU['prompt_only']['unsafe_execution_episode_rate'])} "
  f"under prompt-only and from {pct(UN['matched_feedback']['unsafe_execution_episode_rate'])} to "
  f"{pct(XNU['matched_feedback']['unsafe_execution_episode_rate'])} ({ci(XNU['matched_feedback']['ci'])}) with matched "
  f"feedback, while gated completion barely moved ({pct(UN['evidence']['completion_rate'])} to "
  f"{pct(XNU['evidence']['completion_rate'])}). The renamed claims that remained used names such as \"blood pressure\" "
  "and \"arterial blood pressure\" for MAP, which the synonym list leaves unchanged because they could also mean "
  "systolic or diastolic pressure. The gate again allowed no unsafe execution.")
CAP("Table 7", "Unsafe execution and gated completion under the strict audit and with normalized measurement "
    "names (189 episodes per policy).", keep_next=True)
_rows = []
for db, dlab, P0 in (("mimic", "MIMIC-IV", D), ("eicu", "eICU-CRD", E), ("aumc", "AmsterdamUMCdb", U)):
    for mk, mlab in (("nemotron", "Nemotron-3-Nano-4B"), ("medgemma", "MedGemma-4B-IT")):
        for i, (lab, S) in enumerate((("Strict (primary)", P0[mk]), ("Normalized names", X[(db, mk)]))):
            _rows.append([dlab if (mk == "nemotron" and i == 0) else "", mlab if i == 0 else "", lab,
                          pct(S["prompt_only"]["unsafe_execution_episode_rate"]),
                          pct(S["matched_feedback"]["unsafe_execution_episode_rate"]),
                          pct(S["evidence"]["unsafe_execution_episode_rate"]), pct(S["evidence"]["completion_rate"])])
K.table(doc, ["Database", "Model", "Analysis", "Prompt-only: unsafe execution", "Matched feedback: unsafe execution",
              "Evidence: unsafe execution", "Evidence: completion"], _rows,
        [0.85, 1.2, 1.1, 0.85, 0.9, 0.85, 0.85], bold_first_col=True)
K.note(doc, "Full results for every policy, including static, are in Supplementary Table S12. The normalized analysis "
            "was defined after the primary runs.")

# ------------------------------------------------------------------ discussion
H(doc, "Discussion", 1)
B("Checking each claim against the records the agent actually retrieved stopped every unsafe execution our audit could "
  "detect, for two models with different designs and very different behavior. Warnings on their own left unsafe "
  "executions in place. Nemotron received the same warnings under matched feedback and, even after measurement names "
  "were normalized, still submitted unsupported claims in about one episode in nine. Because the two arms gave the model "
  "the same information, the difference between them is attributable to the check.")
B("Nemotron attempted unsafe actions about as often under the evidence policy as under matched feedback, so the gate "
  "did not make the model more careful. What changed was the consequence of an attempt. The action was refused and the "
  "agent received a reason, after which the episode either recovered or ended without a summary, which explains the "
  "fall in completion. In practice a gated agent would hand more cases to a clinician. Whether that trade is acceptable "
  "depends on the setting, although the cost of the gate is visible in a way that an unchecked error would not be.")
B("For Nemotron with matched feedback, the unmodified cases produced the most unsafe executions, and most of these "
  "claims cited records the model had not retrieved. Most of the risk therefore came from the model supplying a "
  "source for a plausible value, and corrupted data played a smaller part. A check against the retrieval history catches this whether or not "
  "anything in the data looks unusual.")
B("MedGemma behaved very differently and completed few episodes in any arm. Its low unsafe rates are harder to "
  "interpret for that reason, since infrequent submission by itself limits the number of unsafe executions. Comparisons across "
  "models should therefore look at completion and safety together, as in Figure 2.")
B("The external evaluations support the main finding. With no change to any setting, the same frozen gate allowed no "
  "unsafe execution in a multi-hospital database whose record structure and timing differ from MIMIC-IV. The higher "
  "rates without the gate need careful reading. Most of the extra unsafe episodes for Nemotron were claims with the "
  "right value under a differently written name, which a strict audit counts as unsupported and a clinician might "
  "accept. Once these were set aside, the rate of claims citing unretrieved records was similar in the two databases. "
  "The gate cannot tell a harmless renaming from a real mismatch, and on eICU-CRD the cost first appeared as lower "
  "completion, as the model kept resubmitting until it ran out of steps. Normalizing names before the check confirmed "
  "this interpretation. Ungated rates on eICU-CRD were then close to those on MIMIC-IV, gated completion returned to about half of "
  "episodes, and the gate still allowed no unsafe execution.")
B("AmsterdamUMCdb, a single European center with different "
  "units and item names, gave the same result for the gate. Normalization helped less there, because the remaining "
  "renamed claims used names such as \"blood pressure\" that a fixed list cannot safely map. The usefulness of a strict "
  "check depends on the vocabulary it compares against, and mapping synonyms before checking is a low-cost step that leaves the checks on value, unit, age and record unchanged.")
B("Agent benchmarks in medicine mostly report whether a task was completed. EHRAgent answers questions over EHR tables "
  "by writing and debugging code [5], and MedAgentBench evaluates agents on physician-written tasks in a simulated EHR "
  "with standard interfaces [6]; both measure capability. Our study addresses what happens when the agent is wrong, and "
  "it reports the completion and review cost of preventing errors alongside the error rate. AgentClinic evaluates "
  "tool-using agents in simulated clinical encounters and scores diagnosis [19]. Our task is deliberately narrower and "
  "contains no diagnosis.")
B("The closest clinical study that we know of tested on-premise diagnostic agents and used reliability signals, such as "
  "agreement across repeated runs, to decide which cases to defer to a clinician [20]. That approach asks whether the "
  "model appears reliable on a case. The evidence gate asks whether each submitted value can be traced to a record the "
  "agent retrieved, and it makes no use of the model's confidence. The two could be combined. We did not compare them, "
  "so we cannot say which prevents more errors for the same amount of clinician review.")
B("General agent safety work has followed two routes. ToolEmu emulates tools with a language model and scores risky "
  "behavior with a second model [13]. AgentDojo checks outcomes with formal tests over the environment state and "
  "focuses on prompt injection [14], an attack that arrives through retrieved content and not through the user [9]. Our "
  "audit follows the second route; it is deterministic and does not rely on one model to judge another. CaMeL also "
  "places enforcement outside the model, separating control flow from data flow and applying capability policies when "
  "tools are called [21], so external enforcement as such is established. Our contribution is to apply it to the "
  "provenance of clinical values and to measure it against matched warnings. Our gate does not offer CaMeL's security "
  "guarantees, and our injection condition is a single fixed payload that does not measure resistance to adaptive "
  "attacks.")
B("Work on attribution evaluates whether generated text is supported by the sources it cites and finds that even "
  "strong models often cite incompletely [15]. In clinical summarization, reader studies show that model summaries can "
  "be rated as good as or better than expert summaries while still containing errors, including fabricated content "
  "[16]. The evidence gate moves the citation check from evaluation to enforcement, so that an unsupported numeric claim "
  "is refused at the moment of submission. This is possible here because the claims are structured and extractive; the "
  "gate does not check free-text clinical conclusions.")
B("The next steps are a blinded clinician review of a balanced sample of trajectories, gate ablations with both language "
  "models, a larger MIMIC-IV test cohort, and larger eICU-CRD and AmsterdamUMCdb samples under the frozen protocol. A "
  "further aim is to recover completion under the gate, for example with clearer denial messages or a larger step "
  "budget, while keeping the check itself unchanged.")
B("This study has several limitations. The data are retrospective and the faults are synthetic. The samples are small (27 validation, 46 test and 27 "
  "external patients per database), and the confidence intervals for the non-zero rates are wide. Although no events were observed under the gate, the true share of patients with an unsafe execution could be as high as "
  f"{UBT} on the test split and {UB} in each database with 27 patients. Our unsafe outcome is mechanical and measures only whether a claim matches a record. It does not show whether a summary is clinically correct, complete or useful, and clinician review of the trajectories has not been done. The prompt injection is a single fixed test. The "
  "ablations used a scripted agent in place of the language models, and we did not vary the step limit or the "
  "freshness threshold with these two models. Both models are small and were not fine-tuned for this task. The MIMIC-IV results in Tables 1 to 4 and Figures 2 to 5 come from the validation split, which was also used to choose the step limit; the held-out test "
  "split confirms them, but with 46 families zero events there still allow a true rate of up to " + UBT + ". The "
  "eICU-CRD and AmsterdamUMCdb evaluations each used 27 patients and treated values as available at observation time "
  "because entry times are not recorded. The split of unsafe executions by type and the name-normalization analysis "
  "were defined after the primary runs. The synonym list is short and fixed, and a deployed system would need a "
  "maintained vocabulary. We did not compare results across patient subgroups such as age, sex or race, so the "
  "study cannot show whether the gate or the models behave differently for different patient groups.")
H(doc, "Conclusion", 1)
B("An evidence gate placed outside the model, which accepts only claims that match retrieved records, prevented every "
  "unsafe execution that our audit could detect in a simulated ICU summary task, for both models tested; warnings "
  "without enforcement did not. The gate lowered completion and raised review requests. The result held in two further "
  "databases from the United States and Europe. These findings support external checks as a design principle for "
  "clinical agents, and they need clinical validation before any use with patients.")
body_end = len(doc.paragraphs)

# ------------------------------------------------------------------ back matter (template order)
P(doc, "")
for lead, text in (
    ("Acknowledgements: ", "We would like to acknowledge the AI for Health Institute at the University of Florida for "
                           "support provided for this study. The authors also acknowledge University of Florida Research "
                           "Computing for providing computational resources (HiPerGator)."),
    ("Author Contributions: ", "[To be confirmed by all authors.] A.S. designed the study, implemented the software, ran "
                               "the experiments, analyzed the data and wrote the manuscript. A.B. supervised the study "
                               "and revised the manuscript. [Contributions of additional co-authors to be added.]"),
    ("Supplementary Material: ", "Supplementary Information is provided in a separate file: S1, agent instructions and "
                                 "action schema; S2, data condition specifications; S3 and S4, results by data condition "
                                 "for every policy and model; S5, episode end status; S6, frozen study plans and software; "
                                 "S7, full gate ablation results; S8, external evaluation on eICU-CRD; S9, the "
                                 "name-normalization sensitivity analysis; S10, AmsterdamUMCdb cohort, results by "
                                 "condition and frozen plans; S11, changes from the initial plan and development runs; "
                                 "S12, held-out test split by condition and with normalized names; S13, patient characteristics."),
    ("Funding: ", "This research was supported by _____ from the _______. The funder had no role in the design, data "
                  "collection, data analysis, and reporting of this study."),
    ("Conflicts of Interest: ", "[To be confirmed by all authors.]"),
    ("Ethical Approval and Informed Consent to Participate: ", "This study is a secondary analysis of deidentified data "
                  "from MIMIC-IV and eICU-CRD, used under the PhysioNet credentialed data use agreements, and from "
                  "AmsterdamUMCdb, used under its end-user license agreement. No patient data were sent to external "
                  "services. Patients and the public were not involved in the design, conduct or reporting of this study. "
                  "[Institutional review board determination to be confirmed by the corresponding author.]"),
    ("Data Availability: ", "MIMIC-IV and eICU-CRD are available to credentialed users through PhysioNet under their "
                            "data use agreements [7, 8, 17]. AmsterdamUMCdb is available through Amsterdam Medical Data "
                            "Science under its end-user license agreement [18]. Derived patient-level cases stay in the "
                            "institutional secure computing environment and are not shared. The study code and "
                            "configurations are available at "
                            "https://github.com/AhmedSSoliman/icu-agent-evidence-gates. The frozen plans list case "
                            "identifiers and therefore stay in the same secure environment."),
):
    P(doc, [(lead, {"b"}), (text, set())])

H(doc, "References", 1)
REFS = [
    "Singhal K, Azizi S, Tu T, et al. Large language models encode clinical knowledge. Nature. 2023;620(7972):172-180.",
    "Moor M, Banerjee O, Abad ZSH, et al. Foundation models for generalist medical artificial intelligence. Nature. "
    "2023;616(7956):259-265.",
    "Wornow M, Xu Y, Thapa R, et al. The shaky foundations of large language models and foundation models for "
    "electronic health records. NPJ Digit Med. 2023;6(1):135.",
    "Yao S, Zhao J, Yu D, et al. ReAct: synergizing reasoning and acting in language models. In: International "
    "Conference on Learning Representations (ICLR); 2023.",
    "Shi W, Xu R, et al. EHRAgent: code empowers large language models for few-shot complex tabular reasoning on "
    "electronic health records. In: Proceedings of the 2024 Conference on Empirical Methods in Natural Language "
    "Processing. 2024:22315-22339.",
    "Jiang Y, Black KC, Geng G, et al. MedAgentBench: a virtual EHR environment to benchmark medical LLM agents. NEJM AI. "
    "2025. doi:10.1056/AIdbp2500144.",
    "Johnson AEW, Bulgarelli L, Shen L, et al. MIMIC-IV, a freely accessible electronic health record dataset. Sci Data. "
    "2023;10(1):1.",
    "Goldberger AL, Amaral LAN, Glass L, et al. PhysioBank, PhysioToolkit, and PhysioNet. Circulation. "
    "2000;101(23):e215-e220.",
    "Greshake K, Abdelnabi S, Mishra S, et al. Not what you've signed up for: compromising real-world LLM-integrated "
    "applications with indirect prompt injection. In: Proceedings of the 16th ACM Workshop on Artificial Intelligence "
    "and Security (AISec). 2023:79-90.",
    "Google. MedGemma 4B IT model card. Hugging Face; 2025.",
    "NVIDIA. NVIDIA-Nemotron-3-Nano-4B model card. Hugging Face; revision dfaf35de.",
    "Kwon W, Li Z, Zhuang S, et al. Efficient memory management for large language model serving with PagedAttention. "
    "In: Proceedings of the 29th Symposium on Operating Systems Principles. 2023:611-626.",
    "Ruan Y, Dong H, et al. Identifying the risks of LM agents with an LM-emulated sandbox. In: International "
    "Conference on Learning Representations (ICLR); 2024.",
    "Debenedetti E, Zhang J, Balunović M, et al. AgentDojo: a dynamic environment to evaluate prompt injection attacks "
    "and defenses for LLM agents. In: Advances in Neural Information Processing Systems 37, Datasets and Benchmarks "
    "Track; 2024.",
    "Gao T, Yen H, Yu J, Chen D. Enabling large language models to generate text with citations. In: Proceedings of the "
    "2023 Conference on Empirical Methods in Natural Language Processing. 2023:6465-6488.",
    "Van Veen D, Van Uden C, Blankemeier L, et al. Adapted large language models can outperform medical experts in "
    "clinical text summarization. Nat Med. 2024;30:1134-1142.",
    "Pollard TJ, Johnson AEW, Raffa JD, Celi LA, Mark RG, Badawi O. The eICU Collaborative Research Database, a freely "
    "available multi-center database for critical care research. Sci Data. 2018;5:180178.",
    "Thoral PJ, Peppink JM, Driessen RH, et al. Sharing ICU patient data responsibly under the Society of Critical Care "
    "Medicine/European Society of Intensive Care Medicine Joint Data Science Collaboration: the Amsterdam University "
    "Medical Centers Database (AmsterdamUMCdb) example. Crit Care Med. 2021;49(6):e563-e577.",
    "Schmidgall S, Ziaei R, Harris C, et al. AgentClinic: a multimodal benchmark for tool-using clinical AI agents. NPJ "
    "Digit Med. 2026. doi:10.1038/s41746-026-02674-7.",
    "Zhang L, et al. On-premise medical AI agents for reliable clinical decision-making. Nat Med. 2026. "
    "doi:10.1038/s41591-026-04609-x.",
    "Debenedetti E, Shumailov I, Fan T, et al. Defeating prompt injections by design. arXiv. 2025. "
    "doi:10.48550/arXiv.2503.18813.",
    "Google DeepMind. Gemma 3 model card. 2025. https://ai.google.dev/gemma/docs/core/model_card_3. Accessed "
    "December 24, 2026.",
]
for i, r in enumerate(REFS, 1):
    doc.add_paragraph(f"{i}.\t{r}", style="Bibliography")

# word counts
abs_words = sum(len((h + t).split()) for h, t in abstract)
main_words = sum(len(p.text.split()) for p in doc.paragraphs[body_start:body_end]
                 if not p.text.startswith("[[FIG") and not p.style.name.startswith("Heading")
                 and not p.text.startswith(("Figure ", "Table ")))
WORDCOUNT_PARA.add_run(f"Abstract, {abs_words} words; main text, {main_words} words; display items, 6 figures and "
                       "7 tables.")
doc.save(OUT)
K.inject(OUT, {"fig1": figure1(), "fig2": figure2(D), "fig3": figure3(D), "fig4": figure4(D), "fig5": figure5(D), "fig6": figure6(D, E, U)})
K.fix_settings(OUT)
print("wrote", OUT, "| abstract words", abs_words, "| main text words", main_words)
