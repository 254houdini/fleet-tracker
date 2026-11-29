"""Single source of truth for the tracker circuit: parts, footprints and nets.
gen_schematic.py and gen_pcb.py both read this file, so the schematic and the PCB always match.

Circuit summary
- U1 Quectel BG95-M3: LTE-M / NB-IoT / EGPRS modem with built-in GNSS. Its application core runs the
  tracker firmware (QuecOpen), so there is no separate microcontroller.
- U2 eSIM (eUICC) in the MFF2 package, soldered down. Wired to U1's USIM interface like a SIM card.
- J1 USB-C: charging, plus USB 2.0 to U1 for firmware updates and logs.
- U3 MCP73831 single-cell Li-ion charger, ~450 mA. J2 takes a 1-cell LiPo; the battery feeds U1 directly
  (BG95 VBAT range is 3.3-4.3 V, typ. 3.8 V, per Quectel's hardware design guide).
- J3 / J4 u.FL: LTE and GNSS antennas (flexible PCB LTE antenna and ceramic patch GNSS antenna in the case),
  each with a pi matching network (0 ohm + two unfitted shunt caps) for tuning.
- SW1 power key, D1 network-status LED (driven through Q1), D2 charge LED.
"""
import os, sys

KICAD_SHARE = os.environ.get('KICAD_SHARE') or os.path.join(os.path.dirname(os.path.dirname(sys.executable)), 'share', 'kicad')
PROJECT = 'fleet-tracker'
TITLE = 'fleet-stream GPS tracker'

R0402 = 'Resistor_SMD:R_0402_1005Metric'
C0402 = 'Capacitor_SMD:C_0402_1005Metric'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'

# ref: (lib_id, value, footprint, extra fields)
PARTS = {
    'U1': ('RF_GSM:BG95-M3', 'BG95-M3', 'tracker:Quectel_BG95',
           {'MPN': 'BG95-M3', 'Description': 'LTE Cat M1 / Cat NB2 / EGPRS module with GNSS; runs the firmware (QuecOpen)'}),
    'U2': ('Connector:SIM_Card', 'eSIM MFF2', 'tracker:eSIM_MFF2_5x6mm',
           {'Description': 'eUICC in MFF2 (SON-8 5x6 mm). Check the pad map against the chosen eUICC datasheet'}),
    'U3': ('Battery_Management:MCP73831-2-OT', 'MCP73831-2-OT', 'Package_TO_SOT_SMD:SOT-23-5',
           {'MPN': 'MCP73831T-2ACI/OT', 'Description': 'Li-ion charger, 4.2 V, current set by R1'}),
    'J1': ('Connector:USB_C_Receptacle_USB2.0_16P', 'USB-C', 'Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal',
           {'MPN': 'GCT USB4105-GF-A'}),
    'J2': ('Connector_Generic:Conn_01x02', 'LiPo 1S', 'tracker:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal',
           {'MPN': 'JST S2B-PH-SM4-TB', 'Description': 'Battery: 1-cell LiPo, pin 1 = +'}),
    'J3': ('Connector:Conn_Coaxial', 'LTE ant', 'tracker:U.FL_Hirose_U.FL-R-SMT-1_Vertical', {'MPN': 'Hirose U.FL-R-SMT-1'}),
    'J4': ('Connector:Conn_Coaxial', 'GNSS ant', 'tracker:U.FL_Hirose_U.FL-R-SMT-1_Vertical', {'MPN': 'Hirose U.FL-R-SMT-1'}),
    'SW1': ('Switch:SW_Push', 'PWRKEY', 'Button_Switch_SMD:SW_Push_1P1T_NO_CK_KMR2', {'MPN': 'C&K KMR221GLFS', 'Description': 'Hold to power the modem on/off'}),
    'Q1': ('Transistor_BJT:MMBT3904', 'MMBT3904', 'Package_TO_SOT_SMD:SOT-23', {'Description': 'NET_STATUS (1.8 V) LED driver'}),
    'D1': ('Device:LED', 'Green', 'LED_SMD:LED_0603_1608Metric', {'Description': 'Network status: blinks while searching, slow blink when attached'}),
    'D2': ('Device:LED', 'Red', 'LED_SMD:LED_0603_1608Metric', {'Description': 'On while charging'}),
    'R1': ('Device:R', '2.2k', R0402, {'Description': 'Charge current ~450 mA (1000 V / 2.2 kOhm)'}),
    'R2': ('Device:R', '1k', R0402, {}),
    'R3': ('Device:R', '1k', R0402, {}),
    'R4': ('Device:R', '4.7k', R0402, {}),
    'R5': ('Device:R', '47k', R0402, {}),
    'R6': ('Device:R', '5.1k', R0402, {'Description': 'CC1 pull-down: identifies as a USB sink'}),
    'R7': ('Device:R', '5.1k', R0402, {'Description': 'CC2 pull-down'}),
    'R8': ('Device:R', '22', R0402, {'Description': 'USIM_RST series'}),
    'R9': ('Device:R', '22', R0402, {'Description': 'USIM_CLK series'}),
    'R10': ('Device:R', '22', R0402, {'Description': 'USIM_DATA series'}),
    'R11': ('Device:R', '10k', R0402, {'Description': 'USIM_DATA pull-up'}),
    'R12': ('Device:R', '0', R0402, {'Description': 'LTE pi network series element'}),
    'R13': ('Device:R', '0', R0402, {'Description': 'GNSS pi network series element'}),
    'C1': ('Device:C', '100uF', 'Capacitor_SMD:C_1206_3216Metric', {'Description': 'VBAT bulk: EGPRS bursts draw up to ~2 A'}),
    'C2': ('Device:C', '100nF', C0402, {}),
    'C3': ('Device:C', '33pF', C0402, {'Description': 'RF decoupling on VBAT'}),
    'C4': ('Device:C', '4.7uF', C0603, {'Description': 'Charger input'}),
    'C5': ('Device:C', '4.7uF', C0603, {'Description': 'Charger output'}),
    'C6': ('Device:C', '100nF', C0402, {'Description': 'USIM_VDD decoupling, close to U2'}),
    'C7': ('Device:C', 'DNP', C0402, {'Description': 'LTE match, module side (tune on the bench)'}),
    'C8': ('Device:C', 'DNP', C0402, {'Description': 'LTE match, antenna side'}),
    'C9': ('Device:C', 'DNP', C0402, {'Description': 'GNSS match, module side'}),
    'C10': ('Device:C', 'DNP', C0402, {'Description': 'GNSS match, antenna side'}),
    'C11': ('Device:C', '4.7uF', C0603, {'Description': 'VBAT_BB decoupling'}),
}
TP_NETS = {'TP1': 'TXD', 'TP2': 'RXD', 'TP3': 'VDD_EXT', 'TP4': 'RESET_N', 'TP5': 'STATUS', 'TP6': 'GND'}
for tp, net in TP_NETS.items():
    PARTS[tp] = ('Connector:TestPoint', net, 'TestPoint:TestPoint_Pad_D1.0mm', {'Description': f'Test pad: {net}'})
for i in range(1, 5):
    PARTS[f'H{i}'] = ('Mechanical:MountingHole', 'M2', 'MountingHole:MountingHole_2.2mm_M2', {'Description': 'Case screw'})

U1_GND = ['3', '31', '48', '50', '54', '55', '58', '59', '61', '62', '67', '68', '69', '70', '71', '72', '73', '74',
          '79', '80', '81', '82', '89', '90', '91', '100', '101', '102']

NETS = {
    'GND': [('U1', p) for p in U1_GND] + [('U1', '47')] + [('J1', p) for p in ('A1', 'A12', 'B1', 'B12', 'SH')]
           + [('U3', '2'), ('U2', '5'), ('J2', '2'), ('J3', '2'), ('J4', '2'), ('SW1', '2'), ('Q1', '2'), ('R1', '2'),
              ('R5', '2'), ('R6', '2'), ('R7', '2')]
           + [(c, '2') for c in ('C1', 'C2', 'C3', 'C4', 'C5', 'C6', 'C7', 'C8', 'C9', 'C10', 'C11')],
    'VBUS': [('J1', p) for p in ('A4', 'A9', 'B4', 'B9')] + [('U3', '4'), ('C4', '1'), ('U1', '8'), ('R2', '1')],
    'VBAT': [('U3', '3'), ('C5', '1'), ('J2', '1'), ('U1', '32'), ('U1', '33'), ('U1', '52'), ('U1', '53'),
             ('C1', '1'), ('C2', '1'), ('C3', '1'), ('C11', '1'), ('R3', '1')],
    'CC1': [('J1', 'A5'), ('R6', '1')],
    'CC2': [('J1', 'B5'), ('R7', '1')],
    'USB_DP': [('J1', 'A6'), ('J1', 'B6'), ('U1', '9')],
    'USB_DM': [('J1', 'A7'), ('J1', 'B7'), ('U1', '10')],
    'PROG': [('U3', '5'), ('R1', '1')],
    'CHG_LED': [('R2', '2'), ('D2', '2')],
    'CHG_STAT': [('D2', '1'), ('U3', '1')],
    'USIM_VDD': [('U1', '43'), ('U2', '1'), ('C6', '1'), ('R11', '1')],
    'USIM_RST': [('U1', '44'), ('R8', '1')],
    'USIM_CLK': [('U1', '46'), ('R9', '1')],
    'USIM_DATA': [('U1', '45'), ('R10', '1')],
    'SIM_RST': [('R8', '2'), ('U2', '2')],
    'SIM_CLK': [('R9', '2'), ('U2', '3')],
    'SIM_IO': [('R10', '2'), ('U2', '7'), ('R11', '2')],
    'ANT_MAIN': [('U1', '60'), ('R12', '1'), ('C7', '1')],
    'RF_MAIN': [('R12', '2'), ('C8', '1'), ('J3', '1')],
    'ANT_GNSS': [('U1', '49'), ('R13', '1'), ('C9', '1')],
    'RF_GNSS': [('R13', '2'), ('C10', '1'), ('J4', '1')],
    'PWRKEY': [('U1', '15'), ('SW1', '1')],
    'NET_STATUS': [('U1', '21'), ('R4', '1')],
    'Q1_B': [('R4', '2'), ('Q1', '1'), ('R5', '1')],
    'NET_LED_K': [('Q1', '3'), ('D1', '1')],
    'NET_LED_A': [('D1', '2'), ('R3', '2')],
    'TXD': [('U1', '35')], 'RXD': [('U1', '34')], 'VDD_EXT': [('U1', '29')],
    'RESET_N': [('U1', '17')], 'STATUS': [('U1', '20')],
}
for tp, net in TP_NETS.items():
    NETS[net].append((tp, '1'))

NO_CONNECT = [('U2', '6'), ('J1', 'A8'), ('J1', 'B8')]
NC_ALL_UNUSED = {'U1'}          # every other BG95 pin is left open (unused GPIOs, ADCs, UART flow control, ...)
POWER_FLAGS = ['VBUS', 'GND']   # VBAT is driven by U3's power output
RF_NETS = {'ANT_MAIN', 'RF_MAIN', 'ANT_GNSS', 'RF_GNSS'}
POWER_NETS = {'VBAT', 'VBUS'}


def pin_net():
    m = {}
    for net, pins in NETS.items():
        for rp in pins:
            assert rp not in m, f'pin {rp} on two nets'
            m[rp] = net
    return m
