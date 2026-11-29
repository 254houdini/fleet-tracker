"""Builds the README images and animations from KiCad 3D renders of the real design files.

  media/board_spin.gif      the board turning over (top -> bottom -> top)
  media/assembly.gif        the case opening up: lid, antennas, PCB, battery, base
  media/inside.png          the assembled tracker with a see-through lid
  media/power_on.gif        USB-C plugged in (charge LED), power key, then the network LED through
                            boot -> eSIM profile -> network search -> attached -> uplink

The case, battery, antennas and USB plug come from enclosure/out/*.step (run enclosure/enclosure.py first).
They are added to a temporary copy of the board as extra 3D models on one footprint, so KiCad renders the
whole product. LED glows are drawn on top of the renders at the LEDs' real board coordinates.

Usage:  py hardware/tools/make_media.py <path to kicad-cli.exe> [spin] [assembly] [inside] [power]
Needs Pillow (py -m pip install Pillow).
"""
import math, os, re, subprocess, sys, tempfile, uuid
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PCB = os.path.join(ROOT, 'hardware', 'fleet-tracker.kicad_pcb')
PARTS = os.path.join(ROOT, 'enclosure', 'out')
OUT = os.path.join(ROOT, 'media')
KICAD_CLI = sys.argv[1] if len(sys.argv) > 1 else 'kicad-cli'
BG = (13, 17, 23)
DIM = (125, 135, 148)
BOARD_W, BOARD_H, BOARD_T = 62.0, 46.0, 1.6
CENTRE = (131.0, 123.0)            # board centre on the KiCad sheet (gen_pcb.py: origin 100,100 + 31,23)
LED = {'chg': (14.6, 42.2, (255, 50, 35)), 'net': (24.4, 42.2, (60, 255, 120))}   # mm from the board's top-left
FONT = 'bahnschrift.ttf' if os.name == 'nt' else None


def font(size):
    return ImageFont.truetype(FONT, size) if FONT else ImageFont.load_default()


# ------------------------------------------------------------------ scene: board + extra models
def scene_pcb(tmp, models, name='scene'):
    """Copy of the board with one extra footprint carrying `models`: [(part, dz, opacity, dx)]."""
    lines = []
    for part, dz, opacity, dx in models:
        path = os.path.join(PARTS, part + '.step').replace('\\', '/')
        lines.append(f'\t\t(model "{path}" (offset (xyz {dx:.3f} 0 {dz - BOARD_T:.3f})) (scale (xyz 1 1 1)) '
                     f'(rotate (xyz 0 0 0)) (opacity {opacity:.2f}))')
    fp = ('\t(footprint "fleet-tracker:SCENE" (layer "F.Cu") (uuid "%s") (at %s %s)\n'
          '\t\t(property "Reference" "SCENE1" (at 0 0 0) (layer "F.SilkS") (hide yes) (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))\n'
          '\t\t(property "Value" "scene" (at 0 0 0) (layer "F.Fab") (hide yes) (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))\n'
          '\t\t(attr board_only exclude_from_pos_files exclude_from_bom)\n%s\n\t)\n') % (
        uuid.uuid4(), CENTRE[0], CENTRE[1], uuid.uuid4(), uuid.uuid4(), '\n'.join(lines))
    txt = open(PCB, encoding='utf-8').read().rstrip()
    # the copy lives in a temp folder, so project-relative model paths must become absolute
    txt = txt.replace('${KIPRJMOD}', os.path.dirname(PCB).replace(os.sep, '/'))
    assert txt.endswith(')')
    path = os.path.join(tmp, name + '.kicad_pcb')
    open(path, 'w', encoding='utf-8', newline='\n').write(txt[:-1] + fp + ')\n')
    return path


def render(pcb, path, w, h, rotate=None, side='top', perspective=True, zoom=0.9, background='transparent'):
    cmd = [KICAD_CLI, 'pcb', 'render', '--side', side, '--quality', 'high', '--background', background,
           '--width', str(w), '--height', str(h), '--zoom', str(zoom), '-o', path]
    if perspective:
        cmd.append('--perspective')
    if rotate:
        cmd += ['--rotate', rotate]
    subprocess.run(cmd + [pcb], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return Image.open(path).convert('RGBA')


def centered(im, size):
    box = im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
    canvas = Image.new('RGBA', size, BG + (255,))
    if box:
        part = im.crop(box)
        if part.width > size[0] or part.height > size[1]:
            part.thumbnail(size, Image.LANCZOS)
        canvas.alpha_composite(part, ((size[0] - part.width) // 2, (size[1] - part.height) // 2))
    return canvas


def flat(im):
    canvas = Image.new('RGBA', im.size, BG + (255,))
    canvas.alpha_composite(im)
    return canvas


def to_gif(frames, durations, path):
    uniq = list({id(f): f for f in frames}.values())
    pick = uniq[::max(1, len(uniq) // 8)][:8]
    w, h = pick[0].size
    strip = Image.new('RGB', (w, h * len(pick)))
    for i, f in enumerate(pick):
        strip.paste(f.convert('RGB'), (0, i * h))
    pal = strip.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    q = [f.convert('RGB').quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    q[0].save(path, save_all=True, append_images=q[1:], duration=durations, loop=0, optimize=True, disposal=1)
    print(f'{os.path.relpath(path, ROOT)}: {len(frames)} frames, {sum(durations) / 1000:.1f} s, '
          f'{os.path.getsize(path) / 1e6:.2f} MB', flush=True)


def ease(t):
    return (1 - math.cos(math.pi * t)) / 2


# ------------------------------------------------------------------ 1. board turning over
def spin(tmp, tilt=-28, steps=28):
    size = (800, 520)
    angles = [round(half + 180 * ease(i / steps), 1) for half in (0, 180) for i in range(steps)]
    cache, frames, durs = {}, [], []
    for a in angles:
        if a not in cache:
            im = render(PCB, os.path.join(tmp, f'spin_{a:05.1f}.png'), 1000, 700, rotate=f'{tilt},{a},0', zoom=0.85)
            cache[a] = centered(im, size)
        frames.append(cache[a])
        durs.append(1600 if a in (0, 180) else 45)
    to_gif(frames, durs, os.path.join(OUT, 'board_spin.gif'))


# ------------------------------------------------------------------ 2. assembly opening up
LIFT = {  # part: mm it rises when fully exploded (negative = drops)
    'case_lid': 44, 'button': 44, 'light_pipes': 44,
    'gnss_patch': 30, 'gnss_patch_element': 30, 'gnss_feed': 30, 'lte_antenna': 18, 'cable_lte': 9, 'cable_gnss': 15,
    'battery': -16, 'case_bottom': -30,
}


def assembly_models(e, lid_opacity=1.0):
    return [(p, dz * e, lid_opacity if p == 'case_lid' else 1.0, 0.0) for p, dz in LIFT.items()]


def assembly(tmp, steps=12):
    size = (820, 620)
    es = [ease(i / steps) for i in range(steps + 1)]
    cache, frames, durs = {}, [], []
    for i, e in enumerate(es + es[::-1][1:]):
        key = round(e, 3)
        if key not in cache:
            pcb = scene_pcb(tmp, assembly_models(e), f'asm_{i}')
            im = render(pcb, os.path.join(tmp, f'asm_{key:.3f}.png'), 1100, 1000, rotate='-58,0,28', zoom=0.62)
            f = centered(im, (size[0], size[1] - 50))
            canvas = Image.new('RGBA', size, BG + (255,))
            canvas.alpha_composite(f, (0, 0))
            d = ImageDraw.Draw(canvas)
            d.text((size[0] / 2, size[1] - 28), 'lid  ·  GNSS patch + LTE flex antenna  ·  PCB  ·  LiPo  ·  base',
                   font=font(20), fill=DIM, anchor='mm')
            cache[key] = canvas
        frames.append(cache[key])
        durs.append(1500 if key in (0.0, 1.0) else 70)
    to_gif(frames, durs, os.path.join(OUT, 'assembly.gif'))


def inside(tmp):
    pcb = scene_pcb(tmp, assembly_models(0.0, lid_opacity=0.22) + [('usb_plug_shell', 0, 1, -22), ('usb_plug', 0, 1, -22)], 'inside')
    im = render(pcb, os.path.join(tmp, 'inside.png'), 1400, 1050, rotate='-50,0,32', zoom=0.62)
    centered(im, (1000, 700)).convert('RGB').save(os.path.join(OUT, 'inside.png'), optimize=True)
    print('media/inside.png', flush=True)


# ------------------------------------------------------------------ 3. power-on: USB, charge LED, network LED
def led_sprite(px, color):
    r = int(3.4 * px)
    glow = Image.new('RGBA', (4 * r, 4 * r), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse([r, r, 3 * r, 3 * r], fill=color + (210,))
    glow = glow.filter(ImageFilter.GaussianBlur(r * 0.5))
    g = ImageDraw.Draw(glow)
    c = 2 * r
    g.rounded_rectangle([c - 0.8 * px, c - 0.45 * px, c + 0.8 * px, c + 0.45 * px], radius=2, fill=(255, 245, 235, 255))
    return glow, c


# Firmware timeline (device/firmware.py): what the NET_STATUS LED does in each state
POWER_STORY = [
    # (caption, detail, chg, net pattern, duration ms)
    ('USB-C plugged in', 'MCP73831 starts charging the LiPo: CHG LED on', True, None, 1800),
    ('Power key pressed', 'BG95 boots its QuecOpen application (~2.5 s)', True, None, 1400),
    ('Reading the eSIM', 'no operator profile yet: requesting one (SGP.32, simulated)', True, 'search', 4000),
    ('Searching for LTE-M', 'eSIM profile enabled, GNSS acquiring satellites', True, 'search', 4000),
    ('Attached', 'LTE-M registered, GNSS fix, pings recorded every 5 s', True, 'attached', 4000),
    ('Uplink', 'a batch of pings is sent and acknowledged', True, 'data', 1500),
    ('Attached', 'buffering until the next upload', True, 'attached', 3000),
]


def net_on(pattern, t_ms):
    if pattern == 'search':
        return (t_ms % 2000) < 220
    if pattern == 'attached':
        return (t_ms % 3000) < 130
    if pattern == 'data':
        return (t_ms % 250) < 125
    return False


def power(tmp):
    W, H = 1500, 1000
    board = render(PCB, os.path.join(tmp, 'p_board.png'), W, H, perspective=False, zoom=0.8)
    edge = board.getchannel('A').point(lambda a: 255 if a > 128 else 0).getbbox()
    px = (edge[2] - edge[0]) / BOARD_W                         # pixels per mm
    ox, oy = edge[0], edge[1]                                   # board top-left corner in the image
    base_models = [('case_bottom', 0, 1, 0), ('battery', 0, 1, 0), ('cable_lte', 0, 1, 0), ('cable_gnss', 0, 1, 0),
                   ('lte_antenna', 0, 1, 0)]
    crop = (int(ox - 34 * px), int(oy - 12 * px), int(ox + (BOARD_W + 16) * px), int(oy + (BOARD_H + 12) * px))
    out_w = 900
    s = out_w / (crop[2] - crop[0])
    out_h = round((crop[3] - crop[1]) * s)
    cap_h = 96

    def frame(plug_out):
        pcb = scene_pcb(tmp, base_models + [('usb_plug_shell', 0, 1, -plug_out), ('usb_plug', 0, 1, -plug_out)], f'p_{plug_out:.1f}')
        im = render(pcb, os.path.join(tmp, f'p_{plug_out:.1f}.png'), W, H, perspective=False, zoom=0.8)
        im = flat(im).crop(crop).resize((out_w, out_h), Image.LANCZOS)
        return im

    sprites = {k: led_sprite(px * s, col) for k, (_, _, col) in LED.items()}

    def compose(img, chg, net, caption, detail):
        f = Image.new('RGBA', (out_w, out_h + cap_h), BG + (255,))
        f.alpha_composite(img, (0, 0))
        for key, on in (('chg', chg), ('net', net)):
            if on:
                x, y, _ = LED[key]
                spr, c = sprites[key]
                f.alpha_composite(spr, (round((ox + x * px - crop[0]) * s - c), round((oy + y * px - crop[1]) * s - c)))
        d = ImageDraw.Draw(f)
        d.text((out_w / 2, out_h + 30), caption, font=font(32), fill=(230, 236, 242), anchor='mm')
        d.text((out_w / 2, out_h + 68), detail, font=font(20), fill=DIM, anchor='mm')
        return f

    frames, durs = [], []
    # the plug slides in
    for i in range(10):
        out = 26 * (1 - ease(i / 9))
        frames.append(compose(frame(out), False, False, 'Unplugged', 'tracker in its case, lid off'))
        durs.append(900 if i == 0 else 60)
    plugged = frame(0.0)
    # then the firmware story, with the LED patterns at 50 ms resolution
    cache = {}
    for caption, detail, chg, pattern, dur in POWER_STORY:
        t = 0
        while t < dur:
            on = net_on(pattern, t)
            key = (caption, detail, chg, on)
            if key not in cache:
                cache[key] = compose(plugged, chg, on, caption, detail)
            if frames and frames[-1] is cache[key]:
                durs[-1] += 50
            else:
                frames.append(cache[key]); durs.append(50)
            t += 50
    to_gif(frames, durs, os.path.join(OUT, 'power_on.gif'))


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    which = sys.argv[2:] or ['inside', 'assembly', 'power', 'spin']
    with tempfile.TemporaryDirectory(dir=os.environ.get('TMP')) as tmp:
        for job in which:
            {'spin': spin, 'assembly': assembly, 'inside': inside, 'power': power}[job](tmp)
