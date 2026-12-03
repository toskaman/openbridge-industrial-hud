<h1 align="center">OpenBridge Industrial HUD</h1>

<p align="center"><b>Les données du site dans le champ de vision du technicien, avec une réponse d'un tap.</b><br>
Alarmes machine, proximité des engins et procédures mains libres sur les lunettes <a href="https://www.engoeyewear.com">ENGO</a>
(<a href="https://www.activelook.net">ActiveLook by Microoled</a>), pilotées par <a href="https://github.com/toskaman/openbridge">OpenBridge</a>.</p>

<p align="center">
  <a href="https://github.com/toskaman/openbridge-industrial-hud/releases/download/media-2026-12-03/openbridge_engo_industrial_demo_fr.mp4"><b>Voir le film de 3 minutes</b></a> ·
  <a href="https://toskaman.github.io/openbridge-industrial-hud/pitch/"><b>La page de présentation</b></a> ·
  <a href="#lancer-la-démo-en-5-minutes"><b>Lancer la démo</b></a> ·
  <a href="docs/SCHEMA.md"><b>Format des messages</b></a> ·
  <a href="README.md">English</a>
</p>

<p align="center"><sub>PARTENAIRES MATÉRIELS : lunettes à affichage tête haute <a href="https://www.engoeyewear.com">ENGO</a>,
propulsées par <a href="https://www.activelook.net">ActiveLook by Microoled</a></sub></p>

---

N'importe quel système du site (un automate, une supervision, une GMAO, une passerelle de localisation, un flux
Node-RED, un script de 5 lignes) envoie un petit message JSON. Le porteur voit ce qui compte, en gros caractères, sans
rien sortir de sa poche. Il répond d'un double tap sur la branche de l'ENGO 3. La réponse (acquittement, étape faite,
rapport complet) repart, horodatée, vers le système qui a demandé.

```
 Automate (Modbus TCP) ──┐
 Supervision / Node-RED ─┼─ MQTT ──┐                                    ┌──> ENGO 3 (Bluetooth LE, depuis le PC ou le téléphone)
 GMAO / RTLS ────────────┴─ HTTP ──┴──> OpenBridge (écrans, priorités) ─┤
                                          │                             └──> Émulateur HUD Studio (sans lunettes)
          acquittements, étapes, rapports ┘──> MQTT openbridge/hud/out/#  ·  GET /hud/events  ·  URL de rappel
```

## Filmé sur de vraies lunettes

Toutes les vidéos et images ci-dessous montrent une **vraie ENGO 3 Photochromic, filmée au téléphone à travers le
verre** (3 déc. 2026). Le PC n'a pas de Bluetooth : c'est le Companion OpenBridge sur le téléphone qui tient le lien.
**Les double taps ont été envoyés par le PC** (le porteur tenait la caméra). Les prises brutes coupées, sans les
explications : [docs/media/real](docs/media/real/). Les deux films complets (FR et EN, environ 54 Mo chacun) sont joints à la [publication média](https://github.com/toskaman/openbridge-industrial-hud/releases/tag/media-2026-12-03), pour garder le dépôt léger.

## Les quatre démos

| | Démo | Ce qu'elle montre | Chemin des données |
|---|---|---|---|
| <img src="docs/media/01_alarm_fr.gif" width="300" alt="Alarme machine acquittée d'un tap"> | **1. Alarme machine** | La température d'huile de la presse 7 dépasse 80 °C (alerte) puis 85 °C (critique). L'écran passe devant tout le reste. Un double tap acquitte, et l'acquittement horodaté repart vers la supervision. Sous 78 °C, l'alarme se lève seule. | Automate Modbus TCP → OpenBridge · supervision → MQTT |
| <img src="docs/media/02_proximity_fr.gif" width="300" alt="Chariot en approche"> | **2. Proximité engins** | Un chariot passe devant : ATTENTION sous 8 m (avec le côté et la vitesse), DANGER sous 3 m. La balise d'un second chariot se tait : les lunettes affichent SANS SIGNAL au lieu d'effacer l'alerte. | Passerelle RTLS / UWB → webhook HTTP |
| <img src="docs/media/03_procedure_fr.gif" width="300" alt="Consignation mains libres"> | **3. Procédure mains libres** | La GMAO envoie une consignation en 6 étapes. Une étape à la fois, avec son point de contrôle, validée d'un double tap. Le rapport complet (qui, quoi, quand, combien de temps) repart vers la GMAO. | GMAO → webhook HTTP → rapport |
| <img src="docs/media/04_connector_fr.gif" width="300" alt="N'importe quel système écrit dans les lunettes"> | **4. Un seul connecteur** | curl, Node-RED et un script Python écrivent dans les lunettes. Pas de SDK à intégrer ni d'appli à écrire : un POST ou un message MQTT suffit. | HTTP · MQTT |

Chaque vidéo montre les vraies lunettes à droite et, à gauche, les explications du scénario et le flux du site (courbe
de température de l'automate, plan des chariots, rapport de procédure en direct, dernier message envoyé), assemblés
par `tools/render_videos.py --real`. La partie gauche est rejouée à partir de la même chronologie, sur une horloge
simulée, et écrite dans une trace d'audit (`*.audit.json`).

## Lancer la démo en 5 minutes

Il faut Python 3.10+, [OpenBridge](https://github.com/toskaman/openbridge) à côté de ce dossier (ou la variable
`OPENBRIDGE_HOME`) et Pillow pour l'émulateur. Rien d'autre : le kit apporte son propre broker MQTT et son simulateur
d'automate.

```bash
git clone https://github.com/toskaman/openbridge
git clone https://github.com/toskaman/openbridge-industrial-hud
cd openbridge-industrial-hud
pip install pillow            # + bleak pour --link ble
python demo.py check

python demo.py run alarm --link studio              # fenêtre HUD Studio, sans lunettes
python demo.py run all   --link ble                 # vraies lunettes ENGO, en Bluetooth depuis ce PC
python demo.py run all   --link phone               # PC sans Bluetooth : le Companion OpenBridge appairé tient le lien
python demo.py run all   --link studio --auto-tap   # sans surveillance : le lecteur tape à la place du porteur
python demo.py film all  --link phone               # tournage sur les vraies lunettes : attend tes taps (film.cmd sous Windows)
```

La console commente chaque étape et dit quand faire le double tap. Sur l'ENGO 3, c'est le double tap sur la branche
qui sert d'entrée (le capteur de geste des ENGO 1 et 2 marche aussi). Les boutons du téléphone, de la montre et la
voix envoient les mêmes commandes.

Pour refaire les vidéos : `python demo.py render --lang fr --gif` (il faut ffmpeg).

## Brancher vos propres systèmes

Lancez OpenBridge avec les entrées voulues ([référence complète](docs/INTEGRATION.md)) :

```bash
openbridge glasses run --link ble --site \
  --mqtt 192.168.1.20:1883 \
  --webhook 8795 --webhook-host 0.0.0.0 --webhook-token "$TOKEN" \
  --modbus 192.168.1.50:502 --modbus-rules config/modbus_rules.json
```

Puis envoyez des messages ([format](docs/SCHEMA.md)) :

```bash
curl -X POST http://pc-openbridge:8795/hud -H "Authorization: Bearer $TOKEN" -d '{
  "type": "alarm", "id": "press-7/oil-temp", "severity": "critical",
  "title": "Surchauffe presse 7", "value": 86.4, "unit": "°C", "limit": 85, "location": "Ligne B" }'
```

Exemples : [curl](examples/curl.sh) · [PowerShell](examples/powershell.ps1) · [Python](examples/send_alarm.py) ·
[Mosquitto](examples/mosquitto.sh) · [flux Node-RED](examples/node-red-flow.json) · [procédures](procedures/).

## Règles de conception

- **Une couche d'information, pas une fonction de sécurité.** Elle complète les systèmes certifiés (protecteurs,
  arrêts d'urgence, anticollision) sans jamais les remplacer. Voir [docs/SAFETY.md](docs/SAFETY.md).
- **Une donnée périmée n'est jamais présentée comme sûre.** Une balise muette en zone de danger ou d'attention affiche
  SANS SIGNAL.
- **Priorités :** engin en danger > alarme non acquittée > engin en attention > procédure > les menus du porteur.
  Quand plus rien ne l'exige, les lunettes rendent l'écran sur lequel le porteur était.
- **Chaque réponse est tracée :** acquittements (avec le temps de réaction depuis la gravité actuelle), étapes,
  rapports.
- **Réseau local seulement :** les brokers MQTT et les automates publics sont refusés, et le webhook exige un jeton
  hors de la machine locale.
- **Pensé pour la vraie optique :** polices de 24, 38 et 64 px, fenêtre visible mesurée sur l'ENGO 3, palette
  rouge/vert. Pas d'accents sur les lunettes, car leurs polices sont en ASCII (voir les [demandes firmware](https://github.com/toskaman/openbridge/blob/main/docs/partners/engo/ENGO_FEATURE_REQUESTS.md)).

## État d'avancement

| Élément | État |
|---|---|
| Écrans industriels, entrées, trace acquittement / étape / rapport | Dans OpenBridge (`src/glasses/industrial.py`, `industrial_feed.py`), avec tests unitaires |
| Chaîne complète automate → Modbus → OpenBridge, MQTT aller-retour, webhook | Testée en local (les `tests/` de ce dépôt) |
| Vidéos de démo | Images réelles d'une ENGO 3 (3 déc. 2026), explications assemblées à côté |
| Sur de vraies ENGO 3 | **Affichage filmé sur une vraie ENGO 3 Photochromic le 3 déc. 2026** via le lien téléphone ([vidéos](docs/media/real/)). Taps envoyés par le port de contrôle d'OpenBridge, pas encore par la branche. [Comment les filmer](docs/REAL_GLASSES.md) |

AGPL-3.0, comme OpenBridge. ENGO et ActiveLook sont des marques de leurs propriétaires ; elles sont citées ici comme
partenaires matériels d'OpenBridge.
