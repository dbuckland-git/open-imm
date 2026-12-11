#!/usr/bin/env python3
"""Extension 1: Populate resource tables across all 118 IMPACT-119 (2023/ICL 1.0) conditions.

Crosswalks exact & split/renamed IMPACT-119 conditions from IMM-100 legacy CliFF resource tables
and maps the 26 new 2023 conditions strictly to existing canonical resource IDs in
data/processed/resources_catalog.json (keeping the 199-resource catalog intact), with
clinical citations to Diaz et al. (2024) 2023 ISS formulary updates.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
IMM100_PATH = PROCESSED_DIR / "conditions_imm100.json"
IMPACT119_PATH = PROCESSED_DIR / "conditions_impact119.json"
RESOURCES_PATH = PROCESSED_DIR / "resources_catalog.json"

# Exact curated clinical mappings for the 26 new_in_2023 IMPACT-119 conditions
# Tuple format: (resource_id, req_bc, req_wc, essential)
CURATED_2023_RESOURCES: dict[str, list[tuple[str, float, float, bool]]] = {
    "bhp_adjustment_disorder": [
        ("psychotherapy", 1.0, 1.0, True),
        ("ativan_lorazepam_1_mg_tablet", 0.0, 15.0, True),
        ("zolpidem_ambien_5mg_tablet", 5.0, 14.0, True),
        ("zoloft_sertraline_50_mg", 0.0, 30.0, True),
    ],
    "bhp_grief_reaction": [
        ("psychotherapy", 1.0, 1.0, True),
        ("zolpidem_ambien_5mg_tablet", 7.0, 14.0, True),
        ("ativan_lorazepam_1_mg_tablet", 0.0, 10.0, True),
    ],
    "burn_chemical_skin": [
        ("water", 1.0, 1.0, True),
        ("burn_bandage", 2.0, 6.0, True),
        ("bacitracin_500_units_gm_28_gm_tube", 0.5, 1.0, True),
        ("gauze_pads_4x4", 6.0, 20.0, True),
        ("nonstick_bandage_telfa_pads", 4.0, 10.0, True),
        ("medical_tape", 1.0, 2.0, True),
        ("motrin_ibuprofen_400mg", 12.0, 24.0, True),
        ("vicodin_hp_hydrocodone_acetaminophen_hp_10_mg_660_mg", 0.0, 16.0, True),
    ],
    "cerumen_impaction": [
        ("otoscope_head_handle_and_usb_cable", 1.0, 1.0, True),
        ("disposable_otoscope_specula_regular_small", 2.0, 4.0, True),
        ("syringe_35cc", 1.0, 1.0, True),
        ("water", 1.0, 1.0, True),
        ("ciprofloxacin_and_dexamethasone_ciprodex_3_7_7_5_ml_bottle", 0.0, 1.0, True),
    ],
    "dust_exposure_lunar_eva_habitat": [
        ("space_station_eye_wash", 1.0, 1.0, True),
        ("eye_wash_goggles_tubing", 1.0, 1.0, True),
        ("eyewash_waste_water_bag", 1.0, 2.0, True),
        ("refresh_artificial_tears_carboxymethylcellulose_0_5_0_4ml_bottle", 4.0, 10.0, True),
        ("saline_nose_spray_22ml_bottle", 1.0, 1.0, True),
        ("albuterol_inhaler_proventil_90_mcg_6_7_gm", 0.0, 1.0, True),
        ("benadryl_25_mg_capsule", 2.0, 8.0, True),
    ],
    "dust_exposure_lunar_surface_eva": [
        ("space_station_eye_wash", 1.0, 1.0, True),
        ("eye_wash_goggles_tubing", 1.0, 1.0, True),
        ("eyewash_waste_water_bag", 1.0, 3.0, True),
        ("refresh_artificial_tears_carboxymethylcellulose_0_5_0_4ml_bottle", 6.0, 16.0, True),
        ("fluorescein_1mg_strips_2_strips", 1.0, 2.0, True),
        ("saline_nose_spray_22ml_bottle", 1.0, 1.0, True),
        ("albuterol_inhaler_proventil_90_mcg_6_7_gm", 0.0, 1.0, True),
        ("prednisone_20_mg", 0.0, 10.0, True),
        ("benadryl_25_mg_capsule", 4.0, 12.0, True),
    ],
    "ebullism": [
        ("variable_oxygen_system", 1.0, 1.0, True),
        ("blood_oximeter", 1.0, 1.0, True),
        ("blood_pressure_monitor", 1.0, 1.0, True),
        ("blood_pressure_cuff_regular_large", 1.0, 1.0, True),
        ("iv_catheter_18g_20g_or_22g", 1.0, 2.0, True),
        ("iv_administration_set", 1.0, 2.0, True),
        ("iv_fluid_1l_1000ml", 1.0, 2.0, True),
        ("ambu_bag_and_mask", 0.0, 1.0, True),
        ("endotracheal_tube_7_0_8_0", 0.0, 1.0, True),
        ("vos_intubated_patient_hardware_ventilator_respirator", 0.0, 1.0, True),
        ("dexamethasone_decadron_10mg_injectable", 0.0, 2.0, True),
    ],
    "eva_related_dehydration": [
        ("water", 1.0, 1.0, True),
        ("blood_pressure_monitor", 1.0, 1.0, True),
        ("blood_pressure_cuff_regular_large", 1.0, 1.0, True),
        ("urine_color_chart", 1.0, 1.0, False),
        ("iv_catheter_18g_20g_or_22g", 0.0, 2.0, True),
        ("iv_administration_set", 0.0, 1.0, True),
        ("iv_fluid_1l_1000ml", 0.0, 2.0, True),
    ],
    "eva_related_hand_injury": [
        ("bandaid_strip", 2.0, 4.0, True),
        ("bzk_wipes", 2.0, 4.0, True),
        ("bacitracin_500_units_gm_28_gm_tube", 0.25, 0.5, True),
        ("gauze_pads_4x4", 2.0, 6.0, True),
        ("finger_splint", 0.0, 1.0, True),
        ("motrin_ibuprofen_400mg", 6.0, 18.0, True),
        ("hot_and_cold_pad", 1.0, 1.0, False),
    ],
    "eva_related_heat_illness": [
        ("thermometer", 1.0, 1.0, True),
        ("blood_pressure_monitor", 1.0, 1.0, True),
        ("blood_pressure_cuff_regular_large", 1.0, 1.0, True),
        ("water", 1.0, 1.0, True),
        ("hot_and_cold_pad", 1.0, 1.0, True),
        ("iv_catheter_18g_20g_or_22g", 0.0, 2.0, True),
        ("iv_administration_set", 0.0, 1.0, True),
        ("iv_fluid_1l_1000ml", 0.0, 2.0, True),
        ("zofran_ondansetron_8_mg_tablet", 0.0, 4.0, True),
    ],
    "eva_related_shoulder_injury": [
        ("motrin_ibuprofen_400mg", 12.0, 28.0, True),
        ("tylenol_acetaminophen_325_mg", 12.0, 24.0, True),
        ("hot_and_cold_pad", 1.0, 1.0, True),
        ("ace_bandage_4_inches", 0.0, 1.0, True),
        ("vicodin_hp_hydrocodone_acetaminophen_hp_10_mg_660_mg", 0.0, 12.0, True),
    ],
    "eva_related_suit_contact_injury": [
        ("bzk_wipes", 2.0, 4.0, True),
        ("bacitracin_500_units_gm_28_gm_tube", 0.2, 0.5, True),
        ("bandaid_strip", 2.0, 4.0, True),
        ("nonstick_bandage_telfa_pads", 1.0, 4.0, True),
        ("motrin_ibuprofen_400mg", 4.0, 12.0, True),
    ],
    "fracture_arm": [
        ("sam_splint_leg_arm_splint", 1.0, 1.0, True),
        ("ace_bandage_3_inches", 1.0, 1.0, True),
        ("medical_tape", 1.0, 2.0, True),
        ("motrin_ibuprofen_400mg", 16.0, 30.0, True),
        ("vicodin_hp_hydrocodone_acetaminophen_hp_10_mg_660_mg", 8.0, 24.0, True),
        ("toradol_ketorolac_30mg_ml_2ml_single_dose_vial", 0.0, 2.0, True),
        ("ultrasound_machine", 1.0, 1.0, False),
        ("ultrasound_gel", 1.0, 1.0, False),
    ],
    "fracture_cervical_spine": [
        ("cmrs", 1.0, 1.0, True),
        ("blood_oximeter", 1.0, 1.0, True),
        ("blood_pressure_monitor", 1.0, 1.0, True),
        ("blood_pressure_cuff_regular_large", 1.0, 1.0, True),
        ("iv_catheter_18g_20g_or_22g", 1.0, 2.0, True),
        ("iv_administration_set", 1.0, 1.0, True),
        ("iv_fluid_1l_1000ml", 1.0, 2.0, True),
        ("dilaudid_hydromorphone_2mg_ml_1ml_syringe", 2.0, 6.0, True),
        ("variable_oxygen_system", 0.0, 1.0, True),
        ("dexamethasone_decadron_10mg_injectable", 0.0, 4.0, True),
    ],
    "fracture_hand": [
        ("finger_splint", 1.0, 1.0, True),
        ("sam_splint_leg_arm_splint", 0.0, 1.0, True),
        ("ace_bandage_2_inches", 1.0, 1.0, True),
        ("medical_tape", 1.0, 1.0, True),
        ("motrin_ibuprofen_400mg", 12.0, 24.0, True),
        ("vicodin_hp_hydrocodone_acetaminophen_hp_10_mg_660_mg", 0.0, 12.0, True),
    ],
    "gravity_well_entry_motion_sickness": [
        ("phenergan_promethazine_tablet_25_mg", 2.0, 6.0, True),
        ("zofran_ondansetron_8_mg_tablet", 2.0, 6.0, True),
        ("promethazine_phenergan_25mg_ml_1_ml_injectable", 0.0, 2.0, True),
        ("syringe_3cc", 0.0, 2.0, True),
        ("needle_23g", 0.0, 2.0, True),
    ],
    "gravity_well_entry_sensorimotor_neurovestibular_disturbance": [
        ("phenergan_promethazine_tablet_25_mg", 2.0, 4.0, True),
        ("zofran_ondansetron_8_mg_tablet", 2.0, 4.0, True),
        ("cmrs", 0.0, 1.0, False),
    ],
    "gravity_well_orthostatic_intolerance": [
        ("blood_pressure_monitor", 1.0, 1.0, True),
        ("blood_pressure_cuff_regular_large", 1.0, 1.0, True),
        ("water", 1.0, 1.0, True),
        ("iv_catheter_18g_20g_or_22g", 0.0, 1.0, True),
        ("iv_administration_set", 0.0, 1.0, True),
        ("iv_fluid_1l_1000ml", 0.0, 2.0, True),
    ],
    "neuropathy_central_impingement_related": [
        ("motrin_ibuprofen_400mg", 18.0, 36.0, True),
        ("prednisone_20_mg", 6.0, 14.0, True),
        ("tylenol_acetaminophen_325_mg", 12.0, 24.0, True),
        ("vicodin_hp_hydrocodone_acetaminophen_hp_10_mg_660_mg", 0.0, 16.0, True),
    ],
    "pregnancy": [
        ("ept", 1.0, 2.0, True),
        ("ultrasound_machine", 1.0, 1.0, True),
        ("ultrasound_gel", 1.0, 2.0, True),
        ("blood_pressure_monitor", 1.0, 1.0, True),
        ("blood_pressure_cuff_regular_large", 1.0, 1.0, True),
        ("zofran_ondansetron_8_mg_tablet", 0.0, 8.0, True),
    ],
    "pregnancy_risk": [
        ("ept", 1.0, 1.0, True),
        ("norethindrone_and_ethinyl_estradiol_orthonovum", 2.0, 4.0, True),
    ],
    "respiratory_failure": [
        ("blood_oximeter", 1.0, 1.0, True),
        ("stethoscope", 1.0, 1.0, True),
        ("variable_oxygen_system", 1.0, 1.0, True),
        ("albuterol_inhaler_proventil_90_mcg_6_7_gm", 1.0, 1.0, True),
        ("ambu_bag_and_mask", 1.0, 1.0, True),
        ("endotracheal_tube_7_0_8_0", 0.0, 1.0, True),
        ("laryngoscope_blade", 0.0, 1.0, True),
        ("laryngoscope_handle", 0.0, 1.0, True),
        ("vos_intubated_patient_hardware_ventilator_respirator", 0.0, 1.0, True),
        ("etco2_monitor_with_emma_adapter", 0.0, 1.0, True),
        ("dexamethasone_decadron_10mg_injectable", 2.0, 4.0, True),
        ("iv_catheter_18g_20g_or_22g", 1.0, 2.0, True),
        ("iv_administration_set", 1.0, 1.0, True),
        ("iv_fluid_1l_1000ml", 1.0, 2.0, True),
    ],
    "tendinopathy_enthesopathy_bursitis_over_use_injuries_lower_extremity": [
        ("motrin_ibuprofen_400mg", 14.0, 28.0, True),
        ("tylenol_acetaminophen_325_mg", 10.0, 20.0, True),
        ("ace_bandage_3_inches", 1.0, 1.0, True),
        ("hot_and_cold_pad", 1.0, 1.0, True),
    ],
    "tendinopathy_enthesopathy_bursitis_over_use_injuries_upper_extremity": [
        ("motrin_ibuprofen_400mg", 14.0, 28.0, True),
        ("tylenol_acetaminophen_325_mg", 10.0, 20.0, True),
        ("ace_bandage_2_inches", 1.0, 1.0, True),
        ("hot_and_cold_pad", 1.0, 1.0, True),
    ],
    "toxic_dermal_exposure": [
        ("water", 1.0, 1.0, True),
        ("benadryl_25_mg_capsule", 6.0, 16.0, True),
        ("fluocinonide_0_05_30gm_tube", 0.5, 1.0, True),
        ("prednisone_20_mg", 0.0, 12.0, True),
        ("gauze_pads_4x4", 4.0, 12.0, True),
        ("nonstick_bandage_telfa_pads", 2.0, 8.0, True),
    ],
    "venous_thromboembolism": [
        ("ultrasound_machine", 1.0, 1.0, True),
        ("ultrasound_gel", 2.0, 4.0, True),
        ("blood_oximeter", 1.0, 1.0, True),
        ("blood_pressure_monitor", 1.0, 1.0, True),
        ("blood_pressure_cuff_regular_large", 1.0, 1.0, True),
        ("aspirin_325mg_tab", 14.0, 30.0, True),
        ("variable_oxygen_system", 0.0, 1.0, True),
        ("iv_catheter_18g_20g_or_22g", 0.0, 2.0, True),
        ("iv_fluid_1l_1000ml", 0.0, 2.0, True),
        ("dilaudid_hydromorphone_2mg_ml_1ml_syringe", 0.0, 4.0, True),
    ],
}

DIAZ_2023_NOTES: dict[str, list[str]] = {
    "venous_thromboembolism": [
        "Vascular Contingency Pack (Diaz et al. 2024): Apixaban (Eliquis) 2.5 mg & 5 mg, Enoxaparin (Lovenox) 300 mg/3 mL, Protamine Sulfate 10 mg/mL, Prothrombin Complex Concentrate (KCentra) 1000 U"
    ],
    "cerumen_impaction": [
        "Topical & Injectable Pack (Diaz et al. 2024): Carbamide Peroxide (Debrox) 6.5% 15 mL Bottle added for cerumenolysis"
    ],
    "gravity_well_entry_motion_sickness": [
        "Oral Pack (Diaz et al. 2024): Meclizine (Antivert) 25 mg Tablet restored for entry motion sickness prophylaxis"
    ],
    "gravity_well_entry_sensorimotor_neurovestibular_disturbance": [
        "Oral Pack (Diaz et al. 2024): Meclizine (Antivert) 25 mg Tablet for post-entry vestibular symptoms"
    ],
    "respiratory_failure": [
        "Topical & Injectable Pack (Diaz et al. 2024): Fluticasone 220 mcg, Salmeterol 50 mcg, and Glycopyrrolate 0.2 mg/mL added for airway & intubation support"
    ],
    "toxic_dermal_exposure": [
        "Topical & Injectable Pack (Diaz et al. 2024): Desoximetasone (Topicort) 0.05% 60 g Tube and Oral Pack Methylprednisolone (Medrol) 4 mg Dose Pack"
    ],
    "burn_chemical_skin": [
        "Topical & Injectable Pack (Diaz et al. 2024): Cyanoacrylate (Dermabond) 0.7 mL and Oral Pack Hydrocodone/Acetaminophen (Vicodin HP) 10/300 mg"
    ],
    "dust_exposure_lunar_eva_habitat": [
        "Topical & Injectable Pack (Diaz et al. 2024): Cromolyn (Nasalcrom) 5.2 mg, Fluticasone 220 mcg, Salmeterol 50 mcg, Tobramycin/Dexamethasone (Tobradex) 0.3%/0.1%"
    ],
    "dust_exposure_lunar_surface_eva": [
        "Topical & Injectable Pack (Diaz et al. 2024): Cromolyn (Nasalcrom) 5.2 mg, Tetracaine 0.5% 15 mL, Tobramycin/Dexamethasone (Tobradex) 0.3%/0.1%, Methylprednisolone 4 mg Dose Pack"
    ],
    "eye_irritation_corneal_abrasion_ulceration": [
        "Topical & Injectable Pack (Diaz et al. 2024): Tetracaine 0.5% 15 mL (supersedes Proparacaine) & Tobramycin/Dexamethasone (Tobradex)"
    ],
    "acute_coronary_syndrome": [
        "Vascular Contingency Pack (Diaz et al. 2024): Aspirin 81 mg, Clopidogrel (Plavix) 75 mg, Atorvastatin 80 mg, Enoxaparin, Metoprolol 50 mg"
    ],
    "cerebrovascular_accident": [
        "Vascular Contingency Pack (Diaz et al. 2024): Aspirin 81 mg, Metoprolol 50 mg, plus PCC/Protamine reversal support"
    ],
    "urinary_tract_infection": [
        "Oral Pack (Diaz et al. 2024): Nitrofurantoin Monohydrate (Macrobid) 100 mg Capsule added alongside Bactrim DS"
    ],
}


def _merge_imm100_resources(imm_ids: list[str], imm_by_id: dict[str, Any], res_cat: dict[str, Any]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for mid in imm_ids:
        cond = imm_by_id[mid]
        for ritem in cond.get("resources", []):
            rid = ritem["resource_id"]
            if rid not in res_cat:
                raise KeyError(f"Unknown resource_id {rid!r} in IMM-100 condition {mid!r}")
            rbc = float(ritem["req_bc"])
            rwc = float(ritem["req_wc"])
            ess = bool(ritem["essential"])
            if rid not in merged:
                merged[rid] = {
                    "resource_id": rid,
                    "canonical_name": res_cat[rid]["canonical_name"],
                    "req_bc": rbc,
                    "req_wc": rwc,
                    "consumable": bool(res_cat[rid]["consumable"]),
                    "essential": ess,
                }
            else:
                cur = merged[rid]
                cur["req_bc"] = max(cur["req_bc"], rbc)
                cur["req_wc"] = max(cur["req_wc"], rwc)
                cur["essential"] = bool(cur["essential"] or ess)
    return sorted(merged.values(), key=lambda x: (-int(x["essential"]), x["canonical_name"]))


def main() -> None:
    imm_data = json.loads(IMM100_PATH.read_text(encoding="utf-8"))
    imp_data = json.loads(IMPACT119_PATH.read_text(encoding="utf-8"))
    res_data = json.loads(RESOURCES_PATH.read_text(encoding="utf-8"))

    res_cat = res_data["resources"]
    assert len(res_cat) == 199, f"Expected 199 resources, found {len(res_cat)}"
    imm_by_id = {c["condition_id"]: c for c in imm_data["conditions"]}
    cw_meta = imp_data["imm100_crosswalk"]

    prov_counts: Counter[str] = Counter()
    total_resource_links = 0

    for cond in imp_data["conditions"]:
        cid = cond["condition_id"]
        info = cw_meta[cid]
        mtype = info["match_type"]
        targets = list(info["imm100_ids"])

        if mtype == "exact_slug":
            assert len(targets) == 1 and targets[0] in imm_by_id, cid
            res_list = _merge_imm100_resources(targets, imm_by_id, res_cat)
            prov = "imm100_exact"
        elif mtype == "split_or_renamed":
            assert len(targets) >= 1 and all(t in imm_by_id for t in targets), cid
            res_list = _merge_imm100_resources(targets, imm_by_id, res_cat)
            prov = "imm100_merged_crosswalk" if len(targets) > 1 else "imm100_crosswalk"
        elif mtype == "new_in_2023":
            if cid not in CURATED_2023_RESOURCES:
                raise KeyError(f"Missing curated resource mapping for new_in_2023 condition {cid!r}")
            res_list = []
            for rid, rbc, rwc, ess in CURATED_2023_RESOURCES[cid]:
                if rid not in res_cat:
                    raise KeyError(f"Invalid resource_id {rid!r} mapped to {cid!r}")
                res_list.append({
                    "resource_id": rid,
                    "canonical_name": res_cat[rid]["canonical_name"],
                    "req_bc": float(rbc),
                    "req_wc": float(rwc),
                    "consumable": bool(res_cat[rid]["consumable"]),
                    "essential": bool(ess),
                })
            prov = "curated_2023_clinical"
        else:
            raise ValueError(f"Unexpected match_type {mtype!r} for {cid!r}")

        # Validate every resource ID strictly against 199 catalog
        for ritem in res_list:
            assert ritem["resource_id"] in res_cat

        cond["resources"] = res_list
        cond["resource_mapping_provenance"] = prov
        cond["diaz_2023_pack_notes"] = list(DIAZ_2023_NOTES.get(cid, []))
        prov_counts[prov] += 1
        total_resource_links += len(res_list)

    assert sum(prov_counts.values()) == 118
    imp_data["metadata"]["resource_crosswalk_summary"] = {
        "total_mapped_conditions": 118,
        "imm100_exact": prov_counts["imm100_exact"],
        "imm100_crosswalk": prov_counts["imm100_crosswalk"],
        "imm100_merged_crosswalk": prov_counts["imm100_merged_crosswalk"],
        "curated_2023_clinical": prov_counts["curated_2023_clinical"],
        "total_condition_resource_links": total_resource_links,
        "diaz_2023_annotated_conditions": sum(1 for c in imp_data["conditions"] if c["diaz_2023_pack_notes"]),
    }

    IMPACT119_PATH.write_text(json.dumps(imp_data, indent=2) + "\n", encoding="utf-8")
    print("Crosswalk summary:", imp_data["metadata"]["resource_crosswalk_summary"])


if __name__ == "__main__":
    main()
