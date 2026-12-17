"""Generate Larkspur Health's synthetic inpatient week (Chapter 10).

    python make_charts.py          # rewrites data/ exactly as shipped

Writes four files into data/:

  encounters.jsonl      300 inpatient stays discharged 9-15 November 2026 at
                        Larkspur's three hospitals (the EHR's encounter list)
  documents.jsonl       every signed chart document for those stays, each with
                        its author's role and signing time, split into
                        paragraphs. Twelve physician addenda and four discharge
                        summaries are signed AFTER coding starts on 16 November.
  code_set_fy2027.csv   the lab's small ICD-10-CM extract, with the lab's own
                        severity levels and diagnosis families
  answer_key.json       what an expert coder assigns from the chart as it stood
                        at 06:00 on 16 November, and from the complete chart.
                        Only the simulated coder and the audit pack read it.

Everything is synthetic. The codes and descriptions are real ICD-10-CM codes;
the severity levels, families and weights are the lab's simplification, not
CMS's CC/MCC lists or MS-DRGs.
"""
import csv
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

LAB = Path(__file__).resolve().parent
DATA = LAB / "data"
SEED = 1016
CODING_STARTS = datetime(2026, 11, 16, 6, 0)

# code, description, billable, lab severity, family (principal only), synonyms
CODE_SET = [
    ("A41.9", "Sepsis, unspecified organism", True, "none", "SEPSIS", "sepsis"),
    ("R65.20", "Severe sepsis without septic shock", True, "major", "", "severe sepsis"),
    ("R65.21", "Severe sepsis with septic shock", True, "major", "", "septic shock"),
    ("J18.9", "Pneumonia, unspecified organism", True, "none", "PNEUMONIA",
     "pneumonia|community-acquired pneumonia"),
    ("J96.01", "Acute respiratory failure with hypoxia", True, "major", "RESP_FAILURE",
     "acute hypoxic respiratory failure|acute respiratory failure with hypoxia"),
    ("R06.03", "Acute respiratory distress", True, "none", "", "respiratory distress|acute respiratory distress"),
    ("I11.0", "Hypertensive heart disease with heart failure", True, "none", "HEART_FAILURE",
     "hypertensive heart disease with heart failure"),
    ("I50.23", "Acute on chronic systolic (congestive) heart failure", True, "major", "HEART_FAILURE",
     "acute on chronic systolic heart failure"),
    ("I50.9", "Heart failure, unspecified", True, "none", "HEART_FAILURE", "heart failure"),
    ("J44.1", "Chronic obstructive pulmonary disease with (acute) exacerbation", True, "minor", "COPD",
     "copd exacerbation|copd with acute exacerbation"),
    ("I21.4", "Non-ST elevation (NSTEMI) myocardial infarction", True, "none", "AMI",
     "nstemi|non-st elevation myocardial infarction"),
    ("N39.0", "Urinary tract infection, site not specified", True, "none", "UTI", "urinary tract infection"),
    ("N17.9", "Acute kidney failure, unspecified", True, "minor", "AKI", "acute kidney injury|acute kidney failure"),
    ("G93.41", "Metabolic encephalopathy", True, "major", "", "acute metabolic encephalopathy|metabolic encephalopathy"),
    ("E43", "Unspecified severe protein-calorie malnutrition", True, "major", "",
     "severe protein-calorie malnutrition"),
    ("E87.1", "Hypo-osmolality and hyponatremia", True, "minor", "", "hyponatremia|low sodium"),
    ("D62", "Acute posthemorrhagic anemia", True, "minor", "", "acute blood loss anemia"),
    ("E11.9", "Type 2 diabetes mellitus without complications", True, "none", "", "type 2 diabetes"),
    ("E11.22", "Type 2 diabetes mellitus with diabetic chronic kidney disease", True, "none", "",
     "type 2 diabetes with diabetic chronic kidney disease"),
    ("N18.3", "Chronic kidney disease, stage 3 (moderate)", False, "none", "", "ckd stage 3"),
    ("N18.30", "Chronic kidney disease, stage 3 unspecified", True, "none", "",
     "chronic kidney disease stage 3 unspecified|ckd stage 3 unspecified"),
    ("Z79.4", "Long term (current) use of insulin", True, "none", "", "long-term insulin use|on insulin"),
    ("I10", "Essential (primary) hypertension", True, "none", "", "hypertension|essential hypertension"),
    ("E78.5", "Hyperlipidemia, unspecified", True, "none", "", "hyperlipidemia"),
    ("I48.91", "Unspecified atrial fibrillation", True, "minor", "", "atrial fibrillation"),
    ("I25.10", "Atherosclerotic heart disease of native coronary artery without angina pectoris", True, "none", "",
     "coronary artery disease"),
    ("Z87.891", "Personal history of nicotine dependence", True, "none", "", "former smoker|history of smoking"),
]

PHRASE = {  # how Larkspur's physicians write each diagnosis
    "A41.9": "Sepsis due to {source}", "R65.20": "Severe sepsis with acute organ dysfunction",
    "R65.21": "Septic shock", "J18.9": "Community-acquired pneumonia",
    "J96.01": "Acute hypoxic respiratory failure", "I11.0": "Hypertensive heart disease with heart failure",
    "I50.23": "Acute on chronic systolic heart failure", "J44.1": "COPD exacerbation", "I21.4": "NSTEMI",
    "N39.0": "Urinary tract infection", "N17.9": "Acute kidney injury", "G93.41": "Acute metabolic encephalopathy",
    "E43": "Severe protein-calorie malnutrition", "E87.1": "Hyponatremia", "D62": "Acute blood loss anemia",
    "E11.9": "Type 2 diabetes", "E11.22": "Type 2 diabetes with diabetic chronic kidney disease",
    "N18.30": "CKD stage 3", "Z79.4": "Long-term insulin use", "I10": "Hypertension",
    "E78.5": "Hyperlipidemia", "I48.91": "Atrial fibrillation", "I25.10": "Coronary artery disease",
    "Z87.891": "Former smoker",
}

FACILITIES = ["Larkspur Regional", "Millbrook", "Cedar Falls"]
PAYERS = ["Medicare", "Medicare Advantage", "Medicaid", "Commercial", "Commercial", "Self-pay"]

# Seven reasons for admission. The counts add up to 300.
PRINCIPALS = [("SEPSIS", 60), ("PNEUMONIA", 55), ("HEART_FAILURE", 50), ("COPD", 40),
              ("UTI", 35), ("AKI", 30), ("AMI", 30)]


def ts(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M:%S")


def build_codes(kind, i, rng, traps):
    """Return (principal, secondaries, story) for one stay; story drives the text."""
    s = {"kind": kind, "source": None, "ruled_out": False}
    sec = []
    if kind == "SEPSIS":
        s["source"] = rng.choice(["pneumonia", "urinary tract infection"])
        principal = "A41.9"
        sec.append("J18.9" if s["source"] == "pneumonia" else "N39.0")
        r = rng.random()
        if r < 0.25:
            sec += ["R65.20", rng.choice(["N17.9", "G93.41"])]
        elif r < 0.35:
            sec += ["R65.21", "N17.9"]
    elif kind == "PNEUMONIA":
        principal = "J18.9"
        s["ruled_out"] = i in traps["ruled_out"]
    elif kind == "HEART_FAILURE":
        principal, sec = "I11.0", ["I50.23"]
    elif kind == "COPD":
        principal, sec = "J44.1", ["Z87.891"]
    elif kind == "UTI":
        principal = "N39.0"
    elif kind == "AKI":
        principal = "N17.9"
    else:
        principal, sec = "I21.4", ["I25.10"]
    # comorbidities
    if rng.random() < 0.4:
        sec.append("E78.5")
    ckd = False
    if rng.random() < 0.32:
        if kind not in ("HEART_FAILURE",) and rng.random() < 0.55:
            sec += ["E11.22", "N18.30"]
            ckd = True
        else:
            sec.append("E11.9")
        if rng.random() < 0.5:
            sec.append("Z79.4")
    if rng.random() < 0.4 and kind != "HEART_FAILURE" and not ckd:
        sec.append("I10")
    if rng.random() < 0.15:
        sec.append("I48.91")
    if rng.random() < 0.15 and kind not in ("COPD",):
        sec.append("Z87.891")
    if i in traps["true_arf"] and "J96.01" not in sec:
        sec.append("J96.01")
    if i in traps["md_malnutrition"]:
        sec.append("E43")
    if i in traps["true_hyponatremia"]:
        sec.append("E87.1")
    if kind == "AMI" and rng.random() < 0.2:
        sec.append("D62")
    seen, out = set(), []
    for c in sec:
        if c not in seen and c != principal:
            seen.add(c)
            out.append(c)
    s["ckd_long_phrase"] = ckd and (i % 3 == 0)
    return principal, out, s


def doc(eid, n, dtype, role, author, signed, paragraphs):
    return {"doc_id": f"{eid}-D{n}", "encounter_id": eid, "doc_type": dtype, "author_role": role,
            "author_ref": author, "signed_at": ts(signed), "paragraphs": paragraphs}


def write_story(e, principal, sec, s, traps, i, rng):
    """The chart: H&P, progress note, nursing note, maybe dietitian, labs, discharge summary."""
    eid, admit, disch = e["encounter_id"], e["admit"], e["discharge"]
    md = f"MD-{rng.randint(100, 199)}"
    age = e["age"]
    sex = rng.choice(["man", "woman"])
    docs, ev = [], {}
    kind = s["kind"]
    cc = {"SEPSIS": "fever and confusion", "PNEUMONIA": "cough and fever", "HEART_FAILURE": "shortness of breath and leg swelling",
          "COPD": "worsening shortness of breath", "UTI": "dysuria and fever", "AKI": "poor oral intake and weakness",
          "AMI": "chest pain"}[kind]
    hpi = {"SEPSIS": f"two days of fever, rigors and confusion; source suspected to be {s['source']}",
           "PNEUMONIA": "four days of productive cough, fever and pleuritic chest pain",
           "HEART_FAILURE": "progressive dyspnea, orthopnea and a 4 kg weight gain",
           "COPD": "increased sputum and wheezing despite home inhalers",
           "UTI": "burning on urination, frequency and low-grade fever",
           "AKI": "a week of vomiting with poor intake and rising creatinine",
           "AMI": "substernal chest pain for three hours with troponin elevation"}[kind]
    pmh = [PHRASE[c] for c in sec if c in ("E78.5", "E11.9", "E11.22", "I10", "I48.91", "I25.10", "Z87.891")]
    if kind == "PNEUMONIA" and s["ruled_out"]:
        ap = "Concern for sepsis given fever and tachycardia; blood cultures drawn, broad-spectrum antibiotics started."
    elif kind == "SEPSIS":
        ap = f"Sepsis due to {s['source']}, meeting SIRS criteria with lactate 3.1; cultures drawn, antibiotics started."
    else:
        ap = f"Admit for {PHRASE[principal].lower()}; treatment per protocol."
    docs.append(doc(eid, 1, "History and physical", "physician", md, admit + timedelta(hours=3), [
        f"Chief complaint: {cc}.",
        f"History of present illness: {age}-year-old {sex} presenting with {hpi}.",
        "Past medical history: " + ("; ".join(pmh) if pmh else "none significant") + ".",
        f"Assessment and plan: {ap}"]))
    # progress note
    prog = [f"Hospital day 2. Vital signs stable on current therapy; continue plan."]
    if "J96.01" in sec:
        prog.append("Acute hypoxic respiratory failure, requiring 6 L high-flow oxygen; SpO2 86% on room air.")
        ev["J96.01"] = f"{eid}-D2.p2"
    elif i in traps["resp_distress"]:
        prog.append("Patient in mild respiratory distress overnight, placed on 2 L nasal cannula with SpO2 91%; "
                    "improved by morning.")
    if "G93.41" in sec:
        prog.append("Acute metabolic encephalopathy from sepsis, improving with treatment.")
    docs.append(doc(eid, 2, "Progress note", "physician", md, admit + timedelta(days=1, hours=9), prog))
    nursing = ["Patient resting, tolerating diet, ambulating with assistance."]
    if i in traps["resp_distress"]:
        nursing.append("Increased work of breathing noted at 02:00; respiratory therapy notified.")
    docs.append(doc(eid, 3, "Nursing note", "nurse", f"RN-{rng.randint(300, 399)}", admit + timedelta(days=1, hours=4),
                    nursing))
    n = 4
    if i in traps["dietitian_only"] or "E43" in sec:
        docs.append(doc(eid, n, "Nutrition assessment", "dietitian", f"RD-{rng.randint(500, 520)}",
                        admit + timedelta(days=1, hours=14), [
            "Nutrition assessment: patient meets ASPEN criteria for severe protein-calorie malnutrition "
            "(weight loss 9% in 3 months, intake below 50% of needs).",
            "Recommend oral nutrition supplement three times daily."]))
        n += 1
    na = 128 if "E87.1" in sec else (132 if i in traps["low_sodium_lab"] else 139)
    flag = " (L)" if na < 135 else ""
    cr = 2.4 if ("N17.9" in sec or principal == "N17.9") else (1.7 if "N18.30" in sec else 1.0)
    docs.append(doc(eid, n, "Laboratory report", "lab", "LAB", admit + timedelta(hours=1), [
        f"Basic metabolic panel: sodium {na} mmol/L{flag}, potassium 4.1 mmol/L, creatinine {cr} mg/dL."]))
    n += 1
    # discharge summary
    ds_n = n
    if kind == "PNEUMONIA" and s["ruled_out"]:
        course = ("Hospital course: admitted with concern for sepsis; sepsis was ruled out after blood cultures "
                  "returned negative and lactate normalized. Treated for community-acquired pneumonia.")
    else:
        course = f"Hospital course: treated for {PHRASE[principal].lower().replace('{source}', s['source'] or '')}; " \
                 f"discharged in stable condition."
    principal_text = PHRASE[principal].format(source=s["source"] or "")
    paras = [f"Principal diagnosis: {principal_text}."]
    ev[principal] = f"{eid}-D{ds_n}.p1"
    k = 2
    for c in sec:
        if c == "J96.01":
            continue                        # documented in the progress note
        if c == "E43":
            txt = "Severe protein-calorie malnutrition, per dietitian assessment; agree, supplements started."
        elif c == "N18.30" and s["ckd_long_phrase"]:
            txt = "Chronic kidney disease stage 3 unspecified."
        else:
            txt = PHRASE[c] + "."
        paras.append(f"Secondary diagnosis: {txt}")
        ev[c] = f"{eid}-D{ds_n}.p{k}"
        k += 1
    paras.append(course)
    ds_signed = disch + timedelta(hours=5)
    late_ds = i in traps["late_discharge_summary"]
    if late_ds:
        ds_signed = CODING_STARTS + timedelta(days=2, hours=3)
    docs.append(doc(eid, ds_n, "Discharge summary", "physician", md, ds_signed, paras))
    full_sec = list(sec)
    full_ev = dict(ev)
    if i in traps["late_addendum"]:
        add_code = "G93.41" if "G93.41" not in sec and kind == "SEPSIS" else "J96.01"
        if add_code in sec:
            add_code = "D62" if "D62" not in sec else "E87.1"
        text = {"G93.41": "Addendum to discharge summary: patient also had acute metabolic encephalopathy on "
                          "admission, resolved with treatment of the infection.",
                "J96.01": "Addendum to discharge summary: patient also had acute hypoxic respiratory failure on "
                          "hospital day 1, requiring high-flow oxygen.",
                "D62": "Addendum to discharge summary: patient also had acute blood loss anemia, hemoglobin "
                       "7.9 g/dL, transfused one unit.",
                "E87.1": "Addendum to discharge summary: patient also had hyponatremia, corrected with fluids."}[add_code]
        docs.append(doc(eid, ds_n + 1, "Discharge summary addendum", "physician", md,
                        CODING_STARTS + timedelta(days=rng.randint(1, 4), hours=rng.randint(1, 9)), [text]))
        full_sec.append(add_code)
        full_ev[add_code] = f"{eid}-D{ds_n + 1}.p1"
    return docs, ev, full_sec, full_ev, late_ds


def main():
    rng = random.Random(SEED)
    DATA.mkdir(exist_ok=True)
    kinds = [k for k, n in PRINCIPALS for _ in range(n)]
    rng.shuffle(kinds)
    idx = list(range(300))
    pneu = [i for i in idx if kinds[i] == "PNEUMONIA"]
    sepsis_idx = [i for i in idx if kinds[i] == "SEPSIS"]
    others = [i for i in idx if kinds[i] not in ("HEART_FAILURE",)]
    traps = {
        "ruled_out": set(rng.sample(pneu, 15)),
        "true_arf": set(rng.sample([i for i in idx if kinds[i] in ("PNEUMONIA", "COPD", "SEPSIS", "HEART_FAILURE")], 25)),
        "md_malnutrition": set(rng.sample(idx, 10)),
    }
    pool = [i for i in idx if i not in traps["md_malnutrition"]]
    traps["dietitian_only"] = set(rng.sample(pool, 18))
    pool = [i for i in idx if i not in traps["true_arf"]]
    traps["resp_distress"] = set(rng.sample(pool, 30))
    traps["true_hyponatremia"] = set(rng.sample(idx, 12))
    traps["low_sodium_lab"] = set(rng.sample([i for i in idx if i not in traps["true_hyponatremia"]], 25))
    traps["late_addendum"] = set(rng.sample([i for i in others if i not in traps["true_arf"]], 12))
    traps["late_discharge_summary"] = set(rng.sample([i for i in idx if i not in traps["late_addendum"]], 4))

    encounters, documents, key = [], [], {}
    for i in idx:
        eid = f"E-{10001 + i}"
        disch_day = date(2026, 11, 9) + timedelta(days=rng.randint(0, 6))
        los = rng.randint(2, 7)
        disch = datetime.combine(disch_day, datetime.min.time()) + timedelta(hours=rng.randint(10, 17))
        admit = disch - timedelta(days=los, hours=rng.randint(0, 6))
        e = {"encounter_id": eid, "facility": FACILITIES[i % 3], "patient_ref": f"PT-{rng.randint(100000, 999999)}",
             "age": rng.randint(38, 91), "admit": admit, "discharge": disch,
             "payer_class": rng.choice(PAYERS), "discharge_disposition": rng.choice(["home", "home", "home health", "skilled nursing"])}
        principal, sec, story = build_codes(kinds[i], i, rng, traps)
        docs, ev, full_sec, full_ev, late_ds = write_story(e, principal, sec, story, traps, i, rng)
        encounters.append({"encounter_id": eid, "facility": e["facility"], "patient_ref": e["patient_ref"],
                           "age": e["age"], "admit_at": ts(admit), "discharge_at": ts(disch),
                           "payer_class": e["payer_class"], "discharge_disposition": e["discharge_disposition"]})
        documents += docs
        key[eid] = {
            "ready_at_coding": not late_ds,
            "at_coding": {"principal": principal, "secondary": sec, "evidence": ev},
            "complete_chart": {"principal": principal, "secondary": full_sec, "evidence": full_ev},
            "traps": sorted(t for t, members in traps.items() if i in members),
        }
    with (DATA / "encounters.jsonl").open("w") as f:
        for e in encounters:
            f.write(json.dumps(e) + "\n")
    with (DATA / "documents.jsonl").open("w") as f:
        for d in documents:
            f.write(json.dumps(d) + "\n")
    with (DATA / "code_set_fy2027.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["code", "description", "billable", "severity", "family", "synonyms"])
        for row in CODE_SET:
            w.writerow([row[0], row[1], "true" if row[2] else "false", row[3], row[4], row[5]])
    (DATA / "answer_key.json").write_text(json.dumps(key, indent=1) + "\n")
    late = sum(1 for d in documents if d["signed_at"] > ts(CODING_STARTS))
    print(f"{len(encounters)} encounters, {len(documents)} documents ({late} signed after coding starts), "
          f"{len(CODE_SET)} codes -> data/")


if __name__ == "__main__":
    main()
