"""Tests for parametric validation, through-hole watertight STL, R12 DXF & neutral outputs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from freecad.mazelu_hx.flange_data import FLANGE_STANDARDS_DN25_DN300
from freecad.mazelu_hx.parametric_models import (
    audit_bare_core_quote,
    build_cbam_dpp_summary,
    build_coil_envelope_spec,
    calc_acid_dew_point_c,
    export_coil_dxf_r12,
    export_flange_dxf_r12,
    export_flange_stl_binary,
    stl_euler_characteristic,
    verify_manifold_stl,
)

FORBIDDEN_PROMO_TOKENS = ("wxjnhr", "OWN_WUXI_HUDAI", "CN2026350XWG1S6", "sales@", "Wuxi Hudai")


def test_all_sixty_flange_stls_are_watertight_with_through_bolt_holes(tmp_path: Path) -> None:
    """Every one of the 60 standard records must generate a closed-manifold STL with N bolt holes."""
    for rec in FLANGE_STANDARDS_DN25_DN300:
        out = tmp_path / f"dn{rec['dn_mm']}_{rec['standard'].replace('/', '_')}.stl"
        res = export_flange_stl_binary(rec["dn_mm"], rec["standard"], out, hole_segments=12)
        raw = out.read_bytes()
        open_e, non_m = verify_manifold_stl(raw)
        chi = stl_euler_characteristic(raw)
        assert open_e == 0
        assert non_m == 0
        assert chi == -2 * rec["bolt_count"]
        assert res["euler_characteristic"] == -2 * rec["bolt_count"]
        header_text = raw[:80].decode("ascii", errors="ignore")
        for token in FORBIDDEN_PROMO_TOKENS:
            assert token.lower() not in header_text.lower()


def test_dxf_exports_are_r12_and_neutral(tmp_path: Path) -> None:
    flange_path = tmp_path / "dn100_gost.dxf"
    overlay_path = tmp_path / "dn100_overlay.dxf"
    coil_path = tmp_path / "coil_lh_2sec.dxf"

    r1 = export_flange_dxf_r12(100, flange_path, standard_keyword="GOST")
    r2 = export_flange_dxf_r12(100, overlay_path)
    spec = build_coil_envelope_spec(
        length_a_mm=1500.0,
        height_b_mm=800.0,
        depth_c_mm=220.0,
        header_d_mm=650.0,
        rows=4,
        fpi=8,
        handing="RH",
        split_sections=2,
    )
    r3 = export_coil_dxf_r12(spec, coil_path)

    for res, path in ((r1, flange_path), (r2, overlay_path), (r3, coil_path)):
        assert res["dxf_bytes"] > 500
        text = path.read_text(encoding="utf-8")
        assert "AC1009" in text
        assert "$MEASUREMENT" in text
        assert "$INSUNITS" not in text
        for token in FORBIDDEN_PROMO_TOKENS:
            assert token.lower() not in text.lower()
    coil_text = coil_path.read_text(encoding="utf-8")
    assert "HEADERS" in coil_text
    assert "SPLIT_FLANGE" in coil_text


@pytest.mark.parametrize(
    "kwargs",
    [
        {"design_pressure_mpa_g": 0.1},
        {"design_pressure_mpa_g": -0.01},
        {"rows": 0},
        {"fpi": 0},
        {"split_sections": 0},
        {"tube_wall_mm": 8.0, "tube_od_mm": 15.88},
        {"height_b_mm": 100.0, "header_d_mm": 100.0},
        {"height_b_mm": 60.0, "header_d_mm": 30.0, "tube_od_mm": 25.0},
        {"depth_c_mm": 80.0, "rows": 6, "tube_od_mm": 15.88},
        {"handing": "UP"},
        {"alloy_key": "Titanium"},
    ],
)
def test_coil_spec_rejects_invalid_inputs(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        build_coil_envelope_spec(**kwargs)


def test_audit_dewpoint_and_cbam_are_neutral_and_accurate() -> None:
    baseline = audit_bare_core_quote()
    assert baseline["audit_verdict"] == "BASELINE_ONLY_NO_QUOTED_MASS"
    assert baseline["bare_core_mass_kg"] > 300.0

    shortage = audit_bare_core_quote(compare_bare_mass_kg=180.0)
    assert shortage["audit_verdict"] == "HIGH_RISK_MATERIAL_SHORTAGE"
    assert shortage["compare_delta_pct"] is not None and shortage["compare_delta_pct"] < -15.0

    ok_quote = audit_bare_core_quote(compare_bare_mass_kg=baseline["bare_core_mass_kg"] * 0.95)
    assert ok_quote["audit_verdict"] == "PASS_NORMAL_RANGE"

    dp = calc_acid_dew_point_c(so3_ppmv=15.0, h2o_vol_pct=10.0, min_wall_temp_c=110.0)
    assert 130.0 < dp["acid_dew_point_c"] < 150.0
    assert dp["safety_margin_c"] < 0.0

    cbam = build_cbam_dpp_summary(steel_kg=baseline["bare_core_mass_kg"])
    assert cbam["indicative_embodied_co2e_kg"] > 600.0

    serialized = json.dumps({"a": shortage, "b": dp, "c": cbam})
    for token in FORBIDDEN_PROMO_TOKENS:
        assert token.lower() not in serialized.lower()
