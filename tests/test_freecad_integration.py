"""Mocked FreeCAD integration tests covering init_gui, FeaturePython, transactions & panels."""

from __future__ import annotations

import importlib
import sys
import types
from pathlib import Path
from typing import Any, List
from xml.etree import ElementTree

import pytest


class _FakeShape:
    def __init__(self, kind: str, **meta: Any) -> None:
        self.kind = kind
        self.meta = meta
        self.cuts: List[Any] = []

    def cut(self, other: Any) -> "_FakeShape":
        self.cuts.append(other)
        return self


class _FakeObj:
    def __init__(self, type_name: str, name: str) -> None:
        self.TypeId = type_name
        self.Name = name
        self.Proxy: Any = None
        self.Shape: Any = None
        self.ViewObject = types.SimpleNamespace(Proxy=None)
        self._props: dict[str, str] = {}

    def addProperty(self, ptype: str, pname: str, group: str, doc: str) -> None:  # noqa: N802
        _ = (group, doc)
        self._props[pname] = ptype

    def __setattr__(self, key: str, value: Any) -> None:
        super().__setattr__(key, value)
        proxy = self.__dict__.get("Proxy")
        if proxy is not None and key in self.__dict__.get("_props", {}):
            if hasattr(proxy, "onChanged"):
                proxy.onChanged(self, key)


class _FakeDocument:
    def __init__(self, name: str = "MazeluHX") -> None:
        self.Name = name
        self.objects: List[_FakeObj] = []
        self.transactions: List[tuple[str, str]] = []

    def openTransaction(self, label: str) -> None:  # noqa: N802
        self.transactions.append(("open", label))

    def commitTransaction(self) -> None:  # noqa: N802
        self.transactions.append(("commit", ""))

    def abortTransaction(self) -> None:  # noqa: N802
        self.transactions.append(("abort", ""))

    def addObject(self, type_name: str, name: str) -> _FakeObj:  # noqa: N802
        obj = _FakeObj(type_name, name)
        self.objects.append(obj)
        return obj

    def recompute(self) -> None:
        for obj in self.objects:
            if obj.Proxy is not None and hasattr(obj.Proxy, "execute"):
                obj.Proxy.execute(obj)


def _install_fake_freecad(monkeypatch: pytest.MonkeyPatch) -> tuple[Any, Any, Any, _FakeDocument]:
    doc = _FakeDocument()

    class _BaseWorkbench:
        def __init__(self) -> None:
            self.toolbars: list[tuple[str, list[str]]] = []
            self.menus: list[tuple[str, list[str]]] = []
            self.ctx_menus: list[tuple[str, list[str]]] = []

        def appendToolbar(self, label: str, cmds: list[str]) -> None:  # noqa: N802
            self.toolbars.append((label, cmds))

        def appendMenu(self, label: str, cmds: list[str]) -> None:  # noqa: N802
            self.menus.append((label, cmds))

        def appendContextMenu(self, label: str, cmds: list[str]) -> None:  # noqa: N802
            self.ctx_menus.append((label, cmds))

    freecad_mod = types.ModuleType("FreeCAD")
    freecad_mod.ActiveDocument = doc
    freecad_mod.newDocument = lambda name="MazeluHX": doc
    freecad_mod.Vector = lambda x=0.0, y=0.0, z=0.0: (x, y, z)
    freecad_mod.Console = types.SimpleNamespace(PrintMessage=lambda msg: None)
    freecad_mod.Qt = types.SimpleNamespace(translate=lambda ctx, text: text)

    part_mod = types.ModuleType("Part")
    part_mod.makeCylinder = lambda r, h, pos=(0, 0, 0), axis=(0, 0, 1): _FakeShape(
        "cylinder", r=r, h=h, pos=pos, axis=axis
    )
    part_mod.makeBox = lambda dx, dy, dz, pos=(0, 0, 0): _FakeShape(
        "box", dx=dx, dy=dy, dz=dz, pos=pos
    )
    part_mod.makeCompound = lambda parts: _FakeShape("compound", parts=list(parts))
    part_mod.export = lambda objs, path: Path(path).write_text(
        "ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8"
    )

    registered_wbs: list[Any] = []
    registered_cmds: dict[str, Any] = {}
    gui_mod = types.ModuleType("FreeCADGui")
    gui_mod.Workbench = _BaseWorkbench
    gui_mod.addWorkbench = lambda wb: registered_wbs.append(wb)
    gui_mod.addCommand = lambda name, cmd: registered_cmds.__setitem__(name, cmd)
    gui_mod.Control = types.SimpleNamespace(showDialog=lambda p: p, closeDialog=lambda: None)
    gui_mod.Selection = types.SimpleNamespace(getSelection=lambda: [])
    gui_mod._registered_wbs = registered_wbs
    gui_mod._registered_cmds = registered_cmds

    monkeypatch.setitem(sys.modules, "FreeCAD", freecad_mod)
    monkeypatch.setitem(sys.modules, "Part", part_mod)
    monkeypatch.setitem(sys.modules, "FreeCADGui", gui_mod)
    return freecad_mod, part_mod, gui_mod, doc


def test_namespaced_init_gui_loads_and_registers_distinct_commands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, gui_mod, _ = _install_fake_freecad(monkeypatch)
    for mod in ("freecad.mazelu_hx.init_gui", "freecad.mazelu_hx.commands", "freecad.mazelu_hx.i18n"):
        sys.modules.pop(mod, None)

    init_gui = importlib.import_module("freecad.mazelu_hx.init_gui")
    assert len(gui_mod._registered_wbs) == 1
    wb = gui_mod._registered_wbs[0]
    assert wb.__class__.__name__ == "MazeluHXWorkbench"
    assert Path(wb.Icon).is_file()
    assert wb.GetClassName() == "Gui::PythonWorkbench"

    wb.Initialize()
    assert len(wb.toolbars) == 1
    assert len(wb.menus) == 1
    assert set(gui_mod._registered_cmds.keys()) == {
        "Mazelu_CreateFiveStandardFlange",
        "Mazelu_CreateCoilEnvelope",
        "Mazelu_ExportR12DXF",
        "Mazelu_AuditQuoteWeight",
    }

    icons = set()
    for name, cmd in gui_mod._registered_cmds.items():
        res = cmd.GetResources()
        assert Path(res["Pixmap"]).is_file(), f"Missing icon for {name}"
        icons.add(Path(res["Pixmap"]).name)
        assert "CmdType" in res
    # Each of the four commands must have its own distinct icon
    assert len(icons) == 4
    assert gui_mod._registered_cmds["Mazelu_ExportR12DXF"].GetResources()["CmdType"] == "NoTransaction"
    assert gui_mod._registered_cmds["Mazelu_AuditQuoteWeight"].GetResources()["CmdType"] == "NoTransaction"
    assert gui_mod._registered_cmds["Mazelu_CreateFiveStandardFlange"].GetResources()["CmdType"] == "AlterDoc"
    assert gui_mod._registered_cmds["Mazelu_CreateCoilEnvelope"].GetResources()["CmdType"] == "AlterDoc"
    assert init_gui.MazeluHXWorkbench.Icon == wb.Icon


def test_parametric_flange_and_coil_features_and_transactions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, _, doc = _install_fake_freecad(monkeypatch)
    from freecad.mazelu_hx.feature_objects import (
        create_coil_envelope_object,
        create_flange_object,
    )

    flange = create_flange_object(dn_mm=65, standard="EN 1092-1", doc=doc)
    assert flange.TypeId == "Part::FeaturePython"
    assert flange.BoltCount == 8
    assert flange.BoreDiameter == 77.5
    assert flange.Thickness == 18.0
    assert len(flange.Shape.cuts) == 1 + 8  # central bore + 8 bolt holes
    assert ("open", "Create DN65 Flange") in doc.transactions
    assert ("commit", "") in doc.transactions

    # Changing DN/Standard dynamically updates properties and recomputes geometry
    flange.DN = "100"
    flange.Standard = "GOST 33259-2015"
    assert flange.OuterDiameter == 215.0
    assert flange.BoreDiameter == 110.0

    coil = create_coil_envelope_object(
        {
            "length_a_mm": 1200.0,
            "height_b_mm": 600.0,
            "depth_c_mm": 200.0,
            "header_d_mm": 480.0,
            "rows": 3,
            "fpi": 8,
            "tube_od_mm": 15.88,
            "tube_wall_mm": 1.0,
            "alloy_key": "SUS316L",
            "design_pressure_mpa_g": 0.04,
            "handing": "RH",
            "split_sections": 2,
        },
        doc=doc,
    )
    assert coil.TypeId == "Part::FeaturePython"
    assert coil.BareTubeMassKg > 0.0
    parts = coil.Shape.meta["parts"]
    # 4 casing plates + 1 split divider + hollow tubes + 2 header stubs
    assert sum(1 for p in parts if p.kind == "box") == 5
    hollow_cyls = [p for p in parts if p.kind == "cylinder" and len(p.cuts) == 1]
    assert len(hollow_cyls) >= 2  # hollow tubes + 2 hollow header stubs

    # Transaction abort verification on failure during recompute
    bad_doc = _FakeDocument()
    orig_recompute = bad_doc.recompute

    def _boom() -> None:
        raise RuntimeError("Simulated FreeCAD recompute error")

    bad_doc.recompute = _boom  # type: ignore[method-assign]
    with pytest.raises(RuntimeError):
        create_flange_object(dn_mm=100, standard="EN 1092-1", doc=bad_doc)
    assert bad_doc.transactions[-1][0] == "abort"
    bad_doc.recompute = orig_recompute  # type: ignore[method-assign]


def test_package_manifest_matches_layout_and_version() -> None:
    root = Path(__file__).resolve().parent.parent
    tree = ElementTree.parse(root / "package.xml")  # noqa: S314
    xml_root = tree.getroot()
    ns = {"p": "https://wiki.freecad.org/Package_Metadata"}

    assert xml_root.findtext("p:version", namespaces=ns) == "1.1.0"
    icon_rel = xml_root.findtext("p:icon", namespaces=ns)
    assert icon_rel is not None and (root / icon_rel).is_file()

    readme_url = None
    for url_el in xml_root.findall("p:url", namespaces=ns):
        if url_el.attrib.get("type") == "readme":
            readme_url = url_el.text
    assert readme_url is not None and "raw.githubusercontent.com" in readme_url

    wb_el = xml_root.find("p:content/p:workbench", namespaces=ns)
    assert wb_el is not None
    assert wb_el.findtext("p:classname", namespaces=ns) == "MazeluHXWorkbench"
    assert wb_el.findtext("p:freecadmin", namespaces=ns) == "1.0.0"
    assert wb_el.findtext("p:pythonmin", namespaces=ns) == "3.9"
    # Verify PEP 420 namespace layout (no freecad/__init__.py)
    assert not (root / "freecad" / "__init__.py").exists()
    assert (root / "freecad" / "mazelu_hx" / "init_gui.py").is_file()
