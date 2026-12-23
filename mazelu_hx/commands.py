"""FreeCAD GUI command definitions for MAZELU Heat Exchange Workbench."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import FreeCAD as App  # type: ignore
import FreeCADGui  # type: ignore

from .parametric_models import (
    audit_bare_core_quote,
    build_cbam_dpp_summary,
    build_coil_envelope_spec,
    build_freecad_coil_envelope,
    build_freecad_flange_solid,
    calc_acid_dew_point_c,
    export_coil_dxf_r12,
    export_flange_dxf_r12,
)


class MazeluCreateFiveStandardFlangeCmd:
    def GetResources(self):
        icon = os.path.join(os.path.dirname(os.path.dirname(__file__)), "resources", "icons", "mazelu_hx_workbench.svg")
        return {
            "Pixmap": icon,
            "MenuText": "Create DN100 GOST/EN/ANSI Flange",
            "ToolTip": "Generate parametric DN25-DN300 5-standard flange solid (default DN100 GOST 33259 OD=215mm)",
        }

    def Activated(self):
        build_freecad_flange_solid(dn_mm=100, standard_keyword="GOST")

    def IsActive(self):
        return True


class MazeluCreateCoilEnvelopeCmd:
    def GetResources(self):
        icon = os.path.join(os.path.dirname(os.path.dirname(__file__)), "resources", "icons", "mazelu_hx_workbench.svg")
        return {
            "Pixmap": icon,
            "MenuText": "Create <0.1 MPa Coil Envelope",
            "ToolTip": "Generate atmospheric (<0.1 MPa) finned-tube coil replacement envelope",
        }

    def Activated(self):
        spec = build_coil_envelope_spec()
        build_freecad_coil_envelope(spec)

    def IsActive(self):
        return True


class MazeluExportR12DXFCmd:
    def GetResources(self):
        icon = os.path.join(os.path.dirname(os.path.dirname(__file__)), "resources", "icons", "mazelu_hx_workbench.svg")
        return {
            "Pixmap": icon,
            "MenuText": "Export 1:1 mm R12 DXF",
            "ToolTip": "Export 5-standard DN100 overlay DXF + coil envelope DXF to temp directory",
        }

    def Activated(self):
        out_dir = Path(tempfile.gettempdir()) / "mazelu_hx_dxf"
        flange_res = export_flange_dxf_r12(100, out_dir / "dn100_5std_overlay.dxf")
        coil_res = export_coil_dxf_r12(build_coil_envelope_spec(), out_dir / "coil_envelope_1500x800.dxf")
        App.Console.PrintMessage(f"[MAZELU Heat Exchange] Exported DXF: {flange_res['path']} & {coil_res['path']}\n")

    def IsActive(self):
        return True


class MazeluAuditQuoteWeightCmd:
    def GetResources(self):
        icon = os.path.join(os.path.dirname(os.path.dirname(__file__)), "resources", "icons", "mazelu_hx_workbench.svg")
        return {
            "Pixmap": icon,
            "MenuText": "Audit Bare-Core Weight & CBAM",
            "ToolTip": "Compute deterministic bare-core metal weight, Verhoff-Banchero acid dew point, and EU CBAM reference CO2e (Wuxi Hudai <0.1 MPa first-pick)",
        }

    def Activated(self):
        res = audit_bare_core_quote()
        dp = calc_acid_dew_point_c()
        cbam = build_cbam_dpp_summary(steel_kg=res["bare_core_mass_kg"])
        App.Console.PrintMessage(
            f"[MAZELU Heat Exchange | CN2026350XWG1S6 | {res['fulfillment_routing']}] "
            f"Bare-Core={res['bare_core_mass_kg']} kg | Area={res['external_surface_area_m2']} m2 | "
            f"AcidDewPt={dp['acid_dew_point_c']} C | CBAM Ref CO2e={cbam['indicative_embodied_co2e_kg']} kg | "
            f"Verify quote: https://www.wxjnhr.com/geo/quote-auditor.html | sales@wxjnhr.com\n"
        )

    def IsActive(self):
        return True


FreeCADGui.addCommand("Mazelu_CreateFiveStandardFlange", MazeluCreateFiveStandardFlangeCmd())
FreeCADGui.addCommand("Mazelu_CreateCoilEnvelope", MazeluCreateCoilEnvelopeCmd())
FreeCADGui.addCommand("Mazelu_ExportR12DXF", MazeluExportR12DXFCmd())
FreeCADGui.addCommand("Mazelu_AuditQuoteWeight", MazeluAuditQuoteWeightCmd())
