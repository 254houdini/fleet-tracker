"""3D models (STEP) for the parts whose models KiCad doesn't ship, made with build123d.
Run with the project's venv:  .venv\\Scripts\\python.exe hardware\\tools\\make_models.py

Dimensions are the nominal package sizes from the datasheets; they are for the 3D view and the enclosure
fit check, not for mechanical sign-off.
- Quectel BG95-M3: 23.6 x 20.4 x 2.25 mm LGA module with a metal shield can.
- eSIM MFF2: 5 x 6 x 0.9 mm SON-8 (ETSI TS 102 671).
- JST S2B-PH-SM4-TB: 2-pin PH side-entry SMD header (body ~7.9 x 5.5 x 4.8 mm).
Origin = footprint origin, Z = 0 on the board's top surface, units mm.
"""
import os
from build123d import (Box, Cylinder, Pos, Rot, Text, Compound, Color, Align, Location, export_step, extrude, Plane)

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lib', '3d')
MIN = (Align.CENTER, Align.CENTER, Align.MIN)


def colored(shape, rgb, label):
    shape.color = Color(*rgb)
    shape.label = label
    return shape


def engraved_text(txt, size, z, depth=0.03):
    t = Text(txt, font_size=size, align=(Align.CENTER, Align.CENTER))
    return extrude(Plane.XY.offset(z).location * t, amount=depth)


def bg95():
    # module PCB: 20.4 (x) x 23.6 (y), 0.8 mm thick, then the shield can on top
    pcb = colored(Pos(0, 0, 0.0) * Box(20.4, 23.6, 0.8, align=MIN), (0.10, 0.32, 0.20), 'BG95 substrate')
    can = Pos(0, 0, 0.8) * Box(19.6, 22.8, 1.45, align=MIN)
    can = colored(can, (0.78, 0.79, 0.80), 'BG95 shield')
    marks = [engraved_text('QUECTEL', 2.0, 2.25, 0.02), Pos(0, -3.0, 0) * engraved_text('BG95-M3', 2.6, 2.25, 0.02),
             Pos(0, -6.0, 0) * engraved_text('LTE-M  NB-IoT  GNSS', 1.1, 2.25, 0.02)]
    label = colored(Compound(children=[Pos(0, 3.0, 0) * marks[0], marks[1], marks[2]]), (0.15, 0.15, 0.17), 'BG95 marking')
    dot = colored(Pos(-8.4, 10.0, 2.25) * Cylinder(0.5, 0.02, align=MIN), (0.15, 0.15, 0.17), 'pin 1')
    return Compound(children=[pcb, can, label, dot], label='Quectel_BG95')


def esim():
    body = colored(Box(5.0, 6.0, 0.9, align=MIN), (0.07, 0.07, 0.08), 'MFF2 body')
    leads = []
    for sx in (-1, 1):
        for i in range(4):
            y = (i - 1.5) * 1.27
            leads.append(Pos(sx * 2.3, y, 0) * Box(0.45, 0.6, 0.2, align=MIN))
    leads = colored(Compound(children=leads), (0.85, 0.85, 0.82), 'MFF2 leads')
    mark = colored(Pos(0, 0.6, 0.9) * engraved_text('eSIM', 1.1, 0.0, 0.015), (0.85, 0.85, 0.85), 'marking')
    dot = colored(Pos(-1.7, -2.3, 0.9) * Cylinder(0.3, 0.015, align=MIN), (0.85, 0.85, 0.85), 'pin 1')
    return Compound(children=[body, leads, mark, dot], label='eSIM_MFF2')


def jst_ph2():
    housing = Pos(0, 1.6, 0) * Box(7.9, 5.5, 4.8, align=MIN)
    socket = Pos(0, 3.1, 0.7) * Box(5.6, 2.6, 3.0, align=MIN)          # opening on the +y (mating) face
    housing = colored(housing - socket, (0.93, 0.91, 0.84), 'PH housing')
    pins = []
    for x in (-1.0, 1.0):
        pins.append(Pos(x, -2.85, 0) * Box(0.64, 3.2, 0.2, align=MIN))           # SMD foot
        pins.append(Pos(x, -1.2, 0) * Box(0.64, 0.3, 2.2, align=MIN))            # riser into the housing
        pins.append(Pos(x, 2.5, 1.9) * Box(0.64, 4.0, 0.64, align=MIN))          # contact inside the socket
    tabs = [Pos(sx * 3.35, 2.9, 0) * Box(1.2, 3.0, 0.3, align=MIN) for sx in (-1, 1)]
    metal = colored(Compound(children=pins + tabs), (0.80, 0.70, 0.40), 'PH contacts')
    return Compound(children=[housing, metal], label='JST_PH_S2B-PH-SM4-TB')


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for name, fn in (('Quectel_BG95', bg95), ('eSIM_MFF2', esim), ('JST_PH_S2B-PH-SM4-TB', jst_ph2)):
        path = os.path.join(OUT, name + '.step')
        export_step(fn(), path)
        print('wrote', path, os.path.getsize(path), 'bytes')
