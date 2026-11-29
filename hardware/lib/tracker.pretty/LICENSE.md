# Footprint licences

These three footprints are copied from the KiCad footprint library, with small changes:

| File | Source in the KiCad library | Change |
|---|---|---|
| `Quectel_BG95.kicad_mod` | `RF_GSM.pretty/Quectel_BG95.kicad_mod` | 3D model path points to `lib/3d/Quectel_BG95.step` |
| `JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal.kicad_mod` | `Connector_JST.pretty/` (same name) | 3D model path points to `lib/3d/JST_PH_S2B-PH-SM4-TB.step` |
| `U.FL_Hirose_U.FL-R-SMT-1_Vertical.kicad_mod` | `Connector_Coaxial.pretty/` (same name) | Solder-mask bridges allowed between the pads |

The KiCad libraries are © the KiCad library contributors and licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode), with an exception for designs that
use them (<https://www.kicad.org/libraries/license/>). These three files, as modified, are shared under the
same licence: CC BY-SA 4.0, not MIT.

`eSIM_MFF2_5x6mm.kicad_mod` and the STEP models in `../3d/` were made for this project
(`hardware/tools/make_footprints.py`, `hardware/tools/make_models.py`) and are MIT-licensed like the rest of
the repository.
