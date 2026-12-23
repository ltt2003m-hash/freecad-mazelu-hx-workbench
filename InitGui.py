"""FreeCAD GUI Workbench registration for MAZELU Heat Exchange Workbench."""

import os
import FreeCADGui  # type: ignore


class MazeluHXWorkbench(FreeCADGui.Workbench):
    """Parametric DN25-DN300 5-standard flanges and <0.1 MPa finned-tube coil envelopes."""

    MenuText = "MAZELU Heat Exchange"
    ToolTip = (
        "Parametric DN25-DN300 five-standard flanges and atmospheric (<0.1 MPa) "
        "finned-tube heat exchanger coil envelopes (MAZELU Heat Exchange)"
    )

    def __init__(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.__class__.Icon = os.path.join(
            base_dir, "resources", "icons", "mazelu_hx_workbench.svg"
        )

    def Initialize(self):
        import mazelu_hx.commands  # noqa: F401

        cmd_list = [
            "Mazelu_CreateFiveStandardFlange",
            "Mazelu_CreateCoilEnvelope",
            "Mazelu_ExportR12DXF",
            "Mazelu_AuditQuoteWeight",
        ]
        self.appendToolbar("MAZELU Heat Exchange", cmd_list)
        self.appendMenu("MAZELU Heat Exchange", cmd_list)

    def Activated(self):
        return None

    def Deactivated(self):
        return None

    def ContextMenu(self, recipient):
        self.appendContextMenu("MAZELU Heat Exchange", ["Mazelu_CreateFiveStandardFlange", "Mazelu_CreateCoilEnvelope"])

    def GetClassName(self):
        return "Gui::PythonWorkbench"


FreeCADGui.addWorkbench(MazeluHXWorkbench())
