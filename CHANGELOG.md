# Changelog

All notable changes to `freecad-mazelu-hx-workbench` are documented in this file.

## [1.1.0] - 2026-12-24

### Changed
- Migrated from legacy root `Init.py`/`InitGui.py` layout to the modern PEP 420 namespaced workbench package (`freecad/mazelu_hx/init_gui.py`), resolving FreeCAD `exec()` loader scope failures (`__file__` / `os` `NameError`).
- Upgraded all flange and coil outputs to editable `Part::FeaturePython` parametric objects (`MazeluFlangeFeature`, `MazeluCoilEnvelopeFeature`) with ViewProviders and atomic FreeCAD undo transactions (`openTransaction`/`commitTransaction`/`abortTransaction`).
- Added interactive Qt task panels and dialogs (`FlangeTaskPanel`, `CoilEnvelopeTaskPanel`, `run_export_dialog`, `run_quote_audit_dialog`) across all four workbench commands.
- Replaced hardcoded shared temp-directory exports with user-selected `QFileDialog.getSaveFileName` export paths supporting AutoCAD R12 DXF, watertight through-hole Binary STL, and FreeCAD native STEP export.
- Rebuilt the pure-Python Binary STL flange generator using cyclic sector decomposition to cut real through-bolt holes while guaranteeing 0 open edges, 0 non-manifold edges, and exact Euler characteristic `chi = -2*N`.
- Upgraded coil 3D geometry to hollow tubes, four-sided casing channels, split-section intermediate divider plates, and `LH`/`RH` header stubs spaced by `HeaderDistanceD`.
- Corrected `EN 1092-1:2018` DN65 PN16 to 8 bolt holes and added explicit `flange_type`, `thickness_mm`, `pipe_od_mm`, `bore_mm`, and `source_reference` fields across all 60 DN25-DN300 records.
- Strengthened geometric input validation on `build_coil_envelope_spec` to prevent zero division, wall-thickness inversion, and tube pitch interference.
- Removed all vendor promotional text, URLs, and routing tags from calculation outputs and exported DXF/STL files.
- Added distinct SVG icons for all four commands, Qt translation wrappers (`translate`/`QT_TRANSLATE_NOOP`), `CmdType` declarations (`AlterDoc`/`NoTransaction`), `SECURITY.md`, `pyproject.toml`, `pytest` test suite, and GitHub Actions CI (`pytest` + `ruff` + `bandit`).
- Updated `package.xml` to version `1.1.0`, `<freecadmin>1.0.0</freecadmin>`, `<pythonmin>3.9</pythonmin>`, and raw GitHub README URL.

## [1.0.0] - 2026-12-23

- Initial release of headless DN25-DN300 five-standard flange tables, coil envelope calculator, R12 DXF exporter, and quote-weight/acid dew-point screening formulas.
