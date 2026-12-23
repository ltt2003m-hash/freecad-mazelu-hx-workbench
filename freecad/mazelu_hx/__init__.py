"""MAZELU Heat Exchange FreeCAD Workbench core package (freecad.mazelu_hx)."""

from .flange_data import (
    FLANGE_STANDARDS_DN25_DN300,
    STANDARD_METADATA,
    SUPPORTED_DNS,
    SUPPORTED_STANDARDS,
    lookup_flanges,
)
from .parametric_models import (
    FIN_MATERIAL_DENSITIES,
    WHITELISTED_ALLOYS,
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

__version__ = "1.1.0"

__all__ = [
    "__version__",
    "FIN_MATERIAL_DENSITIES",
    "FLANGE_STANDARDS_DN25_DN300",
    "STANDARD_METADATA",
    "SUPPORTED_DNS",
    "SUPPORTED_STANDARDS",
    "WHITELISTED_ALLOYS",
    "audit_bare_core_quote",
    "build_cbam_dpp_summary",
    "build_coil_envelope_spec",
    "calc_acid_dew_point_c",
    "export_coil_dxf_r12",
    "export_flange_dxf_r12",
    "export_flange_stl_binary",
    "lookup_flanges",
    "stl_euler_characteristic",
    "verify_manifold_stl",
]
