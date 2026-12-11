#!/usr/bin/env python3
"""Build and validate data/processed/comorbidities.json for Commercial Crew Modeling.

Defines the 18-item structured commercial spaceflight participant comorbidity &
demographic checklist mapped explicitly to both IMM-100 and IMPACT-119 condition IDs
with published epidemiological / NASA CliFF citations and uncertainty bounds.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"
OUT_PATH = PROCESSED_DIR / "comorbidities.json"


def _eff(
    imm100: str | None,
    impact119: str | None,
    adjustment_type: str,
    value: Any,
    uncertainty_range: list[float] | None,
    citation: str,
    evidence_tier: str,
    notes: str = "",
) -> dict[str, Any]:
    return {
        "condition_id_imm100": imm100,
        "condition_id_impact119": impact119,
        "adjustment_type": adjustment_type,
        "value": value,
        "uncertainty_range": uncertainty_range,
        "citation": citation,
        "evidence_tier": evidence_tier,
        "notes": notes,
    }


COMORBIDITIES: list[dict[str, Any]] = [
    {
        "id": "age_50_59",
        "name": "Age 50–59 Years (vs. NASA ~44 yr Baseline)",
        "category": "Demographic/Age",
        "description": "Applies age-stratified cardiovascular, urologic, GI, and ophthalmic risk elevation relative to NASA's ~44-year astronaut cohort (Hamilton 2005; Framingham/ARIC).",
        "clinical_screening_note": "NASA active astronaut mean age ~44.5 +/- 5.6 yr; typical commercial Orbital/Suborbital tourists range 45–65.",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("angina_myocardial_infarction", "acute_coronary_syndrome", "relative_risk_multiplier", 2.1, [1.6, 2.8], "Framingham / ACC-AHA Pooled Cohort Equations (age 55 vs 44)", "Tier 2 - Epidemiological Cohort"),
            _eff("atrial_fibrillation_atrial_flutter", "atrial_fibrillation_atrial_flutter", "relative_risk_multiplier", 2.3, [1.7, 3.1], "Schnabel et al. 2009, Framingham AFib age hazard", "Tier 2 - Epidemiological Cohort"),
            _eff("stroke_cerebrovascular_accident", "cerebrovascular_accident", "relative_risk_multiplier", 2.0, [1.5, 2.7], "Wolf et al. 1991 / AHA Heart & Stroke Statistics", "Tier 2 - Epidemiological Cohort"),
            _eff("acute_diverticulitis", "diverticulitis_acute", "relative_risk_multiplier", 1.8, [1.3, 2.4], "Wheat & Strate 2016, Clin Gastroenterol Hepatol", "Tier 2 - Epidemiological Cohort"),
            _eff("nephrolithiasis", "nephrolithiasis", "relative_risk_multiplier", 1.35, [1.1, 1.6], "Scales et al. 2012, NHANES kidney stone prevalence by decade", "Tier 2 - Epidemiological Cohort"),
            _eff("acute_angle_closure_glaucoma", "glaucoma_acute_angle_closure", "relative_risk_multiplier", 2.2, [1.5, 3.2], "Day et al. 2012, AACG incidence rises exponentially >50y", "Tier 2 - Epidemiological Cohort"),
            _eff("urinary_retention_space_adaptation", "space_adaptation_urinary_retention", "relative_risk_multiplier", 1.6, [1.2, 2.1], "Jacobsen et al. 1997, Olmsted County AUR age curve", "Tier 2 - Epidemiological Cohort"),
        ],
    },
    {
        "id": "age_60_69",
        "name": "Age 60–69 Years (Mature Commercial Passenger)",
        "category": "Demographic/Age",
        "description": "Models older commercial spaceflight participants (age 60–69) with substantially higher baseline cardiovascular, cerebrovascular, AFib, biliary, diverticular, and fracture incidence.",
        "clinical_screening_note": "If selected alongside age_50_59 in a UI, age bracket should act cleanly or stack cautiously; reflects ~15–25 yr shift above NASA mean.",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("angina_myocardial_infarction", "acute_coronary_syndrome", "relative_risk_multiplier", 4.2, [3.0, 5.8], "ACC/AHA ASCVD 10-yr risk scaling age 65 vs 44", "Tier 2 - Epidemiological Cohort"),
            _eff("cardiogenic_shock_secondary_to_myocardial_infarction", "shock_cardiogenic", "relative_risk_multiplier", 4.2, [3.0, 5.8], "Proportional to AMI risk increase age 65 vs 44", "Tier 2 - Epidemiological Cohort"),
            _eff("atrial_fibrillation_atrial_flutter", "atrial_fibrillation_atrial_flutter", "relative_risk_multiplier", 5.0, [3.5, 7.0], "FHS / Rotterdam Study AFib incidence 60-69 vs 40-49", "Tier 2 - Epidemiological Cohort"),
            _eff("stroke_cerebrovascular_accident", "cerebrovascular_accident", "relative_risk_multiplier", 4.1, [2.9, 5.6], "AHA Stroke incidence doubling each decade >55", "Tier 2 - Epidemiological Cohort"),
            _eff("acute_diverticulitis", "diverticulitis_acute", "relative_risk_multiplier", 3.1, [2.2, 4.3], "Bharucha et al. 2015, Rochester Epidemiology Project", "Tier 2 - Epidemiological Cohort"),
            _eff("acute_cholecystitis_biliary_colic", "cholelithiasis_biliary_colic_acute", "relative_risk_multiplier", 1.8, [1.3, 2.4], "Everhart et al. 1999, NHANES gallbladder disease by age", "Tier 2 - Epidemiological Cohort"),
            _eff("hip_proximal_femur_fracture", "fracture_femur", "relative_risk_multiplier", 3.0, [2.0, 4.5], "Burge et al. 2007, JBMR US fracture incidence by age", "Tier 2 - Epidemiological Cohort"),
            _eff("wrist_fracture", "fracture_wrist", "relative_risk_multiplier", 1.9, [1.4, 2.6], "Owen et al. 1982 / Burge et al. 2007 distal radius rate", "Tier 2 - Epidemiological Cohort"),
            _eff("acute_prostatitis", "prostatitis_acute", "relative_risk_multiplier", 1.8, [1.3, 2.5], "Clemens et al. 2005 (IMM CliFF source cohort age gradient)", "Tier 2 - Epidemiological Cohort"),
        ],
    },
    {
        "id": "elevated_cac_1_99",
        "name": "Elevated Coronary Artery Calcium (CAC 1–99)",
        "category": "Cardiovascular",
        "description": "Mild-to-moderate coronary plaque burden; maps directly to NASA IMM's native CAC>0 stratum on Sudden Cardiac Arrest (6.67x vs CAC=0) plus modest ACS risk elevation.",
        "clinical_screening_note": "NASA MED Vol A flags CAC > 0 for Cardiology special consideration; commercial flyers frequently waive with CAC 1–99 and negative stress test.",
        "nasa_attribute_flag": "cac",
        "effects": [
            _eff("sudden_cardiac_arrest", "sudden_cardiac_arrest", "nasa_stratum", {"cac": True}, None, "NASA IMM SCA CliFF (Gillis DB 2012; 1.0E-4 vs 1.5E-5 / PY)", "Tier 1 - NASA IMM Native Stratum"),
            _eff("angina_myocardial_infarction", "acute_coronary_syndrome", "relative_risk_multiplier", 2.2, [1.6, 3.1], "Detrano et al. 2008, MESA study NEJM (CAC 1-100 HR ~2.2-3.6 for CHD)", "Tier 2 - Prospective Cohort (MESA)"),
        ],
    },
    {
        "id": "elevated_cac_100_plus",
        "name": "Moderate-High Coronary Artery Calcium (CAC >= 100)",
        "category": "Cardiovascular",
        "description": "Significant coronary atherosclerosis typically disqualifying for career NASA astronauts but observed in screened commercial applicants; markedly elevates ACS, SCA, and AFib risks.",
        "clinical_screening_note": "MESA shows HR ~7.7 for major coronary events at CAC 101–300 and HR ~9.7 at CAC > 300 vs CAC=0.",
        "nasa_attribute_flag": "cac",
        "effects": [
            _eff("sudden_cardiac_arrest", "sudden_cardiac_arrest", "override_rate_per_py", 0.00075, [0.0004, 0.0012], "LaMonte et al. 2005 / Gillis 2012 (50% of ~1.5E-3 CHD rate for CAC>=100)", "Tier 2 - Prospective Cohort"),
            _eff("angina_myocardial_infarction", "acute_coronary_syndrome", "relative_risk_multiplier", 5.5, [3.8, 7.8], "Detrano et al. 2008 MESA NEJM (CAC>=100 vs asymptomatic NASA baseline)", "Tier 2 - Prospective Cohort (MESA)"),
            _eff("cardiogenic_shock_secondary_to_myocardial_infarction", "shock_cardiogenic", "relative_risk_multiplier", 5.5, [3.8, 7.8], "Proportional to AMI incidence increase under CAC>=100", "Tier 2 - Prospective Cohort"),
            _eff("atrial_fibrillation_atrial_flutter", "atrial_fibrillation_atrial_flutter", "relative_risk_multiplier", 2.0, [1.4, 2.8], "O'Neal et al. 2014 MESA (CAC >= 100 AFib HR 1.8-2.1)", "Tier 2 - Prospective Cohort (MESA)"),
        ],
    },
    {
        "id": "hypertension_controlled",
        "name": "Controlled Essential Hypertension",
        "category": "Cardiovascular",
        "description": "Medically managed hypertension (~130–140/80–90 mmHg); microgravity fluid shifts and medication gaps elevate HTN exacerbation, epistaxis, AFib, stroke, and ACS risk.",
        "clinical_screening_note": "Note IMM-100 models hypertension exacerbation directly; IMPACT-119 tracks secondary cardiovascular & cerebrovascular sequelae.",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("hypertension", None, "relative_risk_multiplier", 4.0, [2.5, 6.0], "Lawes et al. 2008 / ISS cardiovascular deconditioning & fluid-shift BP lability", "Tier 2 - Clinical Meta-analysis"),
            _eff("stroke_cerebrovascular_accident", "cerebrovascular_accident", "relative_risk_multiplier", 2.2, [1.7, 2.9], "Lewington et al. 2002 Lancet (+20 mmHg SBP -> ~2x stroke mortality/events)", "Tier 2 - Clinical Meta-analysis"),
            _eff("angina_myocardial_infarction", "acute_coronary_syndrome", "relative_risk_multiplier", 1.7, [1.4, 2.1], "Lewington et al. 2002 Lancet; INTERHEART HTN OR ~1.9", "Tier 2 - Clinical Meta-analysis"),
            _eff("atrial_fibrillation_atrial_flutter", "atrial_fibrillation_atrial_flutter", "relative_risk_multiplier", 1.7, [1.4, 2.1], "Allan et al. / Framingham AFib risk score (treated HTN)", "Tier 2 - Epidemiological Cohort"),
            _eff("nose_bleed_space_adaptation", "epistaxis", "relative_risk_multiplier", 1.6, [1.2, 2.2], "Abrich et al. 2014 epistaxis & systemic hypertension association", "Tier 3 - Clinical Case-Control"),
        ],
    },
    {
        "id": "history_nephrolithiasis",
        "name": "Prior History of Nephrolithiasis (Kidney Stones)",
        "category": "Renal/Urologic",
        "description": "Previous renal calculus strongly predicts in-flight recurrence, compounded by microgravity hypercalciuria, bone resorption, and lower urine volumes (~10% EVAC driver on ISS!).",
        "clinical_screening_note": "5-year terrestrial recurrence ~35-50% (~0.08/PY vs ~0.004/PY NASA baseline -> ~10x RR conservatively capped for short pre-flight clearance).",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("nephrolithiasis", "nephrolithiasis", "relative_risk_multiplier", 8.0, [5.0, 12.0], "Pietrow et al. 2003 / Rule et al. 2014 ROKS recurrence ~6-10%/yr vs ~0.004/PY spaceflight mean; Sibonga/Whitson microgravity stone risk", "Tier 2 - Spaceflight/Clinical Evidence"),
            _eff("urinary_tract_infection", "urinary_tract_infection", "relative_risk_multiplier", 1.5, [1.2, 2.0], "Stasis & stone-associated bacteriuria secondary risk", "Tier 3 - Clinical Association"),
        ],
    },
    {
        "id": "asymptomatic_gallstones",
        "name": "Known Asymptomatic Cholelithiasis (Gallstones)",
        "category": "Gastrointestinal",
        "description": "Ultrasonographic gallstones carry ~1–4% annual progression to biliary colic or acute cholecystitis (~10–25x vs screened stone-free astronaut baseline) plus biliary pancreatitis risk.",
        "clinical_screening_note": "Ultrasonography is routine in commercial high-tier flight physicals; prophylactic cholecystectomy is debated terrestrially.",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("acute_cholecystitis_biliary_colic", "cholelithiasis_biliary_colic_acute", "override_rate_per_py", 0.015, [0.008, 0.030], "Gracie & Ransohoff 1982 / Shabanzadeh 2016: ~1-2%/yr symptomatic biliary transition in asymptomatic cholelithiasis", "Tier 2 - Natural History Cohort"),
            _eff("acute_pancreatitis", "pancreatitis_acute", "relative_risk_multiplier", 3.5, [2.0, 5.5], "Yadav & Lowenfels 2013 Gastroenterology (biliary pancreatitis RR with gallstones)", "Tier 2 - Epidemiological Cohort"),
        ],
    },
    {
        "id": "prior_abdominal_surgery",
        "name": "Prior Abdominal Surgery (Adhesions Risk)",
        "category": "Gastrointestinal",
        "description": "Maps natively to NASA IMM's Small Bowel Obstruction gate (0.0048 events/PY vs 0.0 for unoperated crew per SCAR study post-op yrs 2-10).",
        "clinical_screening_note": "History of laparotomy, appendectomy, or pelvic surgery triggers NASA IMM SBO module.",
        "nasa_attribute_flag": "prior_abdominal_surgery",
        "effects": [
            _eff("small_bowel_obstruction", "small_bowel_obstruction", "nasa_stratum", {"prior_abdominal_surgery": True}, None, "NASA IMM SBO CliFF (Parker et al. 2001 SCAR Study; 0.0048/PY)", "Tier 1 - NASA IMM Native Stratum"),
            _eff("abdominal_wall_hernia", "abdominal_wall_hernia", "relative_risk_multiplier", 1.8, [1.3, 2.5], "Incisional/ventral hernia risk following prior laparotomy", "Tier 2 - Surgical Cohort"),
        ],
    },
    {
        "id": "gerd_pud_history",
        "name": "GERD / Peptic Ulcer Disease History",
        "category": "Gastrointestinal",
        "description": "Pre-existing reflux esophagitis or PUD history aggravated by loss of gravity-assisted esophageal clearance and microgravity fluid/motility changes.",
        "clinical_screening_note": "Strongly increases on-orbit PPI/antacid consumption (Prilosec/Pepto-Bismol/famotidine).",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("indigestion", "gastritis_reflux_esophagitis", "relative_risk_multiplier", 3.5, [2.5, 5.0], "El-Serag et al. 2014 Gut (symptomatic GERD flare & microgravity reflux impairment)", "Tier 2 - Clinical Literature"),
        ],
    },
    {
        "id": "asthma_reactive_airway",
        "name": "Mild Controlled Asthma / Reactive Airway",
        "category": "Respiratory",
        "description": "Sensitizes crewmembers to cabin particulates, mild mucosal edema, viral URI bronchospasm, and toxic/smoke inhalation exacerbations.",
        "clinical_screening_note": "Moderate/severe persistent asthma is generally disqualifying; mild intermittent asthma may fly on commercial suborbital/LEO.",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("respiratory_infection", "respiratory_tract_infection_lower", "relative_risk_multiplier", 1.8, [1.3, 2.5], "Busse et al. / viral URI exacerbation & lower tract symptom susceptibility", "Tier 2 - Clinical Cohort"),
            _eff("allergic_reaction_mild_to_moderate", "allergic_reaction_mild_to_moderate", "relative_risk_multiplier", 2.0, [1.5, 2.8], "Atopic triad hyperreactivity in closed cabin environment", "Tier 2 - Clinical Literature"),
            _eff("smoke_inhalation", "toxic_inhalation_exposure_combustion_products", "relative_risk_multiplier", 1.5, [1.1, 2.0], "Increased symptomatic bronchospasm susceptibility during combustion event", "Tier 3 - Mechanistic/Expert"),
        ],
    },
    {
        "id": "migraine_history",
        "name": "History of Migraine / Chronic Headaches",
        "category": "Neurologic/Behavioral",
        "description": "Elevated predisposition to microgravity cephalic fluid-shift headaches, CO2 sensitivity headaches, and prolonged inflight headaches.",
        "clinical_screening_note": "Vein et al. 2009 showed even non-migraineurs experience space headaches; migraineurs have markedly higher recurrence.",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("headache_late", "headache", "relative_risk_multiplier", 2.8, [2.0, 4.0], "Vein et al. 2009 Cephalalgia / Stovner et al. chronic headache recurrence", "Tier 2 - Spaceflight/Neurology"),
            _eff("headache_space_adaptation", "space_adaptation_headache", "relative_risk_multiplier", 1.6, [1.2, 2.1], "Cephalic fluid-shift trigeminal sensitization", "Tier 2 - Spaceflight Cohort"),
            _eff("headache_co2_induced", "headache_co2_induced", "relative_risk_multiplier", 1.8, [1.3, 2.4], "Law et al. 2014 Aviat Space Environ Med (ISS CO2 headache susceptibility)", "Tier 2 - NASA Cohort"),
        ],
    },
    {
        "id": "anxiety_mood_history",
        "name": "History of Anxiety / Mood Disorder (Stable on Therapy)",
        "category": "Neurologic/Behavioral",
        "description": "Commercial passengers without multi-year astronaut psychological resilience screening show higher rates of confinement anxiety, sleep disturbance, and mood relapse.",
        "clinical_screening_note": "Impacts sedative/anxiolytic/antidepressant demand & behavioral support utilization.",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("anxiety", "bhp_anxiety", "relative_risk_multiplier", 4.0, [2.5, 6.5], "Kessler et al. NCS-R generalized/panic recurrence under acute stressor/confinement", "Tier 2 - Psychiatric Epidemiology"),
            _eff("depression", "bhp_depression", "relative_risk_multiplier", 3.5, [2.0, 5.5], "Kessler et al. / 12-mo MDD recurrence vs heavily screened NASA cohort", "Tier 2 - Psychiatric Epidemiology"),
            _eff("sleep_disorder", "bhp_sleep_disturbance", "relative_risk_multiplier", 1.5, [1.2, 1.9], "Barger et al. 2014 Lancet Neurol (sleep deficiency & comorbid anxiety/mood)", "Tier 2 - Clinical/Spaceflight"),
            _eff("behavioral_emergency", "bhp_psychosis_secondary_to_depression", "relative_risk_multiplier", 2.5, [1.4, 4.0], "Elevated decompensation risk in isolated confined extreme environment", "Tier 3 - Analog Expert"),
        ],
    },
    {
        "id": "afib_history",
        "name": "History of Paroxysmal Atrial Fibrillation",
        "category": "Cardiovascular",
        "description": "Prior paroxysmal AFib dramatically elevates recurrent arrhythmia under autonomic/atrial stretch shifts in microgravity, plus secondary cardioembolic stroke risk.",
        "clinical_screening_note": "Typically requires rhythm control / ablation stability & anticoagulation management review before flight.",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("atrial_fibrillation_atrial_flutter", "atrial_fibrillation_atrial_flutter", "override_rate_per_py", 0.15, [0.08, 0.25], "Kerr et al. 2005 / CARAF study: ~15-20%/yr symptomatic paroxysmal AFib recurrence", "Tier 2 - Clinical Cardiology Cohort"),
            _eff("stroke_cerebrovascular_accident", "cerebrovascular_accident", "relative_risk_multiplier", 3.2, [2.2, 4.8], "Wolf et al. 1991 Framingham / CHA2DS2-VASc stroke RR with AFib", "Tier 2 - Clinical Cardiology Cohort"),
        ],
    },
    {
        "id": "bph_prostatitis_history",
        "name": "Benign Prostatic Hyperplasia (BPH) / Prostatitis History (Male)",
        "category": "Renal/Urologic",
        "description": "Urethral resistance elevates Space Adaptation urinary retention risk (where microgravity decreases bladder wall stretch cueing) plus acute prostatitis and UTI.",
        "clinical_screening_note": "Male passenger risk factor; note NASA's acute urinary retention & S-417 Orion kit already depend heavily on urinary catheters/tamsulosin.",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("urinary_retention_space_adaptation", "space_adaptation_urinary_retention", "relative_risk_multiplier", 3.8, [2.5, 5.5], "Jacobsen et al. 1997 (AUASI > 7 / prostate enlargement AUR RR ~3-4x) + spaceflight bladder atony", "Tier 2 - Urologic Cohort"),
            _eff("acute_prostatitis", "prostatitis_acute", "relative_risk_multiplier", 4.0, [2.5, 6.0], "Clemens et al. 2005 / chronic prostatitis relapse rates", "Tier 2 - Urologic Cohort"),
            _eff("urinary_tract_infection", "urinary_tract_infection", "relative_risk_multiplier", 2.0, [1.4, 2.8], "Incomplete bladder emptying post-void residual UTI risk", "Tier 2 - Urologic Cohort"),
        ],
    },
    {
        "id": "dental_crowns_restorations",
        "name": "Dental Crowns & Extensive Restorations",
        "category": "Dental/Ophthalmic",
        "description": "Maps natively to NASA IMM's Crowns=True stratum on Dental Crown Loss (0.00518/PY vs 0) and elevates filling debonding, secondary caries, and abscess risk.",
        "clinical_screening_note": "NASA active crew undergo rigorous preflight dental clearance; paying tourists often carry older multi-surface restorations.",
        "nasa_attribute_flag": "crowns",
        "effects": [
            _eff("dental_crown_loss", "dental_crown_loss", "nasa_stratum", {"crowns": True}, None, "NASA IMM Dental Crown Loss CliFF (Richardson 2005; 0.00518/PY)", "Tier 1 - NASA IMM Native Stratum"),
            _eff("dental_filling_loss", "dental_filling_loss", "relative_risk_multiplier", 3.0, [2.0, 5.0], "Extensive existing restorations elevate filling loss rate toward military analog (IMPACT-119 0.0718/PY)", "Tier 2 - Military Analog"),
            _eff("dental_abscess", "dental_abscess", "relative_risk_multiplier", 1.8, [1.3, 2.5], "Deep restored teeth elevate periapical abscess risk vs pristine dentition", "Tier 3 - Clinical Dental Literature"),
            _eff("dental_exposed_pulp", "dental_fracture_exposed_pulp", "relative_risk_multiplier", 1.6, [1.2, 2.2], "Cuspal fracture risk on endodontically restored teeth", "Tier 3 - Clinical Dental Literature"),
        ],
    },
    {
        "id": "contact_lens_wearer",
        "name": "In-Flight Soft Contact Lens Wearer",
        "category": "Dental/Ophthalmic",
        "description": "Maps natively to NASA IMM's Contacts=True stratum on Eye Corneal Ulcer (~6x higher rate than non-wearers in Processed In-flight model) and eye infections.",
        "clinical_screening_note": "Microgravity debris + extended-wear hygiene challenges increase keratitis & conjunctivitis.",
        "nasa_attribute_flag": "contacts",
        "effects": [
            _eff("eye_corneal_ulcer", "eye_irritation_corneal_abrasion_ulceration", "nasa_stratum", {"contacts": True}, None, "NASA IMM Eye Corneal Ulcer CliFF (Processed In-flight: Gamma a=1.22, b=29.49 vs 9.18, 6243.87)", "Tier 1 - NASA IMM Native Stratum"),
            _eff("eye_infection", "eyelid_and_anterior_eye_infection", "relative_risk_multiplier", 1.8, [1.3, 2.5], "Stapleton et al. 2008 Ophthalmology contact lens microbial keratitis/conjunctivitis risk", "Tier 2 - Ophthalmic Cohort"),
        ],
    },
    {
        "id": "obesity_vte_risk",
        "name": "Obesity (BMI >= 30) / Elevated VTE Risk",
        "category": "Cardiovascular",
        "description": "Models less-athletic commercial passengers with BMI >= 30: increases hypertension, GERD, gallstones, musculoskeletal sprains, and venous thromboembolism (VTE in IMPACT-119).",
        "clinical_screening_note": "VTE is explicitly modeled in 2023 IMPACT-119 following ISS internal jugular vein thrombosis discoveries (Auñón-Chancellor et al.).",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("hypertension", None, "relative_risk_multiplier", 2.2, [1.6, 3.0], "Framingham BMI>=30 hypertension RR ~2-2.5", "Tier 2 - Epidemiological Cohort"),
            _eff("indigestion", "gastritis_reflux_esophagitis", "relative_risk_multiplier", 1.9, [1.4, 2.5], "Hampel et al. 2005 Ann Intern Med (obesity GERD OR ~1.9)", "Tier 2 - Meta-analysis"),
            _eff("acute_cholecystitis_biliary_colic", "cholelithiasis_biliary_colic_acute", "relative_risk_multiplier", 2.0, [1.5, 2.7], "Stampfer et al. / Nurses Health Study BMI>=30 gallstone RR", "Tier 2 - Prospective Cohort"),
            _eff("ankle_sprain_strain", "sprain_strain_lower_extremity", "relative_risk_multiplier", 1.4, [1.1, 1.8], "Increased mechanical load during spacecraft launch/landing/1g adaptation", "Tier 3 - Clinical Literature"),
            _eff(None, "venous_thromboembolism", "relative_risk_multiplier", 2.4, [1.6, 3.5], "Stein et al. 2005 Am J Med (BMI>=30 VTE RR ~2.3-2.5)", "Tier 2 - Epidemiological Cohort"),
        ],
    },
    {
        "id": "osteopenia_low_bmd",
        "name": "Osteopenia / Low Bone Mineral Density",
        "category": "Musculoskeletal",
        "description": "Lower baseline trabecular/cortical BMD compounds spaceflight bone demineralization (~1–1.5%/mo), elevating fracture incidence during hardware impacts and partial-g EVA.",
        "clinical_screening_note": "NASA MED Vol A requires DEXA T-score >= -1.0 (or age-matched Z >= -1.0); commercial flyers aged 55+ often present T-scores between -1.0 and -2.5.",
        "nasa_attribute_flag": None,
        "effects": [
            _eff("hip_proximal_femur_fracture", "fracture_femur", "relative_risk_multiplier", 2.4, [1.7, 3.4], "Marshall et al. 1996 BMJ (~2.4x hip fracture per 1 SD lower hip BMD)", "Tier 2 - Meta-analysis"),
            _eff("lumbar_spine_fracture", "fracture_thoracic_lumbar_spine", "relative_risk_multiplier", 2.2, [1.6, 3.1], "Marshall et al. 1996 BMJ (~2.3x vertebral fracture per 1 SD lower spine BMD)", "Tier 2 - Meta-analysis"),
            _eff("wrist_fracture", "fracture_wrist", "relative_risk_multiplier", 1.8, [1.3, 2.4], "Stone et al. 2003 JBMR forearm fracture hazard with low BMD", "Tier 2 - Prospective Cohort"),
            _eff("lower_extremity_le_stress_fracture", "fracture_distal_leg", "relative_risk_multiplier", 2.0, [1.4, 2.8], "Myburgh et al. 1990 Ann Intern Med low BMD stress fracture risk", "Tier 2 - Clinical Study"),
        ],
    },
]


def main() -> None:
    imm100 = json.loads((PROCESSED_DIR / "conditions_imm100.json").read_text())
    impact119 = json.loads((PROCESSED_DIR / "conditions_impact119.json").read_text())
    valid_100 = {c["condition_id"] for c in imm100["conditions"]}
    valid_119 = {c["condition_id"] for c in impact119["conditions"]}

    assert len(COMORBIDITIES) == 18, f"Expected 18 comorbidities, got {len(COMORBIDITIES)}"

    seen_ids = set()
    total_effects = 0
    for item in COMORBIDITIES:
        assert item["id"] not in seen_ids
        seen_ids.add(item["id"])
        for eff in item["effects"]:
            c100 = eff["condition_id_imm100"]
            c119 = eff["condition_id_impact119"]
            if c100 is not None and c100 not in valid_100:
                raise ValueError(f"Invalid imm100 ID {c100!r} in comorbidity {item['id']}")
            if c119 is not None and c119 not in valid_119:
                raise ValueError(f"Invalid impact119 ID {c119!r} in comorbidity {item['id']}")
            total_effects += 1

    bundle = {
        "metadata": {
            "version": "1.0",
            "count": len(COMORBIDITIES),
            "total_condition_links": total_effects,
            "categories": sorted({c["category"] for c in COMORBIDITIES}),
            "description": "Structured Commercial Spaceflight Participant Comorbidity & Demographic Checklist for Open-IMM.",
        },
        "comorbidities": COMORBIDITIES,
    }
    OUT_PATH.write_text(json.dumps(bundle, indent=2))
    print(f"Wrote {OUT_PATH}: {len(COMORBIDITIES)} comorbidities, {total_effects} validated condition links")


if __name__ == "__main__":
    main()
