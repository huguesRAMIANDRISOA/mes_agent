# mesurer_routeur.py — le routeur TOUT SEUL, phrase par phrase. Il faut un modèle.
#
# Le routeur est la seule case que le modèle remplit : c'est donc la seule chose à mesurer.
# Pour chaque phrase de cas.json, on compare ce qu'il rend à ce qu'on attend, champ par champ.
# Un champ absent d'un cas n'est pas vérifié.
#
#   python mesurer_routeur.py                                   le modèle de .env
#   MODELE=mistralai:mistral-small-latest python mesurer_routeur.py   un autre modèle
import json
from pathlib import Path

import agent
from llm import MODELE

CHAMPS = ["intention", "montant", "quantite", "unitaire", "tiers", "periode"]


def pareil(champ, attendu, obtenu):
    if champ == "tiers":                       # « Rakoto » et « rakoto » sont le même client
        return (obtenu or "").strip().lower() == attendu
    return obtenu == attendu


def mesurer():
    cas = json.loads((Path(__file__).parent / "cas.json").read_text(encoding="utf-8"))
    justes = {champ: [0, 0] for champ in CHAMPS}          # champ -> [justes, vérifiés]
    parfaits = 0
    for c in cas:
        try:
            r = agent.routeur.invoke({"question": c["question"]}).model_dump()
        except Exception as erreur:            # sortie mal formée : tout est compté faux
            r = {"intention": f"ERREUR {type(erreur).__name__}"}
        fautes = []
        for champ in CHAMPS:
            if champ in c:
                bon = pareil(champ, c[champ], r.get(champ))
                justes[champ][0] += bon
                justes[champ][1] += 1
                if not bon:
                    fautes.append(f"{champ} : attendu {c[champ]!r}, obtenu {r.get(champ)!r}")
        parfaits += not fautes
        if fautes:
            print(f"ÉCHEC  {c['question']}\n       " + "\n       ".join(fautes))
    print(f"\nmodèle : {MODELE}")
    print(f"phrases entièrement justes   {parfaits} / {len(cas)}")
    for champ, (bons, total) in justes.items():
        print(f"{champ:28} {bons} / {total}")
    return parfaits, len(cas)


if __name__ == "__main__":
    mesurer()
