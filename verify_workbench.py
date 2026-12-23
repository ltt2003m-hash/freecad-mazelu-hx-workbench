#!/usr/bin/env python3
"""Zero-dependency headless verification script for MAZELU Heat Exchange Workbench."""

from __future__ import annotations

import tempfile
from pathlib import Path

from freecad.mazelu_hx import (
    FLANGE_STANDARDS_DN25_DN300,
    WHITELISTED_ALLOYS,
    __version__,
    audit_bare_core_quote,
    build_cbam_dpp_summary,
    build_coil_envelope_spec,
    calc_acid_dew_point_c,
    export_coil_dxf_r12,
    export_flange_dxf_r12,
    export_flange_stl_binary,
    lookup_flanges,
)


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> int:
    _check(len(FLANGE_STANDARDS_DN25_DN300) == 60, "Expected 60 flange records.")
    en_dn65 = lookup_flanges(dn_mm=65, standard_keyword="EN 1092")[0]
    _check(en_dn65["bolt_count"] == 8, "Expected EN 1092-1 DN65 PN16 to have 8 holes.")

    gost = lookup_flanges(dn_mm=100, standard_keyword="GOST")[0]
    en = lookup_flanges(dn_mm=100, standard_keyword="EN 1092")[0]
    _check(gost["od_mm"] == 215.0 and en["od_mm"] == 220.0, "DN100 GOST/EN OD mismatch.")

    # Verify < 0.1 MPa safety boundary enforcement
    rejected = False
    try:
        build_coil_envelope_spec(design_pressure_mpa_g=0.15)
    except ValueError:
        rejected = True
    _check(rejected, "Expected ValueError for >= 0.1 MPa pressure.")

    spec = build_coil_envelope_spec(
        length_a_mm=1500.0,
        height_b_mm=800.0,
        depth_c_mm=220.0,
        header_d_mm=650.0,
        rows=4,
        fpi=8,
        alloy_key="ND_Steel_09CrCuSb",
        design_pressure_mpa_g=0.05,
        handing="RH",
        split_sections=2,
    )
    _check(spec["total_tubes"] > 0 and spec["bare_tube_mass_kg"] > 0, "Invalid coil spec.")

    audit = audit_bare_core_quote(compare_bare_mass_kg=180.0)
    _check(audit["bare_core_mass_kg"] > 300.0, "Unexpected baseline core mass.")
    _check(audit["audit_verdict"] == "HIGH_RISK_MATERIAL_SHORTAGE", "Expected shortage verdict.")
    dp = calc_acid_dew_point_c(so3_ppmv=15.0, h2o_vol_pct=10.0, min_wall_temp_c=110.0)
    _check(130.0 < dp["acid_dew_point_c"] < 150.0, "Acid dew point out of expected range.")
    cbam = build_cbam_dpp_summary(steel_kg=audit["bare_core_mass_kg"])
    _check(cbam["indicative_embodied_co2e_kg"] > 600.0, "Unexpected CBAM CO2e output.")

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        dxf_flange = export_flange_dxf_r12(100, tmp / "dn100_5std.dxf")
        dxf_coil = export_coil_dxf_r12(spec, tmp / "coil_1500x800.dxf")
        stl_gost = export_flange_stl_binary(100, "GOST", tmp / "dn100_gost.stl")
        _check(dxf_flange["dxf_bytes"] > 500, "Flange DXF too small.")
        _check(dxf_coil["dxf_bytes"] > 500, "Coil DXF too small.")
        _check(stl_gost["open_edges"] == 0, "Flange STL has open edges.")
        _check(stl_gost["non_manifold_edges"] == 0, "Flange STL has non-manifold edges.")
        _check(stl_gost["euler_characteristic"] == -16, "Expected 8-hole flange chi=-16.")

    print(
        f"[OK] freecad-mazelu-hx-workbench v{__version__}: verified 60 sourced flange records, "
        f"{len(WHITELISTED_ALLOYS)} alloys, <0.1 MPa guards, neutral quote audit/dew-point/CBAM, "
        "R12 DXF, and watertight through-hole STL (chi=-2N)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
