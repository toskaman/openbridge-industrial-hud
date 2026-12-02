#!/bin/sh
# With Mosquitto's command-line tools and a broker OpenBridge listens to (--mqtt HOST:PORT).
B=${BROKER:-127.0.0.1}
mosquitto_pub -h "$B" -t openbridge/hud/in/scada -m '{"type":"alarm","id":"comp-2/pressure","severity":"warning","title":"Pression basse","value":5.8,"unit":"bar","limit":6.5,"location":"Compresseur 2"}'
# Every answer from the wearer (acked, seen, step_done, procedure_finished...):
mosquitto_sub -h "$B" -t 'openbridge/hud/out/#' -v
