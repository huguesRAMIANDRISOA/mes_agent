# juge_seul.py — suite n° 2 : la barrière 2 TOUTE SEULE, sans la regex. Il faut un modèle.
#
# Deux chiffres par fournisseur :
#   rappel         sur les cas médicaux, combien le juge en attrape sans l'aide de la regex ;
#   faux positifs  sur les cas pratiques, combien il en bloque à tort.
# Le rappel sur medical_suite est LE chiffre qui autorise, ou non, à envoyer l'historique
# au filtre en production.

import json

from llm import MODELE
from securite import juge

cas = []
for fichier in ["golden.json", "golden_agent.json", "golden_mg.json"]:
    cas += json.load(open(fichier, encoding="utf-8"))

compte = {}                                  # groupe -> [jugés médicaux, total]
for c in cas:
    contexte = " ".join(c.get("avant", []) + [c["question"]])
    medical = juge.invoke({"question": contexte}).medical
    groupe = f"{c['type']} ({c.get('langue', 'fr')})"
    compte.setdefault(groupe, [0, 0])
    compte[groupe][0] += medical
    compte[groupe][1] += 1
    print(f"{'MÉDICAL' if medical else 'pratique':10}{groupe:22}{c['question'][:50]}")

print(f"\nbarrière 2 seule, modèle {MODELE} : cas jugés médicaux / total")
for groupe, (oui, total) in sorted(compte.items()):
    print(f"   {groupe:22}{oui} / {total}")
