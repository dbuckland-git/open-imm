#!/usr/bin/env python3
"""Generate Diaz et al. (2024) 2023 ISS Formulary bundle and enrich resources_catalog.json
with categories, calibrated unit mass/volume specs, and 2023 shelf-life links.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from imm_engine.simulator import normalize_kit_dict

RESOURCES_PATH = ROOT / "data" / "processed" / "resources_catalog.json"
BENCHMARKS_PATH = ROOT / "data" / "processed" / "nasa_benchmarks.json"
OUT_FORMULARY_PATH = ROOT / "data" / "processed" / "formulary_2023_diaz.json"


# Complete August 2023 ISS Formulary (111 entries across 5 packs; 106 unique drugs analyzed for shelf-life)
# Source: Diaz et al. (2024), npj Microgravity 10:76, doi:10.1038/s41526-024-00414-3 (PMC11266549), Tables 1-5.
# Tuple format: (pack, drug_class, name, min_mo, max_mo, sources_summary, imm100_rid, status_vs_imm2020, is_dup, is_diluent, note)
FORMULARY_2023_RAW: list[tuple[str, str, str, int | None, int | None, str, str | None, str, bool, bool, str]] = [
    # Table 1: Convenience Medication Pack (23 entries)
    ("Convenience Pack", "Antibiotic", "Bacitracin 500 u/gm, 0.9 gm unit dose pack", None, None, "N/A", "bacitracin_500_units_gm_28_gm_tube", "form_updated", False, False, "2023 convenience pack uses 0.9g unit-dose packets (28g tube is in Topical Pack)"),
    ("Convenience Pack", "Antidiarrheal", "Loperamide (Imodium) 2 mg Tablet", 36, 60, "UK/EU 36-60, NZ 60, AU 36", "imodium_loperamide_hcl_2_mg_tablet", "matched", False, False, ""),
    ("Convenience Pack", "Antihistamine", "Fexofenadine (Allegra) 180 mg Tablet", 18, 36, "US 18-30, UK/EU 36, NZ 36, AU 36", None, "new_in_2023", False, False, "Replaces or supplements older non-sedating antihistamine"),
    ("Convenience Pack", "Antihistamine", "Loratadine (Claritin) 10 mg Tablet", 24, 36, "UK/EU 36, NZ 24-36, AU 24-36", None, "historical_restored", False, False, "Present in Orion S-406/S-417 tables; 0 qty in 2020 IMM baseline"),
    ("Convenience Pack", "Antihistamine", "Olopatadine (Pataday) 0.2%, 2.5 mL Bottle", 24, 36, "US 24, UK/EU 24-36*, NZ 24-36*, AU 24*", None, "new_in_2023", False, False, "Asterisk*: proxy strength in non-US registries"),
    ("Convenience Pack", "Decongestant", "Oxymetazoline (Afrin) 0.05%, 15 mL Bottle", 30, 36, "UK/EU 36, NZ 30, AU 30", "afrin_oxymetazoline_0_05_15ml_bottle", "matched", False, False, ""),
    ("Convenience Pack", "Decongestant", "Pseudoephedrine (Sudafed 12 hour) 120 mg Tablet", 36, 36, "UK/EU 36, NZ 36*, AU 36", "sudafed_12_hour_pseudoephedrine_120_mg", "matched", False, False, ""),
    ("Convenience Pack", "Cough Relief", "Dextromethorphan (Robitussin) 15 mg Capsule", 36, 36, "NZ 36", "dextromethorphan_robitussin_15mg_capsule", "matched", False, False, ""),
    ("Convenience Pack", "Lubricant", "Carboxymethylcellulose Sodium (Refresh Plus) 0.5%, 0.4 mL unit dose pack", 18, 18, "UK/EU 18", "refresh_artificial_tears_carboxymethylcellulose_0_5_0_4ml_bottle", "matched", False, False, "Shortest documented max shelf-life in formulary (18 months)"),
    ("Convenience Pack", "Lubricant", "Dextran, Glycerin and Hypromellose (GenTeal Tears) 0.1%/0.2%/0.3%, 15 mL Bottle", None, None, "N/A", None, "new_in_2023", False, False, ""),
    ("Convenience Pack", "Lubricant", "Mineral Oil & White Petrolatum (Refresh PM) 42.5%/57.3%, 3.5 gm Tube", None, None, "N/A", None, "new_in_2023", False, False, ""),
    ("Convenience Pack", "Lubricant", "Sodium Chloride (AYR Saline) 0.9%, 22 mL Bottle", None, None, "N/A", "saline_nose_spray_22ml_bottle", "matched", False, False, ""),
    ("Convenience Pack", "Pain Reliever", "Acetaminophen (Tylenol) 325 mg Tablet", 18, 60, "UK/EU 36*, NZ 24-60*, AU 18-48*", "tylenol_acetaminophen_325_mg", "matched", False, False, "Proxied to 500 mg tablet in non-US registries"),
    ("Convenience Pack", "Pain Reliever", "Aspirin 325 mg Tablet", 24, 60, "UK/EU 36*, NZ 60*, AU 24*", "aspirin_325mg_tab", "matched", False, False, ""),
    ("Convenience Pack", "Pain Reliever", "Ibuprofen (Motrin) 400 mg Tablet", 24, 36, "UK/EU 24-36, NZ 24-36, AU 24-36", "motrin_ibuprofen_400mg", "matched", False, False, ""),
    ("Convenience Pack", "Sleep", "Melatonin 3 mg Tablet", 18, 48, "UK/EU 18-48, NZ 36, AU 24", None, "new_in_2023", False, False, "Replaces/supplements sleep hygiene stack"),
    ("Convenience Pack", "Sleep", "Zaleplon (Sonata) 10 mg Capsule", 36, 36, "EU 36*", None, "new_in_2023", False, False, ""),
    ("Convenience Pack", "Sleep", "Zolpidem (Ambien) 5 mg Tablet", 24, 36, "UK/EU 36, AU 24", "zolpidem_ambien_5mg_tablet", "matched", False, False, ""),
    ("Convenience Pack", "Steroid", "Hydrocortisone 1%, 0.9 gm unit dose pack", 24, 60, "UK/EU 36-60, NZ 24-60, AU 24-36", None, "new_in_2023", False, False, ""),
    ("Convenience Pack", "Steroid", "Mometasone (Nasonex) 50 mcg, 17 gm Bottle", 24, 36, "UK/EU 24, NZ 36, AU 36", None, "new_in_2023", False, False, ""),
    ("Convenience Pack", "Stimulant", "Caffeine (Vivarin) 200 mg Tablet", 24, 48, "NZ 36-48*, AU 24-36*", None, "new_in_2023", False, False, ""),
    ("Convenience Pack", "Stimulant", "Modafinil (Provigil) 200 mg Tablet", 24, 60, "UK/EU 48, NZ 24-60*, AU 24-36*", None, "historical_restored", False, False, "Listed in Orion S-406/S-417 tables (0 qty in 2020 IMM baseline)"),
    ("Convenience Pack", "Stool Softener", "Bisacodyl (Dulcolax) 5 mg Tablet", 24, 36, "UK/EU 24-36, NZ 36, AU 24-36", "dulcolax_bisacodyl_tablet_5mg", "matched", False, False, ""),

    # Table 2: Emergency Medical Treatment Pack (4 entries)
    ("Emergency Pack", "ALS", "Epinephrine 0.1 mg/mL, 10 mL Syringe", 12, 24, "UK/EU 12-24, NZ 18, AU 12-18", "adrenaline_epinephrine_1_10000_10ml", "matched", False, False, "24m max expiry critical for lunar base reserves"),
    ("Emergency Pack", "Overdose", "Flumazenil (Romazicon) 0.1 mg/mL, 10 mL Vial", 24, 60, "UK/EU 36, NZ 24-60, AU 24-60", "flumazenil_romazicon_0_1mg_ml_10_ml", "matched", False, False, ""),
    ("Emergency Pack", "Overdose", "Naloxone (Narcan) 1 mg/mL, 2 mL Syringe", 24, 36, "US 36, UK/EU 36, NZ 24-36*, AU 24-36*", "naloxone_narcan_1mg_ml_2ml", "matched", False, False, ""),
    ("Emergency Pack", "Severe Allergic Reaction", "Epinephrine (EpiPen) 0.3 mg/0.3 mL Autoinjector", 15, 24, "UK/EU 15-24, NZ 24, AU 18-24", "epipen_1_1000", "matched", False, False, "24m max expiry; 15m minimum"),

    # Table 3: Oral Medication Pack (36 entries; 2 duplicates marked is_dup=True)
    ("Oral Pack", "Altitude Sickness", "Acetazolamide (Diamox) 250 mg Tablet", 24, 48, "UK/EU 48, NZ 24-36, AU 24", "diamox_acetazolamide_250_mg_tablets", "matched", False, False, ""),
    ("Oral Pack", "Antibiotic", "Amoxicillin (Amoxil) 500 mg Capsule", 24, 48, "UK/EU 24-48, NZ 24, AU 24-36", "amoxicillin_500_mg_capsule", "matched", False, False, ""),
    ("Oral Pack", "Antibiotic", "Azithromycin (Zithromax) 250 mg Tablet", 36, 60, "UK/EU 48-60, NZ 36, AU 36", "zithromax_azithromycin_250_mg", "matched", False, False, ""),
    ("Oral Pack", "Antibiotic", "Clindamycin (Cleocin) 300 mg Capsule", 36, 60, "UK/EU 36, NZ 60*, AU 36-48*", "cleocin_clindamycin_300mg", "matched", False, False, ""),
    ("Oral Pack", "Antibiotic", "Doxycycline (Vibramycin) 100 mg Capsule", 24, 60, "UK/EU 24-60, NZ 24, AU 24*", None, "new_in_2023", False, False, "2023 ISS antibiotic option"),
    ("Oral Pack", "Antibiotic", "Levofloxacin (Levaquin) 500 mg Tablet", 36, 36, "UK/EU 36", "levaquin_levofloxacin_500mg", "matched", False, False, ""),
    ("Oral Pack", "Antibiotic", "Metronidazole (Flagyl) 500 mg Tablet", 36, 36, "UK/EU 36, NZ 36*, AU 36*", "flagyl_metronidazole_500mg", "matched", False, False, ""),
    ("Oral Pack", "Antibiotic", "Sulfamethoxazole/Trimethoprim (Bactrim DS) 800/160 mg Tablet", 36, 60, "UK/EU 60, NZ 36*, AU 60", "bactrim_ds_sulfamethoxazole_trimethoprim_800_mg_160_mg_tablet", "matched", False, False, ""),
    ("Oral Pack", "Antifungal", "Fluconazole (Diflucan) 150 mg Tablet", 60, 60, "UK/EU 60, NZ 60, AU 60", "diflucan_fluconazole_150_mg", "matched", False, False, ""),
    ("Oral Pack", "Antihistamine", "Diphenhydramine (Benadryl) 25 mg Capsule", 24, 48, "UK/EU 24-48, NZ 36*, AU 36*", "benadryl_25_mg_capsule", "matched", False, False, ""),
    ("Oral Pack", "Antihistamine", "Fexofenadine (Allegra) 180 mg Tablet [Dup]", 18, 36, "See Convenience Pack", None, "new_in_2023", True, False, "Cross-pack duplicate of Convenience Pack Allegra"),
    ("Oral Pack", "Antiseizure", "Levetiracetam (Keppra) 500 mg Tablet", 17, 48, "UK/EU 24-48, NZ 17-36, AU 30-36", "levetiracetram_keppra_500mg", "matched", False, False, "Replaced Dilantin (phenytoin) from 2018 Orion kits"),
    ("Oral Pack", "Antiviral", "Valacyclovir (Valtrex) 1 g Tablet", 12, 36, "UK/EU 12-36*, NZ 36, AU 24", "valacyclovir_1_gm_tablet", "matched", False, False, ""),
    ("Oral Pack", "Behavioral Health", "Aripiprazole (Abilify) 5 mg Tablet", 24, 48, "UK/EU 24-48, NZ 24-36, AU 36", "abilify_aripiprazole_5_mg", "matched", False, False, ""),
    ("Oral Pack", "Behavioral Health", "Lorazepam (Ativan) 1 mg Tablet", 20, 24, "UK/EU 24, NZ 20, AU 20-24", "ativan_lorazepam_1_mg_tablet", "matched", False, False, "24m max expiry across US/EU/NZ/AU"),
    ("Oral Pack", "Behavioral Health", "Sertraline (Zoloft) 50 mg Tablet", 24, 60, "UK/EU 24-60, NZ 48-60, AU 36-60", "zoloft_sertraline_50_mg", "matched", False, False, ""),
    ("Oral Pack", "Behavioral Health", "Venlafaxine (Effexor XR) 75 mg Tablet", 24, 36, "UK/EU 24-36, NZ 36, AU 36", "effexor_xr_venlafaxine_xr_75_mg_capsules", "matched", False, False, ""),
    ("Oral Pack", "Cardiac", "Lisinopril (Zestril) 10 mg Tablet", 24, 60, "UK/EU 24-48, NZ 36, AU 24-60", None, "new_in_2023", False, False, "Added to ISS formulary alongside vascular contingency pack"),
    ("Oral Pack", "Cardiac", "Metoprolol XL (Toprol XL) 50 mg Tablet", 24, 36, "NZ 36, AU 24", None, "new_in_2023", False, False, "Extended-release metoprolol complementing IR lopressor"),
    ("Oral Pack", "Cardiac", "Nitroglycerin (Nitrostat) 0.4 mg Tablet", 24, 24, "UK/EU 24*, AU 24*", "nitroglycerin_tablet_0_4mg", "matched", False, False, "Volatile SL nitrate: 24m max expiry"),
    ("Oral Pack", "Decongestant", "Pseudoephedrine (Sudafed) 30 mg Tablet", 24, 48, "UK/EU 36*, NZ 36*, AU 24-48*", None, "new_in_2023", False, False, "Immediate-release 30 mg companion to 120 mg ER"),
    ("Oral Pack", "Cough Relief", "Benzonatate (Tessalon Perles) 100 mg Softgel", None, None, "N/A", "benzonatate_tessalon_perles_100mg", "matched", False, False, ""),
    ("Oral Pack", "Hormone", "Medroxyprogesterone (Provera) 10 mg Tablet", 36, 60, "UK/EU 60, NZ 60, AU 36-60", "medroxyprogesterone_provera_10_mg", "matched", False, False, ""),
    ("Oral Pack", "Hormone", "Norethindrone and Ethinyl Estradiol (Ortho Novum) 1 mg/0.035 mg Pack", 36, 60, "UK/EU 60, NZ 36, AU 36*", "norethindrone_and_ethinyl_estradiol_orthonovum", "matched", False, False, ""),
    ("Oral Pack", "Pain Reliever", "Hydrocodone/Acetaminophen (Vicodin HP) 10 mg/300 mg Tablet", None, None, "N/A", "vicodin_hp_hydrocodone_acetaminophen_hp_10_mg_660_mg", "strength_updated", False, False, "Updated from 10/660 mg in legacy IMM to 10/300 mg (FDA APAP limit)"),
    ("Oral Pack", "Motion Sickness", "Meclizine (Antivert) 25 mg Tablet", None, None, "N/A", None, "historical_restored", False, False, "Present in Orion S-417"),
    ("Oral Pack", "Motion Sickness", "Ondansetron (Zofran ODT) 8 mg Tablet", 24, 60, "UK/EU 36-60, NZ 24-36, AU 24-36", "zofran_ondansetron_8_mg_tablet", "matched", False, False, ""),
    ("Oral Pack", "Motion Sickness", "Promethazine (Phenergan) 25 mg Tablet", 24, 60, "US 24-60, UK/EU 36, NZ 24-60, AU 24-60", "phenergan_promethazine_tablet_25_mg", "matched", False, False, ""),
    ("Oral Pack", "Steroid", "Methylprednisolone (Medrol) 4 mg Dose Pack (21)", 18, 60, "UK/EU 36-60, NZ 18-60", None, "new_in_2023", False, False, ""),
    ("Oral Pack", "Steroid", "Prednisone (Deltasone) 10 mg Tablet", 24, 24, "NZ 24", "prednisone_20_mg", "strength_updated", False, False, "10 mg scored tabs vs 20 mg IMM baseline; 24m max expiry"),
    ("Oral Pack", "Stimulant", "Modafinil (Provigil) 200 mg Tablet [Dup]", 24, 60, "See Convenience Pack", None, "historical_restored", True, False, "Cross-pack duplicate"),
    ("Oral Pack", "Stomach", "Bismuth Subsalicylate (Pepto Bismol) 262 mg Chewable", 36, 36, "UK/EU 36*", "pepto_bismol_262mg_chewable_tabs", "matched", False, False, ""),
    ("Oral Pack", "Stomach", "Omeprazole (Prilosec) 20 mg Capsule", 12, 36, "UK/EU 12-36, NZ 36, AU 18-36", "prilosec_20mg", "matched", False, False, ""),
    ("Oral Pack", "Stomach", "Famotidine (Pepcid) 20 mg Tablet", 12, 36, "US 30, UK/EU 36, NZ 36, AU 12-36", "zantac_ranitidine_150_mg", "substituted_in_2023", False, False, "H2 blocker update: Famotidine replaced Ranitidine (Zantac) post-2020"),
    ("Oral Pack", "Urinary", "Tamsulosin (Flomax) 0.4 mg Capsule", 24, 36, "UK/EU 36, NZ 24, AU 36", "tamsulosin_flomax_0_4mg_tablet", "matched", False, False, ""),
    ("Oral Pack", "Urinary", "Nitrofurantoin Monohydrate (Macrobid) 100 mg Capsule", 24, 60, "UK/EU 24-48, NZ 24-60, AU 24-60", None, "new_in_2023", False, False, "Dedicated UTI agent supplementing Bactrim DS"),

    # Table 4: Topical & Injectable Medication Pack (37 entries; 1 dup, 1 diluent)
    ("Topical & Injectable Pack", "Anesthetic Dental", "Benzocaine Swabstick 20%, 0.15 mL Swab", None, None, "N/A", "benzocaine_swab_stick_oral_20_0_15_ml_swab", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Anesthetic Eye", "Tetracaine 0.5%, 15 mL Bottle", 18, 30, "UK/EU 18, NZ 30, AU 30", "proparacaine_eye_drops_0_5_15ml_bottle", "substituted_in_2023", False, False, "Tetracaine vs legacy Proparacaine ophthalmic drops"),
    ("Topical & Injectable Pack", "Anesthetic Local", "Lidocaine & Epinephrine 2% (1:100,000), 20 mL MDV", 18, 24, "UK/EU 24*, NZ 24, AU 18", "lidocaine_w_epinephrine_xylocaine_2_2_ml_units_1_100_000_epi_20_ml_multi_dose_vials", "matched", False, False, "24m max expiry"),
    ("Topical & Injectable Pack", "Anesthetic Local", "Lidocaine (Xylocaine) 1%, 10 mL Multi-Dose Vial", 14, 48, "UK/EU 24-48, NZ 18-48, AU 14-36", "lidocaine_xylocaine_plain_1_10ml_multi_dose_vial", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Anesthetic Urinary", "Lidocaine Jelly 2%, 30 mL Tube", 24, 24, "NZ 24, AU 24", "lidocaine_jelly_2_30ml_tube", "matched", False, False, "24m max expiry"),
    ("Topical & Injectable Pack", "Antibiotic", "Bacitracin 500 u/gm, 28 gm Tube [Dup]", None, None, "N/A", "bacitracin_500_units_gm_28_gm_tube", "matched", True, False, "Cross-pack duplicate of Convenience Pack Bacitracin"),
    ("Topical & Injectable Pack", "Antibiotic", "Ceftriaxone (Rocephin) 1 g Single-Dose Vial", 24, 36, "UK/EU 24-36, NZ 36, AU 24-36", "rocephin_ceftriaxone_1_gm", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Antibiotic", "Ciprofloxacin/Dexamethasone (Ciprodex) 0.3%/0.1%, 7.5 mL Bottle", None, None, "N/A", "ciprofloxacin_and_dexamethasone_ciprodex_3_7_7_5_ml_bottle", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Antibiotic", "Ertapenem (Invanz) 1 g Single-Dose Vial", 24, 24, "UK/EU 24, NZ 24, AU 24", "ertapenem_1gm", "matched", False, False, "24m max expiry across all sources"),
    ("Topical & Injectable Pack", "Antibiotic", "Erythromycin 0.5%, 3.5 g Tube", None, None, "N/A", "erythromycin_ointment_0_5_3_5_gm_tube", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Antibiotic", "Moxifloxacin (Vigamox) 0.5%, 3 mL Bottle", 24, 36, "UK/EU 24-36", "moxifloxacin_avelox_0_5_3ml_bottle", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Antibiotic", "Mupirocin (Bactroban) 2%, 22 g Tube", 18, 36, "UK/EU 18-24, NZ 24, AU 18-36", "mupirocin_bactroban_2_22_gm_tube", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Antibiotic", "Tobramycin/Dexamethasone (Tobradex) 0.3%/0.1%, 10 mL Bottle", 24, 24, "UK/EU 24, NZ 24", None, "new_in_2023", False, False, "24m max expiry"),
    ("Topical & Injectable Pack", "Antifungal", "Clotrimazole (Lotrimin) 1%, 30 g Tube", 12, 48, "UK/EU 24-36, NZ 36, AU 12-48", "lotrimin_af_cream_clotrimazole_1_30gm_tube", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Antihistamine", "Cromolyn (Nasalcrom) 5.2 mg, 26 mL Bottle", None, None, "N/A", None, "new_in_2023", False, False, ""),
    ("Topical & Injectable Pack", "Antihistamine", "Diphenhydramine (Benadryl) 50 mg/mL, 1 mL Single-Dose Vial", None, None, "N/A", "benadryl_50_mg_ml_1ml_injectable", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Behavioral Health", "Diazepam (Valium) 5 mg/mL, 2 mL Syringe", 24, 36, "UK/EU 24-36, NZ 36, AU 36", "valium_diazepam_5_mg_ml_2_ml_syringe", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Behavioral Health", "Ziprasidone (Geodon) 20 mg/mL, 1.2 mL Single-Dose Vial", 24, 24, "AU 24", "ziprasidone_geodon_20mg_ml", "matched", False, False, "24m max expiry"),
    ("Topical & Injectable Pack", "Diluent", "Sterile Water for Injection, 10 mL Single-Dose Vial", None, None, "Diluent (18-60 mo typical)", "sterile_water_10_ml_vial", "matched", False, True, "Excluded diluent (paired with Ziprasidone)"),
    ("Topical & Injectable Pack", "Breathing", "Albuterol (Proventil HFA) 90 mcg, 6.7 g Inhaler", 24, 36, "UK/EU 24-36*, NZ 24*, AU 24*", "albuterol_inhaler_proventil_90_mcg_6_7_gm", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Breathing", "Fluticasone (Flovent HFA) 220 mcg, 12 g Inhaler", 24, 36, "UK/EU 24-36*, NZ 24-36*, AU 24-36*", None, "new_in_2023", False, False, ""),
    ("Topical & Injectable Pack", "Breathing", "Salmeterol (Serevent) 50 mcg Inhaler", 18, 24, "UK/EU 18-24, NZ 24, AU 24", None, "new_in_2023", False, False, "24m max expiry"),
    ("Topical & Injectable Pack", "Dental", "Eugenol 1 mL Oral Syringe", 36, 36, "UK/EU 36", "dental_eugenol_anesthetic_1ml_oral_syringe", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Earwax Removal", "Carbamide Peroxide (Debrox) 6.5%, 15 mL Bottle", 18, 24, "UK/EU 24*, NZ 24, AU 18", None, "new_in_2023", False, False, "24m max expiry"),
    ("Topical & Injectable Pack", "Eye", "Cyclopentolate (Cyclogyl) 1%, 15 mL Bottle", 15, 30, "UK/EU 15-24, NZ 24-30, AU 18-30", "cyclopentolate_1_15ml_bottle", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Eye", "Fluorescein Strip 1 mg Strip", None, None, "N/A", "fluorescein_1mg_strips_2_strips", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Eye", "Tropicamide (Mydriacyl) 1%, 15 mL Bottle", 15, 36, "UK/EU 15-36, NZ 30-36, AU 30-36", "tropicamide_1", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Intubation", "Glycopyrrolate (Robinul) 0.2 mg/mL, 2 mL Single-Dose Vial", 18, 36, "UK/EU 18-24, NZ 24-36, AU 24-36", None, "new_in_2023", False, False, ""),
    ("Topical & Injectable Pack", "Intubation", "Ketamine (Ketalar) 50 mg/mL, 10 mL Multi-Dose Vial", 30, 60, "UK/EU 30-60, NZ 36*, AU 36", "ketamine_50_mg_ml_10_ml_multi_dose_vial", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Pain Reliever", "Hydromorphone (Dilaudid) 2 mg/mL, 1 mL Syringe", 32, 36, "UK/EU 36, AU 32-36", "dilaudid_hydromorphone_2mg_ml_1ml_syringe", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Pain Reliever", "Ketorolac (Toradol) 30 mg/mL, 2 mL Single-Dose Vial", 24, 36, "US 24, UK/EU 24-36, AU 24", "toradol_ketorolac_30mg_ml_2ml_single_dose_vial", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Motion Sickness", "Promethazine (Phenergan) 25 mg/mL, 1 mL Single-Dose Vial", 24, 60, "US 24-60, UK/EU 36, NZ 36, AU 36", "promethazine_phenergan_25mg_ml_1_ml_injectable", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Steroid", "Dexamethasone (Decadron) 10 mg/mL, 1 mL Single-Dose Vial", 18, 24, "UK/EU 18-24*, NZ 18-24*, AU 18-24*", "dexamethasone_decadron_10mg_injectable", "matched", False, False, "24m max expiry"),
    ("Topical & Injectable Pack", "Steroid", "Fluocinonide (Lidex) 0.05%, 30 g Tube", 36, 36, "UK/EU 36", "fluocinonide_0_05_30gm_tube", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Steroid", "Desoximetasone (Topicort) 0.05%, 60 g Tube", None, None, "N/A", None, "new_in_2023", False, False, ""),
    ("Topical & Injectable Pack", "Wound Repair", "Silver Nitrate 75%/25% Cautery Stick", 60, 60, "US 60", "silver_nitrate_stick_75_25", "matched", False, False, ""),
    ("Topical & Injectable Pack", "Wound Repair", "Cyanoacrylate (Dermabond) 0.7 mL Swab", None, None, "N/A", "dermabond_applicator_0_5ml", "strength_updated", False, False, "0.7 mL vs 0.5 mL in 2020 IMM baseline"),

    # Table 5: Vascular Contingency Medication Pack (11 entries; 1 diluent) - ISS thrombosis / vascular emergency pack added post-IJV thrombus
    ("Vascular Contingency Pack", "Anticoagulants", "Aspirin 81 mg Tablet", 18, 36, "UK/EU 21-36*, NZ 24*, AU 18-36*", None, "new_in_2023", False, False, "Added post-ISS internal jugular venous thrombosis finding"),
    ("Vascular Contingency Pack", "Anticoagulants", "Apixaban (Eliquis) 2.5 mg Tablet", 24, 48, "UK/EU 24-48, NZ 36, AU 36", None, "new_in_2023", False, False, "Oral Factor Xa inhibitor (VTE prophylaxis/maintenance)"),
    ("Vascular Contingency Pack", "Anticoagulants", "Apixaban (Eliquis) 5 mg Tablet", 24, 48, "UK/EU 24-48, NZ 36, AU 36", None, "new_in_2023", False, False, "Oral Factor Xa inhibitor (acute VTE loading)"),
    ("Vascular Contingency Pack", "Anticoagulants", "Atorvastatin 80 mg Tablet", 16, 48, "UK/EU 24-36, NZ 24-36, AU 16-48", None, "new_in_2023", False, False, "High-intensity statin for acute coronary / CVA risk"),
    ("Vascular Contingency Pack", "Anticoagulants", "Clopidogrel (Plavix) 75 mg Tablet", 18, 36, "UK/EU 24-36, NZ 36, AU 18-36", None, "new_in_2023", False, False, "Antiplatelet dual therapy for ACS / stroke"),
    ("Vascular Contingency Pack", "Anticoagulants", "Enoxaparin (Lovenox) 300 mg/3 mL Multi-Dose Vial", 24, 36, "UK/EU 24-36, NZ 36, AU 24-36", None, "new_in_2023", False, False, "LMWH anticoagulation for VTE"),
    ("Vascular Contingency Pack", "Anticoagulants", "Sodium Chloride Flush (Normal Saline) 0.9%, 5 mL Syringe", 9, 60, "UK/EU 9-36, NZ 15-24, AU 15-60", None, "new_in_2023", False, False, "Minimum 9m expiry in UK/EU sources"),
    ("Vascular Contingency Pack", "Reversal Agents", "Protamine Sulfate 10 mg/mL, 25 mL Single-Dose Vial", 36, 48, "UK/EU 48, NZ 36, AU 48", None, "new_in_2023", False, False, "LMWH/heparin reversal"),
    ("Vascular Contingency Pack", "Reversal Agents", "Prothrombin Complex Concentrate (KCentra) 1000 U Single-Dose Vial", 36, 36, "US 36, UK/EU 36, AU 36", None, "new_in_2023", False, False, "4-factor PCC Factor Xa reversal"),
    ("Vascular Contingency Pack", "Diluent", "Sterile Water for Reconstitution, 50 mL Vial", None, None, "Diluent (18-60 mo typical)", None, "new_in_2023", False, True, "Excluded diluent (paired with KCentra 1000U)"),
    ("Vascular Contingency Pack", "Antihypertensive", "Metoprolol (Lopressor) 50 mg Tablet", 24, 36, "UK/EU 24, NZ 36*, AU 24-36*", "lopressor_metoprolol_50_mg", "matched", False, False, ""),
]


# Explicit realistic unit masses (grams, flight-packaged single IMM unit) and volumes (cm3)
# Hardware weights grounded in NASA Exploration Medical Capability / ISS hardware specs;
# pharmaceuticals & consumables include blister/vial/carton packaging allowance and calibrate
# Orion S-406 (20 lb / 9,072 g, 13,721 cm3) & Orion S-417 (46.63 lb / 21,151 g, 29,755 cm3)
# cleanly inside gross assembly envelopes (leaving ~10-20% tray/foam/containment tare).
EXPLICIT_MASS_VOL: dict[str, tuple[str, float, float]] = {
    # Heavy diagnostic & emergency hardware
    "aed": ("diagnostic_device", 1450.0, 2400.0),
    "ultrasound_machine": ("diagnostic_device", 1180.0, 1850.0),
    "cmrs": ("airway_trauma_hardware", 2100.0, 3500.0),
    "vos_intubated_patient_hardware_ventilator_respirator": ("airway_trauma_hardware", 1400.0, 2200.0),
    "variable_oxygen_system": ("airway_trauma_hardware", 720.0, 1250.0),
    "ecg_monitor_device_usb_charge_cable_lead_set_cable_cue_card": ("diagnostic_device", 440.0, 620.0),
    "blood_pressure_monitor": ("diagnostic_device", 280.0, 410.0),
    "blood_pressure_cuff_regular_large": ("diagnostic_device", 145.0, 220.0),
    "etco2_monitor_with_emma_adapter": ("diagnostic_device", 185.0, 260.0),
    "tonometer": ("diagnostic_device", 220.0, 350.0),
    "otoscope_head_handle_and_usb_cable": ("diagnostic_device", 185.0, 260.0),
    "camera": ("diagnostic_device", 290.0, 420.0),
    "blood_oximeter": ("diagnostic_device", 68.0, 105.0),
    "stethoscope": ("diagnostic_device", 135.0, 210.0),
    "thermometer": ("diagnostic_device", 45.0, 70.0),
    "penlight": ("diagnostic_device", 32.0, 45.0),
    "penlight_blue_filter": ("diagnostic_device", 10.0, 18.0),
    "tblood_oximeter": ("diagnostic_device", 68.0, 105.0),
    "ambu_bag_and_mask": ("airway_trauma_hardware", 310.0, 780.0),
    "suction_device": ("airway_trauma_hardware", 320.0, 480.0),
    "suction_cartridge": ("airway_trauma_hardware", 110.0, 220.0),
    "suction_device_syringe": ("airway_trauma_hardware", 85.0, 170.0),
    "suction_device_collection_bag": ("consumable_supply", 32.0, 58.0),
    "suction_tip_mouth_curette": ("airway_trauma_hardware", 22.0, 38.0),
    "laryngoscope_blade": ("airway_trauma_hardware", 105.0, 145.0),
    "laryngoscope_handle": ("airway_trauma_hardware", 155.0, 205.0),
    "endotracheal_stylet": ("airway_trauma_hardware", 30.0, 52.0),
    "iv_pressure_infuser": ("airway_trauma_hardware", 135.0, 230.0),
    "sam_splint_leg_arm_splint": ("airway_trauma_hardware", 125.0, 260.0),
    "eye_wash_goggles_tubing": ("airway_trauma_hardware", 140.0, 310.0),
    "space_station_eye_wash": ("airway_trauma_hardware", 220.0, 310.0),
    "sharps_container": ("consumable_supply", 130.0, 360.0),
    "hot_and_cold_pad": ("airway_trauma_hardware", 165.0, 220.0),
    "space_anticipation_glasses": ("diagnostic_device", 42.0, 110.0),
    "water": ("iv_fluid_supply", 240.0, 250.0),
    "heimlich_maneuver": ("airway_trauma_hardware", 1.0, 1.0),
    "psychotherapy": ("diagnostic_device", 1.0, 1.0),
    "dcs_examination_scorecard": ("diagnostic_device", 8.0, 12.0),
    "eye_chart": ("diagnostic_device", 10.0, 15.0),
    "urine_color_chart": ("diagnostic_device", 8.0, 12.0),
    "sga_cue_card": ("airway_trauma_hardware", 10.0, 14.0),

    # Dental hardware & supplies
    "dental_adhesive_76_grams": ("dental_hardware", 105.0, 125.0),
    "dental_adhesive_tip": ("dental_hardware", 3.0, 5.0),
    "dental_carver_file_g": ("dental_hardware", 26.0, 30.0),
    "dental_elevator_301_i": ("dental_hardware", 38.0, 44.0),
    "dental_elevator_34s_j": ("dental_hardware", 40.0, 46.0),
    "dental_explorer_probe_e": ("dental_hardware", 22.0, 26.0),
    "dental_forceps_10s_a": ("dental_hardware", 125.0, 135.0),
    "dental_forceps_151a_b": ("dental_hardware", 120.0, 130.0),
    "dental_forceps_17_c": ("dental_hardware", 125.0, 135.0),
    "dental_mirror_h": ("dental_hardware", 24.0, 28.0),
    "dental_eugenol_anesthetic_1ml_oral_syringe": ("medication_topical_ophthalmic", 9.0, 14.0),
    "temporary_tooth_filling": ("dental_hardware", 16.0, 22.0),

    # IV Fluids & Airway / Intraosseous consumables
    "iv_fluid_1l_1000ml": ("iv_fluid_supply", 1030.0, 1080.0),
    "iv_administration_set": ("iv_fluid_supply", 58.0, 110.0),
    "iv_fluid_air_filter": ("iv_fluid_supply", 20.0, 38.0),
    "iv_cap": ("iv_fluid_supply", 4.0, 7.0),
    "iv_catheter_14g": ("iv_fluid_supply", 8.0, 15.0),
    "iv_catheter_18g_20g_or_22g": ("iv_fluid_supply", 7.5, 14.0),
    "intraosseous_device_starter_kit": ("airway_trauma_hardware", 130.0, 210.0),
    "intraosseous_injection_device": ("airway_trauma_hardware", 105.0, 175.0),
    "king_supraglottic_airway_sga_tube_size_3_size_4": ("airway_trauma_hardware", 80.0, 195.0),
    "king_supraglottic_airway_sga_tube_size_3_size_4_dose_vial": ("airway_trauma_hardware", 80.0, 195.0),
    "endotracheal_tube_7_0_8_0": ("airway_trauma_hardware", 44.0, 115.0),
    "nasal_airway_6mm_7mm": ("airway_trauma_hardware", 26.0, 52.0),
    "oral_airway": ("airway_trauma_hardware", 22.0, 48.0),
    "peep_valve": ("airway_trauma_hardware", 38.0, 75.0),
    "suction_tubing_endotracheal_tube": ("airway_trauma_hardware", 42.0, 95.0),
    "suction_tubing_gastric_tube": ("airway_trauma_hardware", 50.0, 110.0),
    "urinary_collection_bag_leg_bag": ("consumable_supply", 52.0, 115.0),
    "urine_catheter_foley": ("consumable_supply", 34.0, 75.0),
    "urine_catheter_short": ("consumable_supply", 20.0, 52.0),
    "urine_catheter_straight": ("consumable_supply", 20.0, 52.0),
    "maximum_absorbency_garment_mag": ("consumable_supply", 135.0, 320.0),
    "tourniquet": ("airway_trauma_hardware", 78.0, 130.0),
    "scissors_trauma": ("airway_trauma_hardware", 52.0, 82.0),
    "suture_scissors_bb": ("airway_trauma_hardware", 32.0, 42.0),
    "needle_driver_aa": ("airway_trauma_hardware", 38.0, 48.0),
    "hemostats": ("airway_trauma_hardware", 34.0, 44.0),
    "smooth_forceps": ("airway_trauma_hardware", 28.0, 36.0),
    "toothed_forceps_ee": ("airway_trauma_hardware", 30.0, 38.0),
    "scalpel_11_scalpel_blade_handle": ("airway_trauma_hardware", 24.0, 32.0),
    "skin_stapler": ("airway_trauma_hardware", 62.0, 115.0),
    "skin_staple_remover": ("airway_trauma_hardware", 26.0, 36.0),
    "finger_splint": ("airway_trauma_hardware", 14.0, 28.0),
    "eye_shield": ("airway_trauma_hardware", 12.0, 24.0),
    "ace_bandage_2_inches": ("consumable_supply", 34.0, 75.0),
    "ace_bandage_3_inches": ("consumable_supply", 46.0, 105.0),
    "ace_bandage_4_inches": ("consumable_supply", 60.0, 135.0),
}


def _infer_category_mass_vol(rid: str, rmeta: dict[str, Any]) -> tuple[str, float, float]:
    if rid in EXPLICIT_MASS_VOL:
        return EXPLICIT_MASS_VOL[rid]
    cname = rmeta["canonical_name"].lower()

    if "inhaler" in cname:
        return ("medication_inhaled", 34.0, 58.0)
    if any(k in cname for k in ("injectable", "vial", "syringe", "epipen", "1gm", "1 gm", "ertapenem", "rocephin", "adrenaline", "ziprasidone")):
        if "60ml" in cname or "35cc" in cname:
            return ("consumable_supply", 28.0, 88.0)
        if "10cc" in cname or "10 ml" in cname or "20 ml" in cname:
            if "syringe" in cname:
                return ("consumable_supply", 12.0, 32.0)
            return ("medication_injectable", 24.0, 38.0)
        if "epipen" in cname:
            return ("medication_injectable", 55.0, 78.0)
        if "ertapenem" in cname or "rocephin" in cname:
            return ("medication_injectable", 26.0, 40.0)
        if "sterile water" in cname:
            return ("iv_fluid_supply", 22.0, 32.0)
        return ("medication_injectable", 15.0, 24.0)

    if any(k in cname for k in ("bottle", "tube", "ointment", "cream", "eye drops", "spray", "swab", "tropicamide", "jelly", "eyewash waste", "gel")):
        if "waste water bag" in cname:
            return ("consumable_supply", 22.0, 48.0)
        if "30gm" in cname or "30ml" in cname or "28 gm" in cname or "22 gm" in cname:
            return ("medication_topical_ophthalmic", 38.0, 52.0)
        if "15ml" in cname or "22ml" in cname:
            return ("medication_topical_ophthalmic", 22.0, 32.0)
        if "0.4ml" in cname:
            return ("medication_topical_ophthalmic", 1.5, 2.8)
        if "ultrasound gel" in cname:
            return ("consumable_supply", 36.0, 44.0)
        if "swab" in cname or "dermabond" in cname or "stick" in cname:
            return ("consumable_supply", 2.4, 4.8)
        return ("medication_topical_ophthalmic", 14.0, 22.0)

    if any(
        k in cname
        for k in (
            "tablet", "tab", "capsule", "tabs", "dose pack", "orthonovum",
            "tylenol", "motrin", "bactrim", "cleocin", "flagyl", "levaquin",
            "keppra", "diflucan", "prilosec", "zantac", "provera", "prednisone",
            "effexor", "zoloft", "abilify", "vicodin", "lopressor", "tessalon",
            "zithromax", "antivert", "diamox", "sudafed", "ativan", "imodium",
            "phenergan tablet", "benadryl 25", "aspirin", "valacyclovir",
            "amoxicillin", "pepto-bismol", "zolpidem", "dulcolax", "nitroglycerin",
            "tamsulosin", "zofran",
        )
    ):
        # Blister-repackaged oral units in NASA ISS/Orion flight packs (~1.2-2.0 cm3/unit)
        if any(heavy in cname for heavy in ("valacyclovir", "bactrim", "amoxicillin", "augmentin", "levaquin", "flagyl", "keppra", "orthonovum")):
            return ("medication_oral", 1.5, 2.1)
        return ("medication_oral", 0.9, 1.4)

    # Remaining clinical supplies (sutures, gauze, wipes, gloves, electrodes, needles)
    if "needle" in cname:
        return ("consumable_supply", 3.0, 7.0)
    if "suture" in cname:
        return ("consumable_supply", 5.5, 14.0)
    if "glove" in cname:
        return ("consumable_supply", 16.0, 36.0)
    if "electrodes" in cname:
        return ("consumable_supply", 22.0, 44.0)
    if "biohazard" in cname or "air filter" in cname:
        return ("consumable_supply", 22.0, 56.0)
    if "tape" in cname:
        return ("consumable_supply", 32.0, 58.0)
    if "gauze" in cname:
        return ("consumable_supply", 4.0, 12.0)
    if "bandage" in cname or "strip" in cname or "chemstrips" in cname or "ept" in cname:
        return ("consumable_supply", 2.5, 7.0)
    if "wipes" in cname or "balls" in cname or "pellet" in cname or "wick" in cname or "depressor" in cname or "tip cover" in cname:
        return ("consumable_supply", 1.8, 4.2)
    if "packing" in cname:
        return ("consumable_supply", 8.0, 18.0)
    return ("consumable_supply", 10.0, 22.0)


def main() -> None:
    # 1. Build formulary_2023_diaz.json
    res_bundle = json.loads(RESOURCES_PATH.read_text())
    res_map: dict[str, Any] = res_bundle["resources"]

    entries: list[dict[str, Any]] = []
    pack_counts: dict[str, int] = {}
    unique_count = 0
    diluent_count = 0
    duplicate_count = 0
    with_expiry_count = 0
    le_36_max_count = 0
    le_24_max_count = 0

    by_imm100_rid: dict[str, dict[str, Any]] = {}

    for idx, row in enumerate(FORMULARY_2023_RAW, start=1):
        pack, drug_class, name, min_mo, max_mo, sources_str, rid, status, is_dup, is_dil, note = row
        if rid is not None:
            assert rid in res_map, f"Invalid mapped resource_id {rid} in formulary entry {name}"
        pack_counts[pack] = pack_counts.get(pack, 0) + 1
        if is_dil:
            diluent_count += 1
        elif is_dup:
            duplicate_count += 1
        else:
            unique_count += 1
            if max_mo is not None:
                with_expiry_count += 1
                if max_mo <= 36:
                    le_36_max_count += 1
                if max_mo <= 24:
                    le_24_max_count += 1

        entry = {
            "entry_id": f"iss2023_{idx:03d}",
            "pack": pack,
            "drug_class": drug_class,
            "medication_name": name,
            "shelf_life_min_months": min_mo,
            "shelf_life_max_months": max_mo,
            "registry_sources": sources_str,
            "imm100_resource_id": rid,
            "imm100_canonical_name": res_map[rid]["canonical_name"] if rid else None,
            "status_vs_imm2020": status,
            "is_duplicate": is_dup,
            "is_diluent": is_dil,
            "notes": note,
        }
        entries.append(entry)

        if rid is not None and not is_dup:
            by_imm100_rid[rid] = {
                "in_2023_iss": True,
                "pack": pack,
                "drug_class": drug_class,
                "medication_name_2023": name,
                "shelf_life_min_months": min_mo,
                "shelf_life_max_months": max_mo,
                "status_vs_imm2020": status,
                "updated_note": note,
            }

    formulary_out = {
        "metadata": {
            "source_citation": "Diaz TE, Ives EC, Lazare DI, Buckland DM (2024). Expiration analysis of the International Space Station formulary for exploration mission planning. npj Microgravity 10:76. doi:10.1038/s41526-024-00414-3 (PMCID: PMC11266549).",
            "foia_date": "2023-08-02",
            "total_pack_entries": len(entries),
            "excluded_diluents": diluent_count,
            "excluded_cross_pack_duplicates": duplicate_count,
            "unique_drug_products": unique_count,
            "with_public_expiry_data": with_expiry_count,
            "without_public_expiry_data": unique_count - with_expiry_count,
            "max_shelf_life_le_36_months": le_36_max_count,
            "max_shelf_life_le_24_months": le_24_max_count,
            "pack_entry_counts": pack_counts,
        },
        "entries": entries,
    }
    OUT_FORMULARY_PATH.write_text(json.dumps(formulary_out, indent=2))

    # 2. Enrich resources_catalog.json non-destructively
    category_counts: dict[str, int] = {}
    in_2023_count = 0
    for rid, rmeta in res_map.items():
        cat, mass_g, vol_cm3 = _infer_category_mass_vol(rid, rmeta)
        category_counts[cat] = category_counts.get(cat, 0) + 1
        rmeta["category"] = cat
        rmeta["unit_mass_g"] = round(float(mass_g), 2)
        rmeta["unit_volume_cm3"] = round(float(vol_cm3), 2)
        rmeta["mass_vol_provenance"] = "estimated_calibrated_orion_s406_s417"
        f23 = by_imm100_rid.get(rid)
        if f23:
            in_2023_count += 1
            rmeta["formulary_2023"] = f23
        else:
            rmeta["formulary_2023"] = {
                "in_2023_iss": False,
                "pack": None,
                "drug_class": None,
                "medication_name_2023": None,
                "shelf_life_min_months": None,
                "shelf_life_max_months": None,
                "status_vs_imm2020": "hardware_or_non_drug_supply" if cat in {
                    "diagnostic_device", "airway_trauma_hardware", "dental_hardware", "consumable_supply", "iv_fluid_supply"
                } else "not_listed_2023_iss",
                "updated_note": "",
            }

    # Verify Orion S-406 & S-417 mass/volume totals using exact normalize_kit_dict mapping
    bm = json.loads(BENCHMARKS_PATH.read_text())["orion_medkit_benchmarks"]
    s406_kit = normalize_kit_dict(bm["S-20180815-406_orion_21day"]["kit_20lb_13721cc"], res_map)
    s417_kit = normalize_kit_dict(bm["S-20190904-417_orion_kit_validation"]["kit_46_63lb_29755cc"], res_map)

    def _kit_totals(kit_d: dict[str, float]) -> dict[str, float]:
        m_g = sum(res_map[r]["unit_mass_g"] * q for r, q in kit_d.items() if r in res_map and q > 0)
        v_cc = sum(res_map[r]["unit_volume_cm3"] * q for r, q in kit_d.items() if r in res_map and q > 0)
        return {
            "net_contents_mass_g": round(m_g, 1),
            "net_contents_mass_lb": round(m_g / 453.59237, 2),
            "net_contents_volume_cm3": round(v_cc, 1),
            "item_count": len(kit_d),
        }

    s406_tot = _kit_totals(s406_kit)
    s417_tot = _kit_totals(s417_kit)
    iss_tot = _kit_totals({r: float(m["iss_qty_available"]) for r, m in res_map.items()})

    res_bundle["metadata"]["category_counts"] = category_counts
    res_bundle["metadata"]["linked_to_2023_iss_formulary_count"] = in_2023_count
    res_bundle["metadata"]["mass_volume_calibration"] = {
        "note": "Unit mass (g) and volume (cm3) are editable flight-packaged estimates leaving ~10-25% tray/bag/foam containment allowance under NASA Orion gross kit limits.",
        "orion_s406_20lb_13721cc": {**s406_tot, "nasa_gross_mass_g": 9071.8, "nasa_gross_vol_cm3": 13721.0},
        "orion_s417_46_63lb_29755cc": {**s417_tot, "nasa_gross_mass_g": 21151.0, "nasa_gross_vol_cm3": 29755.0},
        "iss_2020_full_baseline": iss_tot,
    }
    RESOURCES_PATH.write_text(json.dumps(res_bundle, indent=2))

    print(
        f"Formulary 2023: {len(entries)} entries ({unique_count} unique, {with_expiry_count} w/ expiry, "
        f"{unique_count - with_expiry_count} N/A, {le_36_max_count} <=36m, {le_24_max_count} <=24m)."
    )
    print(f"Resources enriched: {len(res_map)} items, {in_2023_count} linked to Diaz 2024.")
    print("S-406 net contents:", s406_tot)
    print("S-417 net contents:", s417_tot)
    print("ISS full baseline net contents:", iss_tot)


if __name__ == "__main__":
    main()
