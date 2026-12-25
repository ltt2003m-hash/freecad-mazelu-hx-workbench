"""Pure-Python parametric flange & atmospheric (<0.1 MPa) coil engineering models.

Runs headlessly in standard Python 3.9+ without external dependencies and powers
the FreeCAD FeaturePython objects and task panels. Produces neutral engineering
results without vendor promotion embedded in exported CAD or calculation outputs.
"""

from __future__ import annotations

import math
import struct
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .flange_data import lookup_flanges

WHITELISTED_ALLOYS: Dict[str, Dict[str, Any]] = {
    "TP2_Copper": {
        "label": "TP2 Copper",
        "density_kg_m3": 8960.0,
        "default_fin": "Aluminum_1100",
    },
    "SUS304": {
        "label": "SUS304",
        "density_kg_m3": 7930.0,
        "default_fin": "Aluminum_1100",
    },
    "SUS316L": {
        "label": "SUS316L",
        "density_kg_m3": 7980.0,
        "default_fin": "SUS316L",
    },
    "CarbonSteel_20": {
        "label": "Carbon Steel 20#",
        "density_kg_m3": 7850.0,
        "default_fin": "Aluminum_1100",
    },
    "ND_Steel_09CrCuSb": {
        "label": "09CrCuSb (ND Steel)",
        "density_kg_m3": 7850.0,
        "default_fin": "09CrCuSb (ND Steel)",
    },
}

FIN_MATERIAL_DENSITIES: Dict[str, float] = {
    "Aluminum_1100": 2700.0,
    "TP2_Copper": 8960.0,
    "SUS304": 7930.0,
    "SUS316L": 7980.0,
    "CarbonSteel_20": 7850.0,
    "ND_Steel_09CrCuSb": 7850.0,
}

Vec3 = Tuple[float, float, float]
Tri = Tuple[Vec3, Vec3, Vec3]


def _require_positive_finite(value: float, name: str) -> float:
    if isinstance(value, bool) or not math.isfinite(float(value)) or float(value) <= 0.0:
        raise ValueError(f"{name} must be a finite number greater than zero (got {value!r}).")
    return float(value)


def _require_positive_int(value: Any, name: str, min_val: int = 1) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be an integer >= {min_val} (got boolean).")
    num = float(value)
    if not math.isfinite(num) or int(num) != num or int(num) < min_val:
        raise ValueError(f"{name} must be an integer >= {min_val} (got {value!r}).")
    return int(num)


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
    return [
        "0",
        "LINE",
        "8",
        layer,
        "62",
        str(color),
        "10",
        f"{x1:.4f}",
        "20",
        f"{y1:.4f}",
        "30",
        "0.0",
        "11",
        f"{x2:.4f}",
        "21",
        f"{y2:.4f}",
        "31",
        "0.0",
    ]


def _dxf_circle(cx: float, cy: float, r: float, layer: str, color: int) -> List[str]:
    return [
        "0",
        "CIRCLE",
        "8",
        layer,
        "62",
        str(color),
        "10",
        f"{cx:.4f}",
        "20",
        f"{cy:.4f}",
        "30",
        "0.0",
        "40",
        f"{r:.4f}",
    ]


def _dxf_text(x: float, y: float, h: float, text: str, layer: str, color: int) -> List[str]:
    safe = (
        text.replace("\n", " ")
        .replace("\r", " ")
        .encode("ascii", errors="replace")
        .decode("ascii")
    )
    return [
        "0",
        "TEXT",
        "8",
        layer,
        "62",
        str(color),
        "10",
        f"{x:.4f}",
        "20",
        f"{y:.4f}",
        "30",
        "0.0",
        "40",
        f"{h:.4f}",
        "1",
        safe,
    ]


def _compute_dxf_extents_and_layers(
    entities: Sequence[str],
) -> Tuple[Tuple[float, float], Tuple[float, float], List[Tuple[str, int, str]]]:
    """Scan entity group/value pairs for bounding box ($EXTMIN/$EXTMAX) and declared layers."""
    xs: List[float] = []
    ys: List[float] = []
    layer_colors: Dict[str, int] = {"0": 7}
    pairs = [(entities[i], entities[i + 1]) for i in range(0, len(entities) - 1, 2)]
    idx = 0
    while idx < len(pairs):
        code, val = pairs[idx]
        if code == "0":
            ent_layer: Optional[str] = None
            ent_color = 7
            cx: Optional[float] = None
            cy: Optional[float] = None
            radius: Optional[float] = None
            j = idx + 1
            while j < len(pairs) and pairs[j][0] != "0":
                ec, ev = pairs[j]
                if ec == "8":
                    ent_layer = ev
                elif ec == "62":
                    ent_color = int(ev)
                elif ec == "10":
                    cx = float(ev)
                    xs.append(cx)
                elif ec == "20":
                    cy = float(ev)
                    ys.append(cy)
                elif ec == "11":
                    xs.append(float(ev))
                elif ec == "21":
                    ys.append(float(ev))
                elif ec == "40":
                    radius = float(ev)
                j += 1
            if val == "CIRCLE" and cx is not None and cy is not None and radius is not None:
                xs.extend([cx - radius, cx + radius])
                ys.extend([cy - radius, cy + radius])
            if ent_layer is not None and ent_layer not in layer_colors:
                layer_colors[ent_layer] = ent_color
            idx = j
            continue
        idx += 1

    min_x = min(xs) if xs else -100.0
    min_y = min(ys) if ys else -100.0
    max_x = max(xs) if xs else 100.0
    max_y = max(ys) if ys else 100.0
    layers: List[Tuple[str, int, str]] = []
    for lname, lcol in layer_colors.items():
        ltype = "DASHDOT" if "CENTER" in lname.upper() or "PCD" in lname.upper() else "CONTINUOUS"
        layers.append((lname, lcol, ltype))
    return (min_x, min_y), (max_x, max_y), layers


def _write_r12_dxf(path: Path, entities: Sequence[str]) -> int:
    """Write strict AutoCAD R12 (AC1009) pure-ASCII DXF in millimeter units."""
    path.parent.mkdir(parents=True, exist_ok=True)
    (min_x, min_y), (max_x, max_y), layers = _compute_dxf_extents_and_layers(entities)
    lines = [
        "0",
        "SECTION",
        "2",
        "HEADER",
        "9",
        "$ACADVER",
        "1",
        "AC1009",
        "9",
        "$MEASUREMENT",
        "70",
        "1",
        "9",
        "$LUNITS",
        "70",
        "2",
        "9",
        "$EXTMIN",
        "10",
        f"{min_x:.3f}",
        "20",
        f"{min_y:.3f}",
        "30",
        "0.0",
        "9",
        "$EXTMAX",
        "10",
        f"{max_x:.3f}",
        "20",
        f"{max_y:.3f}",
        "30",
        "0.0",
        "0",
        "ENDSEC",
        "0",
        "SECTION",
        "2",
        "TABLES",
        "0",
        "TABLE",
        "2",
        "LTYPE",
        "70",
        "2",
        "0",
        "LTYPE",
        "2",
        "CONTINUOUS",
        "70",
        "0",
        "3",
        "Solid line",
        "72",
        "65",
        "73",
        "0",
        "40",
        "0.0",
        "0",
        "LTYPE",
        "2",
        "DASHDOT",
        "70",
        "0",
        "3",
        "Center line ____ . ____ . ____",
        "72",
        "65",
        "73",
        "4",
        "40",
        "18.0",
        "49",
        "10.0",
        "49",
        "-3.0",
        "49",
        "2.0",
        "49",
        "-3.0",
        "0",
        "ENDTAB",
        "0",
        "TABLE",
        "2",
        "LAYER",
        "70",
        str(len(layers)),
    ]
    for lname, lcol, ltype in layers:
        lines.extend(["0", "LAYER", "2", lname, "70", "0", "62", str(lcol), "6", ltype])
    lines.extend(
        [
            "0",
            "ENDTAB",
            "0",
            "ENDSEC",
            "0",
            "SECTION",
            "2",
            "BLOCKS",
            "0",
            "ENDSEC",
            "0",
            "SECTION",
            "2",
            "ENTITIES",
            *entities,
            "0",
            "ENDSEC",
            "0",
            "EOF",
        ]
    )
    payload = ("\n".join(lines) + "\n").encode("ascii", errors="strict")
    path.write_bytes(payload)
    return path.stat().st_size


def verify_manifold_stl(raw: bytes) -> Tuple[int, int]:
    """Return (open_edges, non_manifold_edges) for a Binary STL payload."""
    tri_n = struct.unpack("<I", raw[80:84])[0]
    edges: Counter[Tuple[Vec3, Vec3]] = Counter()
    for i in range(tri_n):
        off = 84 + i * 50 + 12
        v = struct.unpack("<9f", raw[off : off + 36])
        p0, p1, p2 = (v[0], v[1], v[2]), (v[3], v[4], v[5]), (v[6], v[7], v[8])
        for a, b in ((p0, p1), (p1, p2), (p2, p0)):
            edges[(a, b) if a <= b else (b, a)] += 1
    return sum(1 for c in edges.values() if c == 1), sum(1 for c in edges.values() if c != 2)


def stl_euler_characteristic(raw: bytes) -> int:
    """Compute Euler characteristic V - E + F of a Binary STL mesh.

    For a watertight flange plate with 1 central bore and N bolt holes (genus g = N + 1),
    chi = 2 - 2*(N + 1) = -2*N.
    """
    tri_n = struct.unpack("<I", raw[80:84])[0]
    verts = set()
    edges = set()
    for i in range(tri_n):
        off = 84 + i * 50 + 12
        v = struct.unpack("<9f", raw[off : off + 36])
        p0, p1, p2 = (v[0], v[1], v[2]), (v[3], v[4], v[5]), (v[6], v[7], v[8])
        verts.update((p0, p1, p2))
        for a, b in ((p0, p1), (p1, p2), (p2, p0)):
            edges.add((a, b) if a <= b else (b, a))
    return len(verts) - len(edges) + tri_n


def export_flange_dxf_r12(
    dn_mm: int, out_path: Path, standard_keyword: Optional[str] = None
) -> Dict[str, Any]:
    """Export neutral 1:1 mm R12 DXF for a single flange standard or 5-standard overlay."""
    recs = lookup_flanges(dn_mm=dn_mm, standard_keyword=standard_keyword)
    if not recs:
        raise ValueError(f"No flange record found for DN{dn_mm} ({standard_keyword})")
    color_map = {"HG": 5, "EN": 7, "ANSI": 30, "JIS": 3, "GOST": 1}
    max_od = max(float(r["od_mm"]) for r in recs)
    ext = max_od * 0.62
    entities: List[str] = [
        *_dxf_line(-ext, 0.0, ext, 0.0, "CENTERLINES", 8),
        *_dxf_line(0.0, -ext, 0.0, ext, "CENTERLINES", 8),
    ]
    for r in recs:
        tag = next((k for k in color_map if k in r["standard"].upper()), "EN")
        col = color_map[tag]
        od = float(r["od_mm"])
        pcd = float(r["pcd_mm"])
        bore = float(r["bore_mm"])
        n = int(r["bolt_count"])
        hd = float(r["bolt_hole_mm"])
        entities.extend(_dxf_circle(0.0, 0.0, bore / 2.0, f"FLANGE_{tag}_BORE", col))
        entities.extend(_dxf_circle(0.0, 0.0, od / 2.0, f"FLANGE_{tag}_OD", col))
        entities.extend(_dxf_circle(0.0, 0.0, pcd / 2.0, f"FLANGE_{tag}_PCD", col))
        for k in range(n):
            ang = 2.0 * math.pi * k / n + math.pi / n
            cx = (pcd / 2.0) * math.cos(ang)
            cy = (pcd / 2.0) * math.sin(ang)
            entities.extend(_dxf_circle(cx, cy, hd / 2.0, f"FLANGE_{tag}_HOLES", col))

    if len(recs) == 1:
        r0 = recs[0]
        label = (
            f"DN{dn_mm} {r0['standard']} {r0['pressure_class']} | "
            f"OD {r0['od_mm']:g} PCD {r0['pcd_mm']:g} "
            f"{r0['bolt_count']}xD{r0['bolt_hole_mm']:g} BORE {r0['bore_mm']:g} "
            f"THK {r0['thickness_mm']:g} mm (REFERENCE ENVELOPE 1:1 mm)"
        )
    else:
        label = f"DN{dn_mm} 5-STANDARD OVERLAY (HG/EN/ANSI/JIS/GOST) 1:1 mm REFERENCE ENVELOPE"
    entities.extend(
        _dxf_text(-max_od * 0.55, -max_od * 0.68, max(4.5, max_od * 0.022), label, "ANNOTATIONS", 7)
    )
    nbytes = _write_r12_dxf(out_path, entities)
    return {
        "dn_mm": dn_mm,
        "standards": [r["standard"] for r in recs],
        "dxf_bytes": nbytes,
        "path": str(out_path),
    }


def _pack_pt(x: float, y: float, z: float) -> Vec3:
    """Round coordinates to single-precision float32 so shared vertices match identically in STL."""
    return struct.unpack("<3f", struct.pack("<3f", x, y, z))


def export_flange_stl_binary(
    dn_mm: int,
    standard_keyword: str,
    out_path: Path,
    hole_segments: int = 16,
    bore_mm_override: Optional[float] = None,
    thickness_mm_override: Optional[float] = None,
) -> Dict[str, Any]:
    """Export a watertight closed-manifold Binary STL flange plate WITH through bolt holes.

    Uses cyclic N-sector decomposition where each bolt sector maps an M-vertex bolt hole
    loop bijectively onto an M-vertex sector boundary loop (outer arc, radial seam +,
    inner bore arc, radial seam -). Shared seam vertices are computed directly from the
    shared global sector angle so adjacent sectors weld with zero open or non-manifold edges.
    """
    if hole_segments < 8 or hole_segments % 4 != 0:
        raise ValueError("hole_segments must be a multiple of 4 and >= 8.")
    recs = lookup_flanges(dn_mm=dn_mm, standard_keyword=standard_keyword)
    if not recs:
        raise ValueError(f"No flange record found for DN{dn_mm} ({standard_keyword})")
    rec = recs[0]

    r_out = float(rec["od_mm"]) / 2.0
    r_pcd = float(rec["pcd_mm"]) / 2.0
    n_bolts = int(rec["bolt_count"])
    r_hole = float(rec["bolt_hole_mm"]) / 2.0
    bore_mm = (
        _require_positive_finite(bore_mm_override, "bore_mm_override")
        if bore_mm_override is not None
        else _require_positive_finite(rec["bore_mm"], "bore_mm")
    )
    thk = (
        _require_positive_finite(thickness_mm_override, "thickness_mm_override")
        if thickness_mm_override is not None
        else _require_positive_finite(rec["thickness_mm"], "thickness_mm")
    )
    r_in = bore_mm / 2.0

    if not (r_in < r_pcd - r_hole and r_pcd + r_hole < r_out):
        raise ValueError(
            f"Invalid flange geometry: bore={bore_mm}, pcd={rec['pcd_mm']}, "
            f"hole={rec['bolt_hole_mm']}, od={rec['od_mm']}."
        )
    if r_hole >= r_pcd * math.sin(math.pi / n_bolts):
        raise ValueError("Bolt holes overlap adjacent sector boundaries.")

    q = hole_segments // 4  # subdivisions per sector side
    sector_span = 2.0 * math.pi / n_bolts
    tris: List[Tri] = []

    def radial_pt(seam_idx: int, step_from_in: int, z: float) -> Vec3:
        """Compute canonical vertex on the radial seam between sector (seam_idx-1) and seam_idx."""
        ang = (seam_idx % n_bolts) * sector_span
        t = step_from_in / q
        r = r_in + (r_out - r_in) * t
        return _pack_pt(r * math.cos(ang), r * math.sin(ang), z)

    def arc_pt(sector_idx: int, step: int, radius: float, z: float) -> Vec3:
        """Compute canonical vertex on outer or inner circular arc for sector_idx."""
        if step == 0:
            ang = (sector_idx % n_bolts) * sector_span
        elif step == q:
            ang = ((sector_idx + 1) % n_bolts) * sector_span
        else:
            ang = (sector_idx + step / q) * sector_span
        return _pack_pt(radius * math.cos(ang), radius * math.sin(ang), z)

    for k in range(n_bolts):
        center_ang = (k + 0.5) * sector_span
        cos_c = math.cos(center_ang)
        sin_c = math.sin(center_ang)

        # Build CCW outer boundary ring of sector k (length = hole_segments = 4*q):
        # [0..q-1]: outer arc from seam k to seam k+1
        # [q..2q-1]: radial seam k+1 from r_out inward to r_in
        # [2q..3q-1]: inner bore arc from seam k+1 back to seam k
        # [3q..4q-1]: radial seam k from r_in outward to r_out
        bound_bot: List[Vec3] = []
        bound_top: List[Vec3] = []
        for s in range(q):
            bound_bot.append(arc_pt(k, s, r_out, 0.0))
            bound_top.append(arc_pt(k, s, r_out, thk))
        for s in range(q):
            step_from_in = q - s
            bound_bot.append(radial_pt(k + 1, step_from_in, 0.0))
            bound_top.append(radial_pt(k + 1, step_from_in, thk))
        for s in range(q):
            bound_bot.append(arc_pt(k, q - s, r_in, 0.0))
            bound_top.append(arc_pt(k, q - s, r_in, thk))
        for s in range(q):
            bound_bot.append(radial_pt(k, s, 0.0))
            bound_top.append(radial_pt(k, s, thk))

        # Build CCW bolt-hole ring aligned to the 4 boundary segments:
        # j=0 starts at local angle -pi/4 (facing outer-bottom corner of sector)
        hole_bot: List[Vec3] = []
        hole_top: List[Vec3] = []
        for j in range(hole_segments):
            phi = -math.pi / 4.0 + 2.0 * math.pi * j / hole_segments
            lx = r_pcd + r_hole * math.cos(phi)
            ly = r_hole * math.sin(phi)
            gx = lx * cos_c - ly * sin_c
            gy = lx * sin_c + ly * cos_c
            hole_bot.append(_pack_pt(gx, gy, 0.0))
            hole_top.append(_pack_pt(gx, gy, thk))

        # Top face (+Z normal) and bottom face (-Z normal)
        for j in range(hole_segments):
            jn = (j + 1) % hole_segments
            tris.append((hole_top[j], bound_top[j], bound_top[jn]))
            tris.append((hole_top[j], bound_top[jn], hole_top[jn]))
            tris.append((hole_bot[j], bound_bot[jn], bound_bot[j]))
            tris.append((hole_bot[j], hole_bot[jn], bound_bot[jn]))

        # Outer cylindrical wall (outward normal): indices 0..q-1 -> next index 1..q
        for s in range(q):
            sn = s + 1
            tris.append((bound_bot[s], bound_bot[sn], bound_top[sn]))
            tris.append((bound_bot[s], bound_top[sn], bound_top[s]))

        # Inner bore wall (inward normal toward origin): indices 2q..3q-1 -> next index 2q+1..3q
        for s in range(2 * q, 3 * q):
            sn = s + 1
            tris.append((bound_bot[s], bound_bot[sn], bound_top[sn]))
            tris.append((bound_bot[s], bound_top[sn], bound_top[s]))

        # Bolt-hole inner wall (normal pointing inward toward bolt center)
        for j in range(hole_segments):
            jn = (j + 1) % hole_segments
            tris.append((hole_bot[j], hole_top[jn], hole_bot[jn]))
            tris.append((hole_bot[j], hole_top[j], hole_top[jn]))

    hdr_text = (
        f"DN{dn_mm} {rec['standard']} {rec['pressure_class']} "
        f"OD{rec['od_mm']:g} PCD{rec['pcd_mm']:g} {n_bolts}xD{rec['bolt_hole_mm']:g}"
    )
    hdr = hdr_text.encode("ascii", errors="ignore")[:80].ljust(80, b" ")
    buf = bytearray(hdr)
    buf.extend(struct.pack("<I", len(tris)))
    for v0, v1, v2 in tris:
        n = _norm(_cross(_sub(v1, v0), _sub(v2, v0)))
        buf.extend(struct.pack("<12fH", n[0], n[1], n[2], *v0, *v1, *v2, 0))
    raw = bytes(buf)
    open_e, non_m = verify_manifold_stl(raw)
    chi = stl_euler_characteristic(raw)
    if open_e != 0 or non_m != 0:
        raise ValueError(f"Non-manifold flange STL: open={open_e}, non_manifold={non_m}")
    if chi != -2 * n_bolts:
        raise ValueError(f"Unexpected topology Euler characteristic: got {chi}, expected {-2 * n_bolts}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(raw)
    return {
        "dn_mm": dn_mm,
        "standard": rec["standard"],
        "bolt_count": n_bolts,
        "bore_mm": bore_mm,
        "thickness_mm": thk,
        "triangles": len(tris),
        "open_edges": open_e,
        "non_manifold_edges": non_m,
        "euler_characteristic": chi,
        "path": str(out_path),
    }


def build_coil_envelope_spec(
    length_a_mm: float = 1500.0,
    height_b_mm: float = 800.0,
    depth_c_mm: float = 220.0,
    header_d_mm: float = 680.0,
    rows: int = 4,
    fpi: int = 8,
    tube_od_mm: float = 15.88,
    tube_wall_mm: float = 1.0,
    alloy_key: str = "TP2_Copper",
    design_pressure_mpa_g: float = 0.05,
    handing: str = "LH",
    split_sections: int = 1,
) -> Dict[str, Any]:
    """Validate inputs and compute a parametric <0.1 MPa coil envelope specification."""
    length_a_mm = _require_positive_finite(length_a_mm, "length_a_mm")
    height_b_mm = _require_positive_finite(height_b_mm, "height_b_mm")
    depth_c_mm = _require_positive_finite(depth_c_mm, "depth_c_mm")
    header_d_mm = _require_positive_finite(header_d_mm, "header_d_mm")
    tube_od_mm = _require_positive_finite(tube_od_mm, "tube_od_mm")
    tube_wall_mm = _require_positive_finite(tube_wall_mm, "tube_wall_mm")

    rows = _require_positive_int(rows, "rows", min_val=1)
    fpi = _require_positive_int(fpi, "fpi", min_val=1)
    split_sections = _require_positive_int(split_sections, "split_sections", min_val=1)

    if isinstance(design_pressure_mpa_g, bool) or not math.isfinite(float(design_pressure_mpa_g)):
        raise ValueError("design_pressure_mpa_g must be a finite number.")
    if design_pressure_mpa_g < 0.0 or design_pressure_mpa_g >= 0.1:
        raise ValueError(
            "design_pressure_mpa_g must satisfy 0.0 <= P < 0.1 MPa gauge "
            "(scope is strictly limited to atmospheric/low-pressure non-statutory coils)."
        )
    if alloy_key not in WHITELISTED_ALLOYS:
        raise ValueError(f"alloy_key must be one of {list(WHITELISTED_ALLOYS.keys())}")
    handing_norm = handing.strip().upper()
    if handing_norm not in ("LH", "RH"):
        raise ValueError("handing must be 'LH' or 'RH'.")
    if tube_wall_mm * 2.0 >= tube_od_mm:
        raise ValueError("tube_wall_mm * 2 must be strictly smaller than tube_od_mm.")
    if header_d_mm >= height_b_mm:
        raise ValueError(
            f"header_d_mm ({header_d_mm} mm) must be strictly smaller than height_b_mm ({height_b_mm} mm)."
        )

    edge_margin_y = max(25.0, tube_od_mm)
    usable_height = height_b_mm - 2.0 * edge_margin_y
    if usable_height < tube_od_mm:
        raise ValueError(
            f"height_b_mm ({height_b_mm} mm) is too small for tube_od_mm ({tube_od_mm} mm)."
        )
    tube_pitch_y = max(tube_od_mm * 1.9, 32.0)
    tubes_per_row = max(1, int((usable_height + 1e-6) // tube_pitch_y) + 1)
    if tubes_per_row > 1:
        actual_pitch_y = usable_height / (tubes_per_row - 1)
        if actual_pitch_y <= tube_od_mm * 1.1:
            raise ValueError(
                f"Computed vertical tube pitch ({actual_pitch_y:.1f} mm) causes tube interference."
            )
    else:
        actual_pitch_y = usable_height

    edge_margin_x = max(25.0, tube_od_mm)
    usable_depth = depth_c_mm - 2.0 * edge_margin_x
    if rows > 1:
        actual_pitch_x = usable_depth / (rows - 1)
        if actual_pitch_x <= tube_od_mm * 1.1:
            raise ValueError(
                f"depth_c_mm ({depth_c_mm} mm) is too shallow for {rows} rows of OD {tube_od_mm} mm tubes."
            )
    elif usable_depth < tube_od_mm:
        raise ValueError(
            f"depth_c_mm ({depth_c_mm} mm) is too shallow for tube_od_mm ({tube_od_mm} mm)."
        )
    else:
        actual_pitch_x = usable_depth

    total_tubes = rows * tubes_per_row
    cross_m2 = (
        math.pi
        * ((tube_od_mm / 1000.0) ** 2 - ((tube_od_mm - 2.0 * tube_wall_mm) / 1000.0) ** 2)
        / 4.0
    )
    bare_tube_mass_kg = round(
        cross_m2 * (length_a_mm / 1000.0) * total_tubes * WHITELISTED_ALLOYS[alloy_key]["density_kg_m3"],
        2,
    )
    return {
        "regulatory_scope": "Atmospheric/low-pressure (<0.1 MPa gauge) / EU PED 2014/68/EU Art. 4(3) SEP",
        "geometry_note": (
            "Envelope reference model (hollow tubes, headers, casing, split dividers; "
            "fins represented analytically)."
        ),
        "A_length_mm": length_a_mm,
        "B_height_mm": height_b_mm,
        "C_depth_mm": depth_c_mm,
        "D_header_center_mm": header_d_mm,
        "rows": rows,
        "fpi": fpi,
        "fin_pitch_mm": round(25.4 / fpi, 2),
        "tube_od_mm": tube_od_mm,
        "tube_wall_mm": tube_wall_mm,
        "tube_pitch_y_mm": round(actual_pitch_y, 2),
        "tube_pitch_x_mm": round(actual_pitch_x, 2),
        "alloy_key": alloy_key,
        "alloy": WHITELISTED_ALLOYS[alloy_key]["label"],
        "fin_material": WHITELISTED_ALLOYS[alloy_key]["default_fin"],
        "design_pressure_mpa_g": float(design_pressure_mpa_g),
        "handing": handing_norm,
        "split_sections": split_sections,
        "tubes_per_row": tubes_per_row,
        "total_tubes": total_tubes,
        "bare_tube_mass_kg": bare_tube_mass_kg,
    }


def export_coil_dxf_r12(spec: Dict[str, Any], out_path: Path) -> Dict[str, Any]:
    """Export neutral 1:1 mm R12 DXF front elevation (with header stubs) & tubesheet hole array."""
    a = _require_positive_finite(spec["A_length_mm"], "A_length_mm")
    b = _require_positive_finite(spec["B_height_mm"], "B_height_mm")
    c = _require_positive_finite(spec["C_depth_mm"], "C_depth_mm")
    d_hdr = _require_positive_finite(spec["D_header_center_mm"], "D_header_center_mm")
    rows = _require_positive_int(spec["rows"], "rows", min_val=1)
    od = _require_positive_finite(spec["tube_od_mm"], "tube_od_mm")
    sec = _require_positive_int(spec.get("split_sections", 1), "split_sections", min_val=1)
    handing_raw = spec.get("handing")
    if not isinstance(handing_raw, str):
        raise ValueError("handing must be 'LH' or 'RH'.")
    handing = handing_raw.strip().upper()
    if handing not in ("LH", "RH"):
        raise ValueError(f"handing must be 'LH' or 'RH' (got {handing_raw!r}).")
    tpr = _require_positive_int(
        spec.get("tubes_per_row", max(1, int(spec["total_tubes"]) // rows)),
        "tubes_per_row",
        min_val=1,
    )

    entities: List[str] = [
        *_dxf_line(0.0, -b / 2.0, a, -b / 2.0, "CASING", 7),
        *_dxf_line(a, -b / 2.0, a, b / 2.0, "CASING", 7),
        *_dxf_line(a, b / 2.0, 0.0, b / 2.0, "CASING", 7),
        *_dxf_line(0.0, b / 2.0, 0.0, -b / 2.0, "CASING", 7),
        *_dxf_line(-30.0, 0.0, a + 30.0, 0.0, "CENTERLINES", 8),
    ]

    # Header connection stubs reflecting Handing (LH = x<0, RH = x>a) and Header Distance D
    stub_len = 80.0
    stub_r = max(16.0, min(45.0, c * 0.16))
    hx0, hx1 = (-stub_len, 0.0) if handing == "LH" else (a, a + stub_len)
    for hy in (-d_hdr / 2.0, d_hdr / 2.0):
        entities.extend(_dxf_line(hx0, hy - stub_r, hx1, hy - stub_r, "HEADERS", 4))
        entities.extend(_dxf_line(hx0, hy + stub_r, hx1, hy + stub_r, "HEADERS", 4))
        entities.extend(_dxf_line(hx0, hy - stub_r, hx0, hy + stub_r, "HEADERS", 4))
        entities.extend(_dxf_line(hx1, hy - stub_r, hx1, hy + stub_r, "HEADERS", 4))

    # Side tubesheet hole array
    ox = a + 220.0 + c / 2.0
    entities.extend(
        [
            *_dxf_line(ox - c / 2.0, -b / 2.0, ox + c / 2.0, -b / 2.0, "TUBESHEET", 5),
            *_dxf_line(ox + c / 2.0, -b / 2.0, ox + c / 2.0, b / 2.0, "TUBESHEET", 5),
            *_dxf_line(ox + c / 2.0, b / 2.0, ox - c / 2.0, b / 2.0, "TUBESHEET", 5),
            *_dxf_line(ox - c / 2.0, b / 2.0, ox - c / 2.0, -b / 2.0, "TUBESHEET", 5),
        ]
    )
    edge_margin_x = max(25.0, od)
    edge_margin_y = max(25.0, od)
    pitch_x = (c - 2.0 * edge_margin_x) / (rows - 1) if rows > 1 else 0.0
    pitch_y = (b - 2.0 * edge_margin_y) / (tpr - 1) if tpr > 1 else 0.0
    for r_idx in range(rows):
        cz = 0.0 if rows == 1 else (-c / 2.0 + edge_margin_x + r_idx * pitch_x)
        for t_idx in range(tpr):
            cy = 0.0 if tpr == 1 else (-b / 2.0 + edge_margin_y + t_idx * pitch_y)
            entities.extend(_dxf_circle(ox + cz, cy, od / 2.0 + 0.15, "TUBE_HOLES", 1))

    for s_idx in range(1, sec):
        sy = -b / 2.0 + s_idx * (b / sec)
        entities.extend(_dxf_line(0.0, sy, a, sy, "SPLIT_FLANGE", 3))

    entities.extend(
        _dxf_text(
            0.0,
            -b / 2.0 - 70.0,
            18.0,
            (
                f"COIL ENVELOPE {a:g}x{b:g}x{c:g}mm D={d_hdr:g}mm {handing} | "
                f"{rows}R {spec['fpi']}FPI {sec}SEC | {spec['alloy']} (<0.1 MPa)"
            ),
            "ANNOTATIONS",
            7,
        )
    )
    nbytes = _write_r12_dxf(out_path, entities)
    return {"dxf_bytes": nbytes, "path": str(out_path)}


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
    compare_bare_mass_kg: Optional[float] = None,
) -> Dict[str, Any]:
    """Deterministic bare-core dry metal mass & external surface-area audit.

    Computes theoretical bare tube + fin metal weight purely from geometry and
    standard material densities. When compare_bare_mass_kg is supplied, compares
    a vendor's quoted bare-core weight against theoretical mass and flags a
    shortage warning when under-weight by 15% or more.
    """
    length_a_mm = _require_positive_finite(length_a_mm, "length_a_mm")
    height_b_mm = _require_positive_finite(height_b_mm, "height_b_mm")
    tube_pitch_mm = _require_positive_finite(tube_pitch_mm, "tube_pitch_mm")
    tube_od_mm = _require_positive_finite(tube_od_mm, "tube_od_mm")
    tube_wall_mm = _require_positive_finite(tube_wall_mm, "tube_wall_mm")
    fin_od_mm = _require_positive_finite(fin_od_mm, "fin_od_mm")
    fpi = _require_positive_finite(fpi, "fpi")
    fin_thickness_mm = _require_positive_finite(fin_thickness_mm, "fin_thickness_mm")
    fin_density_kg_m3 = _require_positive_finite(fin_density_kg_m3, "fin_density_kg_m3")

    rows = _require_positive_int(rows, "rows", min_val=1)
    if (
        isinstance(design_pressure_mpa_g, bool)
        or not math.isfinite(float(design_pressure_mpa_g))
        or float(design_pressure_mpa_g) < 0.0
    ):
        raise ValueError("design_pressure_mpa_g must be a finite number >= 0.0.")
    design_pressure_mpa_g = float(design_pressure_mpa_g)
    if tube_wall_mm * 2.0 >= tube_od_mm:
        raise ValueError("tube_wall_mm * 2 must be strictly smaller than tube_od_mm.")
    if fin_od_mm <= tube_od_mm:
        raise ValueError("fin_od_mm must be strictly greater than tube_od_mm.")
    if tube_alloy_key not in WHITELISTED_ALLOYS:
        raise ValueError(f"tube_alloy_key must be one of {list(WHITELISTED_ALLOYS.keys())}")
    if compare_bare_mass_kg is not None:
        compare_bare_mass_kg = _require_positive_finite(compare_bare_mass_kg, "compare_bare_mass_kg")

    tubes_per_row = max(1, int(math.floor((height_b_mm + 1e-6) / tube_pitch_mm)))
    total_tubes = tubes_per_row * rows
    total_tube_length_m = total_tubes * (length_a_mm / 1000.0)
    tube_area_m2 = (math.pi / 4.0) * (
        (tube_od_mm / 1000.0) ** 2 - ((tube_od_mm - 2.0 * tube_wall_mm) / 1000.0) ** 2
    )
    base_tube_mass_kg = (
        total_tube_length_m * tube_area_m2 * WHITELISTED_ALLOYS[tube_alloy_key]["density_kg_m3"]
    )

    fin_pitch_mm = 25.4 / fpi
    if fin_pitch_mm <= fin_thickness_mm:
        raise ValueError("fin_pitch_mm (25.4/fpi) must exceed fin_thickness_mm.")
    total_fins = (total_tube_length_m * 1000.0) / fin_pitch_mm
    fin_annulus_m2 = (math.pi / 4.0) * ((fin_od_mm / 1000.0) ** 2 - (tube_od_mm / 1000.0) ** 2)
    fin_mass_kg = total_fins * fin_annulus_m2 * (fin_thickness_mm / 1000.0) * fin_density_kg_m3
    bare_core_mass_kg = base_tube_mass_kg + fin_mass_kg
    exposed_bare_m2 = (
        math.pi
        * (tube_od_mm / 1000.0)
        * total_tube_length_m
        * max(0.0, 1.0 - fin_thickness_mm / fin_pitch_mm)
    )
    fin_tip_m2 = total_fins * math.pi * (fin_od_mm / 1000.0) * (fin_thickness_mm / 1000.0)
    ext_area_m2 = exposed_bare_m2 + total_fins * 2.0 * fin_annulus_m2 + fin_tip_m2

    scope_class = (
        "NON_STATUTORY_LOW_PRESSURE_UNDER_0_1_MPA"
        if design_pressure_mpa_g < 0.1
        else "STATUTORY_PRESSURE_EQUIPMENT_OUT_OF_WORKBENCH_SCOPE"
    )
    delta_pct = None
    verdict = "BASELINE_ONLY_NO_QUOTED_MASS"
    if compare_bare_mass_kg is not None and bare_core_mass_kg > 0.0:
        delta_pct = round(((compare_bare_mass_kg - bare_core_mass_kg) / bare_core_mass_kg) * 100.0, 2)
        verdict = "HIGH_RISK_MATERIAL_SHORTAGE" if delta_pct <= -15.0 else "PASS_NORMAL_RANGE"

    return {
        "regulatory_scope_class": scope_class,
        "design_pressure_mpa_g": float(design_pressure_mpa_g),
        "tube_alloy": WHITELISTED_ALLOYS[tube_alloy_key]["label"],
        "tubes_per_row": tubes_per_row,
        "total_tubes": total_tubes,
        "total_tube_length_m": round(total_tube_length_m, 2),
        "base_tube_mass_kg": round(base_tube_mass_kg, 2),
        "fin_mass_kg": round(fin_mass_kg, 2),
        "bare_core_mass_kg": round(bare_core_mass_kg, 2),
        "external_surface_area_m2": round(ext_area_m2, 2),
        "compare_bare_mass_kg": compare_bare_mass_kg,
        "compare_delta_pct": delta_pct,
        "audit_verdict": verdict,
    }


def calc_acid_dew_point_c(
    so3_ppmv: float = 15.0, h2o_vol_pct: float = 10.0, min_wall_temp_c: float = 110.0
) -> Dict[str, Any]:
    """Verhoff-Banchero (1974) sulfuric acid dew point & metallurgy margin check."""
    so3_ppmv = _require_positive_finite(so3_ppmv, "so3_ppmv")
    if so3_ppmv > 10000.0:
        raise ValueError(f"so3_ppmv must be <= 10000.0 ppmv (got {so3_ppmv!r}).")
    h2o_vol_pct = _require_positive_finite(h2o_vol_pct, "h2o_vol_pct")
    if h2o_vol_pct >= 100.0:
        raise ValueError(f"h2o_vol_pct must be strictly < 100.0 vol% (got {h2o_vol_pct!r}).")
    if isinstance(min_wall_temp_c, bool) or not math.isfinite(float(min_wall_temp_c)):
        raise ValueError("min_wall_temp_c must be a finite number.")
    p_h2o = (h2o_vol_pct / 100.0) * 760.0
    p_so3 = (so3_ppmv / 1_000_000.0) * 760.0
    inv_t = (
        2.276
        - 0.02943 * math.log(p_h2o)
        - 0.0858 * math.log(p_so3)
        + 0.0062 * math.log(p_h2o) * math.log(p_so3)
    )
    if not math.isfinite(inv_t) or inv_t <= 0.0:
        raise ValueError("Verhoff-Banchero correlation diverged (1000/T_K <= 0); check SO3/H2O inputs.")
    t_dp = (1000.0 / inv_t) - 273.15
    p_h2o_kpa = 101.325 * (h2o_vol_pct / 100.0)
    ln_rw = math.log(max(1e-9, p_h2o_kpa) / 0.61121)
    t_water_dp_c = (243.04 * ln_rw) / (17.625 - ln_rw)
    if t_dp < t_water_dp_c - 0.5:
        raise ValueError(
            f"Inputs (so3_ppmv={so3_ppmv}, h2o_vol_pct={h2o_vol_pct}) fall outside the valid "
            f"Verhoff-Banchero correlation domain "
            f"(T_vb={t_dp:.2f} C < T_water_dp={t_water_dp_c:.2f} C - 0.5 C)."
        )
    if t_dp < t_water_dp_c:
        t_dp = t_water_dp_c
    margin = float(min_wall_temp_c) - t_dp
    if margin < 0.0:
        risk = (
            "ACTIVE_ACID_CONDENSATION_ZONE: Wall temperature is below sulfuric acid dew point; "
            "consider acid-resistant metallurgy such as 09CrCuSb (ND Steel) per GB 150.2 / NB/T 47019."
        )
    elif margin < 15.0:
        risk = (
            "MARGINAL_CORROSION_ZONE: Narrow thermal margin (<15 C above dew point); "
            "consider 09CrCuSb (ND Steel) cold-end rows or raising minimum wall temperature."
        )
    else:
        risk = "SAFE_ABOVE_DEW_POINT: Carbon steel 20# or SUS304 typically suitable per flue-gas duty."
    return {
        "correlation": "Verhoff-Banchero (1974)",
        "so3_ppmv": so3_ppmv,
        "h2o_vol_pct": h2o_vol_pct,
        "acid_dew_point_c": round(t_dp, 2),
        "min_wall_temp_c": float(min_wall_temp_c),
        "safety_margin_c": round(margin, 2),
        "material_guidance": risk,
    }


def build_cbam_dpp_summary(
    steel_kg: float = 0.0,
    stainless_kg: float = 0.0,
    aluminum_kg: float = 0.0,
    copper_kg: float = 0.0,
) -> Dict[str, Any]:
    """Indicative embodied-carbon screening summary from dry metal BOM mass."""
    for name, val in (
        ("steel_kg", steel_kg),
        ("stainless_kg", stainless_kg),
        ("aluminum_kg", aluminum_kg),
        ("copper_kg", copper_kg),
    ):
        if isinstance(val, bool) or not math.isfinite(float(val)) or float(val) < 0.0:
            raise ValueError(f"{name} must be a finite number >= 0.")
    co2e_kg = steel_kg * 2.1 + stainless_kg * 4.5 + aluminum_kg * 8.6 + copper_kg * 3.8
    return {
        "schema": "EU-CBAM-ESPR-Screening-2026",
        "bom_mass_kg": {
            "carbon_or_nd_steel": round(steel_kg, 2),
            "stainless_304_316l": round(stainless_kg, 2),
            "aluminum_fins": round(aluminum_kg, 2),
            "tp2_copper": round(copper_kg, 2),
            "total_metal_kg": round(steel_kg + stainless_kg + aluminum_kg + copper_kg, 2),
        },
        "indicative_embodied_co2e_kg": round(co2e_kg, 2),
        "disclaimer": (
            "Screening estimate using generic industry intensity factors only; "
            "formal EU CBAM declarations require verified mill MTRs and installation emission records."
        ),
    }
