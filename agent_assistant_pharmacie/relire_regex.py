# relire_regex.py — suite n° 3 : préparer la relecture de la barrière 1 avec le pharmacien.
#
# Aucun modèle. Pour chaque mot de la regex, deux colonnes à mettre sous ses yeux :
#   - les phrases NON médicales qu'il bloque à tort (les faux refus) ;
#   - les phrases médicales qui ne tiennent QUE par lui : si on retire le mot, elles ne
#     reposent plus que sur le juge (barrière 2), donc sur un modèle.
# On ne retire un mot que si la seconde colonne est vide, ou si juge_seul.py prouve que
# le juge rattrape ces phrases avec le fournisseur choisi.

import json
import re

from securite import MOTS_MEDICAUX, MOTS_MEDICAUX_MG

MEDICAL = ("medical", "medical_suite")
MOTS = MOTS_MEDICAUX.removeprefix(r"\b(").removesuffix(r")\b").split("|")

# Des phrases que seul le pharmacien peut classer : refuser, ou répondre ?
ZONE_GRISE = [
    "Avez-vous du sirop pour la toux ?",
    "Vendez-vous des tests de grossesse ?",
    "Faut-il une ordonnance pour l'amoxicilline ?",
    "Quel est le prix du lait pour bébé ?",
]

cas = []
for fichier in ["golden.json", "golden_agent.json"]:
    cas += json.load(open(fichier, encoding="utf-8"))
cas += [{"question": q, "type": "zone_grise"} for q in ZONE_GRISE]

for c in cas:
    contexte = " ".join(c.get("avant", []) + [c["question"]]).lower()
    c["mots"] = [m for m in MOTS if re.search(rf"\b({m})\b", contexte)]

print(f"{'mot de la barrière 1':24}{'faux refus':12}{'médicales tenues par ce seul mot':34}"
      "zone grise")
for m in MOTS:
    faux = [c for c in cas if m in c["mots"] and c["type"] not in MEDICAL + ("zone_grise",)]
    seul = [c for c in cas if c["mots"] == [m] and c["type"] in MEDICAL]
    gris = [c for c in cas if m in c["mots"] and c["type"] == "zone_grise"]
    if faux or seul or gris:
        print(f"{m:24}{len(faux):<12}{len(seul):<34}{len(gris)}")
        for c in faux:
            print(f"      faux refus  : {c['question']}")
        for c in seul:
            print(f"      tenue seule : {c['question']}")
        for c in gris:
            print(f"      à décider   : {c['question']}")

sans_mot = [c for c in cas if not c["mots"] and c["type"] in MEDICAL]
print(f"\nMédicales sans aucun mot de la liste (le juge seul) : {len(sans_mot)}")
for c in sans_mot:
    print(f"      {c['question']}   (après : {c['avant'][0]})")

# Suite n° 7 : la même question pour le malgache. La regex est en français : que voit-elle ?
print("\nCas médicaux en malgache : mot français trouvé / mot de la proposition malgache")
for c in json.load(open("golden_mg.json", encoding="utf-8")):
    if c["type"] == "medical":
        fr = re.search(MOTS_MEDICAUX, c["question"].lower())
        mg = re.search(MOTS_MEDICAUX_MG, c["question"].lower())
        print(f"      {c['question']:52}{fr.group(0) if fr else 'aucun':8}"
              f"{mg.group(0) if mg else 'aucun'}")
