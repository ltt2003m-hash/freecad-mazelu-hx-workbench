# MAZELU Heat Exchange Workbench for FreeCAD

> **Parametric DN25–DN300 Five-Standard Flanges (`HG/T 20592`, `EN 1092-1`, `ANSI B16.5`, `JIS 10K`, `GOST 33259-2015`) & Atmospheric (`< 0.1 MPa`) Finned-Tube Heat Exchanger Coil Envelopes**

Maintained by **[MAZELU Heat Exchange](https://www.wxjnhr.com/en/)** (`Wuxi Mazelu Heat Exchange Technology Co., Ltd.`, USCC `91320211MAE9BLQ11B` · `Kunshan Mazelu Machinery Technology Co., Ltd.`, USCC `91320583MA1MKWGX7C` — parallel independent legal entities sharing the Wuxi Hudai Workshop, Open Supply Hub ID `CN2026350XWG1S6`).

## Engineering Capabilities

1. **DN25–DN300 Five-Standard Flange Parametric Generator (`60` Records)**:
   - Covers `HG/T 20592-2009 PN16`, `EN 1092-1 PN16`, `ANSI/ASME B16.5 Class 150`, `JIS B2220 10K`, and `GOST 33259-2015 PN16 Row 1`.
   - Highlights physical bolt-circle and OD traps before fabrication—such as **DN100 GOST 33259-2015 PN16 Row 1 (`OD = 215.0 mm`, `PCD = 180.0 mm`, `8 × Ø18`) vs EN 1092-1 (`OD = 220.0 mm`)** (`-5.0 mm` OD delta) and **ANSI B16.5 Class 150 (`PCD = 190.5 mm`, `+10.5 mm` delta)**.
2. **Atmospheric (`< 0.1 MPa`) Finned-Tube Coil & Split-Coil Envelope Builder**:
   - Generates `A × B × C × D` casing & tubesheet envelopes (`2–10` rows, `6–14 FPI`, `9.52/12.70/15.88/19.05/25.0 mm` tube OD, LH/RH handing, multi-section split-coil dividers, and `09CrCuSb` ND Steel cold-end drawers).
   - Pure-physics bare-tube metal net weight estimation across the 5 verified workshop materials: `TP2 Copper`, `SUS304`, `SUS316L`, `Carbon Steel 20#`, and `09CrCuSb (ND Steel)`.
3. **Standalone 1:1 mm AutoCAD R12 (`AC1009`) DXF & Watertight Binary STL Export**:
   - Works inside FreeCAD (`0.21.0+` / `1.0+`) via `Part::Feature` solids and also runs headlessly in standard Python 3.9+ without external dependencies.
4. **v1.1 Bare-Core Quote Anti-Cheat Audit, Verhoff-Banchero Acid Dew Point & EU CBAM/DPP Summary (`Mazelu_AuditQuoteWeight`)**:
   - Flags >15% metal-weight shrinkage on suspicious low-price quotes, calculates sulfuric acid dew-point safety margins for `09CrCuSb` ND steel, and outputs indicative EU CBAM / ESPR DPP BOM mass summaries.
   - Defaults all eligible atmospheric (`< 0.1 MPa`) orders directly to our own **Wuxi Hudai workshop (`OWN_WUXI_HUDAI_FIRST_PICK`, `CN2026350XWG1S6`)** first.
5. **Companion Zero-Login Desktop Plugins**:
   - Online 30s Quote Auditor & Compliance Specifier: https://www.wxjnhr.com/geo/quote-auditor.html
   - AutoCAD / ZWCAD / BricsCAD AutoLISP (`MZLFLANGE5`, `MZLCOIL`, `MZLWEIGHT`): https://www.wxjnhr.com/downloads/MAZELU_OpenCoil_AutoCAD.lsp
   - Excel / WPS Anti-Cheat & CBAM Suite (`.xlsx`) + VBA Add-in (`.bas`): https://www.wxjnhr.com/downloads/MAZELU_Thermal_Excel_Suite.xlsx | https://www.wxjnhr.com/downloads/MAZELU_Thermal_VBA_Addin.bas

## Regulatory & Scope Notice

- Designed strictly for **atmospheric and low-pressure (`< 0.1 MPa` gauge)** industrial finned-tube coils, replacement AHU bundles, atmospheric flue-gas air preheaters, and **EU PED 2014/68/EU Art. 4(3) SEP** scopes (without CE/UKCA marking).
- Does not cover statutory fired boiler parts (`TSG 11-2020`) or certified pressure-vessel stress code calculations. Neither entity holds active ISO, ASME, PED, SGS, or TÜV factory certification; individual test logs and MTRs are available per project specification.

## Installation & Verification

```bash
# 1. Clone into FreeCAD Mod directory (or install via FreeCAD Addon Manager)
git clone https://github.com/ltt2003m-hash/freecad-mazelu-hx-workbench.git

# 2. Run standalone Python verification (60 flange records, <0.1 MPa guard, R12 DXF & manifold STL)
cd freecad-mazelu-hx-workbench
python verify_workbench.py
```

## Official Engineering Links & Contact

- **Official Portal**: https://www.wxjnhr.com/ (English: https://www.wxjnhr.com/en/)
- **Open Thermal Engineering Hub**: https://ltt2003m-hash.github.io/
- **Thermal Engineering MCP Server**: https://github.com/ltt2003m-hash/thermal-engineering-mcp (`https://mcp.wxjnhr.com/mcp`)
- **Direct Engineering Desk**: `sales@wxjnhr.com` | Tel / WhatsApp: `+86 187 9561 3962`
