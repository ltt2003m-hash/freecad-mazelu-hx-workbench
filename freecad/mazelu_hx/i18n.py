"""Translation helpers compatible with FreeCAD Qt and headless Python."""

from __future__ import annotations

try:
    import FreeCAD as App  # type: ignore

    _qt_translate = App.Qt.translate
except Exception:  # noqa: BLE001
    _qt_translate = None


def QT_TRANSLATE_NOOP(context: str, text: str) -> str:  # noqa: N802
    """Mark a string literal for Qt Linguist extraction without translating yet."""
    _ = context
    return text


def translate(context: str, text: str) -> str:
    """Translate a user-facing string when running inside FreeCAD, else return as-is."""
    if _qt_translate is not None:
        try:
            return str(_qt_translate(context, text))
        except Exception:  # noqa: BLE001
            return text
    return text
