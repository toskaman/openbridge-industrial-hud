"""The four demo scenarios, as timelines. The same timeline drives the live demo (real transports, real glasses or
HUD Studio) and the rendered videos (tools/render_videos.py).

A scenario is a list of timed steps plus optional continuous sources:
    ('caption', {'fr': ..., 'en': ...})      what the narrator / the video side panel says
    ('hud', via, message, label)              a HUD message sent by a site system (via: webhook | mqtt)
    ('tap', note)                             the wearer double-taps the temple (ENGO 3)
    plc(t)  -> {register: value}              PLC registers over time (read by the Modbus poller)
    tracks(t) -> [message]                    proximity updates (UWB / RTLS gateway), every 0.25 s
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

from hudkit import plc_sim


@dataclass
class Scenario:
    id: str
    title: dict
    subtitle: dict
    duration: float
    steps: list
    plc: Callable | None = None
    tracks: Callable | None = None
    sources: list = field(default_factory=list)        # shown in the video header: where the data comes from

    def t(self, lang, key='title'):
        return getattr(self, key)[lang]


def C(fr, en):
    return ('caption', {'fr': fr, 'en': en})


# ---------------------------------------------------------------- 1. machine alarm (Modbus + MQTT)

def _alarm_plc(t):
    air = 7.2 if t < 21 else max(5.8, 7.2 - (t - 21) * 0.7)
    if t > 30:
        air = min(7.2, 5.8 + (t - 30) * 0.7)
    return {plc_sim.OIL: plc_sim.overheat_profile(t) * 10, plc_sim.AIR: air * 10}


ALARM = Scenario(
    'alarm',
    {'fr': 'Alarme machine, acquittée d\'un tap', 'en': 'Machine alarm, acknowledged with a tap'},
    {'fr': 'PLC Modbus TCP + supervision MQTT -> ENGO 3', 'en': 'Modbus TCP PLC + MQTT supervision -> ENGO 3'},
    40.0,
    [
        (0.0, *C('Ligne B, presse 7 en production. Le PLC publie la température d\'huile (registre 40001) en Modbus TCP. '
                 'OpenBridge le lit toutes les 0,5 s.',
                 'Line B, press 7 running. The PLC exposes the oil temperature (register 40001) over Modbus TCP. '
                 'OpenBridge reads it every 0.5 s.')),
        (7.0, *C('La température monte. Au-dessus de 80 °C : alerte. Au-dessus de 85 °C : critique. '
                 'L\'écran passe devant tout le reste, le technicien n\'a rien à sortir de sa poche.',
                 'The temperature rises. Above 80 °C: warning. Above 85 °C: critical. The screen takes over; '
                 'the technician has nothing to take out of a pocket.')),
        (18.0, *C('Double tap sur la branche : alarme acquittée, mains toujours sur l\'outil. L\'acquittement horodaté '
                  'repart vers la supervision (MQTT openbridge/hud/out/acked).',
                  'Double tap on the temple: alarm acknowledged, hands still on the tool. The time-stamped ack goes '
                  'back to supervision (MQTT openbridge/hud/out/acked).')),
        (19.5, 'tap', 'ack'),
        (23.0, *C('Une deuxième source, la supervision du compresseur, signale une pression basse par MQTT.',
                  'A second source, the compressor supervision, reports low pressure over MQTT.')),
        (24.0, 'hud', 'mqtt', {'type': 'alarm', 'id': 'comp-2/pressure', 'severity': 'warning',
                               'title': {'fr': 'Pression basse', 'en': 'Low pressure'}, 'value': 5.8, 'unit': 'bar',
                               'limit': 6.5, 'location': {'fr': 'Compresseur 2', 'en': 'Compressor 2'},
                               'source': 'scada-air'}, 'SCADA air -> MQTT openbridge/hud/in/air'),
        (28.0, 'tap', 'ack'),
        (30.0, *C('Retour à la normale : sous 78 °C l\'alarme se lève seule (hystérésis), la supervision le sait.',
                  'Back to normal: under 78 °C the alarm clears by itself (hysteresis), and supervision knows.')),
        (34.0, 'hud', 'mqtt', {'type': 'clear', 'id': 'comp-2/pressure', 'source': 'scada-air'},
         'SCADA air -> clear comp-2/pressure'),
    ],
    plc=_alarm_plc,
    sources=['PLC Modbus TCP', 'MQTT', 'ENGO 3'],
)


# ---------------------------------------------------------------- 2. forklift proximity (RTLS / UWB gateway)

def _bearing(x, y):
    return math.degrees(math.atan2(x, y))


def _fl12(t):
    """Forklift 12 crosses in front of the wearer from front-right to back-left (closest ~2.1 m ahead-left)."""
    t0, t1 = 2.0, 16.0
    if not t0 <= t <= 23.0:                     # keeps reporting until it is well clear (17 m), then leaves
        return None
    k = (t - t0) / (t1 - t0)
    x, y = 12 - 18 * k, 15 - 18 * k
    return x, y


def _fl7(t):
    """Forklift 7 comes from the left, then its tag goes silent for 5 s (battery, shadowing...)."""
    if t < 19:
        return None
    if t < 24:
        k = (t - 19) / 5.0
        return -9 + 4.5 * k, 4 - 1.5 * k
    if t < 30:
        return 'silent'
    if t < 34:
        k = (t - 30) / 4
        return -6 - 8 * k, -2 - 4 * k
    return None


def _tracks(t):
    out = []
    p = _fl12(t)
    if p is not None:
        x, y = p
        out.append({'type': 'proximity', 'id': 'forklift-12', 'label': {'fr': 'Chariot 12', 'en': 'Forklift 12'},
                    'distance_m': round(math.hypot(x, y), 2), 'bearing_deg': round(_bearing(x, y), 1),
                    'speed_kmh': 6.8, 'source': 'rtls-uwb'})
    p = _fl7(t)
    if p not in (None, 'silent'):
        x, y = p
        out.append({'type': 'proximity', 'id': 'forklift-7', 'label': {'fr': 'Chariot 7', 'en': 'Forklift 7'},
                    'distance_m': round(math.hypot(x, y), 2), 'bearing_deg': round(_bearing(x, y), 1),
                    'speed_kmh': 4.0, 'source': 'rtls-uwb'})
    return out


PROXIMITY = Scenario(
    'proximity',
    {'fr': 'Chariot en approche, alerte dans le champ de vision', 'en': 'Forklift approaching, alert in view'},
    {'fr': 'Passerelle RTLS / UWB -> webhook HTTP -> ENGO 3', 'en': 'RTLS / UWB gateway -> HTTP webhook -> ENGO 3'},
    38.0,
    [
        (0.0, *C('Allée 4 de l\'entrepôt. La passerelle de localisation (UWB) envoie la position des chariots '
                 '4 fois par seconde à OpenBridge, en HTTP.',
                 'Warehouse aisle 4. The location gateway (UWB) sends the forklifts\' positions to OpenBridge 4 times a '
                 'second, over HTTP.')),
        (4.0, *C('Sous 8 m : ATTENTION, avec le côté et la vitesse. Sous 3 m : DANGER, le cadre clignote.',
                 'Under 8 m: CAUTION, with side and speed. Under 3 m: DANGER, the frame flashes.')),
        (17.0, *C('Le chariot s\'éloigne : l\'écran rend la main tout seul.',
                  'The forklift moves away: the screen hands back on its own.')),
        (21.0, *C('Chariot 7 arrive par la gauche... puis sa balise se tait. OpenBridge n\'efface pas l\'alerte : '
                  'il affiche SANS SIGNAL. Une donnée périmée n\'est jamais présentée comme sûre.',
                  'Forklift 7 comes from the left... then its tag goes silent. OpenBridge does not clear the alert: it '
                  'shows NO SIGNAL. Stale data is never presented as safe.')),
        (32.0, *C('Rappel : c\'est une couche d\'information. Elle complète les systèmes anticollision certifiés, '
                  'elle ne les remplace pas.',
                  'Reminder: this is an information layer. It complements certified anti-collision systems, it does '
                  'not replace them.')),
    ],
    tracks=_tracks,
    sources=['RTLS / UWB', 'HTTP webhook', 'ENGO 3'],
)


# ---------------------------------------------------------------- 3. hands-free procedure

LOTO_STEPS = {
    'fr': [{'text': 'Prévenir le chef d\'équipe et l\'opérateur de la presse 7', 'check': 'Accord donné'},
           {'text': 'Arrêter la presse au pupitre', 'check': 'Voyant MARCHE éteint'},
           {'text': 'Ouvrir le sectionneur général Q1', 'check': 'Poignée sur 0'},
           {'text': 'Poser votre cadenas et l\'étiquette sur Q1', 'warning': 'Un cadenas par intervenant'},
           {'text': 'Purger l\'accumulateur hydraulique', 'check': 'Manomètre à 0 bar'},
           {'text': 'Vérifier l\'absence de tension', 'check': 'VAT : 0 V sur 3 phases'}],
    'en': [{'text': 'Tell the team leader and the press 7 operator', 'check': 'Agreement given'},
           {'text': 'Stop the press at the console', 'check': 'RUN light off'},
           {'text': 'Open main isolator Q1', 'check': 'Handle on 0'},
           {'text': 'Fit your padlock and tag on Q1', 'warning': 'One padlock per person'},
           {'text': 'Bleed the hydraulic accumulator', 'check': 'Gauge at 0 bar'},
           {'text': 'Verify there is no voltage', 'check': 'Tester: 0 V on 3 phases'}],
}

PROCEDURE = Scenario(
    'procedure',
    {'fr': 'Consignation pas à pas, mains libres', 'en': 'Step-by-step lockout, hands-free'},
    {'fr': 'GMAO -> webhook HTTP -> ENGO 3 -> rapport horodaté', 'en': 'CMMS -> HTTP webhook -> ENGO 3 -> time-stamped report'},
    42.0,
    [
        (0.0, *C('La GMAO envoie la procédure de consignation de la presse 7 au technicien qui prend le bon de travail.',
                 'The CMMS sends the press 7 lockout procedure to the technician who takes the work order.')),
        (2.0, 'hud', 'webhook', {'type': 'procedure', 'id': 'loto-press-7',
                                 'title': {'fr': 'Consignation presse 7', 'en': 'Lockout press 7'},
                                 'steps': LOTO_STEPS, 'source': 'gmao'}, 'GMAO -> POST /hud (procédure, 6 étapes)'),
        (5.0, *C('Une étape à la fois, en gros, avec son point de contrôle. Un double tap valide : les mains restent '
                 'sur le cadenas, le VAT, la vanne.',
                 'One step at a time, large, with its checkpoint. A double tap confirms it: hands stay on the padlock, '
                 'the tester, the valve.')),
        (7.0, 'tap', 'step'), (12.5, 'tap', 'step'), (16.7, 'tap', 'step'), (22.7, 'tap', 'step'),
        (27.7, 'tap', 'step'),
        (29.0, *C('Chaque étape est horodatée. À la fin, le rapport complet repart vers la GMAO : qui, quoi, quand, '
                  'combien de temps.',
                  'Every step is time-stamped. At the end, the full report goes back to the CMMS: who, what, when, how '
                  'long.')),
        (32.2, 'tap', 'step'),
        (39.0, 'tap', 'close'),
    ],
    sources=['GMAO / CMMS', 'HTTP webhook', 'ENGO 3'],
)


# ---------------------------------------------------------------- 4. any system, one connector

CONNECTOR = Scenario(
    'connector',
    {'fr': 'Un connecteur pour tout le site', 'en': 'One connector for the whole site'},
    {'fr': 'curl, Node-RED, Python, SCADA : un POST ou un message MQTT', 'en': 'curl, Node-RED, Python, SCADA: one POST or MQTT message'},
    34.0,
    [
        (0.0, *C('N\'importe quel logiciel du site peut écrire dans les lunettes : un POST HTTP ou un message MQTT en '
                 'JSON. Pas de SDK à intégrer, pas d\'appli à écrire.',
                 'Any software on the site can write to the glasses: one HTTP POST or one MQTT message in JSON. No SDK '
                 'to embed, no app to write.')),
        (3.0, 'hud', 'webhook', {'type': 'info', 'id': 'wo-4521',
                                 'title': {'fr': 'Bon de travail #4521', 'en': 'Work order #4521'},
                                 'text': {'fr': 'Filtre hydraulique presse 7, avant 14 h', 'en': 'Press 7 hydraulic filter, before 2 pm'},
                                 'ttl_s': 30, 'source': 'gmao'},
         'curl -X POST :8795/hud -d \'{"type":"info","id":"wo-4521",...}\''),
        (8.0, 'tap', 'seen'),
        (10.0, *C('Node-RED surveille les cuves et publie sur MQTT quand un niveau passe sous le seuil.',
                  'Node-RED watches the tanks and publishes over MQTT when a level drops under its threshold.')),
        (12.0, 'hud', 'mqtt', {'type': 'alarm', 'id': 'tank-3/level', 'severity': 'warning',
                               'title': {'fr': 'Cuve 3 : niveau bas', 'en': 'Tank 3: low level'}, 'value': 18, 'unit': '%',
                               'limit': 20, 'location': {'fr': 'Atelier peinture', 'en': 'Paint shop'}, 'source': 'node-red'},
         'Node-RED -> MQTT openbridge/hud/in/tanks'),
        (17.0, 'tap', 'ack'),
        (19.0, *C('Un script Python de 5 lignes annonce la relève. Et chaque réponse du porteur revient en JSON : '
                  'GET /hud/events ou MQTT openbridge/hud/out/#.',
                  'A 5-line Python script announces the shift change. And every answer from the wearer comes back as '
                  'JSON: GET /hud/events or MQTT openbridge/hud/out/#.')),
        (21.0, 'hud', 'mqtt', {'type': 'info', 'id': 'shift', 'title': {'fr': 'Relève dans 10 min', 'en': 'Shift change in 10 min'},
                               'text': {'fr': 'Passage de consignes au poste 3', 'en': 'Hand-over at station 3'},
                               'ttl_s': 12, 'source': 'python'},
         'python send_alarm.py --mqtt (paho / stdlib)'),
        (27.0, 'tap', 'seen'),
    ],
    sources=['curl / GMAO', 'Node-RED', 'Python', 'ENGO 3'],
)

ALL = {s.id: s for s in (ALARM, PROXIMITY, PROCEDURE, CONNECTOR)}


def localise(obj, lang):
    """{'fr': x, 'en': y} -> x or y, recursively (messages are written once for both languages)."""
    if isinstance(obj, dict):
        if set(obj) == {'fr', 'en'}:
            return obj[lang]
        return {k: localise(v, lang) for k, v in obj.items()}
    if isinstance(obj, list):
        return [localise(v, lang) for v in obj]
    return obj
