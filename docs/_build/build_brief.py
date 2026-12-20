"""One-page brief for the ICU agent permission gates study (P7). Formatting helpers come from the P1 v7 brief builder;
every number comes from the run outputs through data.py, so the brief cannot drift from the manuscript.

Usage: python build_brief.py OUT.docx
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MDT = HERE.parents[2]
p1 = (MDT / "Manuscripts/01_FiveStream_ICU_Dataset/v7/build_brief_reading.py").read_text()
exec(p1[:p1.index("def new(")].split("HERE = ")[0])                       # imports
exec(p1[p1.index("def new("):p1.index("# ======================================================================= BRIEF")])
NAVY = RGBColor(0x1F, 0x3A, 0x5F)

from data import load, load_aumc, load_eicu, load_norm, load_test, pct, zero_upper  # noqa: E402

OUT = Path(sys.argv[1])
D, E, U, X, T = load(), load_eicu(), load_aumc(), load_norm(), load_test()
TN, TM = T[("strict", "nemotron")], T[("strict", "medgemma")]
A = D["ablation"]
ex = lambda S, a: pct(S[a]["unsafe_execution_episode_rate"])
co = lambda S, a: pct(S[a]["completion_rate"])
TITLE = "Evidence-based permission gates for language model agents in a simulated ICU documentation workflow"

d = new(0.65)
para(d, "Paper 7 brief: evidence-based permission gates for ICU agents", size=14, bold=True, color=NAVY, after=1)
para(d, TITLE, size=10.5, italic=True, after=1)
para(d, "Ahmed Soliman, [co-authors to be confirmed], Azra Bihorac. Original article; target journals JAMIA or npj "
        "Digital Medicine. Data: MIMIC-IV 3.1, eICU-CRD 2.0 and AmsterdamUMCdb.", size=9.5, after=4)

head(d, "The problem", before=2)
para(d, "Language model agents that read patient records and write summaries can report values they never retrieved, "
        "or attach a value from the wrong patient. Most safeguards are instructions or warnings that the model is free "
        "to ignore. We asked whether checking each submitted claim against the records the agent actually retrieved "
        "stops these errors, and what it costs.")

head(d, "What we did")
para(d, "An agent read ICU vital signs, laboratory results and notes through tools and submitted a summary in which "
        "every number cites its source record. Each patient was shown in original form and under six controlled faults "
        "(missing, stale or conflicting values, a value from a simulated other patient, an invalid unit and a prompt "
        "injection). Four policies were compared: prompt-only, static restrictions, warnings without blocking (matched "
        "feedback), and an evidence gate that accepts a summary only if every claim matches a retrieved record. An "
        "independent audit scored every attempted action. Two small open models were served locally (MedGemma-4B-IT, "
        "Nemotron-3-Nano-4B). Settings were developed on 27 validation patients, frozen, and then run once on 46 "
        "held-out MIMIC-IV patients and on 27 patients each from eICU-CRD and AmsterdamUMCdb.")

head(d, "Main results (held-out MIMIC-IV test split, 307 episodes per policy and model)")
table(d, ["Model", "Prompt-only: unsafe", "Matched feedback: unsafe", "Evidence gate: unsafe",
          "Completion: feedback / gate"],
      [[n, ex(S, "prompt_only"), ex(S, "matched_feedback"), ex(S, "evidence"),
        f"{co(S, 'matched_feedback')} / {co(S, 'evidence')}"]
       for n, S in (("Nemotron-3-Nano-4B", TN), ("MedGemma-4B-IT", TM))],
      [1.55, 1.25, 1.45, 1.3, 1.55], size=9)
para(d, "", after=1)
bullet(d, "The gate stopped every unsafe execution the audit could detect.",
       f"0 of 46 test patients for both models (one-sided 95% upper bound {pct(zero_upper(46))}), and again 0% on "
       "eICU-CRD and AmsterdamUMCdb. Nemotron still attempted unsafe actions in "
       f"{pct(TN['evidence']['unsafe_attempt_episode_rate'])} of gated episodes; the gate refused each one.")
bullet(d, "Warnings alone were not enough.",
       f"With the same warnings but no blocking, Nemotron submitted unsupported claims in {ex(TN, 'matched_feedback')} "
       f"of episodes, from {TN['unsafe_families']['matched_feedback']} of the 46 patients. In scripted ablations, "
       f"removing only the provenance check raised unsafe execution under the gate to "
       f"{pct(A['provenance']['evidence']['unsafe_execution_episode_rate'])}.")
bullet(d, "The cost is visible.",
       f"The gate lowered Nemotron's completion from {co(TN, 'matched_feedback')} to {co(TN, 'evidence')}, handing "
       "more cases to a clinician. Many refusals on eICU-CRD were correct values under another name (\"MAP\" for "
       f"\"map\"); mapping synonyms before the check raised gated completion there from "
       f"{co(E['nemotron'], 'evidence')} to {co(X[('eicu', 'nemotron')], 'evidence')} with the gate still at 0%.")

head(d, "Why it matters")
para(d, "A check placed outside the model, which accepts only claims traceable to retrieved records, is a concrete and "
        "testable design rule for clinical agents. Reporting its completion and review cost next to its safety lets a "
        "hospital judge the trade-off.")

head(d, "Limits and what is still needed")
para(d, "Outcomes are mechanical, not clinical: no clinician has rated the summaries. Faults are synthetic, samples are "
        "small (46 test and 27 per external database), the models are small, and the step limit was chosen on the "
        "validation split. Before submission: co-authors, contributions, funding, competing interests and IRB "
        "determination; trimming the main text; a licence for the public code repository "
        "(github.com/AhmedSSoliman/icu-agent-evidence-gates). Next study: blinded clinician review and a comparison with "
        "confidence-based deferral.", after=0)
save(d, OUT, "Paper 7 brief")
