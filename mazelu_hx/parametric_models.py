"""Pure-Python parametric flange & <0.1 MPa finned-tube coil geometry generators.

Works both inside FreeCAD (using Part/App solids) and in standalone Python 3.9+
(generating true 1:1 mm AutoCAD R12 AC1009 DXF and watertight closed-manifold Binary STL).
"""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from .flange_data import lookup_flanges

BRAND_EN = "MAZELU Heat Exchange"
PORTAL_URL = "https://www.wxjnhr.com/"
CONTACT_EMAIL = "sales@wxjnhr.com"

WHITELISTED_ALLOYS: Dict[str, Dict[str, Any]] = {
    "TP2_Copper": {"label": "TP2 Copper", "density_kg_m3": 8960.0, "default_fin": "Aluminum_1100"},
    "SUS304": {"label": "SUS304", "density_kg_m3": 7930.0, "default_fin": "Aluminum_1100"},
    "SUS316L": {"label": "SUS316L", "density_kg_m3": 7980.0, "default_fin": "SUS316L"},
    "CarbonSteel_20": {"label": "Carbon Steel 20#", "density_kg_m3": 7850.0, "default_fin": "Aluminum_1100"},
    "ND_Steel_09CrCuSb": {"label": "09CrCuSb (ND Steel)", "density_kg_m3": 7850.0, "default_fin": "09CrCuSb (ND Steel)"},
}

Vec3 = Tuple[float, float, float]
Tri = Tuple[Vec3, Vec3, Vec3]


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(v: Vec3) -> Vec3:
    mag = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (0.0, 0.0, 1.0) if mag <= 1e-12 else (v[0] / mag, v[1] / mag, v[2] / mag)


def _dxf_line(x1: float, y1: float, x2: float, y2: float, layer: str, color: int) -> List[str]:
    return ["0", "LINE", "8", layer, "62", str(color), "10", f"{x1:.4f}", "20", f"{y1:.4f}", "30", "0.0", "11", f"{x2:.4f}", "21", f"{y2:.4f}", "31", "0.0"]


def _dxf_circle(cx: float, cy: float, r: float, layer: str, color: int) -> List[str]:
    return ["0", "CIRCLE", "8", layer, "62", str(color), "10", f"{cx:.4f}", "20", f"{cy:.4f}", "30", "0.0", "40", f"{r:.4f}"]


def _dxf_text(x: float, y: float, h: float, text: str, layer: str, color: int) -> List[str]:
    safe = text.replace("\n", " ").replace("\r", " ")
    return ["0", "TEXT", "8", layer, "62", str(color), "10", f"{x:.4f}", "20", f"{y:.4f}", "30", "0.0", "40", f"{h:.4f}", "1", safe]


def _write_r12_dxf(path: Path, entities: Sequence[str]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$INSUNITS", "70", "4", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES", *entities, "0", "ENDSEC", "0", "EOF"]
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return path.stat().st_size


def verify_manifold_stl(raw: bytes) -> Tuple[int, int]:
    from collections import Counter

    tri_n = struct.unpack("<I", raw[80:84])[0]
    edges: Counter = Counter()
    for i in range(tri_n):
        off = 84 + i * 50 + 12
        v = struct.unpack("<9f", raw[off : off + 36])
        p0, p1, p2 = (v[0], v[1], v[2]), (v[3], v[4], v[5]), (v[6], v[7], v[8])
        for a, b in ((p0, p1), (p1, p2), (p2, p0)):
            edges[(a, b) if a <= b else (b, a)] += 1
    return sum(1 for c in edges.values() if c == 1), sum(1 for c in edges.values() if c != 2)


def export_flange_dxf_r12(dn_mm: int, out_path: Path, standard_keyword: str | None = None) -> Dict[str, Any]:
    """Export 1:1 mm R12 DXF for a single flange standard or 5-standard overlay."""
    recs = lookup_flanges(dn_mm=dn_mm, standard_keyword=standard_keyword)
    if not recs:
        raise ValueError(f"No flange record found for DN{dn_mm} ({standard_keyword})")
    color_map = {"HG": 5, "EN": 7, "ANSI": 30, "JIS": 3, "GOST": 1}
    max_od = max(float(r["od_mm"]) for r in recs)
    ext = max_od * 0.62
    entities: List[str] = [
        *_dxf_line(-ext, 0.0, ext, 0.0, "CENTERLINES", 8),
        *_dxf_line(0.0, -ext, 0.0, ext, "CENTERLINES", 8),
        *_dxf_circle(0.0, 0.0, dn_mm / 2.0, "NOMINAL_BORE", 8),
    ]
    for r in recs:
        tag = next((k for k in color_map if k in r["standard"].upper()), "EN")
        col = color_map[tag]
        od, pcd, n, hd = float(r["od_mm"]), float(r["pcd_mm"]), int(r["bolt_count"]), float(r["bolt_hole_mm"])
        entities.extend(_dxf_circle(0.0, 0.0, od / 2.0, f"FLANGE_{tag}_OD", col))
        entities.extend(_dxf_circle(0.0, 0.0, pcd / 2.0, f"FLANGE_{tag}_PCD", col))
        for k in range(n):
            ang = 2.0 * math.pi * k / n + math.pi / n
            entities.extend(_dxf_circle((pcd / 2.0) * math.cos(ang), (pcd / 2.0) * math.sin(ang), hd / 2.0, f"FLANGE_{tag}_HOLES", col))
    label = recs[0]["standard"] if len(recs) == 1 else "5-STD OVERLAY"
    entities.extend(_dxf_text(-max_od * 0.55, -max_od * 0.68, max(4.5, max_od * 0.025), f"DN{dn_mm} {label} 1:1 mm | {BRAND_EN} | {PORTAL_URL}", "ANNOTATIONS", 7))
    nbytes = _write_r12_dxf(out_path, entities)
    return {"dn_mm": dn_mm, "standards": [r["standard"] for r in recs], "dxf_bytes": nbytes, "path": str(out_path)}


def export_flange_stl_binary(dn_mm: int, standard_keyword: str, out_path: Path, segs: int = 48) -> Dict[str, Any]:
    """Export watertight closed-manifold Binary STL for a DN25-DN300 flange ring."""
    recs = lookup_flanges(dn_mm=dn_mm, standard_keyword=standard_keyword)
    if not recs:
        raise ValueError(f"No flange record found for DN{dn_mm} ({standard_keyword})")
    rec = recs[0]
    r_in = dn_mm / 2.0
    r_out = float(rec["od_mm"]) / 2.0
    thk = max(14.0, min(32.0, 12.0 + dn_mm * 0.06))
    in_b, in_t, out_b, out_t = [], [], [], []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        in_b.append((r_in * ca, r_in * sa, 0.0))
        in_t.append((r_in * ca, r_in * sa, thk))
        out_b.append((r_out * ca, r_out * sa, 0.0))
        out_t.append((r_out * ca, r_out * sa, thk))
    tris: List[Tri] = []
    for i in range(segs):
        j = (i + 1) % segs
        tris.extend([
            (in_t[i], out_t[i], out_t[j]), (in_t[i], out_t[j], in_t[j]),
            (in_b[i], out_b[j], out_b[i]), (in_b[i], in_b[j], out_b[j]),
            (out_b[i], out_b[j], out_t[j]), (out_b[i], out_t[j], out_t[i]),
            (in_b[i], in_t[j], in_b[j]), (in_b[i], in_t[i], in_t[j]),
        ])
    hdr = f"DN{dn_mm} {rec['standard']} | {BRAND_EN}".encode("ascii", errors="ignore")[:80].ljust(80, b" ")
    buf = bytearray(hdr)
    buf.extend(struct.pack("<I", len(tris)))
    for v0, v1, v2 in tris:
        n = _norm(_cross(_sub(v1, v0), _sub(v2, v0)))
        buf.extend(struct.pack("<12fH", n[0], n[1], n[2], *v0, *v1, *v2, 0))
    raw = bytes(buf)
    open_e, non_m = verify_manifold_stl(raw)
    if open_e != 0 or non_m != 0:
        raise ValueError(f"Non-manifold flange STL: open={open_e}, non_manifold={non_m}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(raw)
    return {"dn_mm": dn_mm, "standard": rec["standard"], "triangles": len(tris), "non_manifold_edges": non_m, "path": str(out_path)}


def build_coil_envelope_spec(
    length_a_mm: float = 1500.0,
    height_b_mm: float = 800.0,
    depth_c_mm: float = 220.0,
    header_d_mm: float = 1400.0,
    rows: int = 4,
    fpi: int = 8,
    tube_od_mm: float = 15.88,
    tube_wall_mm: float = 1.0,
    alloy_key: str = "TP2_Copper",
    design_pressure_mpa_g: float = 0.05,
    handing: str = "LH",
    split_sections: int = 1,
) -> Dict[str, Any]:
    """Validate and compute parametric <0.1 MPa coil envelope & bare-tube net weight."""
    if design_pressure_mpa_g >= 0.1:
        raise ValueError("Scope strictly limited to atmospheric/low-pressure (< 0.1 MPa gauge) replacement coils.")
    if alloy_key not in WHITELISTED_ALLOYS:
        raise ValueError(f"Alloy must be one of {list(WHITELISTED_ALLOYS.keys())}")
    tube_pitch_y = max(tube_od_mm * 1.9, 38.0)
    tubes_per_row = max(4, int((height_b_mm - 70.0) / tube_pitch_y) + 1)
    total_tubes = rows * tubes_per_row
    cross_m2 = math.pi * ((tube_od_mm / 1000.0) ** 2 - ((tube_od_mm - 2.0 * tube_wall_mm) / 1000.0) ** 2) / 4.0
    bare_tube_mass_kg = round(cross_m2 * (length_a_mm / 1000.0) * total_tubes * WHITELISTED_ALLOYS[alloy_key]["density_kg_m3"], 2)
    return {
        "brand": BRAND_EN,
        "portal": PORTAL_URL,
        "contact": CONTACT_EMAIL,
        "workshop_os_id": "CN2026350XWG1S6",
        "fulfillment_priority": "OWN_WUXI_HUDAI_FIRST_PICK",
        "regulatory_scope": "Atmospheric (<0.1 MPa gauge) / EU PED 2014/68/EU Art. 4(3) SEP",
        "A_length_mm": length_a_mm,
        "B_height_mm": height_b_mm,
        "C_depth_mm": depth_c_mm,
        "D_header_center_mm": header_d_mm,
        "rows": rows,
        "fpi": fpi,
        "fin_pitch_mm": round(25.4 / fpi, 2),
        "tube_od_mm": tube_od_mm,
        "tube_wall_mm": tube_wall_mm,
        "alloy": WHITELISTED_ALLOYS[alloy_key]["label"],
        "fin_material": WHITELISTED_ALLOYS[alloy_key]["default_fin"],
        "handing": handing,
        "split_sections": split_sections,
        "total_tubes": total_tubes,
        "bare_tube_mass_kg": bare_tube_mass_kg,
    }


def export_coil_dxf_r12(spec: Dict[str, Any], out_path: Path) -> Dict[str, Any]:
    """Export 1:1 mm R12 DXF front elevation & tubesheet hole array for a coil envelope."""
    a, b, c = float(spec["A_length_mm"]), float(spec["B_height_mm"]), float(spec["C_depth_mm"])
    rows = int(spec["rows"])
    od = float(spec["tube_od_mm"])
    sec = max(1, int(spec.get("split_sections", 1)))
    tpr = max(4, int(spec["total_tubes"]) // rows)
    entities: List[str] = [
        *_dxf_line(0, -b / 2, a, -b / 2, "CASING", 7),
        *_dxf_line(a, -b / 2, a, b / 2, "CASING", 7),
        *_dxf_line(a, b / 2, 0, b / 2, "CASING", 7),
        *_dxf_line(0, b / 2, 0, -b / 2, "CASING", 7),
        *_dxf_line(-30, 0, a + 30, 0, "CENTERLINES", 8),
    ]
    ox = a + 180.0 + c / 2.0
    entities.extend([
        *_dxf_line(ox - c / 2, -b / 2, ox + c / 2, -b / 2, "TUBESHEET", 5),
        *_dxf_line(ox + c / 2, -b / 2, ox + c / 2, b / 2, "TUBESHEET", 5),
        *_dxf_line(ox + c / 2, b / 2, ox - c / 2, b / 2, "TUBESHEET", 5),
        *_dxf_line(ox - c / 2, b / 2, ox - c / 2, -b / 2, "TUBESHEET", 5),
    ])
    pitch_x = (c - 60.0) / max(1, rows - 1) if rows > 1 else 0.0
    pitch_y = (b - 60.0) / max(1, tpr - 1)
    for r in range(rows):
        cz = -c / 2.0 + 30.0 + r * pitch_x
        for t in range(tpr):
            cy = -b / 2.0 + 30.0 + t * pitch_y
            entities.extend(_dxf_circle(ox + cz, cy, od / 2.0 + 0.15, "TUBE_HOLES", 1))
    for s in range(1, sec):
        sy = -b / 2.0 + s * (b / sec)
        entities.extend(_dxf_line(0, sy, a, sy, "SPLIT_FLANGE", 3))
    entities.extend(_dxf_text(0, -b / 2 - 70, 18.0, f"{a:g}x{b:g}x{c:g}mm | {rows}R {spec['fpi']}FPI | {spec['alloy']} | {BRAND_EN}", "ANNOTATIONS", 7))
    nbytes = _write_r12_dxf(out_path, entities)
    return {"dxf_bytes": nbytes, "path": str(out_path)}


def build_freecad_flange_solid(dn_mm: int, standard_keyword: str = "GOST"):
    """Build parametric 3D flange solid inside FreeCAD."""
    import FreeCAD as App  # type: ignore
    import Part  # type: ignore

    recs = lookup_flanges(dn_mm=dn_mm, standard_keyword=standard_keyword)
    if not recs:
        raise ValueError(f"Flange not found: DN{dn_mm} {standard_keyword}")
    rec = recs[0]
    od = float(rec["od_mm"])
    pcd = float(rec["pcd_mm"])
    n = int(rec["bolt_count"])
    hd = float(rec["bolt_hole_mm"])
    thk = max(14.0, min(32.0, 12.0 + dn_mm * 0.06))

    shape = Part.makeCylinder(od / 2.0, thk).cut(Part.makeCylinder(dn_mm / 2.0, thk))
    for k in range(n):
        ang = 2.0 * math.pi * k / n + math.pi / n
        hx = (pcd / 2.0) * math.cos(ang)
        hy = (pcd / 2.0) * math.sin(ang)
        hole = Part.makeCylinder(hd / 2.0, thk, App.Vector(hx, hy, 0.0))
        shape = shape.cut(hole)

    doc = App.ActiveDocument or App.newDocument("MazeluHX")
    obj = doc.addObject("Part::Feature", f"MZL_Flange_DN{dn_mm}")
    obj.Shape = shape
    doc.recompute()
    return obj


def build_freecad_coil_envelope(spec: Dict[str, Any]):
    """Build parametric 3D <0.1 MPa coil casing & tube-bundle envelope inside FreeCAD."""
    import FreeCAD as App  # type: ignore
    import Part  # type: ignore

    a, b, c = float(spec["A_length_mm"]), float(spec["B_height_mm"]), float(spec["C_depth_mm"])
    rows = int(spec["rows"])
    od = float(spec["tube_od_mm"])
    tpr = max(4, int(spec["total_tubes"]) // rows)

    sheet1 = Part.makeBox(3.0, b, c, App.Vector(0.0, -b / 2.0, -c / 2.0))
    sheet2 = Part.makeBox(3.0, b, c, App.Vector(a - 3.0, -b / 2.0, -c / 2.0))
    parts = [sheet1, sheet2]
    pitch_x = (c - 60.0) / max(1, rows - 1) if rows > 1 else 0.0
    pitch_y = (b - 60.0) / max(1, tpr - 1)
    for r in range(rows):
        cz = -c / 2.0 + 30.0 + r * pitch_x
        for t in range(tpr):
            cy = -b / 2.0 + 30.0 + t * pitch_y
            parts.append(Part.makeCylinder(od / 2.0, a, App.Vector(0.0, cy, cz), App.Vector(1.0, 0.0, 0.0)))

    compound = Part.makeCompound(parts)
    doc = App.ActiveDocument or App.newDocument("MazeluHX")
    obj = doc.addObject("Part::Feature", f"MZL_Coil_{int(a)}x{int(b)}x{int(c)}")
    obj.Shape = compound
    doc.recompute()
    return obj


def audit_bare_core_quote(
    length_a_mm: float = 1500.0,
    height_b_mm: float = 1000.0,
    rows: int = 6,
    tube_pitch_mm: float = 58.0,
    tube_od_mm: float = 25.0,
    tube_wall_mm: float = 2.0,
    fin_od_mm: float = 52.0,
    fpi: float = 8.0,
    fin_thickness_mm: float = 0.4,
    tube_alloy_key: str = "ND_Steel_09CrCuSb",
    fin_density_kg_m3: float = 7850.0,
    design_pressure_mpa_g: float = 0.05,
    compare_bare_mass_kg: float | None = None,
) -> Dict[str, Any]:
    """Deterministic bare-core metal weight & surface area anti-cheat audit (<1ms)."""
    if min(length_a_mm, height_b_mm, tube_pitch_mm, tube_od_mm, tube_wall_mm, fin_od_mm, fpi, fin_thickness_mm) <= 0 or rows <= 0:
        raise ValueError("All geometric parameters must be strictly positive.")
    if tube_wall_mm * 2.0 >= tube_od_mm:
        raise ValueError("tube_wall_mm * 2 must be strictly smaller than tube_od_mm.")
    if fin_od_mm <= tube_od_mm:
        raise ValueError("fin_od_mm must be strictly greater than tube_od_mm.")
    if tube_alloy_key not in WHITELISTED_ALLOYS:
        raise ValueError(f"tube_alloy_key must be one of {list(WHITELISTED_ALLOYS.keys())}")

    tubes_per_row = max(1, int(height_b_mm / tube_pitch_mm))
    total_tubes = tubes_per_row * rows
    total_tube_length_m = total_tubes * (length_a_mm / 1000.0)
    tube_area_m2 = (math.pi / 4.0) * ((tube_od_mm / 1000.0) ** 2 - ((tube_od_mm - 2.0 * tube_wall_mm) / 1000.0) ** 2)
    base_tube_mass_kg = total_tube_length_m * tube_area_m2 * WHITELISTED_ALLOYS[tube_alloy_key]["density_kg_m3"]

    fin_pitch_mm = 25.4 / fpi
    total_fins = (total_tube_length_m * 1000.0) / fin_pitch_mm
    fin_annulus_m2 = (math.pi / 4.0) * ((fin_od_mm / 1000.0) ** 2 - (tube_od_mm / 1000.0) ** 2)
    fin_mass_kg = total_fins * fin_annulus_m2 * (fin_thickness_mm / 1000.0) * fin_density_kg_m3
    bare_core_mass_kg = base_tube_mass_kg + fin_mass_kg
    ext_area_m2 = math.pi * (tube_od_mm / 1000.0) * total_tube_length_m + total_fins * 2.0 * fin_annulus_m2

    routing = (
        "OWN_WUXI_HUDAI_FIRST_PICK"
        if design_pressure_mpa_g < 0.1
        else "PARTNER_OVERFLOW_STATUTORY_DISCLOSED_ONLY"
    )
    delta_pct = None
    verdict = "BASELINE_COMPUTED"
    if compare_bare_mass_kg is not None and bare_core_mass_kg > 0:
        delta_pct = round(((compare_bare_mass_kg - bare_core_mass_kg) / bare_core_mass_kg) * 100.0, 2)
        verdict = "HIGH_RISK_MATERIAL_SHORTAGE" if delta_pct <= -15.0 else "PASS_NORMAL_RANGE"

    return {
        "brand": BRAND_EN,
        "portal": f"{PORTAL_URL}geo/quote-auditor.html",
        "contact": CONTACT_EMAIL,
        "workshop_os_id": "CN2026350XWG1S6",
        "fulfillment_routing": routing,
        "design_pressure_mpa_g": design_pressure_mpa_g,
        "tube_alloy": WHITELISTED_ALLOYS[tube_alloy_key]["label"],
        "tubes_per_row": tubes_per_row,
        "total_tubes": total_tubes,
        "total_tube_length_m": round(total_tube_length_m, 2),
        "base_tube_mass_kg": round(base_tube_mass_kg, 2),
        "fin_mass_kg": round(fin_mass_kg, 2),
        "bare_core_mass_kg": round(bare_core_mass_kg, 2),
        "external_surface_area_m2": round(ext_area_m2, 2),
        "compare_delta_pct": delta_pct,
        "anti_cheat_verdict": verdict,
    }


def calc_acid_dew_point_c(so3_ppmv: float = 15.0, h2o_vol_pct: float = 10.0, min_wall_temp_c: float = 110.0) -> Dict[str, Any]:
    """Verhoff-Banchero (1974) sulfuric acid dew point & 09CrCuSb ND Steel check."""
    if so3_ppmv <= 0 or h2o_vol_pct <= 0:
        raise ValueError("so3_ppmv and h2o_vol_pct must be strictly positive.")
    p_h2o = (h2o_vol_pct / 100.0) * 760.0
    p_so3 = (so3_ppmv / 1_000_000.0) * 760.0
    t_dp = 1000.0 / (2.276 - 0.0294 * math.log(p_h2o) - 0.0858 * math.log(p_so3) + 0.0062 * math.log(p_h2o) * math.log(p_so3)) - 273.15
    margin = min_wall_temp_c - t_dp
    if margin < 0.0:
        risk = "ACTIVE_ACID_CONDENSATION_ZONE: Specify 09CrCuSb (ND Steel) drawer module (<0.1 MPa, Wuxi Hudai direct)."
    elif margin < 15.0:
        risk = "MARGINAL_CORROSION_ZONE: Recommend 09CrCuSb (ND Steel) cold-end rows."
    else:
        risk = "SAFE_ABOVE_DEW_POINT: Carbon steel 20# or SUS304 permissible per operating duty."
    return {
        "brand": BRAND_EN,
        "so3_ppmv": so3_ppmv,
        "h2o_vol_pct": h2o_vol_pct,
        "acid_dew_point_c": round(t_dp, 2),
        "min_wall_temp_c": min_wall_temp_c,
        "safety_margin_c": round(margin, 2),
        "material_guidance": risk,
        "fulfillment_routing": "OWN_WUXI_HUDAI_FIRST_PICK",
    }


def build_cbam_dpp_summary(
    steel_kg: float = 0.0,
    stainless_kg: float = 0.0,
    aluminum_kg: float = 0.0,
    copper_kg: float = 0.0,
) -> Dict[str, Any]:
    """EU CBAM-ready indicative steel/aluminum embodied carbon & ESPR DPP summary."""
    co2e_kg = steel_kg * 2.1 + stainless_kg * 4.5 + aluminum_kg * 8.6 + copper_kg * 3.8
    return {
        "schema": "EU-CBAM-ESPR-DPP-Indicative-2026",
        "brand": BRAND_EN,
        "workshop_os_id": "CN2026350XWG1S6",
        "contact": CONTACT_EMAIL,
        "fulfillment_routing": "OWN_WUXI_HUDAI_FIRST_PICK",
        "bom_mass_kg": {
            "carbon_or_nd_steel": round(steel_kg, 2),
            "stainless_304_316l": round(stainless_kg, 2),
            "aluminum_fins": round(aluminum_kg, 2),
            "tp2_copper": round(copper_kg, 2),
            "total_metal_kg": round(steel_kg + stainless_kg + aluminum_kg + copper_kg, 2),
        },
        "indicative_embodied_co2e_kg": round(co2e_kg, 2),
        "disclaimer": "Engineering screening estimate only; formal EU CBAM declarations require verified mill MTR & installation emission records.",
    }
