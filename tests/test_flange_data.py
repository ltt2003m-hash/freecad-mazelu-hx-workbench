"""Unit tests for the 60-record DN25-DN300 five-standard flange dataset."""

from __future__ import annotations

from freecad.mazelu_hx.flange_data import (
    FLANGE_STANDARDS_DN25_DN300,
    SUPPORTED_DNS,
    SUPPORTED_STANDARDS,
    lookup_flanges,
)

REQUIRED_KEYS = {
    "dn",
    "dn_mm",
    "nps_inch",
    "standard",
    "pressure_class",
    "flange_type",
    "region",
    "od_mm",
    "pcd_mm",
    "bolt_count",
    "bolt_hole_mm",
    "thickness_mm",
    "pipe_od_mm",
    "bore_mm",
    "source_reference",
    "notes",
}


def test_sixty_complete_sourced_records() -> None:
    assert len(FLANGE_STANDARDS_DN25_DN300) == 60
    assert len(SUPPORTED_DNS) == 12
    assert len(SUPPORTED_STANDARDS) == 5

    for rec in FLANGE_STANDARDS_DN25_DN300:
        assert REQUIRED_KEYS.issubset(rec.keys())
        assert rec["source_reference"].strip() != ""
        assert rec["flange_type"].strip() != ""
        assert rec["od_mm"] > rec["pcd_mm"] > rec["bore_mm"] > rec["pipe_od_mm"] * 0.9
        assert rec["thickness_mm"] > 0.0
        assert rec["bolt_count"] in (4, 8, 12, 16)
        assert rec["bolt_hole_mm"] > 0.0
        # Physical clearance check: holes must lie strictly between bore and OD
        assert rec["bore_mm"] < rec["pcd_mm"] - rec["bolt_hole_mm"]
        assert rec["pcd_mm"] + rec["bolt_hole_mm"] < rec["od_mm"]


def test_en1092_dn65_corrected_to_eight_holes() -> None:
    en_dn65 = lookup_flanges(dn_mm=65, standard_keyword="EN 1092")[0]
    hg_dn65 = lookup_flanges(dn_mm=65, standard_keyword="HG/T")[0]
    gost_dn65 = lookup_flanges(dn_mm=65, standard_keyword="GOST")[0]
    assert en_dn65["bolt_count"] == 8
    assert en_dn65["od_mm"] == 185.0
    assert en_dn65["pcd_mm"] == 145.0
    assert hg_dn65["bolt_count"] == 4
    assert gost_dn65["bolt_count"] == 4
    assert gost_dn65["od_mm"] == 180.0


def test_dn100_gost_vs_en_od_delta() -> None:
    gost = lookup_flanges(dn_mm=100, standard_keyword="GOST")[0]
    en = lookup_flanges(dn_mm=100, standard_keyword="EN 1092")[0]
    ansi = lookup_flanges(dn_mm=100, standard_keyword="ANSI")[0]
    assert gost["od_mm"] == 215.0
    assert en["od_mm"] == 220.0
    assert gost["pcd_mm"] == en["pcd_mm"] == 180.0
    assert ansi["pcd_mm"] == 190.5
    assert gost["bore_mm"] == 110.0
    assert en["bore_mm"] == 116.0
