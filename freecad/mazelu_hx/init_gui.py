"""Modern FreeCAD namespaced GUI workbench registration (freecad.mazelu_hx.init_gui)."""

from __future__ import annotations

from pathlib import Path

import FreeCADGui as Gui  # type: ignore

from .i18n import translate

_ICON_PATH = str(
    Path(__file__).resolve().parent / "resources" / "icons" / "mazelu_hx_workbench.svg"
)


class MazeluHXWorkbench(Gui.Workbench):
    """Parametric DN25-DN300 five-standard flanges and <0.1 MPa finned-tube coil envelopes."""

    MenuText = translate("MazeluHX", "MAZELU Heat Exchange")
    ToolTip = translate(
        "MazeluHX",
        "Parametric DN25-DN300 five-standard flanges and atmospheric (<0.1 MPa) "
        "finned-tube coil envelopes",
    )
    Icon = _ICON_PATH

    def Initialize(self) -> None:  # noqa: N802
        from . import commands  # noqa: F401

        cmd_list = [
            "Mazelu_CreateFiveStandardFlange",
            "Mazelu_CreateCoilEnvelope",
            "Mazelu_ExportR12DXF",
            "Mazelu_AuditQuoteWeight",
        ]
        label = translate("MazeluHX", "MAZELU Heat Exchange")
        self.appendToolbar(label, cmd_list)
        self.appendMenu(label, cmd_list)

    def Activated(self) -> None:  # noqa: N802
        return None

    def Deactivated(self) -> None:  # noqa: N802
        return None

    def ContextMenu(self, recipient: str) -> None:  # noqa: N802
        _ = recipient
        self.appendContextMenu(
            translate("MazeluHX", "MAZELU Heat Exchange"),
            ["Mazelu_CreateFiveStandardFlange", "Mazelu_CreateCoilEnvelope"],
        )

    def GetClassName(self) -> str:  # noqa: N802
        return "Gui::PythonWorkbench"


Gui.addWorkbench(MazeluHXWorkbench())
