#!/usr/bin/env python3
"""Headless verification script for MAZELU Heat Exchange FreeCAD Workbench."""

import tempfile
from pathlib import Path

from mazelu_hx import (
    FLANGE_STANDARDS_DN25_DN300,
    WHITELISTED_ALLOYS,
    audit_bare_core_quote,
    build_cbam_dpp_summary,
    build_coil_envelope_spec,
    calc_acid_dew_point_c,
    export_coil_dxf_r12,
    export_flange_dxf_r12,
    export_flange_stl_binary,
    lookup_flanges,
)


def main() -> int:
    assert len(FLANGE_STANDARDS_DN25_DN300) == 60, f"Expected 60 flange records, got {len(FLANGE_STANDARDS_DN25_DN300)}"
    dn100 = lookup_flanges(dn_mm=100)
    assert len(dn100) == 5
    gost = lookup_flanges(dn_mm=100, standard_keyword="GOST")[0]
    en = lookup_flanges(dn_mm=100, standard_keyword="EN 1092")[0]
    assert gost["od_mm"] == 215.0 and en["od_mm"] == 220.0
    assert gost["pcd_mm"] == 180.0 and en["pcd_mm"] == 180.0

    # Verify < 0.1 MPa safety boundary enforcement
    try:
        build_coil_envelope_spec(design_pressure_mpa_g=0.15)
        raise AssertionError("Expected ValueError for >= 0.1 MPa pressure")
    except ValueError:
        pass

    spec = build_coil_envelope_spec(
        length_a_mm=1500.0,
        height_b_mm=800.0,
        depth_c_mm=220.0,
        rows=4,
        fpi=8,
        alloy_key="ND_Steel_09CrCuSb",
        design_pressure_mpa_g=0.05,
    )
    assert spec["total_tubes"] > 0 and spec["bare_tube_mass_kg"] > 0
    assert spec["fulfillment_priority"] == "OWN_WUXI_HUDAI_FIRST_PICK"

    # Verify v1.1 Bare-Core Anti-Cheat Audit, Acid Dew Point & EU CBAM/DPP Summary
    audit = audit_bare_core_quote(compare_bare_mass_kg=180.0)
    assert audit["bare_core_mass_kg"] > 300.0
    assert audit["anti_cheat_verdict"] == "HIGH_RISK_MATERIAL_SHORTAGE"
    assert audit["fulfillment_routing"] == "OWN_WUXI_HUDAI_FIRST_PICK"
    dp = calc_acid_dew_point_c(so3_ppmv=15.0, h2o_vol_pct=10.0, min_wall_temp_c=110.0)
    assert 130.0 < dp["acid_dew_point_c"] < 150.0
    assert dp["safety_margin_c"] < 0
    cbam = build_cbam_dpp_summary(steel_kg=audit["bare_core_mass_kg"])
    assert cbam["indicative_embodied_co2e_kg"] > 600.0

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        dxf_flange = export_flange_dxf_r12(100, tmp / "dn100_5std.dxf")
        dxf_coil = export_coil_dxf_r12(spec, tmp / "coil_1500x800.dxf")
        stl_gost = export_flange_stl_binary(100, "GOST", tmp / "dn100_gost.stl")
        assert dxf_flange["dxf_bytes"] > 500
        assert dxf_coil["dxf_bytes"] > 500
        assert stl_gost["non_manifold_edges"] == 0

    print(
        f"[OK] Verified 60 flange records, {len(WHITELISTED_ALLOYS)} whitelisted alloys, "
        "<0.1 MPa enforcement, v1.1 Bare-Core Audit + Acid Dew Point + CBAM DPP, R12 DXF, and watertight STL."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
