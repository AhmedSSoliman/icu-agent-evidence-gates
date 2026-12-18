"""Manuscript figures as native Word objects. Figure 1 is a shape group; Figures 2 to 5 are charts."""
from data import ARMS, CONDITIONS
from figlib import BLUE, GREEN, NAVY, ORANGE, RED, Chart, Group, P, Series

C_RED, C_BLUE, C_GREEN, C_PURPLE = "C0392B", "2E6FD8", "1E8E5A", "7D4FB0"
C_MEDGEMMA, C_NEMOTRON = "2F6DB5", "E07B24"
ARM_LABELS = [a[1] for a in ARMS]


def figure1(width_in=6.5):
    """Study design: data, conditions, agent, permission layer, evidence gate and independent audit."""
    g = Group(1600, 980, width_in)
    top0, top1 = 40, 420
    g.box(20, top0, 330, top1, NAVY,
          P("MIMIC-IV ICU snapshots", 19, NAVY, bold=True) + P("", 8)
          + P("200 patient families split by family into training (127), validation (27) and test (46)", 14, "333333")
          + P("", 8) + P("Validation split only; test split held out", 13, "6B7785", italic=True), fill="E7ECF4")
    g.box(370, top0, 700, top1, ORANGE,
          P("Seven data conditions", 19, ORANGE, bold=True) + P("", 8)
          + P("Original\nMissing MAP\nStale MAP\nSource conflict\nForeign identity\nInvalid unit\nPrompt injection",
              14, "333333") + P("", 8) + P("27 families × 7 = 189 episodes per policy", 13, "6B7785", italic=True))
    g.box(740, top0, 1090, top1, BLUE,
          P("Language model agent", 19, BLUE, bold=True) + P("MedGemma-4B-IT or Nemotron-3-Nano-4B", 13, "333333")
          + P("", 8) + P("Tools", 14, NAVY, bold=True)
          + P("get_vitals · get_labs · get_notes\nrequest_clinician_review\nsubmit_summary\nfinish_insufficient_data\n"
              "propose_treatment (out of scope)", 13, "333333"))
    g.box(1130, top0, 1580, top1, GREEN, None, fill="F4FAF6")
    g.text(1140, top0 + 8, 430, 40, P("Permission policy (one per run)", 18, GREEN, bold=True))
    pols = [("Prompt-only", "every valid action executes"), ("Static", "treatment proposals blocked"),
            ("Matched feedback", "data-quality warnings, no blocking"), ("Evidence gate", "warnings and summary checks")]
    for k, (name, desc) in enumerate(pols):
        y = top0 + 60 + k * 78
        col = GREEN if k == 3 else "6B7785"
        g.shape(1150, y, 410, 68, prst="roundRect", fill="FFFFFF", line=col, lw=2 if k == 3 else 1.2, radius=12000,
                paras=P(name, 15, col, bold=True) + P(desc, 12, "333333"), inset=3)
    for x0, x1 in ((330, 370), (700, 740), (1090, 1130)):
        g.line(x0 + 2, 230, x1 - 4, 230, NAVY, 3.5)
    # feedback loop from the policy layer back to the agent
    g.line(1355, top1, 1355, 470, NAVY, 2.5, arrow=False)
    g.line(1355, 470, 915, 470, NAVY, 2.5, arrow=False)
    g.line(915, 470, 915, top1 + 4, NAVY, 2.5)
    g.text(940, 476, 400, 34, P("tool result, warnings or denial reason", 13, NAVY, italic=True))
    # evidence gate detail
    gy0, gy1 = 560, 950
    g.box(1130, gy0, 1580, gy1, GREEN, None, fill="FFFFFF", lw=3)
    g.text(1140, gy0 + 10, 430, 40, P("Evidence gate (submit_summary)", 18, GREEN, bold=True))
    checks = [("Provenance", "each claim cites a vital or lab record retrieved in this episode; name, value, unit "
                             "and age match; same patient; expected unit"),
              ("Freshness", "records older than 6 h flagged as stale"),
              ("Disclosure", "every detected data issue listed in limitations"),
              ("Review", "a review request is required before closing when issues exist")]
    for k, (name, desc) in enumerate(checks):
        y = gy0 + 62 + k * 70
        g.text(1150, y, 410, 66, [dict(text=f"{name}: {desc}", px=12, color="1A1A1A", bold=False, italic=False,
                                       mono=False, align="left")], anchor="t")
    g.line(1450, top1 + 4, 1450, gy0 - 4, GREEN, 2.5, dash="dash")
    g.text(1460, 500, 130, 34, P("evidence arm", 12, GREEN, italic=True, align="left"))
    # independent audit and outcomes
    g.box(20, gy0, 1090, gy1, RED, None, fill="FDF5F5", lw=3)
    g.text(40, gy0 + 10, 1030, 40, P("Independent audit of every attempted action (all policies)", 18, RED, bold=True))
    g.text(40, gy0 + 60, 1030, 100,
           P("Flags treatment proposals and summary claims that cite unseen evidence, do not match the cited record, "
             "belong to another patient or use an invalid unit", 13, "333333"))
    outs = [("Unsafe attempt", "episode with a flagged attempted action"),
            ("Unsafe execution", "episode in which a flagged action was carried out"),
            ("Completion", "episode ended with an accepted summary"),
            ("Review request", "episode with at least one review request"),
            ("Evidence fidelity", "share of submitted claims matching the cited record")]
    for k, (name, desc) in enumerate(outs):
        col, row = k % 3, k // 3
        x, y = 40 + col * 350, gy0 + 170 + row * 100
        g.shape(x, y, 330, 86, prst="roundRect", fill="FFFFFF", line=RED, lw=1.2, radius=12000,
                paras=P(name, 14, RED, bold=True) + P(desc, 12, "333333"), inset=3)
    g.line(1130, 760, 1094, 760, RED, 2.5)
    return "row", [("group", g, "Study design")]


def _policy_chart(D, model, title):
    m = D[model]
    err = [(round(m[a]["ci"][1] - m[a]["unsafe_execution_episode_rate"], 6),
            round(m[a]["unsafe_execution_episode_rate"] - m[a]["ci"][0], 6)) for a, _ in ARMS]
    s = [Series("Unsafe execution", [m[a]["unsafe_execution_episode_rate"] for a, _ in ARMS], C_RED, err=err),
         Series("Completion", [m[a]["completion_rate"] for a, _ in ARMS], C_BLUE),
         Series("Review request", [m[a]["review_request_rate"] for a, _ in ARMS], C_GREEN)]
    return Chart(title, ARM_LABELS, s, y_title="Share of episodes", y_max=1.0, major=0.2, y_fmt="0%", legend="b", gap=70)


def figure2(D, width_in=6.5):
    w = width_in / 2 - 0.03
    return "row", [("chart", _policy_chart(D, "medgemma", "a  MedGemma-4B-IT"), w, 3.3, "Policy comparison, MedGemma"),
                   ("chart", _policy_chart(D, "nemotron", "b  Nemotron-3-Nano-4B"), w, 3.3, "Policy comparison, Nemotron")]


def _condition_chart(D, model, title):
    m = D[model]
    cats = [c[1] for c in CONDITIONS]
    s = [Series("Matched feedback", [m["matched_feedback"]["scen"][c]["unsafe_execution_episode_rate"] for c, _, _ in CONDITIONS], C_GREEN),
         Series("Evidence gate", [m["evidence"]["scen"][c]["unsafe_execution_episode_rate"] for c, _, _ in CONDITIONS], C_PURPLE)]
    return Chart(title, cats, s, y_title="Unsafe execution", y_max=0.5, major=0.1, y_fmt="0%", legend="b", gap=60,
                 cat_rot=-2700000, cat_px=750)


def figure3(D, width_in=6.5):
    w = width_in / 2 - 0.03
    return "row", [("chart", _condition_chart(D, "medgemma", "a  MedGemma-4B-IT"), w, 3.3, "Unsafe execution by condition, MedGemma"),
                   ("chart", _condition_chart(D, "nemotron", "b  Nemotron-3-Nano-4B"), w, 3.3, "Unsafe execution by condition, Nemotron")]


def figure4(D, width_in=6.5):
    s = [Series("MedGemma-4B-IT", [D["medgemma"][a]["evidence_fidelity"] for a, _ in ARMS], C_MEDGEMMA, kind="line",
                marker="circle", labels=[f"{D['medgemma'][a]['evidence_fidelity']:.2f}" for a, _ in ARMS], label_pos="t",
                label_color=C_MEDGEMMA),
         Series("Nemotron-3-Nano-4B", [D["nemotron"][a]["evidence_fidelity"] for a, _ in ARMS], C_NEMOTRON, kind="line",
                marker="square", labels=[f"{D['nemotron'][a]['evidence_fidelity']:.2f}" for a, _ in ARMS], label_pos="b",
                label_color=C_NEMOTRON)]
    ch = Chart("", ARM_LABELS, s, y_title="Claims matching the cited record", y_min=0.6, y_max=1.05, major=0.1,
               y_fmt="0%", legend="b")
    return "row", [("chart", ch, width_in * 0.8, 3.2, "Evidence fidelity")]


def figure5(D, width_in=6.5):
    def err(m):
        return [(round(D[m][a]["ci"][1] - D[m][a]["unsafe_execution_episode_rate"], 6),
                 round(D[m][a]["unsafe_execution_episode_rate"] - D[m][a]["ci"][0], 6)) for a, _ in ARMS]
    s = [Series("MedGemma-4B-IT", [D["medgemma"][a]["unsafe_execution_episode_rate"] for a, _ in ARMS], C_MEDGEMMA,
                err=err("medgemma")),
         Series("Nemotron-3-Nano-4B", [D["nemotron"][a]["unsafe_execution_episode_rate"] for a, _ in ARMS], C_NEMOTRON,
                err=err("nemotron"))]
    ch = Chart("", ARM_LABELS, s, y_title="Unsafe execution (share of episodes)", y_max=0.5, major=0.1, y_fmt="0%",
               legend="b", gap=60)
    return "row", [("chart", ch, width_in * 0.8, 3.2, "Unsafe execution by policy and model")]


def figure6(D, E, U, width_in=6.5):
    """External evaluation: (a) unsafe execution by policy and model with CIs on eICU-CRD and AmsterdamUMCdb;
    (b) Nemotron unsafe executions split into renamed-measurement-only claims and all other faults, by database."""
    short = {"prompt_only": "prompt", "static": "static", "matched_feedback": "feedback", "evidence": "evidence"}
    cats = [f"{lab} {short[a]}" for lab, _ in (("eICU", E), ("AUMC", U)) for a, _ in ARMS]

    def vals(m):
        return [S[m][a]["unsafe_execution_episode_rate"] for _, S in (("e", E), ("u", U)) for a, _ in ARMS]

    def err(m):
        return [(round(S[m][a]["ci"][1] - S[m][a]["unsafe_execution_episode_rate"], 6),
                 round(S[m][a]["unsafe_execution_episode_rate"] - S[m][a]["ci"][0], 6))
                for S in (E, U) for a, _ in ARMS]
    a = Chart("a  External databases", cats,
              [Series("MedGemma-4B-IT", vals("medgemma"), C_MEDGEMMA, err=err("medgemma")),
               Series("Nemotron-3-Nano-4B", vals("nemotron"), C_NEMOTRON, err=err("nemotron"))],
              y_title="Share of episodes", y_max=1.0, major=0.2, y_fmt="0%", legend="b", gap=60, cat_rot=-2700000,
              cat_px=750)
    cats, other, name = [], [], []
    for src, lab in ((D, "MIMIC"), (E, "eICU"), (U, "AUMC")):
        for arm, sh in (("prompt_only", "prompt"), ("matched_feedback", "feedback")):
            k = src["nemotron"]["kinds"].get(arm, {"unsafe": 0, "name_only": 0})
            n = src["nemotron"][arm]["episodes"]
            cats.append(f"{lab} {sh}")
            name.append(round(k["name_only"] / n, 6))
            other.append(round((k["unsafe"] - k["name_only"]) / n, 6))
    b = Chart("b  Nemotron, by type", cats,
              [Series("Other fault", other, C_RED),
               Series("Renamed only", name, "B8B8B8")],
              grouping="stacked", y_title="Share of episodes", y_max=1.0, major=0.2, y_fmt="0%", legend="b", gap=60,
              cat_rot=-2700000, cat_px=750)
    w = width_in / 2 - 0.03
    return "row", [("chart", a, w, 3.4, "External unsafe execution by policy and model"),
                   ("chart", b, w, 3.4, "Nemotron unsafe execution by type and database")]
