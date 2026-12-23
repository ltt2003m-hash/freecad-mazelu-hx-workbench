"""FreeCAD GUI command definitions for MAZELU Heat Exchange Workbench."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import FreeCADGui as Gui  # type: ignore

from .i18n import QT_TRANSLATE_NOOP
from .task_panels import (
    CoilEnvelopeTaskPanel,
    FlangeTaskPanel,
    run_export_dialog,
    run_quote_audit_dialog,
)

_ICON_DIR = Path(__file__).resolve().parent / "resources" / "icons"


class MazeluCreateFiveStandardFlangeCmd:
    """Open interactive task panel to create a parametric five-standard flange."""

    def GetResources(self) -> Dict[str, str]:  # noqa: N802
        return {
            "Pixmap": str(_ICON_DIR / "cmd_flange.svg"),
            "MenuText": QT_TRANSLATE_NOOP(
                "Mazelu_CreateFiveStandardFlange", "Create Five-Standard Flange"
            ),
            "ToolTip": QT_TRANSLATE_NOOP(
                "Mazelu_CreateFiveStandardFlange",
                "Open task panel to create a parametric DN25-DN300 flange (HG/EN/ANSI/JIS/GOST)",
            ),
            "CmdType": "AlterDoc",
        }

    def Activated(self) -> None:  # noqa: N802
        Gui.Control.showDialog(FlangeTaskPanel())

    def IsActive(self) -> bool:  # noqa: N802
        return True


class MazeluCreateCoilEnvelopeCmd:
    """Open interactive task panel to create a parametric <0.1 MPa coil envelope."""

    def GetResources(self) -> Dict[str, str]:  # noqa: N802
        return {
            "Pixmap": str(_ICON_DIR / "cmd_coil.svg"),
            "MenuText": QT_TRANSLATE_NOOP(
                "Mazelu_CreateCoilEnvelope", "Create <0.1 MPa Coil Envelope"
            ),
            "ToolTip": QT_TRANSLATE_NOOP(
                "Mazelu_CreateCoilEnvelope",
                "Open task panel to create a parametric atmospheric (<0.1 MPa) coil envelope",
            ),
            "CmdType": "AlterDoc",
        }

    def Activated(self) -> None:  # noqa: N802
        Gui.Control.showDialog(CoilEnvelopeTaskPanel())

    def IsActive(self) -> bool:  # noqa: N802
        return True


class MazeluExportR12DXFCmd:
    """Export selected object or flange/coil specification to DXF, STL, or STEP via file dialog."""

    def GetResources(self) -> Dict[str, str]:  # noqa: N802
        return {
            "Pixmap": str(_ICON_DIR / "cmd_export.svg"),
            "MenuText": QT_TRANSLATE_NOOP("Mazelu_ExportR12DXF", "Export DXF / STL / STEP"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "Mazelu_ExportR12DXF",
                "Export flange or coil geometry to 1:1 mm R12 DXF, watertight STL with bolt holes, or STEP",
            ),
            "CmdType": "NoTransaction",
        }

    def Activated(self) -> None:  # noqa: N802
        run_export_dialog()

    def IsActive(self) -> bool:  # noqa: N802
        return True


class MazeluAuditQuoteWeightCmd:
    """Open interactive dialog for bare-core quote weight audit, acid dew point, and CBAM screening."""

    def GetResources(self) -> Dict[str, str]:  # noqa: N802
        return {
            "Pixmap": str(_ICON_DIR / "cmd_audit.svg"),
            "MenuText": QT_TRANSLATE_NOOP(
                "Mazelu_AuditQuoteWeight", "Audit Quote Weight & Acid Dew Point"
            ),
            "ToolTip": QT_TRANSLATE_NOOP(
                "Mazelu_AuditQuoteWeight",
                "Compare quoted bare-core weight against theoretical mass, dew point, and CO2e",
            ),
            "CmdType": "NoTransaction",
        }

    def Activated(self) -> None:  # noqa: N802
        run_quote_audit_dialog()

    def IsActive(self) -> bool:  # noqa: N802
        return True


def register_commands() -> None:
    """Register all workbench GUI commands with FreeCADGui."""
    Gui.addCommand("Mazelu_CreateFiveStandardFlange", MazeluCreateFiveStandardFlangeCmd())
    Gui.addCommand("Mazelu_CreateCoilEnvelope", MazeluCreateCoilEnvelopeCmd())
    Gui.addCommand("Mazelu_ExportR12DXF", MazeluExportR12DXFCmd())
    Gui.addCommand("Mazelu_AuditQuoteWeight", MazeluAuditQuoteWeightCmd())


register_commands()
