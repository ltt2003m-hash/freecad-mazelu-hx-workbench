"""Qt task panels and dialogs for MAZELU Heat Exchange FreeCAD Workbench."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from .feature_objects import create_coil_envelope_object, create_flange_object
from .flange_data import SUPPORTED_DNS, SUPPORTED_STANDARDS, lookup_flanges
from .i18n import translate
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
)


def _import_qt() -> Any:
    """Import QtWidgets across FreeCAD 1.0+ (PySide6 / PySide / PySide2)."""
    for mod_name in ("PySide.QtWidgets", "PySide6.QtWidgets", "PySide2.QtWidgets"):
        try:
            parts = mod_name.split(".")
            mod = __import__(mod_name, fromlist=[parts[-1]])
            return mod
        except ImportError:
            continue
    raise ImportError("PySide QtWidgets is required for FreeCAD GUI panels.")


def _show_message(title: str, text: str, critical: bool = False) -> None:
    QtWidgets = _import_qt()
    if critical:
        QtWidgets.QMessageBox.critical(None, title, text)
    else:
        QtWidgets.QMessageBox.information(None, title, text)


class FlangeTaskPanel:
    """Task panel for creating a parametric DN25-DN300 five-standard flange."""

    def __init__(self) -> None:
        QtWidgets = _import_qt()
        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle(translate("MazeluHX", "Create Five-Standard Flange"))
        layout = QtWidgets.QFormLayout(self.form)

        self.dn_combo = QtWidgets.QComboBox()
        for dn in SUPPORTED_DNS:
            self.dn_combo.addItem(f"DN{dn}", dn)
        self.dn_combo.setCurrentText("DN100")

        self.std_combo = QtWidgets.QComboBox()
        for std in SUPPORTED_STANDARDS:
            self.std_combo.addItem(std, std)
        self.std_combo.setCurrentText("GOST 33259-2015")

        self.custom_check = QtWidgets.QCheckBox(
            translate("MazeluHX", "Override bore / thickness (自定义内孔或厚度)")
        )
        self.bore_spin = QtWidgets.QDoubleSpinBox()
        self.bore_spin.setRange(10.0, 600.0)
        self.bore_spin.setSuffix(" mm")
        self.bore_spin.setEnabled(False)
        self.bore_spin.setToolTip(
            translate("MazeluHX", "Inner bore diameter must leave clearance inside bolt circle (PCD - hole).")
        )

        self.thk_spin = QtWidgets.QDoubleSpinBox()
        self.thk_spin.setRange(4.0, 120.0)
        self.thk_spin.setSuffix(" mm")
        self.thk_spin.setEnabled(False)

        self.guide_label = QtWidgets.QLabel(
            translate(
                "MazeluHX",
                "Field Tip: Verify caliper OD, PCD, and bolt count "
                "(e.g. DN100 GOST OD=215 mm vs EN/HG OD=220 mm; DN65 EN=8 holes).",
            )
        )
        self.guide_label.setWordWrap(True)

        self.summary_label = QtWidgets.QLabel()
        self.summary_label.setWordWrap(True)

        layout.addRow(translate("MazeluHX", "Nominal Size 公称通径 (DN):"), self.dn_combo)
        layout.addRow(translate("MazeluHX", "Standard 法兰标准:"), self.std_combo)
        layout.addRow("", self.custom_check)
        layout.addRow(translate("MazeluHX", "Bore Diameter 内孔直径:"), self.bore_spin)
        layout.addRow(translate("MazeluHX", "Flange Thickness 法兰厚度:"), self.thk_spin)
        layout.addRow(translate("MazeluHX", "Field Check 现场核对提示:"), self.guide_label)
        layout.addRow(translate("MazeluHX", "Standard Preview 标准预览:"), self.summary_label)

        self.dn_combo.currentIndexChanged.connect(self._refresh_preview)
        self.std_combo.currentIndexChanged.connect(self._refresh_preview)
        self.custom_check.toggled.connect(self._toggle_override)
        self._refresh_preview()

    def _toggle_override(self, checked: bool) -> None:
        self.bore_spin.setEnabled(checked)
        self.thk_spin.setEnabled(checked)

    def _refresh_preview(self) -> None:
        dn = int(self.dn_combo.currentData())
        std = str(self.std_combo.currentData())
        rec = lookup_flanges(dn_mm=dn, standard_keyword=std)[0]
        if not self.custom_check.isChecked():
            self.bore_spin.setValue(float(rec["bore_mm"]))
            self.thk_spin.setValue(float(rec["thickness_mm"]))
        self.summary_label.setText(
            f"{rec['standard']} {rec['pressure_class']} ({rec['flange_type']})\n"
            f"OD={rec['od_mm']} mm | PCD={rec['pcd_mm']} mm | "
            f"{rec['bolt_count']}x D{rec['bolt_hole_mm']} mm | "
            f"Pipe OD={rec['pipe_od_mm']} mm | Bore={rec['bore_mm']} mm | "
            f"Thk={rec['thickness_mm']} mm\n"
            f"Source: {rec['source_reference']}\n"
            f"Note: {rec['notes']}"
        )

    def accept(self) -> bool:
        import FreeCADGui as Gui  # type: ignore

        dn = int(self.dn_combo.currentData())
        std = str(self.std_combo.currentData())
        bore = float(self.bore_spin.value()) if self.custom_check.isChecked() else None
        thk = float(self.thk_spin.value()) if self.custom_check.isChecked() else None
        try:
            create_flange_object(dn_mm=dn, standard=std, bore_mm=bore, thickness_mm=thk)
        except Exception as exc:  # noqa: BLE001
            _show_message(translate("MazeluHX", "Invalid Flange Parameters"), str(exc), critical=True)
            return False
        Gui.Control.closeDialog()
        return True

    def reject(self) -> bool:
        import FreeCADGui as Gui  # type: ignore

        Gui.Control.closeDialog()
        return True


class CoilEnvelopeTaskPanel:
    """Task panel for creating a parametric <0.1 MPa finned-tube coil envelope."""

    def __init__(self) -> None:
        QtWidgets = _import_qt()
        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle(translate("MazeluHX", "Create <0.1 MPa Coil Envelope"))
        layout = QtWidgets.QFormLayout(self.form)

        self.a_spin = self._dspin(200.0, 6000.0, 1500.0, " mm")
        self.b_spin = self._dspin(150.0, 4000.0, 800.0, " mm")
        self.c_spin = self._dspin(80.0, 1500.0, 220.0, " mm")
        self.d_spin = self._dspin(80.0, 3900.0, 680.0, " mm")
        self.rows_spin = self._ispin(1, 24, 4)
        self.fpi_spin = self._ispin(4, 16, 8)
        self.od_spin = self._dspin(9.52, 50.8, 15.88, " mm")
        self.wall_spin = self._dspin(0.5, 5.0, 1.0, " mm")
        self.press_spin = self._dspin(0.0, 0.099, 0.05, " MPa", decimals=3)
        self.split_spin = self._ispin(1, 6, 1)

        self.alloy_combo = QtWidgets.QComboBox()
        for key, meta in WHITELISTED_ALLOYS.items():
            self.alloy_combo.addItem(meta["label"], key)

        self.handing_combo = QtWidgets.QComboBox()
        self.handing_combo.addItem("LH (Left-Hand 面对进风口接管在左侧)", "LH")
        self.handing_combo.addItem("RH (Right-Hand 面对进风口接管在右侧)", "RH")

        self.a_spin.setToolTip(
            translate(
                "MazeluHX",
                "Tube/fin length A along airflow-perpendicular span (盘管管长 A).",
            )
        )
        self.b_spin.setToolTip(
            translate(
                "MazeluHX",
                "Face height B (盘管高度 B). Must be strictly > Header D.",
            )
        )
        self.c_spin.setToolTip(
            translate(
                "MazeluHX",
                "Casing depth C along airflow (盘管厚度/进深 C).",
            )
        )
        self.d_spin.setToolTip(
            translate(
                "MazeluHX",
                "Center distance between inlet/outlet headers (上下接管中心距 D < B).",
            )
        )
        self.press_spin.setToolTip(
            translate(
                "MazeluHX",
                "Strictly < 0.1 MPa gauge (atmospheric/low-pressure non-statutory envelope).",
            )
        )
        self.wall_spin.setToolTip(
            translate(
                "MazeluHX",
                "Tube wall thickness; 2 * wall must be < tube OD.",
            )
        )

        self.note_label = QtWidgets.QLabel(
            translate(
                "MazeluHX",
                "Guide: Face the air-inlet side to pick LH/RH header handing; "
                "keep D < B, C deep enough for rows, and pressure < 0.1 MPa "
                "(envelope shows tubes/casing/headers; use Audit Quote for full finned weight).",
            )
        )
        self.note_label.setWordWrap(True)

        layout.addRow(translate("MazeluHX", "Length A 盘管管长 (mm):"), self.a_spin)
        layout.addRow(translate("MazeluHX", "Height B 迎风面高度 (mm):"), self.b_spin)
        layout.addRow(translate("MazeluHX", "Depth C 迎风面进深 (mm):"), self.c_spin)
        layout.addRow(translate("MazeluHX", "Header Center Distance D 接管中心距 (< B):"), self.d_spin)
        layout.addRow(translate("MazeluHX", "Tube Rows 管排数:"), self.rows_spin)
        layout.addRow(translate("MazeluHX", "Fins Per Inch (FPI 每英寸片数):"), self.fpi_spin)
        layout.addRow(translate("MazeluHX", "Tube OD 基管外径:"), self.od_spin)
        layout.addRow(translate("MazeluHX", "Tube Wall 基管壁厚:"), self.wall_spin)
        layout.addRow(translate("MazeluHX", "Tube Alloy 基管材质:"), self.alloy_combo)
        layout.addRow(translate("MazeluHX", "Design Pressure 设计压力 (<0.1 MPa):"), self.press_spin)
        layout.addRow(translate("MazeluHX", "Header Handing 左右向:"), self.handing_combo)
        layout.addRow(translate("MazeluHX", "Split Sections 分段数量:"), self.split_spin)
        layout.addRow("", self.note_label)

    @staticmethod
    def _dspin(
        low: float, high: float, val: float, suffix: str, decimals: int = 2
    ) -> Any:
        QtWidgets = _import_qt()
        box = QtWidgets.QDoubleSpinBox()
        box.setDecimals(decimals)
        box.setRange(low, high)
        box.setValue(val)
        box.setSuffix(suffix)
        return box

    @staticmethod
    def _ispin(low: int, high: int, val: int) -> Any:
        QtWidgets = _import_qt()
        box = QtWidgets.QSpinBox()
        box.setRange(low, high)
        box.setValue(val)
        return box

    def collect_params(self) -> Dict[str, Any]:
        return {
            "length_a_mm": float(self.a_spin.value()),
            "height_b_mm": float(self.b_spin.value()),
            "depth_c_mm": float(self.c_spin.value()),
            "header_d_mm": float(self.d_spin.value()),
            "rows": int(self.rows_spin.value()),
            "fpi": int(self.fpi_spin.value()),
            "tube_od_mm": float(self.od_spin.value()),
            "tube_wall_mm": float(self.wall_spin.value()),
            "alloy_key": str(self.alloy_combo.currentData()),
            "design_pressure_mpa_g": float(self.press_spin.value()),
            "handing": str(self.handing_combo.currentData() or self.handing_combo.currentText()),
            "split_sections": int(self.split_spin.value()),
        }

    def accept(self) -> bool:
        import FreeCADGui as Gui  # type: ignore

        try:
            create_coil_envelope_object(self.collect_params())
        except Exception as exc:  # noqa: BLE001
            _show_message(translate("MazeluHX", "Invalid Coil Parameters"), str(exc), critical=True)
            return False
        Gui.Control.closeDialog()
        return True

    def reject(self) -> bool:
        import FreeCADGui as Gui  # type: ignore

        Gui.Control.closeDialog()
        return True


def run_export_dialog() -> Optional[Dict[str, Any]]:
    """Prompt user for export mode and destination file path via QFileDialog."""
    import FreeCAD as App  # type: ignore
    import FreeCADGui as Gui  # type: ignore

    QtWidgets = _import_qt()
    dlg = QtWidgets.QDialog()
    dlg.setWindowTitle(translate("MazeluHX", "Export Flange / Coil CAD (DXF / STL / STEP)"))
    layout = QtWidgets.QFormLayout(dlg)

    mode_combo = QtWidgets.QComboBox()
    mode_combo.addItem(translate("MazeluHX", "Selected FreeCAD Object -> STEP (.step)"), "step")
    mode_combo.addItem(translate("MazeluHX", "Flange R12 DXF (Selected or Specified DN)"), "flange_dxf")
    mode_combo.addItem(
        translate("MazeluHX", "Flange 5-Standard Overlay R12 DXF (.dxf)"), "flange_overlay_dxf"
    )
    mode_combo.addItem(
        translate("MazeluHX", "Flange Watertight STL with Bolt Holes (.stl)"), "flange_stl"
    )
    mode_combo.addItem(
        translate("MazeluHX", "Coil Envelope R12 DXF (Selected Coil or Default)"), "coil_dxf"
    )

    dn_combo = QtWidgets.QComboBox()
    for dn in SUPPORTED_DNS:
        dn_combo.addItem(f"DN{dn}", dn)
    dn_combo.setCurrentText("DN100")

    std_combo = QtWidgets.QComboBox()
    for std in SUPPORTED_STANDARDS:
        std_combo.addItem(std, std)
    std_combo.setCurrentText("GOST 33259-2015")

    # Pre-fill from selected parametric object if available
    sel = Gui.Selection.getSelection() if hasattr(Gui, "Selection") else []
    selected_obj = sel[0] if sel else None
    if selected_obj is not None and hasattr(selected_obj, "DN") and hasattr(selected_obj, "Standard"):
        dn_combo.setCurrentText(f"DN{selected_obj.DN}")
        std_combo.setCurrentText(str(selected_obj.Standard))

    buttons = QtWidgets.QDialogButtonBox(
        QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
    )
    buttons.accepted.connect(dlg.accept)
    buttons.rejected.connect(dlg.reject)

    layout.addRow(translate("MazeluHX", "Export Format:"), mode_combo)
    layout.addRow(translate("MazeluHX", "Flange DN:"), dn_combo)
    layout.addRow(translate("MazeluHX", "Flange Standard:"), std_combo)
    layout.addRow(buttons)

    if dlg.exec() != QtWidgets.QDialog.Accepted:
        return None

    mode = str(mode_combo.currentData())
    dn_val = int(dn_combo.currentData())
    std_val = str(std_combo.currentData())

    ext_filters = {
        "step": ("STEP Files (*.step *.stp)", "mazelu_hx_model.step"),
        "flange_dxf": ("AutoCAD R12 DXF (*.dxf)", f"flange_dn{dn_val}.dxf"),
        "flange_overlay_dxf": ("AutoCAD R12 DXF (*.dxf)", f"flange_dn{dn_val}_5std_overlay.dxf"),
        "flange_stl": ("Binary STL (*.stl)", f"flange_dn{dn_val}.stl"),
        "coil_dxf": ("AutoCAD R12 DXF (*.dxf)", "coil_envelope.dxf"),
    }
    file_filter, default_name = ext_filters[mode]
    file_path, _ = QtWidgets.QFileDialog.getSaveFileName(
        None, translate("MazeluHX", "Save Exported CAD File"), default_name, file_filter
    )
    if not file_path:
        return None

    out_path = Path(file_path)
    try:
        if mode == "step":
            import Part  # type: ignore

            if selected_obj is None:
                raise ValueError(
                    translate("MazeluHX", "Select a flange or coil object in the document first.")
                )
            out_path.parent.mkdir(parents=True, exist_ok=True)
            Part.export([selected_obj], str(out_path))
            result: Dict[str, Any] = {"format": "STEP", "path": str(out_path), "object": selected_obj.Name}
        elif mode == "flange_dxf":
            result = export_flange_dxf_r12(dn_val, out_path, standard_keyword=std_val)
        elif mode == "flange_overlay_dxf":
            result = export_flange_dxf_r12(dn_val, out_path, standard_keyword=None)
        elif mode == "flange_stl":
            bore_ov = (
                float(selected_obj.BoreDiameter)
                if selected_obj is not None and hasattr(selected_obj, "BoreDiameter")
                else None
            )
            thk_ov = (
                float(selected_obj.Thickness)
                if selected_obj is not None and hasattr(selected_obj, "Thickness")
                else None
            )
            result = export_flange_stl_binary(
                dn_val,
                std_val,
                out_path,
                bore_mm_override=bore_ov,
                thickness_mm_override=thk_ov,
            )
        else:
            if selected_obj is not None and hasattr(selected_obj, "LengthA"):
                spec = build_coil_envelope_spec(
                    length_a_mm=float(selected_obj.LengthA),
                    height_b_mm=float(selected_obj.HeightB),
                    depth_c_mm=float(selected_obj.DepthC),
                    header_d_mm=float(selected_obj.HeaderDistanceD),
                    rows=int(selected_obj.Rows),
                    fpi=int(selected_obj.FPI),
                    tube_od_mm=float(selected_obj.TubeOD),
                    tube_wall_mm=float(selected_obj.TubeWall),
                    alloy_key=str(selected_obj.Alloy),
                    design_pressure_mpa_g=float(selected_obj.DesignPressureMPa),
                    handing=str(selected_obj.Handing),
                    split_sections=int(selected_obj.SplitSections),
                )
            else:
                spec = build_coil_envelope_spec()
            result = export_coil_dxf_r12(spec, out_path)
    except Exception as exc:  # noqa: BLE001
        _show_message(translate("MazeluHX", "Export Failed"), str(exc), critical=True)
        return None

    msg = translate("MazeluHX", "Export completed:\n{path}").format(path=result["path"])
    App.Console.PrintMessage(f"[MazeluHX] {msg}\n")
    _show_message(translate("MazeluHX", "Export Successful"), msg)
    return result


def run_quote_audit_dialog() -> Optional[Dict[str, Any]]:
    """Interactive bare-core quote weight audit, acid dew-point & CBAM screening dialog."""
    import FreeCAD as App  # type: ignore

    QtWidgets = _import_qt()
    dlg = QtWidgets.QDialog()
    dlg.setWindowTitle(translate("MazeluHX", "Bare-Core Quote Weight, Dew-Point & CBAM Audit"))
    layout = QtWidgets.QFormLayout(dlg)

    def dspin(low: float, high: float, val: float, suffix: str = "", dec: int = 2) -> Any:
        box = QtWidgets.QDoubleSpinBox()
        box.setDecimals(dec)
        box.setRange(low, high)
        box.setValue(val)
        if suffix:
            box.setSuffix(suffix)
        return box

    a_spin = dspin(200.0, 6000.0, 1500.0, " mm")
    b_spin = dspin(150.0, 4000.0, 1000.0, " mm")
    rows_spin = QtWidgets.QSpinBox()
    rows_spin.setRange(1, 24)
    rows_spin.setValue(6)
    pitch_spin = dspin(20.0, 150.0, 58.0, " mm")
    od_spin = dspin(9.52, 60.0, 25.0, " mm")
    wall_spin = dspin(0.5, 6.0, 2.0, " mm")
    fin_od_spin = dspin(18.0, 120.0, 52.0, " mm")
    fpi_spin = dspin(4.0, 16.0, 8.0, " FPI", 1)
    fin_thk_spin = dspin(0.1, 2.5, 0.4, " mm")

    alloy_combo = QtWidgets.QComboBox()
    for key, meta in WHITELISTED_ALLOYS.items():
        alloy_combo.addItem(meta["label"], key)
    alloy_combo.setCurrentText("09CrCuSb (ND Steel)")

    fin_combo = QtWidgets.QComboBox()
    for fname, dens in FIN_MATERIAL_DENSITIES.items():
        fin_combo.addItem(f"{fname} ({int(dens)} kg/m3)", dens)
    fin_combo.setCurrentText("ND_Steel_09CrCuSb (7850 kg/m3)")

    compare_check = QtWidgets.QCheckBox(
        translate("MazeluHX", "Compare against quoted bare-core weight")
    )
    compare_check.setChecked(True)
    quoted_mass_spin = dspin(1.0, 50000.0, 300.0, " kg")
    compare_check.toggled.connect(quoted_mass_spin.setEnabled)

    so3_spin = dspin(0.1, 500.0, 15.0, " ppmv", 1)
    h2o_spin = dspin(0.5, 50.0, 10.0, " vol%", 1)
    wall_temp_spin = dspin(20.0, 400.0, 110.0, " C", 1)

    output_box = QtWidgets.QPlainTextEdit()
    output_box.setReadOnly(True)
    output_box.setMinimumHeight(170)

    calc_btn = QtWidgets.QPushButton(translate("MazeluHX", "Run Audit"))
    close_btn = QtWidgets.QPushButton(translate("MazeluHX", "Close"))
    close_btn.clicked.connect(dlg.accept)

    last_result: Dict[str, Any] = {}

    def _run_calc() -> None:
        try:
            alloy_key = str(alloy_combo.currentData())
            compare_val = float(quoted_mass_spin.value()) if compare_check.isChecked() else None
            audit = audit_bare_core_quote(
                length_a_mm=float(a_spin.value()),
                height_b_mm=float(b_spin.value()),
                rows=int(rows_spin.value()),
                tube_pitch_mm=float(pitch_spin.value()),
                tube_od_mm=float(od_spin.value()),
                tube_wall_mm=float(wall_spin.value()),
                fin_od_mm=float(fin_od_spin.value()),
                fpi=float(fpi_spin.value()),
                fin_thickness_mm=float(fin_thk_spin.value()),
                tube_alloy_key=alloy_key,
                fin_density_kg_m3=float(fin_combo.currentData()),
                compare_bare_mass_kg=compare_val,
            )
            dp = calc_acid_dew_point_c(
                so3_ppmv=float(so3_spin.value()),
                h2o_vol_pct=float(h2o_spin.value()),
                min_wall_temp_c=float(wall_temp_spin.value()),
            )
            steel_alloys = ("CarbonSteel_20", "ND_Steel_09CrCuSb")
            steel_kg = audit["base_tube_mass_kg"] if alloy_key in steel_alloys else 0.0
            stainless_kg = audit["base_tube_mass_kg"] if alloy_key in ("SUS304", "SUS316L") else 0.0
            copper_kg = audit["base_tube_mass_kg"] if alloy_key == "TP2_Copper" else 0.0
            fin_dens = float(fin_combo.currentData())
            aluminum_kg = audit["fin_mass_kg"] if fin_dens < 3500.0 else 0.0
            if fin_dens >= 3500.0:
                if alloy_key in ("SUS304", "SUS316L"):
                    stainless_kg += audit["fin_mass_kg"]
                else:
                    steel_kg += audit["fin_mass_kg"]
            cbam = build_cbam_dpp_summary(
                steel_kg=steel_kg,
                stainless_kg=stainless_kg,
                aluminum_kg=aluminum_kg,
                copper_kg=copper_kg,
            )
        except Exception as exc:  # noqa: BLE001
            _show_message(translate("MazeluHX", "Audit Input Error"), str(exc), critical=True)
            return

        delta_line = (
            f"Quoted Weight: {audit['compare_bare_mass_kg']} kg | Delta: {audit['compare_delta_pct']}%"
            if audit["compare_bare_mass_kg"] is not None
            else "Quoted Weight: (not entered)"
        )
        report = (
            f"Verdict: {audit['audit_verdict']}\n"
            f"Theoretical Bare-Core Mass: {audit['bare_core_mass_kg']} kg "
            f"(Tubes {audit['base_tube_mass_kg']} kg + Fins {audit['fin_mass_kg']} kg)\n"
            f"{delta_line}\n"
            f"External Surface Area: {audit['external_surface_area_m2']} m2 "
            f"({audit['total_tubes']} tubes, {audit['total_tube_length_m']} m)\n"
            f"Acid Dew Point ({dp['correlation']}): {dp['acid_dew_point_c']} C "
            f"(Margin: {dp['safety_margin_c']} C)\n"
            f"Metallurgy Guidance: {dp['material_guidance']}\n"
            f"Indicative Embodied CO2e: {cbam['indicative_embodied_co2e_kg']} kg\n"
            f"Disclosure: Pure geometric/density calculation only; verify mill MTRs before procurement."
        )
        output_box.setPlainText(report)
        App.Console.PrintMessage(f"[MazeluHX Audit]\n{report}\n")
        last_result.clear()
        last_result.update({"audit": audit, "dew_point": dp, "cbam": cbam})

    calc_btn.clicked.connect(_run_calc)

    layout.addRow(translate("MazeluHX", "Core Length A 管长 (mm):"), a_spin)
    layout.addRow(translate("MazeluHX", "Core Height B 高度 (mm):"), b_spin)
    layout.addRow(translate("MazeluHX", "Rows 管排数:"), rows_spin)
    layout.addRow(translate("MazeluHX", "Tube Pitch 管间距 (mm):"), pitch_spin)
    layout.addRow(translate("MazeluHX", "Tube OD 基管外径 (mm):"), od_spin)
    layout.addRow(translate("MazeluHX", "Tube Wall 基管壁厚 (mm):"), wall_spin)
    layout.addRow(translate("MazeluHX", "Fin OD 翅片外径 (mm):"), fin_od_spin)
    layout.addRow(translate("MazeluHX", "FPI 每英寸片数:"), fpi_spin)
    layout.addRow(translate("MazeluHX", "Fin Thickness 翅片厚度 (mm):"), fin_thk_spin)
    layout.addRow(translate("MazeluHX", "Tube Alloy 基管材质:"), alloy_combo)
    layout.addRow(translate("MazeluHX", "Fin Material 翅片材质:"), fin_combo)
    layout.addRow("", compare_check)
    layout.addRow(translate("MazeluHX", "Quoted Bare-Core Mass 供应商报价净重 (kg):"), quoted_mass_spin)
    layout.addRow(translate("MazeluHX", "Flue Gas SO3 烟气SO3含量 (ppmv):"), so3_spin)
    layout.addRow(translate("MazeluHX", "Flue Gas H2O 烟气水汽占比 (vol%):"), h2o_spin)
    layout.addRow(translate("MazeluHX", "Min Wall Temp 最低壁温 (C):"), wall_temp_spin)
    layout.addRow(calc_btn, close_btn)
    layout.addRow(translate("MazeluHX", "Audit Report 审计结论:"), output_box)

    _run_calc()
    dlg.exec()
    return last_result or None
