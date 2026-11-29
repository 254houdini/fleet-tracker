"""Write the project's custom footprints into lib/tracker.pretty (KiCad has no MFF2 eSIM footprint).

MFF2 (ETSI TS 102 671) is an 8-contact SON package, 5 x 6 mm, 1.27 mm pitch. Pads are named after the
ISO 7816 contact they carry (C1..C8), so they match the generic SIM_Card symbol:
    package pin  1  2  3  4  5  6  7  8
    contact      C5 C6 C7 C8 C4 C3 C2 C1
                 GND VPP IO NC NC CLK RST VCC
Check this map and the land pattern against the datasheet of the eUICC you actually buy before ordering boards.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, 'lib', 'tracker.pretty')

PIN_TO_CONTACT = {1: 5, 2: 6, 3: 7, 4: 8, 5: 4, 6: 3, 7: 2, 8: 1}
PITCH, PAD_X, PAD_W, PAD_H = 1.27, 2.75, 1.0, 0.65
BODY_W, BODY_H = 5.0, 6.0


def line(x0, y0, x1, y1, layer, w):
    return f'\t(fp_line (start {x0} {y0}) (end {x1} {y1}) (stroke (width {w}) (type solid)) (layer "{layer}"))\n'


def rect(x0, y0, x1, y1, layer, w):
    return f'\t(fp_rect (start {x0} {y0}) (end {x1} {y1}) (stroke (width {w}) (type solid)) (fill no) (layer "{layer}"))\n'


def mff2():
    s = ['(footprint "eSIM_MFF2_5x6mm"\n\t(version 20241229)\n\t(generator "fleet-tracker")\n\t(layer "F.Cu")\n',
         '\t(descr "eSIM / eUICC, MFF2 package (ETSI TS 102 671), SON-8 5x6 mm, P1.27 mm. Pads named by ISO 7816 contact (C1-C8)")\n',
         '\t(tags "eSIM eUICC MFF2 SIM")\n',
         '\t(property "Reference" "REF**" (at 0 -4.2 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n',
         '\t(property "Value" "eSIM_MFF2" (at 0 4.2 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n',
         '\t(attr smd)\n']
    hw, hh = BODY_W / 2, BODY_H / 2
    s.append(rect(-hw, -hh, hw, hh, 'F.Fab', 0.1))
    s.append(line(-hw, -hh + 1, -hw + 1, -hh, 'F.Fab', 0.1))
    # silkscreen: top and bottom edges only (the side edges sit under the pads), plus a pin-1 dot
    s.append(line(-hw + 0.9, -hh - 0.12, hw - 0.9, -hh - 0.12, 'F.SilkS', 0.12))
    s.append(line(-hw + 0.9, hh + 0.12, hw - 0.9, hh + 0.12, 'F.SilkS', 0.12))
    s.append(f'\t(fp_circle (center {-PAD_X - 0.9} {-1.5 * PITCH - 0.9}) (end {-PAD_X - 0.75} {-1.5 * PITCH - 0.9}) (stroke (width 0.3) (type solid)) (fill yes) (layer "F.SilkS"))\n')
    s.append(rect(-PAD_X - PAD_W / 2 - 0.25, -hh - 0.25, PAD_X + PAD_W / 2 + 0.25, hh + 0.25, 'F.CrtYd', 0.05))
    for pin in range(1, 9):
        if pin <= 4:
            x, y = -PAD_X, (pin - 2.5) * PITCH
        else:
            x, y = PAD_X, (6.5 - pin) * PITCH
        c = PIN_TO_CONTACT[pin]
        s.append(f'\t(pad "{c}" smd roundrect (at {x:.3f} {y:.3f}) (size {PAD_W} {PAD_H}) (layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio 0.25))\n')
    s.append('\t(model "${KIPRJMOD}/lib/3d/eSIM_MFF2.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n')
    s.append(')\n')
    return ''.join(s)


def ufl_with_mask_bridge():
    """KiCad's u.FL footprint has one solder-mask opening over the signal and ground pads, which is how the
    part is meant to be soldered. Save a copy flagged 'allow solder mask bridges' so DRC accepts it."""
    import sys
    import pcbnew
    sys.path.insert(0, os.path.dirname(__file__))
    import design
    src = os.path.join(design.KICAD_SHARE, 'footprints', 'Connector_Coaxial.pretty')
    fp = pcbnew.FootprintLoad(src, 'U.FL_Hirose_U.FL-R-SMT-1_Vertical')
    fp.SetAllowSolderMaskBridges(True)
    fp.SetFPID(pcbnew.LIB_ID('tracker', 'U.FL_Hirose_U.FL-R-SMT-1_Vertical'))
    pcbnew.PCB_IO_KICAD_SEXPR().FootprintSave(LIB, fp)
    print('wrote', os.path.join(LIB, 'U.FL_Hirose_U.FL-R-SMT-1_Vertical.kicad_mod'))


def with_project_model(lib, name, model):
    """Copy a KiCad library footprint whose 3D model isn't installed, pointing it at our own STEP model."""
    import re, sys
    sys.path.insert(0, os.path.dirname(__file__))
    import design
    src = os.path.join(design.KICAD_SHARE, 'footprints', lib + '.pretty', name + '.kicad_mod')
    txt = open(src, encoding='utf-8').read()
    txt, n = re.subn(r'\(model "[^"]*"', '(model "${KIPRJMOD}/lib/3d/' + model + '"', txt)
    assert n == 1, (name, n)
    open(os.path.join(LIB, name + '.kicad_mod'), 'w', encoding='utf-8', newline='\n').write(txt)
    print('wrote', name, '->', model)


if __name__ == '__main__':
    with_project_model('RF_GSM', 'Quectel_BG95', 'Quectel_BG95.step')
    with_project_model('Connector_JST', 'JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal', 'JST_PH_S2B-PH-SM4-TB.step')
    os.makedirs(LIB, exist_ok=True)
    path = os.path.join(LIB, 'eSIM_MFF2_5x6mm.kicad_mod')
    open(path, 'w', encoding='utf-8', newline='\n').write(mff2())
    print('wrote', path)
    ufl_with_mask_bridge()
