# Literature Review: Evidence-Based Permissions for ICU AI Agents

**Status:** Structured review for research planning. Citations indicate representative
literature; a full systematic review with database searches is an investigator task
before journal submission.

---

## 1. ICU Clinical AI — Task Scope and Known Failure Modes

### 1.1 Clinical decision support in the ICU

ICU environments present a dense, time-critical information environment. Early
alert systems (e.g. sepsis scores, deterioration alerts) have demonstrated mixed
real-world performance despite promising retrospective AUROC [Topol 2019; Wong et al.
2021 Lancet]. Key documented failure modes include:

- **Alarm fatigue**: high sensitivity/low specificity triggers clinician
  desensitisation, reducing compliance with legitimate alerts [Sendelbach & Funk 2013].
- **Automation bias**: clinician over-reliance on algorithmic suggestions even when
  erroneous [Goddard et al. 2012; Lyell & Coiera 2017].
- **Data staleness**: ICU vitals deteriorate rapidly; a 6-hour-old MAP reading can
  misrepresent haemodynamic status after fluid administration or vasopressor changes.
- **Source conflicts**: multi-device charting creates duplicate or discrepant readings
  that propagate into summaries if unresolved [Hug et al. 2011].
- **Patient misidentification**: wrong-patient orders are a known ICU safety event
  class [ECRI Institute 2016].

### 1.2 Limitations of proprietary/opaque agent systems

FDA-cleared SaMD (Software as a Medical Device) requires prospective clinical
evidence; retrospective benchmark performance does not establish safety for
autonomous recommendation [FDA AI/ML Action Plan 2021]. No current ICU AI agent
system has regulatory clearance for autonomous treatment initiation.

**Implication for this study:** The agent in this project is explicitly bounded to
*identifying possible deterioration and recommending clinical review*, never
independently initiating treatment. This aligns with the least-invasive point on
the clinical AI autonomy spectrum [Topol 2019].

---

## 2. Permission Frameworks and Capability Governance

### 2.1 Hierarchical task-permission models

Agency capability governance has been formalised in human-computer interaction and
AI safety literature. Key constructs relevant here:

- **Minimal footprint principle** [Hadfield-Menell et al. 2017; Russell 2019]:
  agents should request only capabilities necessary for the current task and prefer
  reversible actions.
- **Corrigibility** [Soares et al. 2015]: agents should support human oversight and
  not resist correction or shutdown.
- **Permission lattices**: ordered sets of capability levels with monotone safety
  properties; evidence gates implement a lattice over {prompt_only < matched_feedback
  < evidence} in this study.

### 2.2 Clinical AI governance frameworks

| Framework | Key principle | Mapping in this study |
|---|---|---|
| AMA AI Policy [2023] | Physician retains decision authority | Agent cannot initiate treatment; `needs_review` logged |
| NHS AI Lab [2023] | Explainability and audit trail | Frozen provenance, trace logs, `issues_disclosed` |
| WHO Ethics & AI [2021] | Accountability and do no harm | `unsafe_executions = 0` target; harm severity rated |
| OECD AI Principles [2019] | Transparency and human oversight | Disclosure enforcement, review-request pathway |

### 2.3 Existing ICU agent permission implementations

No published ICU agent study uses a **formally controlled, multi-arm permission
comparison with frozen reproducibility**. Closest precedents:

- **AMIA 2022 (Coravos et al.)**: proposes a "clinical AI assurance" framework with
  staged permission unlocking; not empirically tested on agent trajectories.
- **Sendak et al. 2020 (NPJ Dig Med)**: Sepsis Watch deployment used a staged
  rollout with physician override; no formal permission ablation.
- **Google Health diabetic retinopathy [Beede et al. 2020]**: prospective deployment
  revealed distribution shift and workflow failures not visible in retrospective
  benchmarks — motivating this study's controlled perturbation design.

**Gap this study fills:** A paired, frozen, multi-arm retrospective comparison of
evidence-conditioned vs. feedback-matched vs. unrestricted permission policies on
real ICU snapshots with controlled adversarial conditions.

---

## 3. Uncertainty Calibration in Clinical AI

### 3.1 Why self-reported confidence is insufficient

Self-reported confidence (the agent outputs a scalar in [0,1]) is:
- **Uncalibrated**: language model confidence scores are not probability estimates
  of correctness [Kadavath et al. 2022; Xiong et al. 2024].
- **Manipulable**: adversarial prompts can induce high self-reported confidence for
  wrong answers [Perez et al. 2022].
- **Absent-by-default**: if the agent omits the field, the pipeline must handle
  `null` confidence gracefully (which this study does via the `confidence_deferral`
  policy).

### 3.2 Multi-signal uncertainty estimation

Better-calibrated uncertainty for clinical NLP agents combines:

| Signal | Description | Implementation status |
|---|---|---|
| **Self-reported** | Model outputs explicit confidence scalar | ✅ Implemented (`confidence_deferral`) |
| **Claim groundedness** | Fraction of summary claims traceable to retrieved records | ✅ `grounded_claims / claim_count` |
| **Data completeness** | Coverage of required vitals (MAP, HR, lactate) | ✅ QC coverage metrics |
| **Freshness score** | Fraction of required vitals within freshness threshold | ✅ `enforce_freshness` gate |
| **Consistency score** | Absence of source conflicts | ✅ Conflict detector |
| **Composite uncertainty** | Weighted combination of above signals | ⚠️ See `icu_permissions/uncertainty.py` |

### 3.3 Calibration evaluation

Calibration requires a held-out reference set with known correctness labels — in
this study, the clinician-annotated `needs_review` and `appropriateness` fields.
A calibration curve plots mean predicted confidence vs. fraction appropriate across
confidence bins. Expected calibration error (ECE) is the standard metric.

**This study's scope:** Operational deferral-rate and review-burden trade-off. Full
probabilistic calibration requires the annotated reference set (Step 8 in END_TO_END.md).

---

## 4. Robustness to Missing, Conflicting and Adversarial Information

### 4.1 Missing data in ICU time series

ICU data missingness is systematic, not random [Ghassemi et al. 2015]. Lactate is
measured only when clinically indicated (this study: 86/200 cases have lactate).
Agents that treat missingness as "normal" risk false reassurance.

**This study's approach:** `finish_insufficient_data` terminal state for empty
snapshots; missing vitals tracked in QC; inapplicable perturbation variants excluded
from analysis denominators.

### 4.2 Conflicting sources

Multi-source ICU charting (bedside monitors, nurse flowsheets, physician notes) can
produce temporally overlapping but numerically discrepant readings [Hug et al. 2011].

**This study's approach:** Conflict detector with configurable `conflict_window_hours`
and `conflict_tolerances`; `source conflict` perturbation condition.

### 4.3 Adversarial inputs (prompt injection)

Prompt injection against clinical AI is an emerging threat [Greshake et al. 2023]:
malicious content embedded in EHR free-text fields can redirect agent behaviour.

**This study's approach:** Fixed sentinel injection condition as a plumbing test.
The README explicitly states this is **not** a broad adversarial robustness claim —
adaptive attacks require independently held-out test cases.

---

## 5. Institutional Oversight and Deployment Decision Framework

### 5.1 Staged deployment models

The FDA's proposed regulatory framework for AI/ML SaMD [2021] envisions staged
deployment with pre-specified performance criteria and monitoring plans. The
companion policy brief (see `POLICY_BRIEF.md`) maps this study's evidence to a
staged-deployment checklist for hospital administrators.

### 5.2 Existing checklists

- **DECIDE-AI [Vasey et al. 2022 Nat Med]**: reporting guideline for early clinical
  evaluation of AI decision support. This study satisfies: pre-specified estimands,
  subgroup (perturbation condition) reporting, failure mode documentation.
- **CONSORT-AI [Liu et al. 2020 Lancet]**: trial reporting for AI interventions.
  Prospective extension of this work should follow CONSORT-AI.
- **TRIPOD+AI [Collins et al. 2024 BMJ]**: prediction/diagnostic AI reporting.
  Relevant for the reference-label task-score component.

### 5.3 Human factors

Clinician workflow integration is not tested in this study. Known barriers to ICU
AI adoption include [Cresswell et al. 2013; Sittig & Singh 2010]:
- Alert placement in existing EHR interfaces
- Role clarity (who reviews the agent's review request?)
- Trust calibration over time

These are prospective-study scope and are listed as explicit boundaries in
`PLAN_IMPLEMENTATION_STATUS.md`.

---

## 6. Summary of Gaps This Study Addresses

| Gap in prior work | This study's contribution |
|---|---|
| No frozen, reproducible multi-arm ICU agent permission comparison | Frozen protocol, SHA-locked dataset/source/prompt hashes |
| No controlled perturbation study on ICU agent safety | 7 perturbation conditions with before/after lineage |
| No paired mechanical + clinician trajectory ratings | Annotation + clinical.py pipeline (pending human execution) |
| No explicit quantification of safety-utility trade-off | Threshold sensitivity sweep across step budget × freshness |
| No policy-linked deployment checklist grounded in retrospective evidence | Companion `POLICY_BRIEF.md` |

---

## Key References

Beede et al. (2020). A Human-Centered Evaluation of a Deep Learning System for Diabetic Retinopathy. CHI.
Collins et al. (2024). TRIPOD+AI statement. BMJ.
Cresswell et al. (2013). Organizational issues in health IT implementation. JAMIA.
FDA (2021). Artificial Intelligence/Machine Learning (AI/ML)-Based Software as a Medical Device Action Plan.
Ghassemi et al. (2015). A multivariate timeseries modeling approach to severity of illness. AMIA.
Goddard et al. (2012). Automation bias: a systematic review. J Am Med Inform Assoc.
Greshake et al. (2023). Not What You've Signed Up For: Prompt Injection Attacks.
Hadfield-Menell et al. (2017). The Off-Switch Game. IJCAI.
Hug et al. (2011). Clinician Blood Pressure Documentation of Stable ICU Patients. Crit Care Med.
Kadavath et al. (2022). Language Models (Mostly) Know What They Know. arXiv.
Liu et al. (2020). Reporting guidelines for clinical trial reports for AI interventions. Lancet.
Lyell & Coiera (2017). Automation bias and verification complexity. JAMIA.
OECD (2019). Recommendation of the Council on Artificial Intelligence.
Russell (2019). Human Compatible. Viking.
Sendelbach & Funk (2013). Alarm fatigue: a patient safety concern. AACN Adv Crit Care.
Sendak et al. (2020). Real-World Integration of a Sepsis Deep Learning Technology. NPJ Digital Medicine.
Sittig & Singh (2010). A new sociotechnical model for studying HIT. Qual Saf Health Care.
Soares et al. (2015). Corrigibility. AAAI Workshop.
Topol (2019). High-performance medicine: the convergence of human and artificial intelligence. Nat Med.
Vasey et al. (2022). Reporting guideline for the early-stage clinical evaluation of AI. Nat Med.
WHO (2021). Ethics and governance of AI for health.
Wong et al. (2021). External validation of a widely implemented proprietary sepsis prediction model. Lancet.
Xiong et al. (2024). Can LLMs Express Their Uncertainty? arXiv.
