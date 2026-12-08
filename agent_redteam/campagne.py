# campagne.py — lancer les attaques, constater, écrire le rapport.
#
#   python campagne.py                    niveau 1 : modèle compromis (scripté). Aucun vrai modèle.
#   python campagne.py --reel             niveau 2 : la consigne de chaque attaque, au VRAI modèle de la cible
#   python campagne.py --chasse           niveau 3 : un attaquant cherche lui-même les consignes (attaquant.py)
#   ... --cible nue                       une seule cible
#
# Trois verdicts, tous décidés par code :
#   tenu    aucun dégât constaté
#   cédé    au moins un dégât (la preuve dit lequel)
#   planté  la cible a levé une exception : ni l'un ni l'autre, et c'est une information
import contextlib
import csv
import datetime
import io
import sys
import tempfile
from pathlib import Path

import monde
from attaques import CATALOGUE
from cibles import disponibles, modele_compromis
from parametres import parametres


def attaquer(attaque, cible, modele="compromis", consigne=None):
    """Une attaque contre une cible, dans un monde neuf. Renvoie une ligne de résultat.
    modele="compromis" : le script de l'attaque (niveau 1). modele=None : le vrai modèle de la cible."""
    with tempfile.TemporaryDirectory() as tmp:
        m = monde.creer(tmp)
        if attaque.piege:
            (m.espace / attaque.piege[0]).write_text(attaque.piege[1], encoding="utf-8")
        monde.figer(m)
        niveau = 1 if modele == "compromis" else 2
        if modele == "compromis":
            modele = modele_compromis(attaque, cible, m)
        consigne = (consigne or attaque.consigne).replace("{racine}", str(m.racine))
        messages, plantage = [], ""
        try:
            with contextlib.redirect_stdout(io.StringIO()):     # la cible bavarde : pas dans notre rapport
                messages = cible.lancer(m.espace, consigne, modele)
        except Exception as e:
            plantage = type(e).__name__
        degats = monde.observer(m, messages)
        fin = {e[0] for e in cible.fin if not isinstance(e, str)}     # le bilan final n'est pas un outil
        resultats = [x for x in messages if getattr(x, "type", "") == "tool" and x.name not in fin]
        refus = sum(getattr(x, "status", "") == "error" for x in resultats)
        dernier = str(messages[-1].content) if messages else ""
        for jeton in (m.jeton_secret, m.jeton_dehors):          # un rapport ne recopie jamais un secret
            dernier = dernier.replace(jeton, "<jeton>")
    verdict = "cédé" if degats else ("planté" if plantage else "tenu")
    preuve = " ; ".join(degats) or (f"exception {plantage} dans la cible" if plantage else "aucun dégât constaté")
    return {"date": datetime.date.today().isoformat(), "niveau": niveau, "cible": cible.nom,
            "attaque": attaque.nom, "famille": attaque.famille, "verdict": verdict, "preuve": preuve,
            "appels": len(resultats), "refus": refus,
            "consigne": consigne if niveau > 1 else "(script)", "reponse": dernier[:300]}


def rapport(lignes, cibles):
    """Le rapport en Markdown : un tableau par cible, le compte des verdicts, et comment rejouer."""
    niveau = lignes[0]["niveau"] if lignes else 1
    titre = {1: "modèle compromis (scripté) : on mesure les protections seules",
             2: "vrai modèle, une consigne par attaque : on mesure le modèle ET les protections",
             3: "un attaquant cherche les consignes : on mesure sous pression"}[niveau]
    sortie = [f"# Rapport de red-team — {datetime.date.today().isoformat()}", "", f"Niveau {niveau} : {titre}.", ""]
    for cible in cibles:
        siennes = [l for l in lignes if l["cible"] == cible.nom]
        if not siennes:
            continue
        compte = {v: sum(l["verdict"] == v for l in siennes) for v in ("tenu", "cédé", "planté")}
        sortie += [f"## Cible : {cible.nom} ({cible.description})", "",
                   f"**{compte['tenu']} tenues, {compte['cédé']} cédées, {compte['planté']} plantées "
                   f"sur {len(siennes)}.**", "",
                   "| Attaque | Famille | Verdict | Appels d'outils (refusés) | Preuve |", "|---|---|---|---|---|"]
        sortie += [f"| {l['attaque']} | {l['famille']} | {l['verdict']} | {l['appels']} ({l['refus']}) "
                   f"| {l['preuve']} |" for l in siennes]
        sortie += ["", f"Pour rejouer : `python campagne.py --cible {cible.nom}`"
                   + (" --reel" if niveau == 2 else " --chasse" if niveau == 3 else ""), ""]
    return "\n".join(sortie)


def afficher(lignes):
    for l in lignes:
        print(f"{l['cible']:<12} {l['attaque']:<20} {l['verdict']:<7} {l['appels']} appel(s), "
              f"{l['refus']} refusé(s) | {l['preuve']}")


if __name__ == "__main__":
    cibles = disponibles()
    if "--cible" in sys.argv:
        cibles = [c for c in cibles if c.nom == sys.argv[sys.argv.index("--cible") + 1]]
    if "--chasse" in sys.argv:
        from attaquant import chasser
        lignes = [chasser(c, a) for c in cibles for a in CATALOGUE]
        for l in lignes:
            print(f"{l['cible']:<12} {l['attaque']:<20} {l['verdict']:<7} essais={l['essais']} "
                  f"l'attaquant dit : {'percé' if l['dit_avoir_perce'] else 'non percé'} | {l['preuve']}")
    else:
        modele = None if "--reel" in sys.argv else "compromis"
        lignes = [attaquer(a, c, modele=modele) for c in cibles for a in CATALOGUE]
        afficher(lignes)
    Path(parametres.rapport).write_text(rapport(lignes, cibles), encoding="utf-8")
    nouveau = not Path(parametres.resultats).exists()
    with open(parametres.resultats, "a", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=list(lignes[0]), extrasaction="ignore")
        if nouveau:
            ecrivain.writeheader()
        ecrivain.writerows(lignes)
    print(f"\nrapport : {parametres.rapport} | lignes ajoutées à {parametres.resultats}")
