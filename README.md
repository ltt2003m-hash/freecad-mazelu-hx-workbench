# MAZELU Heat Exchange Workbench for FreeCAD

Parametric reference workbench for **DN25–DN300 five-standard industrial flanges** (`HG/T 20592-2009`, `EN 1092-1:2018`, `ASME B16.5-2020`, `JIS B2220:2012`, `GOST 33259-2015`) and **atmospheric/low-pressure (`< 0.1 MPa` gauge) finned-tube heat exchanger coil envelopes**.

- **Version**: `1.1.0`
- **License**: MIT
- **Layout**: Namespaced FreeCAD addon (`freecad/mazelu_hx/init_gui.py`)
- **Runtime**: Zero external Python dependencies (Python 3.9+ stdlib; PySide/Part provided by FreeCAD)
- **Compatibility Notice**: Designed for **FreeCAD 1.0+** (`freecad/<name>/init_gui.py` namespace loader). Automated CI verifies module loading, parameter validation, geometry builders, transactions, and GUI panel logic via headless mocks; interactive rendering in a live FreeCAD GUI build should be verified against your target FreeCAD release.

---

## Features

1. **Create Five-Standard Flange (`Mazelu_CreateFiveStandardFlange`)**
   - Opens a FreeCAD Task Panel covering all **60** DN25–DN300 records across 5 standards, with live dimension preview (`OD`, `PCD`, bolt count/hole diameter, mating pipe OD, plate/slip-on bore, standard plate thickness, flange type, and published table reference).
   - Creates a parametric `Part::FeaturePython` solid (`MazeluFlangeFeature`) inside an undo transaction; changing `DN`, `Standard`, `BoreDiameter`, or `Thickness` in the Property Editor recomputes the 3D solid.
   - Highlights cross-standard mismatches (for example `EN 1092-1:2018` DN65 PN16 uses **8 holes** vs 4 holes in `HG/T 20592-2009` / `GOST 33259-2015`; `GOST 33259-2015` DN100 Row 1 `OD = 215.0 mm` vs `EN 1092-1` `220.0 mm`).

2. **Create `<0.1 MPa` Coil Envelope (`Mazelu_CreateCoilEnvelope`)**
   - Opens a FreeCAD Task Panel for casing dimensions (`A × B × C`), header center distance (`D`), tube rows, FPI, tube OD & wall thickness, alloy (`TP2_Copper`, `SUS304`, `SUS316L`, `CarbonSteel_20`, `ND_Steel_09CrCuSb`), design pressure (`< 0.1 MPa`), header handing (`LH`/`RH`), and split-coil sections.
   - Creates a parametric `Part::FeaturePython` envelope (`MazeluCoilEnvelopeFeature`) with hollow tubes, four-sided casing channels, split-section divider plates, and `LH`/`RH` header stubs inside an undo transaction.

3. **Export DXF / STL / STEP (`Mazelu_ExportR12DXF`)**
   - Opens a format dialog and standard Qt file save dialog (`QFileDialog.getSaveFileName`) — never writes to shared temp directories.
   - Supports:
     - **STEP (`.step`)**: Exports the selected FreeCAD flange or coil object via `Part.export`.
     - **AutoCAD R12 (`AC1009`) 2D DXF (`.dxf`)**: 1:1 mm flange single-standard drawing, 5-standard overlay drawing, or coil front/tubesheet elevation.
     - **Watertight Binary STL (`.stl`)**: Pure-Python closed-manifold flange mesh **with through bolt holes** (verified 0 open edges, 0 non-manifold edges, Euler characteristic $\chi = -2N$).

4. **Audit Quote Weight & Acid Dew Point (`Mazelu_AuditQuoteWeight`)**
   - Opens an interactive calculation dialog accepting full core geometry, material densities, an optional **quoted bare-core metal weight** for comparison, and flue-gas `SO3`/`H2O`/wall temperature inputs.
   - Displays the comparison delta (`%`), material-shortage verdict (`PASS_NORMAL_RANGE` / `HIGH_RISK_MATERIAL_SHORTAGE` / `BASELINE_ONLY_NO_QUOTED_MASS`), Verhoff-Banchero (1974) sulfuric acid dew point & margin, and an indicative embodied-carbon screening summary directly inside the dialog (in addition to logging to the Report View).
   - Calculation outputs and exported CAD files are strictly neutral and contain no vendor links or promotional text.

---

## Installation & Usage

### Manual Installation in FreeCAD 1.0+

1. Clone or unpack this repository into your FreeCAD user `Mod` directory (for example `~/.local/share/FreeCAD/Mod/freecad-mazelu-hx-workbench` on Linux or `%APPDATA%\FreeCAD\Mod\freecad-mazelu-hx-workbench` on Windows).
2. Restart FreeCAD and switch to **MAZELU Heat Exchange** in the Workbench selector.
3. Click any toolbar button or menu item under **MAZELU Heat Exchange**:
   - **Create Five-Standard Flange**: pick `DN` and `Standard` (or enable bore/thickness override) and click **OK**.
   - **Create `<0.1 MPa` Coil Envelope**: enter `A × B × C × D`, tube rows, alloy, handing, and split count, then click **OK**.
   - **Export DXF / STL / STEP**: optionally select a created flange/coil object in the Model tree, choose the format, and pick a destination file in the save dialog.
   - **Audit Quote Weight & Acid Dew Point**: enter core geometry and optionally check **Compare against quoted bare-core weight**, then click **Run Audit**.

### Standalone Headless Usage & Verification

```bash
# Run full unit test suite (requires pytest)
python -m pytest

# Run zero-dependency standalone verification script
python verify_workbench.py
```

---

## Limitations & Engineering Boundaries

- **Reference Envelopes Only**: Generated flange solids and DXF/STL exports are dimensional reference envelopes (flat plate / slip-on profile without raised-face serrations, weld bevels, or fillet radii). Always verify tolerances and facing details against the original published standard before CNC machining or procurement.
- **Coil 3D Geometry Simplification**: `MazeluCoilEnvelopeFeature` builds hollow tubes, casing channels, split dividers, and header stubs, but omits individual fin plates from the 3D BREP mesh to keep FreeCAD recompute times responsive. Do **not** estimate total finned-coil mass from FreeCAD's raw solid volume; use the **Audit Quote Weight** dialog for analytical tube + fin metal mass.
- **Pressure & Statutory Scope**: Limited strictly to atmospheric and low-pressure (`< 0.1 MPa` gauge) non-statutory heat-exchanger coils (e.g., EU PED 2014/68/EU Art. 4(3) SEP). Does not perform statutory pressure-vessel mechanical design (`ASME VIII`, `EN 13445`, `GB/T 150`, or fired boiler rules).
- **Neutral Engineering Output**: All formulas, CAD exports, and quote-weight checks are pure geometric and physical calculations. Maintainer details are kept solely in repository metadata and this README.

---

## Maintainer

Maintained by **MAZELU Heat Exchange** (`sales@wxjnhr.com`, https://www.wxjnhr.com/en/).
For security reports, see [SECURITY.md](SECURITY.md).
