"""FreeCAD Part::FeaturePython parametric objects for flanges and <0.1 MPa coils."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, Optional

from .flange_data import SUPPORTED_DNS, SUPPORTED_STANDARDS, lookup_flanges
from .parametric_models import WHITELISTED_ALLOYS, build_coil_envelope_spec

_ICON_DIR = Path(__file__).resolve().parent / "resources" / "icons"


class MazeluViewProvider:
    """ViewProvider supplying custom workbench icons for FeaturePython objects."""

    def __init__(self, vobj: Any, icon_name: str = "mazelu_hx_workbench.svg") -> None:
        self._icon_name = icon_name
        vobj.Proxy = self

    def getIcon(self) -> str:  # noqa: N802
        return str(_ICON_DIR / self._icon_name)

    def attach(self, vobj: Any) -> None:
        self.Object = getattr(vobj, "Object", None)

    def updateData(self, obj: Any, prop: str) -> None:  # noqa: N802
        _ = (obj, prop)

    def onChanged(self, vobj: Any, prop: str) -> None:  # noqa: N802
        _ = (vobj, prop)

    def dumps(self) -> Dict[str, str]:
        return {"icon_name": self._icon_name}

    def loads(self, state: Any) -> None:
        if isinstance(state, dict) and "icon_name" in state:
            self._icon_name = str(state["icon_name"])


class MazeluFlangeFeature:
    """Parametric DN25-DN300 five-standard flange FeaturePython object."""

    def __init__(
        self,
        obj: Any,
        dn_mm: int = 100,
        standard: str = "GOST 33259-2015",
        bore_mm: Optional[float] = None,
        thickness_mm: Optional[float] = None,
    ) -> None:
        self._syncing = False
        obj.Proxy = self

        obj.addProperty(
            "App::PropertyEnumeration", "DN", "Flange", "Nominal flange size (DN25-DN300)"
        )
        obj.DN = [str(d) for d in SUPPORTED_DNS]
        obj.DN = str(dn_mm)

        obj.addProperty(
            "App::PropertyEnumeration", "Standard", "Flange", "Flange standard family"
        )
        obj.Standard = list(SUPPORTED_STANDARDS)
        obj.Standard = standard

        obj.addProperty(
            "App::PropertyBool",
            "UseStandardDimensions",
            "Flange",
            "Sync OD, PCD, bolts, bore and thickness automatically from standard table",
        )
        obj.UseStandardDimensions = bore_mm is None and thickness_mm is None

        obj.addProperty("App::PropertyLength", "OuterDiameter", "Dimensions", "Flange OD (mm)")
        obj.addProperty(
            "App::PropertyLength", "BoltCircleDiameter", "Dimensions", "Bolt circle PCD (mm)"
        )
        obj.addProperty("App::PropertyInteger", "BoltCount", "Dimensions", "Number of bolt holes")
        obj.addProperty(
            "App::PropertyLength", "BoltHoleDiameter", "Dimensions", "Bolt hole diameter (mm)"
        )
        obj.addProperty(
            "App::PropertyLength", "BoreDiameter", "Dimensions", "Central slip-on/plate bore (mm)"
        )
        obj.addProperty("App::PropertyLength", "Thickness", "Dimensions", "Flange thickness (mm)")

        obj.addProperty(
            "App::PropertyString", "FlangeType", "Metadata", "Standard flange type"
        )
        obj.addProperty(
            "App::PropertyString", "SourceReference", "Metadata", "Published standard table reference"
        )
        obj.addProperty(
            "App::PropertyString", "EnvelopeNotice", "Metadata", "Engineering usage boundary"
        )

        self._apply_standard_record(obj, bore_override=bore_mm, thickness_override=thickness_mm)

    def _apply_standard_record(
        self,
        obj: Any,
        bore_override: Optional[float] = None,
        thickness_override: Optional[float] = None,
    ) -> None:
        recs = lookup_flanges(dn_mm=int(obj.DN), standard_keyword=str(obj.Standard))
        if not recs:
            raise ValueError(f"No flange record found for DN{obj.DN} ({obj.Standard}).")
        rec = recs[0]
        self._syncing = True
        try:
            obj.OuterDiameter = float(rec["od_mm"])
            obj.BoltCircleDiameter = float(rec["pcd_mm"])
            obj.BoltCount = int(rec["bolt_count"])
            obj.BoltHoleDiameter = float(rec["bolt_hole_mm"])
            obj.BoreDiameter = (
                float(bore_override) if bore_override is not None else float(rec["bore_mm"])
            )
            obj.Thickness = (
                float(thickness_override)
                if thickness_override is not None
                else float(rec["thickness_mm"])
            )
            obj.FlangeType = str(rec["flange_type"])
            obj.SourceReference = str(rec["source_reference"])
            obj.EnvelopeNotice = (
                "Reference envelope only (not for direct CNC fabrication; verify sealing face "
                "against original published standard)."
            )
        finally:
            self._syncing = False

    def onChanged(self, obj: Any, prop: str) -> None:  # noqa: N802
        if getattr(self, "_syncing", False):
            return
        if prop in ("DN", "Standard") and getattr(obj, "UseStandardDimensions", True):
            if hasattr(obj, "OuterDiameter") and hasattr(obj, "Standard") and hasattr(obj, "DN"):
                self._apply_standard_record(obj)

    def execute(self, obj: Any) -> None:
        import FreeCAD as App  # type: ignore
        import Part  # type: ignore

        od = float(obj.OuterDiameter)
        pcd = float(obj.BoltCircleDiameter)
        n_bolts = int(obj.BoltCount)
        hole_d = float(obj.BoltHoleDiameter)
        bore = float(obj.BoreDiameter)
        thk = float(obj.Thickness)

        if min(od, pcd, hole_d, bore, thk) <= 0.0 or n_bolts < 1:
            raise ValueError("Flange dimensions and bolt count must be strictly positive.")
        if bore >= pcd - hole_d or pcd + hole_d >= od:
            raise ValueError(
                "Invalid flange proportions: require bore < pcd - hole_d and pcd + hole_d < od."
            )

        shape = Part.makeCylinder(od / 2.0, thk).cut(Part.makeCylinder(bore / 2.0, thk))
        for k in range(n_bolts):
            ang = 2.0 * math.pi * k / n_bolts + math.pi / n_bolts
            hx = (pcd / 2.0) * math.cos(ang)
            hy = (pcd / 2.0) * math.sin(ang)
            hole = Part.makeCylinder(hole_d / 2.0, thk, App.Vector(hx, hy, 0.0))
            shape = shape.cut(hole)
        obj.Shape = shape

    def dumps(self) -> None:
        return None

    def loads(self, state: Any) -> None:
        _ = state
        self._syncing = False


class MazeluCoilEnvelopeFeature:
    """Parametric atmospheric (<0.1 MPa) finned-tube coil envelope FeaturePython object."""

    def __init__(self, obj: Any, params: Optional[Dict[str, Any]] = None) -> None:
        p = params or {}
        obj.Proxy = self

        obj.addProperty("App::PropertyLength", "LengthA", "Dimensions", "Casing length A (mm)")
        obj.addProperty("App::PropertyLength", "HeightB", "Dimensions", "Casing height B (mm)")
        obj.addProperty("App::PropertyLength", "DepthC", "Dimensions", "Casing depth C (mm)")
        obj.addProperty(
            "App::PropertyLength",
            "HeaderDistanceD",
            "Dimensions",
            "Header inlet-to-outlet center distance D (mm)",
        )
        obj.addProperty("App::PropertyInteger", "Rows", "TubeBundle", "Number of tube rows")
        obj.addProperty("App::PropertyInteger", "FPI", "TubeBundle", "Fins per inch (analytical)")
        obj.addProperty("App::PropertyLength", "TubeOD", "TubeBundle", "Base tube OD (mm)")
        obj.addProperty("App::PropertyLength", "TubeWall", "TubeBundle", "Base tube wall (mm)")
        obj.addProperty("App::PropertyEnumeration", "Alloy", "Material", "Tube alloy")
        obj.Alloy = list(WHITELISTED_ALLOYS.keys())
        obj.addProperty(
            "App::PropertyFloat",
            "DesignPressureMPa",
            "Operating",
            "Design gauge pressure in MPa (<0.1 MPa only)",
        )
        obj.addProperty(
            "App::PropertyEnumeration", "Handing", "Connections", "Header side facing airflow"
        )
        obj.Handing = ["LH", "RH"]
        obj.addProperty(
            "App::PropertyInteger",
            "SplitSections",
            "Casing",
            "Number of vertical split-coil sections (>=1)",
        )
        obj.addProperty(
            "App::PropertyFloat",
            "BareTubeMassKg",
            "Calculated",
            "Theoretical bare-tube dry mass (kg, excludes fins/casing)",
        )
        obj.addProperty(
            "App::PropertyString",
            "GeometryNote",
            "Metadata",
            "Envelope simplification disclosure",
        )

        obj.LengthA = float(p.get("length_a_mm", 1500.0))
        obj.HeightB = float(p.get("height_b_mm", 800.0))
        obj.DepthC = float(p.get("depth_c_mm", 220.0))
        obj.HeaderDistanceD = float(p.get("header_d_mm", 680.0))
        obj.Rows = int(p.get("rows", 4))
        obj.FPI = int(p.get("fpi", 8))
        obj.TubeOD = float(p.get("tube_od_mm", 15.88))
        obj.TubeWall = float(p.get("tube_wall_mm", 1.0))
        obj.Alloy = str(p.get("alloy_key", "TP2_Copper"))
        obj.DesignPressureMPa = float(p.get("design_pressure_mpa_g", 0.05))
        obj.Handing = str(p.get("handing", "LH")).upper()
        obj.SplitSections = int(p.get("split_sections", 1))
        obj.GeometryNote = (
            "Envelope model with hollow tubes, casing walls, split dividers and header stubs; "
            "fins are omitted from 3D solid geometry and calculated analytically."
        )

    def execute(self, obj: Any) -> None:
        import FreeCAD as App  # type: ignore
        import Part  # type: ignore

        spec = build_coil_envelope_spec(
            length_a_mm=float(obj.LengthA),
            height_b_mm=float(obj.HeightB),
            depth_c_mm=float(obj.DepthC),
            header_d_mm=float(obj.HeaderDistanceD),
            rows=int(obj.Rows),
            fpi=int(obj.FPI),
            tube_od_mm=float(obj.TubeOD),
            tube_wall_mm=float(obj.TubeWall),
            alloy_key=str(obj.Alloy),
            design_pressure_mpa_g=float(obj.DesignPressureMPa),
            handing=str(obj.Handing),
            split_sections=int(obj.SplitSections),
        )
        obj.BareTubeMassKg = float(spec["bare_tube_mass_kg"])

        a = float(spec["A_length_mm"])
        b = float(spec["B_height_mm"])
        c = float(spec["C_depth_mm"])
        d_hdr = float(spec["D_header_center_mm"])
        rows = int(spec["rows"])
        tpr = int(spec["tubes_per_row"])
        od = float(spec["tube_od_mm"])
        wall = float(spec["tube_wall_mm"])
        sec = int(spec["split_sections"])
        handing = str(spec["handing"])

        plate_t = 3.0
        parts = [
            # Left and right end tubesheets
            Part.makeBox(plate_t, b, c, App.Vector(0.0, -b / 2.0, -c / 2.0)),
            Part.makeBox(plate_t, b, c, App.Vector(a - plate_t, -b / 2.0, -c / 2.0)),
            # Top and bottom casing channels
            Part.makeBox(a, plate_t, c, App.Vector(0.0, b / 2.0 - plate_t, -c / 2.0)),
            Part.makeBox(a, plate_t, c, App.Vector(0.0, -b / 2.0, -c / 2.0)),
        ]

        # Split-section intermediate divider plates
        for s_idx in range(1, sec):
            sy = -b / 2.0 + s_idx * (b / sec) - plate_t / 2.0
            parts.append(Part.makeBox(a, plate_t, c, App.Vector(0.0, sy, -c / 2.0)))

        # Hollow tube array
        edge_x = max(25.0, od)
        edge_y = max(25.0, od)
        pitch_x = (c - 2.0 * edge_x) / (rows - 1) if rows > 1 else 0.0
        pitch_y = (b - 2.0 * edge_y) / (tpr - 1) if tpr > 1 else 0.0
        r_out = od / 2.0
        r_in = max(0.2, (od - 2.0 * wall) / 2.0)
        for r_idx in range(rows):
            cz = 0.0 if rows == 1 else (-c / 2.0 + edge_x + r_idx * pitch_x)
            for t_idx in range(tpr):
                cy = 0.0 if tpr == 1 else (-b / 2.0 + edge_y + t_idx * pitch_y)
                outer_tube = Part.makeCylinder(
                    r_out, a, App.Vector(0.0, cy, cz), App.Vector(1.0, 0.0, 0.0)
                )
                inner_bore = Part.makeCylinder(
                    r_in, a, App.Vector(0.0, cy, cz), App.Vector(1.0, 0.0, 0.0)
                )
                parts.append(outer_tube.cut(inner_bore))

        # Inlet/outlet header stubs positioned per Handing (LH/RH) and HeaderDistanceD
        stub_len = 80.0
        stub_r_out = max(16.0, min(45.0, c * 0.16))
        stub_r_in = max(12.0, stub_r_out - 3.0)
        stub_x = -stub_len if handing == "LH" else a
        for hy in (-d_hdr / 2.0, d_hdr / 2.0):
            s_out = Part.makeCylinder(
                stub_r_out, stub_len, App.Vector(stub_x, hy, 0.0), App.Vector(1.0, 0.0, 0.0)
            )
            s_in = Part.makeCylinder(
                stub_r_in, stub_len, App.Vector(stub_x, hy, 0.0), App.Vector(1.0, 0.0, 0.0)
            )
            parts.append(s_out.cut(s_in))

        obj.Shape = Part.makeCompound(parts)

    def dumps(self) -> None:
        return None

    def loads(self, state: Any) -> None:
        _ = state


def create_flange_object(
    dn_mm: int = 100,
    standard: str = "GOST 33259-2015",
    bore_mm: Optional[float] = None,
    thickness_mm: Optional[float] = None,
    doc: Any = None,
) -> Any:
    """Create a parametric MazeluFlangeFeature inside an undo transaction."""
    import FreeCAD as App  # type: ignore

    target_doc = doc if doc is not None else (App.ActiveDocument or App.newDocument("MazeluHX"))
    target_doc.openTransaction(f"Create DN{dn_mm} Flange")
    try:
        safe_std = "".join(ch if ch.isalnum() else "_" for ch in standard).strip("_")
        obj = target_doc.addObject("Part::FeaturePython", f"Flange_DN{dn_mm}_{safe_std}")
        MazeluFlangeFeature(
            obj,
            dn_mm=dn_mm,
            standard=standard,
            bore_mm=bore_mm,
            thickness_mm=thickness_mm,
        )
        if getattr(obj, "ViewObject", None) is not None:
            MazeluViewProvider(obj.ViewObject, "cmd_flange.svg")
        target_doc.recompute()
        target_doc.commitTransaction()
        return obj
    except Exception:
        target_doc.abortTransaction()
        raise


def create_coil_envelope_object(params: Optional[Dict[str, Any]] = None, doc: Any = None) -> Any:
    """Create a parametric MazeluCoilEnvelopeFeature inside an undo transaction."""
    import FreeCAD as App  # type: ignore

    p = params or {}
    # Validate inputs before touching the FreeCAD document
    spec = build_coil_envelope_spec(**p)
    target_doc = doc if doc is not None else (App.ActiveDocument or App.newDocument("MazeluHX"))
    target_doc.openTransaction("Create Coil Envelope")
    try:
        name = f"Coil_{int(spec['A_length_mm'])}x{int(spec['B_height_mm'])}x{int(spec['C_depth_mm'])}"
        obj = target_doc.addObject("Part::FeaturePython", name)
        MazeluCoilEnvelopeFeature(obj, params=p)
        if getattr(obj, "ViewObject", None) is not None:
            MazeluViewProvider(obj.ViewObject, "cmd_coil.svg")
        target_doc.recompute()
        target_doc.commitTransaction()
        return obj
    except Exception:
        target_doc.abortTransaction()
        raise
