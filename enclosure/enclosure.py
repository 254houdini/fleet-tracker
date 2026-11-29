"""Tracker enclosure, internal antennas and battery, built with build123d.
Run:  .venv\\Scripts\\python.exe enclosure\\enclosure.py

Frame (mm, Z up): origin = centre of the PCB at its bottom face. X = board x - 31, Y = 23 - board y.
That matches the board GLB exported by kicad-cli with --user-origin at the board centre, so the viewer
can drop both files into one scene without any transform.

Stack-up inside the case, bottom to top:
  floor (2 mm) | LiPo 503040 (40 x 30 x 5 mm, ~600 mAh) | 8 mm standoffs | PCB 1.6 mm | parts (max 4.8 mm)
  | GNSS patch (25 x 25 x 4 mm) and LTE flex antenna stuck under the lid | lid (2 mm)
Outputs (enclosure/out/): case_bottom / case_lid / button / light_pipes as STEP + STL for printing,
and tracker_parts.glb for the 3D viewer.
"""
import os
from build123d import (Box, Cylinder, Pos, Rot, Text, Compound, Color, Align, Plane, extrude, export_step, export_stl, export_gltf, Axis)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
MIN = (Align.CENTER, Align.CENTER, Align.MIN)

# ---- key dimensions
BOARD_W, BOARD_H, BOARD_T = 62.0, 46.0, 1.6
IN_X, IN_Y = 70.0, 54.0          # cavity
WALL, FLOOR, TOP = 2.0, 2.0, 2.0
OUT_X, OUT_Y = IN_X + 2 * WALL, IN_Y + 2 * WALL
R_OUT = 5.0
Z_FLOOR_TOP = -8.0               # standoff height below the PCB
Z_BOTTOM = Z_FLOOR_TOP - FLOOR
Z_CEIL = BOARD_T + 9.0           # inside of the lid
Z_TOP = Z_CEIL + TOP
Z_SPLIT = 6.0                    # where the lid meets the base
CASE_DX = 3.3                    # case shifted right so the left wall meets the USB-C receptacle mouth


def b2e(bx, by):
    """PCB coordinates (mm, origin top-left) -> enclosure frame."""
    return bx - BOARD_W / 2, BOARD_H / 2 - by


HOLES = [b2e(3.5, 3.5), b2e(58.5, 3.5), b2e(3.5, 42.5), b2e(58.5, 42.5)]
LID_SCREWS = [(-29.9, 25.0), (-29.9, -25.0), (35.3, 24.2), (35.3, -24.2)]   # clear of the PCB's rounded corners
BOSS_R = 2.2
USB = b2e(0, 22.6)               # USB-C centre line (y); the port is on the left wall
USB_Z = BOARD_T + 1.63
LEDS = {'CHG': b2e(14.6, 42.2), 'NET': b2e(24.4, 42.2)}
BUTTON = b2e(9.6, 41.4)
GNSS_PATCH = (17.0, 8.0)         # over the eSIM / GNSS connector corner, away from the LTE antenna
LTE_FLEX = (-11.5, IN_Y / 2 - 0.6)   # flex antenna stuck to the inside of the top wall, away from the GNSS patch


def rbox(x, y, z, r):
    """Box standing on Z=0 with its vertical edges rounded."""
    b = Box(x, y, z, align=MIN)
    return b.fillet(r, b.edges().filter_by(Axis.Z))


def shell(z0, z1):
    outer = Pos(CASE_DX, 0, z0) * Box(OUT_X, OUT_Y, z1 - z0, align=MIN)
    outer = outer.fillet(R_OUT, outer.edges().filter_by(Axis.Z))
    return outer


def cavity(z0, z1):
    c = Pos(CASE_DX, 0, z0) * Box(IN_X, IN_Y, z1 - z0, align=MIN)
    return c.fillet(R_OUT - WALL, c.edges().filter_by(Axis.Z))


def usb_port():
    """Opening for a USB-C plug's overmould (12.8 x 6.8 mm stadium) through the left wall, so the plug's
    metal shell reaches the receptacle, whose mouth sits at the inside face of the wall."""
    port = Pos(-OUT_X / 2 + CASE_DX - 1, USB[1], USB_Z) * Rot(0, 90, 0) *         Box(6.8, 12.8, WALL + 1.6, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return port.fillet(3.3, port.edges().filter_by(Axis.X))


def base():
    b = shell(Z_BOTTOM, Z_SPLIT) - cavity(Z_FLOOR_TOP, Z_SPLIT + 1)
    for x, y in HOLES:                       # PCB standoffs with M2 pilot holes
        b += Pos(x, y, Z_FLOOR_TOP) * Cylinder(2.6, -Z_FLOOR_TOP, align=MIN)
        b -= Pos(x, y, Z_FLOOR_TOP - 1) * Cylinder(0.9, -Z_FLOOR_TOP + 2, align=MIN)
    for x, y in LID_SCREWS:                  # lid screw bosses
        b += Pos(x, y, Z_FLOOR_TOP) * Cylinder(BOSS_R, Z_SPLIT - Z_FLOOR_TOP, align=MIN)
        b -= Pos(x, y, Z_FLOOR_TOP + 2) * Cylinder(0.9, Z_SPLIT - Z_FLOOR_TOP, align=MIN)
    # battery cradle: two low rails keep the LiPo from sliding
    for sy in (-1, 1):
        b += Pos(0, sy * 16.5, Z_FLOOR_TOP) * Box(36, 1.2, 2.0, align=MIN)
    b -= usb_port()
    # mounting ears on the outside, for a cable tie or two screws under a dashboard
    for sx in (-1, 1):
        b += Pos(CASE_DX + sx * (OUT_X / 2 + 4), 0, Z_BOTTOM) * rbox(10, 16, 3, 3)
        b -= Pos(CASE_DX + sx * (OUT_X / 2 + 5), 0, Z_BOTTOM - 1) * rbox(3.4, 8, 5, 1.5)   # slot for a screw or cable tie
    return b


def lid():
    l = shell(Z_SPLIT, Z_TOP) - cavity(Z_SPLIT - 1, Z_CEIL)
    # locating lip that drops 2 mm inside the base wall
    lip = cavity(Z_SPLIT - 2, Z_SPLIT) - Pos(0, 0, Z_SPLIT - 3) * rbox(IN_X - 2.4, IN_Y - 2.4, 4, R_OUT - WALL - 1.2)
    l += lip
    for x, y in LID_SCREWS:
        l += Pos(x, y, Z_SPLIT) * Cylinder(BOSS_R, Z_CEIL - Z_SPLIT, align=MIN)
        l -= Pos(x, y, Z_SPLIT - 1) * Cylinder(1.1, Z_TOP - Z_SPLIT + 2, align=MIN)          # M2 clearance
        l -= Pos(x, y, Z_TOP - 1.4) * Cylinder(2.1, 2, align=MIN)                            # counterbore
    for x, y in LEDS.values():
        l -= Pos(x, y, Z_CEIL - 1) * Cylinder(1.1, TOP + 2, align=MIN)
    l -= Pos(*BUTTON, Z_CEIL - 1) * Cylinder(2.6, TOP + 2, align=MIN)
    l -= usb_port()
    # debossed marks on top
    for txt, x, y, size in (('fleet-stream', CASE_DX, 6, 6.0), ('tracker', CASE_DX, -2.5, 4.0),
                            ('CHG', LEDS['CHG'][0], LEDS['CHG'][1] + 3.2, 2.2), ('NET', LEDS['NET'][0], LEDS['NET'][1] + 3.2, 2.2),
                            ('PWR', BUTTON[0], BUTTON[1] + 4.4, 2.2)):
        t = Text(txt, font_size=size, align=(Align.CENTER, Align.CENTER))
        l -= extrude(Plane.XY.offset(Z_TOP - 0.4).location * Pos(x, y, 0) * t, amount=1)
    return l


def button():
    cap = Pos(*BUTTON, Z_CEIL - 0.6) * Cylinder(2.35, TOP + 1.2, align=MIN)
    flange = Pos(*BUTTON, Z_CEIL - 1.4) * Cylinder(3.4, 0.8, align=MIN)
    stem = Pos(*BUTTON, BOARD_T + 1.8) * Cylinder(1.0, Z_CEIL - 1.4 - (BOARD_T + 1.8), align=MIN)
    return cap + flange + stem


def light_pipes():
    parts = []
    for x, y in LEDS.values():
        parts.append(Pos(x, y, BOARD_T + 1.3) * Cylinder(1.0, Z_TOP - (BOARD_T + 1.3) + 0.2, align=MIN))
    return Compound(children=parts)


def battery():
    cell = Pos(0, 0, Z_FLOOR_TOP) * rbox(40, 30, 5, 1.5)
    tab = Pos(21, -6, Z_FLOOR_TOP + 1.5) * Box(4, 8, 2, align=MIN)
    return cell + tab


def gnss_patch():
    x, y = GNSS_PATCH
    ceramic = Pos(x, y, Z_CEIL - 4.1) * Box(25, 25, 4, align=MIN)
    silver = Pos(x, y, Z_CEIL - 0.1) * Box(19, 19, 0.06, align=MIN)                      # radiating element faces the sky
    feed = Pos(x + 3, y + 3, Z_CEIL - 4.7) * Cylinder(0.7, 0.6, align=MIN)
    return ceramic, silver, feed


def lte_flex():
    x, y = LTE_FLEX
    return Pos(x, y, BOARD_T + 0.6) * Box(35, 0.3, 7.5, align=MIN)


def usb_plug(out=0.0):
    """USB-C cable plug, fully inserted at out=0; `out` pulls it back along -X (for the animation)."""
    mouth = -BOARD_W / 2 - 1.1                       # receptacle mouth (footprint courtyard edge)
    tip = mouth + 6.2                                 # inserted depth
    y, z = USB[1], USB_Z
    shell_ = Pos(tip - out, y, z) * Rot(0, -90, 0) * Box(2.4, 8.25, 6.6, align=MIN)
    shell_ = shell_.fillet(1.1, shell_.edges().filter_by(Axis.X))
    mould = Pos(tip - 6.6 - out, y, z) * Rot(0, -90, 0) * Box(6.4, 12.2, 18, align=MIN)
    mould = mould.fillet(2.9, mould.edges().filter_by(Axis.X))
    cable = Pos(tip - 24.6 - out, y, z) * Rot(0, -90, 0) * Cylinder(1.8, 30, align=MIN)
    return shell_, mould + cable


def cable(a, b, z0, z1):
    """u.FL coax as a straight-ish run from the connector up to the antenna feed (shown only in the viewer)."""
    import math
    (ax, ay), (bx, by) = a, b
    length = math.hypot(bx - ax, by - ay)
    run = Pos((ax + bx) / 2, (ay + by) / 2, (z0 + z1) / 2) * Rot(0, 0, math.degrees(math.atan2(by - ay, bx - ax))) * \
        Rot(0, math.degrees(math.atan2(length, z1 - z0)), 0) * Cylinder(0.6, math.hypot(length, z1 - z0))
    return run


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    pieces = {
        'case_bottom': (base(), (0.16, 0.17, 0.19)),
        'case_lid': (lid(), (0.20, 0.21, 0.24)),
        'button': (button(), (0.95, 0.55, 0.10)),
        'light_pipes': (light_pipes(), (0.85, 0.92, 1.00)),
    }
    for name, (shape, rgb) in pieces.items():
        shape.label, shape.color = name, Color(*rgb)     # set before export so the STEP files carry colour
        export_step(shape, os.path.join(OUT, name + '.step'))
        export_stl(shape, os.path.join(OUT, name + '.stl'))
        print('wrote', name, '.step/.stl')

    ceramic, silver, feed = gnss_patch()
    extras = {
        'battery': (battery(), (0.22, 0.42, 0.75)),
        'gnss_patch': (ceramic, (0.80, 0.70, 0.52)),
        'gnss_patch_element': (silver, (0.85, 0.85, 0.88)),
        'gnss_feed': (feed, (0.85, 0.85, 0.88)),
        'lte_antenna': (lte_flex(), (0.85, 0.55, 0.12)),
        'cable_lte': (cable(b2e(16.75, 4.2), (LTE_FLEX[0] - 2, LTE_FLEX[1] - 0.3), BOARD_T + 1.3, BOARD_T + 4.0), (0.10, 0.10, 0.10)),
        'cable_gnss': (cable(b2e(40.6, 9.6), (GNSS_PATCH[0] + 3, GNSS_PATCH[1] + 3), BOARD_T + 1.3, Z_CEIL - 4.7), (0.10, 0.10, 0.10)),
        'usb_plug_shell': (usb_plug()[0], (0.78, 0.79, 0.80)),
        'usb_plug': (usb_plug()[1], (0.92, 0.92, 0.93)),
    }
    for name, (shape, rgb) in extras.items():         # STEP copies for the KiCad renders in make_media.py
        shape.label, shape.color = name, Color(*rgb)
        export_step(shape, os.path.join(OUT, name + '.step'))
    children = []
    for name, (shape, rgb) in {**pieces, **extras}.items():
        shape.label = name
        shape.color = Color(*rgb)
        children.append(shape)
    assembly = Compound(children=children, label='tracker_parts')
    export_gltf(assembly, os.path.join(OUT, 'tracker_parts.glb'), binary=True, linear_deflection=0.05, angular_deflection=0.3)
    print('wrote tracker_parts.glb')
    print(f'outer size {OUT_X + 0:.0f} x {OUT_Y:.0f} x {Z_TOP - Z_BOTTOM:.1f} mm (+ mounting ears)')
