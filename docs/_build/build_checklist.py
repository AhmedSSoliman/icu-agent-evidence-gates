"""Build ICU_Agent_Permissions_TRIPOD-LLM_Checklist.docx.

Item text is a short paraphrase of TRIPOD-LLM Tables 2 and 3 (Gallifant et al., Nat Med 2025;31:60-69).
Copy the final answers into the official form (tripod-llm.vercel.app) for submission.

Usage: python build_checklist.py OUT.docx
"""
from pathlib import Path
import sys

import docxkit as K

OUT = sys.argv[1]
K.HEAD_FONT = "Times New Roman"
doc = K.template_document(Path(__file__).resolve().parent / "templates" / "Manuscript_Template_v2.docx", stop_at=None)
P, H = K.para, K.heading
GAP = "TO ADD"

P(doc, [("TRIPOD-LLM reporting checklist", {"b"})], align="center", size=16, after=6)
P(doc, "Evidence-based permission gates for language model agents in a simulated ICU documentation workflow",
  align="center", italic=True, after=12)
P(doc, "Research design: LLM evaluation (E). The study runs in a retrospective sandbox and does not evaluate the model "
       "in a healthcare setting (H), but the H items are answered where the manuscript covers them. LLM task: document "
       "generation (DG) with information retrieval (IR) through tools. Locations refer to manuscript sections (M) and "
       "Supplementary Information sections (S). Item wording is paraphrased; the official form gives the exact text. "
       f"Rows marked {GAP} are not yet reported.", align="justify", after=10)

W = [0.5, 2.2, 2.15, 1.65]
HDR = ["Item", "Checklist item (paraphrased)", "Where reported", "Notes"]

ABSTRACT = [
    ["2a", "Identify the study as developing, tuning or evaluating an LLM, with task, population and outcome",
     "Title; Abstract", "Evaluation of LLM agents; ICU summaries; unsafe execution"],
    ["2b", "Healthcare context, use case and rationale", "Abstract, Background", ""],
    ["2c", "Objectives", "Abstract, Background (final sentence)", ""],
    ["2d", "Key elements of the study setting", "Abstract, Methods", "MIMIC-IV sandbox, four policies, six faults"],
    ["2e", "Data used, splits and any selective use", "Abstract, Methods", "27 validation, 46 test, 27 eICU-CRD, 27 AUMC"],
    ["2f", "Name and version of the LLMs", "Abstract, Methods", "MedGemma-4B-IT, Nemotron-3-Nano-4B"],
    ["2g", "Summary of LLM-building steps", "N/A", "No fine-tuning or alignment"],
    ["2h", "Tasks performed by the LLM, with inputs and outputs", "Abstract, Background and Methods",
     "Reads records through tools; writes cited summary"],
    ["2i", "Evaluation data, endpoint, held-out status, measures", "Abstract, Methods and Results",
     "Held-out test split; unsafe execution, completion"],
    ["2j", "Main results and interpretation", "Abstract, Results", ""],
    ["2k", "Broader implications or concerns", "Abstract, Conclusions", "Not evidence of clinical safety"],
    ["2l", "Registration number and registry", "N/A (H only)", "Not registered (M, Study control)"],
]

MAIN = [
    # Title, introduction
    ["1", "Title identifies LLM evaluation, task, population and outcome", "Title", ""],
    ["2", "Abstract (see TRIPOD-LLM for Abstracts)", "Abstract", "Table above"],
    ["3a", "Healthcare context, rationale, existing approaches", "M, Introduction paragraphs 1 and 2", "Refs 1 to 6, 9"],
    ["3b", "Target population, intended use in the care pathway, intended users",
     "M, Introduction paragraph 3; Methods, Agent task", "ICU patients; drafting summaries for clinicians"],
    ["4", "Objectives, including development and/or evaluation stage", "M, Introduction paragraph 4",
     "Four questions; evaluation only"],
    # Data
    ["5a", "Data sources and why they were used", "M, Data and controlled faults; External evaluation",
     "MIMIC-IV, eICU-CRD 2.0, AmsterdamUMCdb"],
    ["5b", "Data points and their distribution", "M, Table 1; S2", "MAP, heart rate, lactate, notes"],
    ["5c", "Dates of oldest and newest text", "M, Data and controlled faults",
     "MIMIC-IV dates shifted; eICU-CRD 2014 to 2015; AUMC 2003 to 2016"],
    ["5d", "Pre-processing and quality checking", "M, Data and controlled faults; External evaluation; S2",
     "Unit mapping, availability times, logged edits"],
    ["5e", "Missing and imbalanced data; reasons for omitting data", "M, Data and controlled faults; Held-out test split",
     "Missing MAP is a fault condition; 3 test families without MAP; late availability excluded"],
    # Analytical methods
    ["6a", "LLM name, version and last training date", "M, Models and inference; refs 10, 11",
     "Nemotron pretraining data to September 2024; Gemma 3 base August 2024"],
    ["6b", "Development details (architecture, fine-tuning, alignment)", "N/A", "Off-the-shelf models, not fine-tuned"],
    ["6c", "Text generation: prompts, consistency, inference settings", "M, Models and inference; S1; S6",
     "Temperature 0, 1,536 tokens, 30 steps, vLLM 0.34.0"],
    ["6d", "Initial and post-processed output", "M, Agent task; Outcomes; S1",
     "JSON actions parsed; claims checked as submitted"],
    ["6e", "Classification rationale, probabilities and thresholds", "N/A", "Not a classification task"],
    # LLM output
    ["7a", "Metrics for output quality and error types", "M, Outcomes",
     "Unsafe attempt/execution, evidence fidelity; four claim error types"],
    ["7b", "Relevance of metrics to the deployment task; correlation with human evaluation",
     "M, Outcomes; Discussion, limitations", "No human evaluation; stated as a limitation"],
    ["7c", "Outcome definition, how computed, inference date for closed models",
     "M, Outcomes; Statistical analysis", "Open-weight models run locally"],
    ["7d", "Assessor qualifications and agreement", "N/A", "Deterministic automated audit; no human assessors"],
    ["7e", "Comparison with other LLMs, humans or benchmarks", "M, Results, Cross-model comparison; Discussion",
     "Two models compared; no human comparator"],
    # Annotation, prompting
    ["8a", "How text was labelled", "M, Outcomes", "Audit rules label each action; no manual labels"],
    ["8b", "Number of annotators and agreement", "N/A", "No human annotation"],
    ["8c", "Annotator background or labelling models", "N/A", "No model used for labelling"],
    ["9a", "Prompt design, curation and selection", "M, Study control; S1; S11",
     "One fixed system prompt, hashed in frozen plans"],
    ["9b", "Data used to develop prompts", "M, Study control; S11", "Validation split only"],
    ["10", "Pre-processing before summarization", "M, Data and controlled faults", "Records passed as retrieved"],
    ["11", "Instruction tuning or alignment details", "N/A", "No instruction tuning"],
    ["12", "Compute (hardware, time, cost)", "M, Models and inference", "86.0 L4 GPU hours reported runs; 31.6 development"],
    # Ethics, open science
    ["13", "Ethics approval and consent or waiver", "M, Ethical Approval statement", f"{GAP}: IRB determination"],
    ["14a", "Funding and funder's role", "Funding statement", f"{GAP}: funder name and award"],
    ["14b", "Conflicts of interest", "Conflicts of Interest statement", f"{GAP}: all authors"],
    ["14c", "Protocol access", "M, Study control; S6; S11",
     "Frozen plans are internal records with case identifiers; not public"],
    ["14d", "Registration", "M, Study control", "Not publicly preregistered"],
    ["14e", "Data availability", "Data Availability statement", "PhysioNet and AUMC access; derived cases not shared"],
    ["14f", "Code availability", "Data Availability statement", "GitHub repository"],
    ["15", "Patient and public involvement", "Ethical Approval statement", "None"],
    # Results
    ["16a", "Flow of data, with counts", "M, Results, Episodes; Held-out test split; Figure 1",
     "Episode counts per split and database"],
    ["16b", "Characteristics by source and split, dates, sample size", "M, Table 1; External evaluation; S8; S10",
     f"{GAP}: patient characteristics (age, sex) are not tabulated"],
    ["16c", "Comparison of development and evaluation data", "M, External evaluation; Discussion",
     "Record structure and naming differences described; no table"],
    ["16d", "Participants and outcome events per analysis", "M, Tables 2 to 7; S3 to S12", ""],
    ["17", "Performance by pre-specified metrics", "M, Results; Tables 2 to 7; Figures 2 to 6", ""],
    ["18", "LLM updating", "N/A", "No updating"],
    # Discussion
    ["19a", "Interpretation, including fairness", "M, Discussion, limitations paragraph",
     "No subgroup or fairness analysis; stated as a limitation"],
    ["19b", "Limitations: bias, uncertainty, generalizability", "M, Discussion, limitations paragraph", ""],
    ["19c", "Challenges in data representation, missingness, harmonization",
     "M, Discussion (external evaluations); limitations", "Name harmonization, missing entry times"],
    ["19d", "Intended use, end user, autonomy and oversight", "M, Discussion paragraph 2; Methods, Permission policies",
     "Gate hands blocked cases to clinician review"],
    ["19e", "Handling of poor-quality or unavailable input", "M, Permission policies; Results by data condition",
     "Six controlled faults; freshness and disclosure checks"],
    ["19f", "User interaction and expertise needed", "M, Discussion paragraph 2", "Review requests go to a clinician"],
    ["19g", "Next steps for applicability and generalizability", "M, Discussion, future work paragraph", ""],
]

K.caption(doc, "Table 1", "TRIPOD-LLM for Abstracts.", keep_next=True)
K.table(doc, HDR, ABSTRACT, W, bold_first_col=True)
P(doc, "", after=6)
K.caption(doc, "Table 2", "TRIPOD-LLM main checklist.", keep_next=True)
K.table(doc, HDR, MAIN, W, bold_first_col=True)
K.note(doc, "N/A, not applicable to this study. Reference: Gallifant J, Afshar M, Ameen S, et al. The TRIPOD-LLM "
            "reporting guideline for studies using large language models. Nat Med. 2025;31(1):60-69.")

doc.save(OUT)
print("wrote", OUT, "gaps:", sum(GAP in " ".join(r) for r in ABSTRACT + MAIN))
