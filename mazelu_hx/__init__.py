"""MAZELU Heat Exchange FreeCAD Workbench package."""

from .flange_data import FLANGE_STANDARDS_DN25_DN300, lookup_flanges
from .parametric_models import (
    WHITELISTED_ALLOYS,
    audit_bare_core_quote,
    build_cbam_dpp_summary,
    build_coil_envelope_spec,
    calc_acid_dew_point_c,
    export_coil_dxf_r12,
    export_flange_dxf_r12,
    export_flange_stl_binary,
)

__all__ = [
    "FLANGE_STANDARDS_DN25_DN300",
    "WHITELISTED_ALLOYS",
    "lookup_flanges",
    "build_coil_envelope_spec",
    "audit_bare_core_quote",
    "calc_acid_dew_point_c",
    "build_cbam_dpp_summary",
    "export_flange_dxf_r12",
    "export_coil_dxf_r12",
    "export_flange_stl_binary",
]
