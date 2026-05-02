"""
Seed data for Domain 4: Drug.

This module intentionally uses deterministic ObjectId strings and plain dicts so it can be
loaded directly by the repository seed script with `from seed_drugs import DRUGS`.
Clinical values are representative test data, not prescribing guidance.
"""

LAST_UPDATED = "2025-06-01T00:00:00Z"
EXPIRES_AT = "2025-06-08T00:00:00Z"


def _oid(n: int) -> dict:
    return {"$oid": f"507f1f77bcf86cd799439{n:03x}"}


def _fmt_ndc(ndc: str) -> str:
    return f"{ndc[:5]}-{ndc[5:9]}-{ndc[9:]}"


def _interaction(
    rxcui: str,
    name: str,
    severity: str,
    mechanism: str,
    effect: str,
    management: str,
    documentation: str = "GOOD",
) -> dict:
    return {
        "interacting_rxcui": rxcui,
        "interacting_name": name,
        "severity": severity,
        "mechanism": mechanism,
        "clinical_effect": effect,
        "management": management,
        "documentation_level": documentation,
    }


def _dose(
    route: str,
    min_dose: float | None,
    max_dose: float | None,
    max_daily: float | None,
    pediatric: float | None = None,
    renal: bool = False,
    hepatic: bool = False,
) -> dict:
    return {
        "route": route,
        "min_dose_mg": min_dose,
        "max_dose_mg": max_dose,
        "max_daily_dose_mg": max_daily,
        "pediatric_max_mg_per_kg": pediatric,
        "renal_adjustment": renal,
        "hepatic_adjustment": hepatic,
    }


BENZO_MAJOR = _interaction(
    "308047",
    "alprazolam",
    "MAJOR",
    "CNS depression additive effect",
    "Respiratory depression, profound sedation, coma, and death",
    "Avoid combination when possible; if required use the lowest effective doses and monitor closely",
    "EXCELLENT",
)

MAOI_CONTRAINDICATED = _interaction(
    "30121",
    "phenelzine",
    "CONTRAINDICATED",
    "Excess serotonergic and sympathomimetic activity with monoamine oxidase inhibition",
    "Serotonin syndrome or hypertensive crisis",
    "Do not use together or within 14 days of MAOI therapy",
    "EXCELLENT",
)

CYP3A4_MAJOR = _interaction(
    "2551",
    "clarithromycin",
    "MAJOR",
    "Strong CYP3A4 inhibition increases substrate exposure",
    "Increased toxicity risk",
    "Avoid combination or reduce dose and monitor for toxicity",
)

BLEED_MAJOR = _interaction(
    "36437",
    "sertraline",
    "MAJOR",
    "SSRI platelet effects may increase anticoagulant bleeding risk",
    "Bleeding, bruising, or elevated INR",
    "Monitor INR and bleeding signs after initiation or dose changes",
)

QT_MODERATE = _interaction(
    "308460",
    "azithromycin",
    "MODERATE",
    "Additive QT interval prolongation",
    "Torsades de pointes risk in susceptible patients",
    "Avoid in high-risk patients or monitor ECG and electrolytes",
)


def _drug(
    idx: int,
    ndc: str,
    rxcui: str,
    gpi: str | None,
    brand: str | None,
    generic: str,
    drug_class: str | None,
    form: str,
    form_desc: str,
    strength: str,
    unit: str,
    route: str,
    package_size: float | None,
    package_unit: str | None,
    dea: str,
    pregnancy: str | None,
    doses: list[dict],
    interactions: list[dict] | None = None,
    rems: str | None = None,
    states: list[str] | None = None,
    high_alert: bool = False,
    lasa: list[str] | None = None,
) -> dict:
    return {
        "_id": _oid(idx),
        "ndc": ndc,
        "ndc_formatted": _fmt_ndc(ndc),
        "rxcui": rxcui,
        "gpi": gpi,
        "labeler_code": ndc[:5],
        "brand_name": brand,
        "generic_name": generic,
        "drug_class": drug_class,
        "dose_form": form,
        "dose_form_desc": form_desc,
        "strength": strength,
        "strength_unit": unit,
        "route": route,
        "package_size": package_size,
        "package_unit": package_unit,
        "dea_schedule": dea,
        "rems_required": rems is not None,
        "rems_program": rems,
        "pregnancy_cat": pregnancy,
        "controlled_in_states": states or [],
        "known_interactions": interactions or [],
        "dosage_ranges": doses,
        "ismp_high_alert": high_alert,
        "lasa_drugs": lasa or [],
        "data_source": "rxnorm",
        "last_updated": LAST_UPDATED,
        "expires_at": EXPIRES_AT,
    }


DRUGS = [
    # Opioid analgesics, including one TIRF REMS product.
    _drug(1, "00590030010", "1049502", "59011043010", "OxyContin", "oxycodone HCl", "Opioid Analgesic", "TAB", "Extended-release tablet", "10", "mg", "oral", 100.0, "EA", "CII", "B", [_dose("oral", 10.0, 80.0, 240.0, renal=True, hepatic=True)], [BENZO_MAJOR], high_alert=False, lasa=["hydrocodone", "oxymorphone"]),
    _drug(2, "00406052301", "857005", "65991702100356", "Norco", "hydrocodone/acetaminophen", "Opioid Analgesic Combination", "TAB", "Tablet", "5/325", "mg", "oral", 100.0, "EA", "CII", "C", [_dose("oral", 5.0, 10.0, 60.0, renal=True, hepatic=True)], [BENZO_MAJOR], high_alert=True, lasa=["hydromorphone", "morphine"]),
    _drug(3, "00054023525", "892494", "65100055100415", "MS Contin", "morphine sulfate ER", "Opioid Analgesic", "TAB", "Extended-release tablet", "15", "mg", "oral", 100.0, "EA", "CII", "C", [_dose("oral", 15.0, 60.0, 200.0, renal=True, hepatic=True)], [BENZO_MAJOR], high_alert=True, lasa=["hydromorphone"]),
    _drug(4, "00045081015", "583490", "65100025108620", "Duragesic", "fentanyl", "Opioid Analgesic", "PAT", "Transdermal patch", "25", "mcg/hr", "topical", 5.0, "EA", "CII", "C", [_dose("topical", None, None, None, renal=False, hepatic=True)], [BENZO_MAJOR, CYP3A4_MAJOR], high_alert=True, lasa=["sufentanil"]),
    _drug(5, "00406324301", "848768", "65100035100310", "Dilaudid", "hydromorphone HCl", "Opioid Analgesic", "TAB", "Tablet", "2", "mg", "oral", 100.0, "EA", "CII", "C", [_dose("oral", 2.0, 8.0, 32.0, renal=True, hepatic=True)], [BENZO_MAJOR], high_alert=True, lasa=["hydroxyzine", "morphine"]),
    _drug(6, "00406051201", "1049221", "65990002200310", "Percocet", "oxycodone/acetaminophen", "Opioid Analgesic Combination", "TAB", "Tablet", "5/325", "mg", "oral", 100.0, "EA", "CII", "C", [_dose("oral", 5.0, 10.0, 60.0, renal=True, hepatic=True)], [BENZO_MAJOR], high_alert=True, lasa=["hydrocodone/acetaminophen"]),
    _drug(7, "00406157701", "8640", "65100050100305", "Dolophine", "methadone HCl", "Opioid Analgesic", "TAB", "Tablet", "10", "mg", "oral", 100.0, "EA", "CII", "C", [_dose("oral", 2.5, 10.0, 120.0, renal=False, hepatic=True)], [BENZO_MAJOR, QT_MODERATE], high_alert=True),
    _drug(8, "63459054130", "668622", "65100074200320", "Fentora", "fentanyl buccal", "Opioid Analgesic TIRF", "TAB", "Buccal tablet", "200", "mcg", "oral", 28.0, "EA", "CII", "C", [_dose("oral", None, None, None, renal=False, hepatic=True)], [BENZO_MAJOR, CYP3A4_MAJOR], rems="TIRF REMS", high_alert=True),

    # Stimulants.
    _drug(9, "00078034305", "40114", "61400020100310", "Ritalin", "methylphenidate HCl", "CNS Stimulant", "TAB", "Tablet", "10", "mg", "oral", 100.0, "EA", "CII", "C", [_dose("oral", 5.0, 20.0, 60.0)]),
    _drug(10, "00555097202", "541879", "61109902100310", "Adderall", "amphetamine/dextroamphetamine", "CNS Stimulant", "TAB", "Tablet", "10", "mg", "oral", 100.0, "EA", "CII", "C", [_dose("oral", 5.0, 30.0, 60.0)], [MAOI_CONTRAINDICATED]),
    _drug(11, "59417010210", "854836", "61100025100130", "Vyvanse", "lisdexamfetamine dimesylate", "CNS Stimulant", "CAP", "Capsule", "30", "mg", "oral", 100.0, "EA", "CII", "C", [_dose("oral", 30.0, 70.0, 70.0)], [MAOI_CONTRAINDICATED]),
    _drug(12, "00078038205", "899518", "61400016100330", "Focalin", "dexmethylphenidate HCl", "CNS Stimulant", "TAB", "Tablet", "5", "mg", "oral", 100.0, "EA", "CII", "C", [_dose("oral", 2.5, 10.0, 20.0)]),

    # Buprenorphine products.
    _drug(13, "12496120803", "351267", "65200010208240", "Suboxone", "buprenorphine/naloxone", "Partial Opioid Agonist Combination", "TAB", "Sublingual film", "8/2", "mg", "oral", 30.0, "EA", "CIII", "C", [_dose("oral", 2.0, 24.0, 24.0, hepatic=True)], [BENZO_MAJOR]),
    _drug(14, "12496010001", "1996192", "65200010208210", "Sublocade", "buprenorphine", "Partial Opioid Agonist", "INJ", "Extended-release injection", "300", "mg", "subcutaneous", 1.5, "ML", "CIII", "C", [_dose("subcutaneous", 100.0, 300.0, 300.0, hepatic=True)], [BENZO_MAJOR]),
    _drug(15, "58284010014", "2116144", "65200010100760", "Brixadi", "buprenorphine", "Partial Opioid Agonist", "INJ", "Extended-release injection", "16", "mg", "subcutaneous", 0.32, "ML", "CIII", "C", [_dose("subcutaneous", 8.0, 32.0, 32.0, hepatic=True)], [BENZO_MAJOR]),

    # Benzodiazepines.
    _drug(16, "00009002901", "308047", "57100010000310", "Xanax", "alprazolam", "Benzodiazepine", "TAB", "Tablet", "0.5", "mg", "oral", 100.0, "EA", "CIV", "D", [_dose("oral", 0.25, 2.0, 4.0, hepatic=True)], lasa=["lorazepam"]),
    _drug(17, "00004080501", "197591", "57100040000310", "Valium", "diazepam", "Benzodiazepine", "TAB", "Tablet", "5", "mg", "oral", 100.0, "EA", "CIV", "D", [_dose("oral", 2.0, 10.0, 40.0, hepatic=True)]),
    _drug(18, "00009006101", "197901", "57100060000305", "Ativan", "lorazepam", "Benzodiazepine", "TAB", "Tablet", "1", "mg", "oral", 100.0, "EA", "CIV", "D", [_dose("oral", 0.5, 2.0, 10.0, hepatic=True)], lasa=["alprazolam"]),
    _drug(19, "00004006801", "2598", "72100010000305", "Klonopin", "clonazepam", "Benzodiazepine", "TAB", "Tablet", "1", "mg", "oral", 100.0, "EA", "CIV", "D", [_dose("oral", 0.25, 2.0, 20.0, hepatic=True)], lasa=["clonidine"]),
    _drug(20, "00093083301", "10355", "60201030000103", "Restoril", "temazepam", "Benzodiazepine Hypnotic", "CAP", "Capsule", "15", "mg", "oral", 100.0, "EA", "CIV", "X", [_dose("oral", 7.5, 30.0, 30.0, hepatic=True)]),

    # Sleep aids and tramadol.
    _drug(21, "00024519610", "836466", "60204080100315", "Ambien", "zolpidem tartrate", "Nonbenzodiazepine Hypnotic", "TAB", "Tablet", "10", "mg", "oral", 100.0, "EA", "CIV", "C", [_dose("oral", 5.0, 10.0, 10.0, hepatic=True)]),
    _drug(22, "00071010124", "25480", "72600030000110", "Neurontin", "gabapentin", "Anticonvulsant Neuropathic Pain Agent", "CAP", "Capsule", "300", "mg", "oral", 100.0, "EA", "NON_CS", "C", [_dose("oral", 300.0, 1200.0, 3600.0, renal=True)]),
    _drug(23, "00093558598", "20610", "41550020100320", "Zyrtec", "cetirizine HCl", "Second-generation Antihistamine", "TAB", "Tablet", "10", "mg", "oral", 100.0, "EA", "NON_CS", "B", [_dose("oral", 5.0, 10.0, 10.0, renal=True, hepatic=True)], lasa=["ranitidine", "Zantac"]),
    _drug(24, "00527165701", "41493", "65100095100320", "Ultram", "tramadol HCl", "Opioid Analgesic", "TAB", "Tablet", "50", "mg", "oral", 100.0, "EA", "CIV", "C", [_dose("oral", 50.0, 100.0, 400.0, renal=True, hepatic=True)], [MAOI_CONTRAINDICATED, BENZO_MAJOR], states=["AR", "KY", "MN", "MS", "TN"]),
    _drug(25, "00093005801", "835605", "65100095100420", "Ultram ER", "tramadol HCl ER", "Opioid Analgesic", "TAB", "Extended-release tablet", "100", "mg", "oral", 30.0, "EA", "CIV", "C", [_dose("oral", 100.0, 300.0, 300.0, renal=True, hepatic=True)], [MAOI_CONTRAINDICATED, BENZO_MAJOR], states=["AR", "KY", "MN", "MS", "TN"]),

    # Schedule V cough products.
    _drug(26, "00603158558", "991502", "43995202341210", "Phenergan with Codeine", "promethazine/codeine", "Antitussive Opioid Combination", "SOL", "Oral solution", "6.25/10", "mg/mL", "oral", 473.0, "ML", "CV", "C", [_dose("oral", 6.25, 25.0, 60.0, hepatic=True)], [BENZO_MAJOR]),
    _drug(27, "00121077516", "996520", "43997002521220", "Robitussin AC", "guaifenesin/codeine", "Antitussive Expectorant Opioid Combination", "SOL", "Oral solution", "100/10", "mg/mL", "oral", 473.0, "ML", "CV", "C", [_dose("oral", 10.0, 20.0, 120.0, hepatic=True)], [BENZO_MAJOR]),

    # Antibiotics.
    _drug(28, "00093416201", "723", "1200010100110", "Amoxil", "amoxicillin", "Aminopenicillin Antibiotic", "CAP", "Capsule", "500", "mg", "oral", 100.0, "EA", "NON_CS", "B", [_dose("oral", 250.0, 875.0, 3000.0, pediatric=45.0, renal=True)]),
    _drug(29, "00069305575", "308460", "3400010000320", "Zithromax", "azithromycin", "Macrolide Antibiotic", "TAB", "Tablet", "250", "mg", "oral", 6.0, "EA", "NON_CS", "B", [_dose("oral", 250.0, 500.0, 500.0, pediatric=12.0)], [QT_MODERATE]),
    _drug(30, "00093314205", "3640", "4000020100305", "Vibramycin", "doxycycline hyclate", "Tetracycline Antibiotic", "CAP", "Capsule", "100", "mg", "oral", 50.0, "EA", "NON_CS", "D", [_dose("oral", 100.0, 100.0, 200.0)]),
    _drug(31, "00093314601", "2551", "5000020100315", "Cipro", "ciprofloxacin HCl", "Fluoroquinolone Antibiotic", "TAB", "Tablet", "500", "mg", "oral", 100.0, "EA", "NON_CS", "C", [_dose("oral", 250.0, 750.0, 1500.0, renal=True)], [QT_MODERATE]),
    _drug(32, "00093314701", "2231", "2100020000110", "Keflex", "cephalexin", "Cephalosporin Antibiotic", "CAP", "Capsule", "500", "mg", "oral", 100.0, "EA", "NON_CS", "B", [_dose("oral", 250.0, 1000.0, 4000.0, renal=True)]),
    _drug(33, "00093308905", "10831", "16990002300320", "Bactrim DS", "trimethoprim/sulfamethoxazole", "Sulfonamide Antibiotic Combination", "TAB", "Tablet", "160/800", "mg", "oral", 100.0, "EA", "NON_CS", "D", [_dose("oral", 160.0, 320.0, 640.0, renal=True)], [_interaction("11289", "warfarin", "MAJOR", "CYP2C9 inhibition and altered vitamin K flora", "Elevated INR and bleeding", "Avoid when possible; monitor INR closely", "EXCELLENT")]),

    # Cardiovascular and LASA records.
    _drug(34, "00006020168", "29046", "36100030000310", "Prinivil", "lisinopril", "ACE Inhibitor", "TAB", "Tablet", "10", "mg", "oral", 100.0, "EA", "NON_CS", "D", [_dose("oral", 5.0, 40.0, 40.0, renal=True)]),
    _drug(35, "00603210932", "17767", "34000003100330", "Norvasc", "amlodipine besylate", "Calcium Channel Blocker", "TAB", "Tablet", "5", "mg", "oral", 90.0, "EA", "NON_CS", "C", [_dose("oral", 2.5, 10.0, 10.0, hepatic=True)]),
    _drug(36, "00093073301", "6918", "33200030100305", "Lopressor", "metoprolol tartrate", "Beta Blocker", "TAB", "Tablet", "50", "mg", "oral", 100.0, "EA", "NON_CS", "C", [_dose("oral", 25.0, 100.0, 450.0, hepatic=True)]),
    _drug(37, "00006095231", "52175", "36150040200330", "Cozaar", "losartan potassium", "Angiotensin II Receptor Blocker", "TAB", "Tablet", "50", "mg", "oral", 90.0, "EA", "NON_CS", "D", [_dose("oral", 25.0, 100.0, 100.0, hepatic=True)]),
    _drug(38, "00093018901", "2599", "36201010100305", "Catapres", "clonidine HCl", "Alpha-2 Agonist Antihypertensive", "TAB", "Tablet", "0.1", "mg", "oral", 100.0, "EA", "NON_CS", "C", [_dose("oral", 0.1, 0.3, 2.4, renal=True)], lasa=["clonazepam"]),

    # Statins.
    _drug(39, "00071015640", "83367", "39400010100330", "Lipitor", "atorvastatin calcium", "HMG-CoA Reductase Inhibitor", "TAB", "Tablet", "40", "mg", "oral", 90.0, "EA", "NON_CS", "X", [_dose("oral", 10.0, 80.0, 80.0, hepatic=True)], [CYP3A4_MAJOR]),
    _drug(40, "00006077131", "301542", "39400060100320", "Crestor", "rosuvastatin calcium", "HMG-CoA Reductase Inhibitor", "TAB", "Tablet", "20", "mg", "oral", 90.0, "EA", "NON_CS", "X", [_dose("oral", 5.0, 40.0, 40.0, renal=True, hepatic=True)]),
    _drug(41, "00006075331", "36567", "39400075000330", "Zocor", "simvastatin", "HMG-CoA Reductase Inhibitor", "TAB", "Tablet", "20", "mg", "oral", 90.0, "EA", "NON_CS", "X", [_dose("oral", 5.0, 40.0, 40.0, hepatic=True)], [CYP3A4_MAJOR]),
    _drug(42, "00006055131", "42463", "39400065100330", "Pravachol", "pravastatin sodium", "HMG-CoA Reductase Inhibitor", "TAB", "Tablet", "40", "mg", "oral", 90.0, "EA", "NON_CS", "X", [_dose("oral", 10.0, 80.0, 80.0, renal=True, hepatic=True)]),

    # Diabetes and high-alert non-controlled drugs.
    _drug(43, "00087600101", "6809", "27250050000320", "Glucophage", "metformin HCl", "Biguanide Antihyperglycemic", "TAB", "Tablet", "500", "mg", "oral", 100.0, "EA", "NON_CS", "B", [_dose("oral", 500.0, 1000.0, 2550.0, renal=True)]),
    _drug(44, "00056017275", "11289", "83200030200315", "Coumadin", "warfarin sodium", "Vitamin K Antagonist Anticoagulant", "TAB", "Tablet", "5", "mg", "oral", 100.0, "EA", "NON_CS", "X", [_dose("oral", 1.0, 10.0, 15.0, hepatic=True)], [BLEED_MAJOR], high_alert=True, lasa=["Jantoven"]),
    _drug(45, "05971015290", "1545658", "27700050000310", "Jardiance", "empagliflozin", "SGLT2 Inhibitor", "TAB", "Tablet", "10", "mg", "oral", 90.0, "EA", "NON_CS", "C", [_dose("oral", 10.0, 25.0, 25.0, renal=True)]),
    _drug(46, "00088222033", "274783", "27104003002020", "Lantus", "insulin glargine", "Long-acting Insulin", "INJ", "Injection solution", "100", "units/mL", "subcutaneous", 10.0, "ML", "NON_CS", "B", [_dose("subcutaneous", None, None, None, renal=True, hepatic=True)], high_alert=True),

    # Antidepressants, psych, and related LASA/renal edge cases.
    _drug(47, "00049494030", "36437", "58160070100310", "Zoloft", "sertraline HCl", "SSRI Antidepressant", "TAB", "Tablet", "50", "mg", "oral", 100.0, "EA", "NON_CS", "C", [_dose("oral", 25.0, 200.0, 200.0, hepatic=True)], [MAOI_CONTRAINDICATED, BLEED_MAJOR]),
    _drug(48, "00007751002", "321988", "58160034100320", "Lexapro", "escitalopram oxalate", "SSRI Antidepressant", "TAB", "Tablet", "10", "mg", "oral", 100.0, "EA", "NON_CS", "C", [_dose("oral", 5.0, 20.0, 20.0, hepatic=True)], [MAOI_CONTRAINDICATED]),
    _drug(49, "00054455025", "6851", "21300050100310", "Trexall", "methotrexate", "Antimetabolite Immunosuppressant", "TAB", "Tablet", "2.5", "mg", "oral", 100.0, "EA", "NON_CS", "X", [_dose("oral", 2.5, 25.0, 25.0, renal=True, hepatic=True)], [_interaction("10831", "trimethoprim/sulfamethoxazole", "MAJOR", "Additive antifolate activity", "Severe myelosuppression and mucositis", "Avoid combination when possible; monitor CBC if unavoidable", "EXCELLENT")], high_alert=True),
    _drug(50, "00093085601", "5553", "57200040100310", "Clozaril", "clozapine", "Atypical Antipsychotic", "TAB", "Tablet", "100", "mg", "oral", 100.0, "EA", "NON_CS", "B", [_dose("oral", 12.5, 300.0, 900.0, hepatic=True)], [_interaction("857002", "carbamazepine", "CONTRAINDICATED", "Additive bone marrow suppression", "Agranulocytosis and severe neutropenia", "Avoid combination", "EXCELLENT")], rems="Clozapine REMS", high_alert=True),
    _drug(51, "00069323066", "5489", "57200040100310", "Atarax", "hydroxyzine HCl", "Antihistamine Anxiolytic", "TAB", "Tablet", "25", "mg", "oral", 100.0, "EA", "NON_CS", "C", [_dose("oral", 25.0, 100.0, 400.0, renal=True, hepatic=True)], [QT_MODERATE], lasa=["hydralazine"]),

    # REMS and other required edge-case records.
    _drug(52, "00004021069", "5640", "90050013000140", "Accutane", "isotretinoin", "Retinoid", "CAP", "Capsule", "40", "mg", "oral", 30.0, "EA", "NON_CS", "X", [_dose("oral", 20.0, 80.0, 120.0, hepatic=True)], rems="iPLEDGE"),
    _drug(53, "59572041028", "429503", "99394050000140", "Revlimid", "lenalidomide", "Immunomodulatory Agent", "CAP", "Capsule", "10", "mg", "oral", 28.0, "EA", "NON_CS", "X", [_dose("oral", 2.5, 25.0, 25.0, renal=True)], rems="BCMA REMS"),
    _drug(54, "59572020510", "38682", "99392070000130", "Thalomid", "thalidomide", "Immunomodulatory Agent", "CAP", "Capsule", "50", "mg", "oral", 28.0, "EA", "NON_CS", "X", [_dose("oral", 50.0, 200.0, 400.0, renal=False, hepatic=True)], rems="BCMA REMS"),
    _drug(55, "00093735556", "35208", "56851030000320", "Proscar", "finasteride", "5-alpha Reductase Inhibitor", "TAB", "Tablet", "5", "mg", "oral", 90.0, "EA", "NON_CS", "X", [_dose("oral", 1.0, 5.0, 5.0, hepatic=True)], lasa=["fexofenadine"]),
]


assert len(DRUGS) == 55
assert all(len(d["ndc"]) == 11 and d["ndc"].isdigit() for d in DRUGS)
assert all(d["labeler_code"] == d["ndc"][:5] for d in DRUGS)
