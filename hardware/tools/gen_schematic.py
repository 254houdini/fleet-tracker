"""Generate fleet-tracker.kicad_sch from design.py. Every pin gets a short wire stub and a net label."""
import os, sys, uuid, copy, datetime
sys.path.insert(0, os.path.dirname(__file__))
from sexpr import Q, dump, find, first, lib_symbol, symbol_pins
import design

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KLIB = os.path.join(design.KICAD_SHARE, 'symbols')
U = lambda: Q(str(uuid.uuid4()))
ROOT_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL, 'fleet-tracker-root'))
G = 2.54


def sym_uuid(ref):  # stable, so the PCB can link footprints to symbols
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'fleet-tracker-' + ref))


def load_lib_symbol(lib_id):
    lib, name = lib_id.split(':')
    path = os.path.join(KLIB, lib + '.kicad_sym')
    s = copy.deepcopy(lib_symbol(path, name))
    ext = first(s, 'extends')
    if ext:  # flatten a derived symbol: parent graphics and pins, child properties
        parent = copy.deepcopy(lib_symbol(path, str(ext[1])))
        child_props = {p[1]: p for p in find(s, 'property')}
        flat = [x for x in parent if not (isinstance(x, list) and x[0] == 'property')]
        props = [child_props.get(p[1], p) for p in find(parent, 'property')]
        props += [p for k, p in child_props.items() if k not in {q[1] for q in props}]
        flat = flat[:2] + [x for x in flat[2:] if isinstance(x, list) and x[0] in ('exclude_from_sim', 'in_bom', 'on_board', 'in_pos_files', 'duplicate_pin_numbers_are_jumpers', 'pin_numbers', 'pin_names')] \
            + props + [x for x in flat[2:] if isinstance(x, list) and x[0] in ('symbol', 'embedded_fonts')]
        for sub in find(flat, 'symbol'):
            sub[1] = Q(str(sub[1]).replace(str(ext[1]), name))
        s = flat
    s[1] = Q(lib_id)
    return s


# ---- placement on an A2 sheet (grid units of 2.54 mm) ----
COLUMNS = [  # functional groups, one column each, top to bottom
    ['J1', 'R6', 'R7', 'U3', 'R1', 'C4', 'C5', 'R2', 'D2', 'J2'],              # power in, charging, battery
    ['C1', 'C2', 'C3', 'C11', 'SW1', 'R4', 'R5', 'Q1', 'R3', 'D1'],             # VBAT decoupling, power key, LED
    ['U2', 'C6', 'R11', 'R8', 'R9', 'R10'],                                     # eSIM
    ['R12', 'C7', 'C8', 'J3', 'R13', 'C9', 'C10', 'J4'],                        # antennas
    ['TP1', 'TP2', 'TP3', 'TP4', 'TP5', 'TP6', 'H1', 'H2', 'H3', 'H4'],          # test pads, holes
]
PLACE = {'U1': (40 * G, 60 * G)}
TALL = {'J1': 30, 'U3': 14, 'U2': 16}   # grid rows a tall symbol needs
for c, refs in enumerate(COLUMNS):
    y = 14
    for ref in refs:
        h = TALL.get(ref, 12)
        PLACE[ref] = ((84 + 28 * c) * G, (y + h / 2 - 6) * G)
        y += h


def effects(hide=False, justify=None):
    e = ['effects', ['font', ['size', 1.27, 1.27]]]
    if justify:
        e.append(['justify'] + justify)
    if hide:
        e.append(['hide', 'yes'])
    return e


def instances(ref):
    return ['instances', ['project', Q(design.PROJECT), ['path', Q('/' + ROOT_UUID), ['reference', Q(ref)], ['unit', 1]]]]


def main():
    pin_net = design.pin_net()
    lib_syms, used, items = [], {}, []
    for ref, (lib_id, value, fp, extra) in design.PARTS.items():
        if lib_id not in used:
            used[lib_id] = load_lib_symbol(lib_id)
            lib_syms.append(used[lib_id])
        sym = used[lib_id]
        x, y = PLACE[ref]
        pins = symbol_pins(sym)
        mech = ref.startswith(('TP', 'H'))
        node = ['symbol', ['lib_id', Q(lib_id)], ['at', x, y, 0], ['unit', 1],
                ['exclude_from_sim', 'no'], ['in_bom', 'no' if mech else 'yes'], ['on_board', 'yes'],
                ['dnp', 'yes' if value == 'DNP' else 'no'], ['uuid', Q(sym_uuid(ref))],
                ['property', Q('Reference'), Q(ref), ['at', x + 3.81, y - 5.08, 0], effects(justify=['left'])],
                ['property', Q('Value'), Q(value), ['at', x + 3.81, y + 5.08, 0], effects(justify=['left'])],
                ['property', Q('Footprint'), Q(fp), ['at', x, y, 0], effects(hide=True)],
                ['property', Q('Datasheet'), Q(''), ['at', x, y, 0], effects(hide=True)]]
        if ref == 'U1':
            node[9][3] = ['at', x - 20.32, y - 46.99, 0]
            node[10][3] = ['at', x + 12.7, y - 46.99, 0]
        for k, v in extra.items():
            node.append(['property', Q(k), Q(v), ['at', x, y, 0], effects(hide=True)])
        for num, *_ in pins:
            node.append(['pin', Q(num), ['uuid', U()]])
        node.append(instances(ref))
        items.append(node)

        for num, name, ptype, px, py, ang in pins:
            sx, sy = round(x + px, 3), round(y - py, 3)
            out = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[int(ang) % 360]
            net = pin_net.get((ref, num))
            if net is None:
                if (ref, num) in design.NO_CONNECT or ref in design.NC_ALL_UNUSED:
                    items.append(['no_connect', ['at', sx, sy], ['uuid', U()]])
                    continue
                raise SystemExit(f'unassigned pin {ref}.{num} ({name})')
            ex, ey = round(sx + out[0] * G, 3), round(sy + out[1] * G, 3)
            items.append(['wire', ['pts', ['xy', sx, sy], ['xy', ex, ey]], ['stroke', ['width', 0], ['type', 'default']], ['uuid', U()]])
            lang = {(-1, 0): 180, (1, 0): 0, (0, 1): 270, (0, -1): 90}[out]
            just = ['right' if lang == 180 else 'left', 'bottom'] if lang in (0, 180) else (['right'] if lang == 270 else ['left'])
            items.append(['label', Q(net), ['at', ex, ey, lang], effects(justify=just), ['uuid', U()]])

    flag = load_lib_symbol('power:PWR_FLAG'); lib_syms.append(flag)
    for i, net in enumerate(design.POWER_FLAGS, 1):
        x, y = (10 + 10 * i) * G, 6 * G
        ref = f'#FLG0{i}'
        items.append(['symbol', ['lib_id', Q('power:PWR_FLAG')], ['at', x, y, 0], ['unit', 1], ['exclude_from_sim', 'no'],
                      ['in_bom', 'yes'], ['on_board', 'yes'], ['dnp', 'no'], ['uuid', Q(sym_uuid(ref))],
                      ['property', Q('Reference'), Q(ref), ['at', x, y - 3.81, 0], effects(hide=True)],
                      ['property', Q('Value'), Q('PWR_FLAG'), ['at', x, y - 3.81, 0], effects()],
                      ['property', Q('Footprint'), Q(''), ['at', x, y, 0], effects(hide=True)],
                      ['property', Q('Datasheet'), Q(''), ['at', x, y, 0], effects(hide=True)],
                      ['pin', Q('1'), ['uuid', U()]], instances(ref)])
        items.append(['wire', ['pts', ['xy', x, y], ['xy', x, y + G]], ['stroke', ['width', 0], ['type', 'default']], ['uuid', U()]])
        items.append(['label', Q(net), ['at', x, y + G, 270], effects(justify=['right']), ['uuid', U()]])

    notes = [
        'BG95-M3 runs the tracker firmware itself (QuecOpen): GNSS fix -> ping -> LTE-M/NB-IoT uplink. No separate MCU.',
        'eSIM U2 (MFF2) is wired like a SIM card: VCC=C1, RST=C2, CLK=C3, GND=C5, I/O=C7. Pad map must be checked against the eUICC datasheet.',
        'Antennas: J3 LTE (flexible PCB antenna in the lid), J4 GNSS (ceramic patch under the lid). C7-C10 are left empty until tuned.',
        'Power: USB-C 5 V -> MCP73831 (450 mA) -> 1-cell LiPo -> BG95 VBAT directly (3.3-4.3 V). UART test pads are 1.8 V logic.',
    ]
    for i, t in enumerate(notes):
        items.append(['text', Q(t), ['exclude_from_sim', 'no'], ['at', 84 * G, (150 + 3 * i) * G, 0], effects(justify=['left', 'bottom']), ['uuid', U()]])

    doc = ['kicad_sch', ['version', 20250114], ['generator', Q('eeschema')], ['generator_version', Q('9.0')],
           ['uuid', Q(ROOT_UUID)], ['paper', Q('A2')],
           ['title_block', ['title', Q(design.TITLE)], ['date', Q(datetime.date.today().isoformat())],
            ['rev', Q('0.1')], ['comment', 1, Q('BG95-M3 LTE-M/NB-IoT + GNSS, MFF2 eSIM, USB-C charging, 1S LiPo')]],
           ['lib_symbols'] + lib_syms] + items + [['sheet_instances', ['path', Q('/'), ['page', Q('1')]]], ['embedded_fonts', 'no']]
    out = os.path.join(ROOT, design.PROJECT + '.kicad_sch')
    open(out, 'w', encoding='utf-8', newline='\n').write(dump(doc) + '\n')
    print('wrote', out, '|', len(design.PARTS), 'parts |', len(design.NETS), 'nets')


if __name__ == '__main__':
    main()
