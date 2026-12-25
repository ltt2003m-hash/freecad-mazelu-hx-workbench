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
        raw_bytes = path.read_bytes()
        text = raw_bytes.decode("ascii")  # strict ASCII check
        assert "AC1009" in text
        assert "$MEASUREMENT" in text
        assert "$LUNITS" in text
        assert "$EXTMIN" in text and "$EXTMAX" in text
        assert "TABLES" in text and "LTYPE" in text and "LAYER" in text
        assert "\n0\nLAYER\n2\n0\n" in text
        assert "0\nSECTION\n2\nBLOCKS\n0\nENDSEC" in text
        assert "ENDBLK" not in text
        assert "$INSUNITS" not in text
        for token in FORBIDDEN_PROMO_TOKENS:
            assert token.lower() not in text.lower()
    coil_text = coil_path.read_text(encoding="ascii")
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


def test_parametric_boundary_guards_and_dewpoint_precision(tmp_path: Path) -> None:
    import math

    # 1. Verhoff-Banchero 0.02943 precision check against exact formula
    p_h2o = 0.10 * 760.0
    p_so3 = 15e-6 * 760.0
    expected_dp = round(
        1000.0
        / (
            2.276
            - 0.02943 * math.log(p_h2o)
            - 0.0858 * math.log(p_so3)
            + 0.0062 * math.log(p_h2o) * math.log(p_so3)
        )
        - 273.15,
        2,
    )
    assert calc_acid_dew_point_c(so3_ppmv=15.0, h2o_vol_pct=10.0)["acid_dew_point_c"] == expected_dp

    # Domain checks for calc_acid_dew_point_c
    with pytest.raises(ValueError):
        calc_acid_dew_point_c(h2o_vol_pct=100.0)
    with pytest.raises(ValueError):
        calc_acid_dew_point_c(so3_ppmv=10001.0)
    with pytest.raises(ValueError, match="correlation domain"):
        calc_acid_dew_point_c(so3_ppmv=0.001, h2o_vol_pct=95.0)
    clamped_dp = calc_acid_dew_point_c(so3_ppmv=0.000251, h2o_vol_pct=30.0, min_wall_temp_c=80.0)
    ln_rw = math.log((101.325 * 0.30) / 0.61121)
    t_water_30 = (243.04 * ln_rw) / (17.625 - ln_rw)
    assert clamped_dp["acid_dew_point_c"] == round(t_water_30, 2)
    assert clamped_dp["safety_margin_c"] == round(80.0 - t_water_30, 2)

    # 2. inf/nan integer guards must raise ValueError (not OverflowError)
    for bad in (float("inf"), float("nan"), True):
        with pytest.raises(ValueError):
            build_coil_envelope_spec(rows=bad)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            build_coil_envelope_spec(fpi=bad)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            audit_bare_core_quote(rows=bad)  # type: ignore[arg-type]

    # 3. design_pressure_mpa_g bool/nan/negative guards in audit_bare_core_quote
    for bad_p in (True, float("nan"), float("inf"), -0.01):
        with pytest.raises(ValueError):
            audit_bare_core_quote(design_pressure_mpa_g=bad_p)  # type: ignore[arg-type]

    # 4. usable_height + 1e-6 tolerance near exact multiple of tube_pitch_y
    # For tube_od_mm=15.88 -> edge_margin_y=25.0, tube_pitch_y=32.0; usable_height = 5*32.0 = 160.0 -> 6 tubes
    # With IEEE-754 drift (e.g. 210.0 - 1e-10 -> usable_height = 159.9999999999), +1e-6 prevents losing 1 tube
    s_drift = build_coil_envelope_spec(height_b_mm=210.0 - 1e-9, header_d_mm=150.0, rows=1)
    assert s_drift["tubes_per_row"] == 6

    # 5. export_coil_dxf_r12 explicit handing validation
    spec = build_coil_envelope_spec()
    spec["handing"] = "INVALID"
    with pytest.raises(ValueError, match="handing"):
        export_coil_dxf_r12(spec, tmp_path / "bad_handing.dxf")

    # 6. export_flange_stl_binary rejects bool/non-finite/non-positive overrides before float() coercion
    for bad_val in (True, False, float("nan"), float("inf"), 0.0, -5.0):
        with pytest.raises(ValueError):
            export_flange_stl_binary(
                100, "GOST", tmp_path / "bad_bore.stl", bore_mm_override=bad_val  # type: ignore[arg-type]
            )
        with pytest.raises(ValueError):
            export_flange_stl_binary(
                100, "GOST", tmp_path / "bad_thk.stl", thickness_mm_override=bad_val  # type: ignore[arg-type]
            )

    # 7. task_panels.py neutrality check
    panels_txt = (
        Path(__file__).resolve().parent.parent / "freecad" / "mazelu_hx" / "task_panels.py"
    ).read_text(encoding="utf-8")
    for token in FORBIDDEN_PROMO_TOKENS:
        assert token.lower() not in panels_txt.lower()
