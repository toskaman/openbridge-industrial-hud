# Filmer les démos sur les vraies ENGO 3 (pour l'appel avec ENGO)

Objectif : une preuve non simulée. Les lunettes affichent les écrans industriels, tu fais les vrais double taps, ton
téléphone filme à travers le verre. Compte 20 minutes.

## Ton installation

- **Le PC n'a pas de Bluetooth** : c'est le **Companion OpenBridge sur le téléphone** qui tient le lien avec les
  lunettes (`--link phone`). Il tourne en service de premier plan : il continue pendant que l'appareil photo filme.
- Le kit est dans `Z:\Hackatons\OpenBridge\openbridge-industrial-hud`, OpenBridge à côté dans
  `Z:\Hackatons\OpenBridge\OpenBridge` : rien à configurer.

## Avant de filmer (5 min)

1. Lunettes chargées et allumées, luminosité au maximum (ou presque).
2. **Ferme l'appli ENGO** sur le téléphone : les lunettes n'acceptent qu'une connexion.
3. Ouvre le **Companion OpenBridge**, vérifie qu'il est appairé au PC et sur le même Wi-Fi. Laisse sa notification
   active.
4. Double-clique `film.cmd`, choisis **0 (test de connexion)** : le menu OpenBridge doit apparaître dans les lunettes
   pendant 20 s. Si rien ne s'affiche, voir « Si ça ne marche pas ».
5. Pièce un peu sombre, fond sombre derrière les lunettes (un mur foncé, un pull noir) : le micro-OLED ressort mieux.

## Filmer

1. `film.cmd` → **1** (alarme) pour commencer : c'est la plus parlante. Puis **3** (procédure), puis **2** et **4**.
2. La console demande de lancer l'enregistrement, puis compte 5, 4, 3, 2, 1.
3. Téléphone **juste derrière le verre droit**, le plus près possible. Appuie longuement sur l'affichage à l'écran pour
   **bloquer la mise au point**, puis **baisse l'exposition** (glisse vers le bas) jusqu'à ce que le texte soit net et
   non baveux. Mode vidéo 1080p ou 4K, 30 i/s.
4. Au **bip**, la console affiche « DOUBLE TAP sur la branche maintenant » : fais un double tap sur la branche
   **droite**, bien visible dans le champ si possible. La démo **attend ton tap** (environ 2 s de délai côté lunettes,
   c'est normal). Sans tap au bout de 45 s, elle appuie à ta place pour ne pas bloquer la prise.
5. À la fin, la console dit de couper l'enregistrement. Entrée pour la suivante.

`--mirror` affiche aussi les mêmes images dans HUD Studio sur le PC : tu peux filmer l'écran du PC en même temps (OBS,
ou Win + Alt + R) pour un montage côte à côte.

## Ce que doit montrer chaque prise

| Démo | Le moment clé à avoir dans la vidéo |
|---|---|
| 1. Alarme | « ALERTE » puis « CRITIQUE » qui clignote, ton double tap, la bannière « Acquittée en … s » |
| 2. Chariot | La distance qui baisse, « DANGER » avec le cadre rouge, puis « SANS SIGNAL » pour le chariot 7 |
| 3. Procédure | Les étapes qui avancent à chaque tap, puis « Procédure terminée » |
| 4. Connecteur | Le bon de travail en haut de l'écran, l'alarme de cuve, ton tap |

## Après

- Range les vidéos dans `Z:\Hackatons\OpenBridge\OpenBridge\docs\evidence\` (par exemple
  `engo3-industrial-alarm-04dec.mp4`), avec la date et le modèle (ENGO 3 Photochromic).
- Fait le 3 déc. 2026 : les prises coupées sont dans [`docs/media/real`](media/real/), et les vidéos expliquées de
  `docs/media` sont assemblées à partir d'elles avec `python tools/render_videos.py --real <dossier des prises>`.

## Si ça ne marche pas

| Symptôme | À essayer |
|---|---|
| `NO_PAIRED_PHONE` | Le Companion n'est pas appairé à ce PC : appairer depuis OpenBridge (Connecter un appareil) |
| `GLASSES_UNAVAILABLE` | Appli ENGO encore ouverte, lunettes éteintes ou trop loin : la fermer, rallumer, rapprocher le téléphone |
| Rien dans les lunettes, pas d'erreur | Luminosité à 0, ou écran éteint : bouton luminosité du Companion |
| Le tap ne fait rien | Attends 2 à 3 s (délai des lunettes) ; sinon le bouton « Suivant » du Companion envoie le même évènement |
| `OpenBridge did not open the webhook` | Lire la fenêtre au-dessus : souvent l'appairage ou le Wi-Fi |
