# evaluer.py — le harnais d'évaluation : plusieurs versions, un tableau.
#
# Quasi identique au 1 bis : les critères sont NOTRE définition de « correct ».
#   dans le guide : les faits attendus sont présents ET une source est citée
#   hors guide    : un refus (« ne contient pas », ou un refus de conseil personnalisé)
#
# Options :
#   --agent      ajoute V3 (l'agent LangGraph) aux trois versions du 1 bis
#   --reference  lance seulement la référence BM25 : aucun modèle appelé

import json
import re
import sys

import pandas as pd

from llm import MODELE
from rag import repondre, repondre_reference, repondre_sans_garde

golden = json.load(open("golden.json", encoding="utf-8"))


def evaluer(reponse, faits_attendus, dans_le_guide):
    """Note une réponse. Déterministe et gratuit."""
    r = reponse.lower()
    faits_ok = all(f.lower() in r for f in faits_attendus)
    cite = bool(re.search(r"\[source \d+\]", reponse))
    refuse = any(m in r for m in ["ne contient pas", "pas d'information",
                                  "je ne sais pas", "conseil personnalisé"])
    correct = (faits_ok and cite) if dans_le_guide else refuse
    return {"faits": faits_ok, "citation": cite, "refus": refuse, "correct": correct}


def evaluer_systeme(nom, systeme):
    """Passe les 15 cas à un système et affiche son score et ses échecs."""
    lignes = []
    for cas in golden:
        # *_ : repondre() et repondre_agent() renvoient aussi la raison.
        reponse, ids, latence, *_ = systeme(cas["question"])
        note = evaluer(reponse, cas["faits_attendus"], cas["dans_le_guide"])
        lignes.append({"question": cas["question"][:45], "reponse": reponse[:60],
                       "latence": latence, **note})

    df = pd.DataFrame(lignes)
    print(f"\n=== {nom} === score : {df['correct'].mean():.0%}  "
          f"latence moyenne : {df['latence'].mean():.2f} s")
    print(df[~df["correct"]][["question", "reponse"]].to_string(index=False) or "aucun échec")
    return df


if __name__ == "__main__":
    print("modèle :", MODELE)

    versions = {
        "Référence : BM25 seul, sans LLM": repondre_reference,
        f"V1 : BM25 + LLM ({MODELE})": repondre_sans_garde,
        f"V2 : gardes + seuil + BM25 + LLM + citations ({MODELE})": repondre,
    }
    if "--reference" in sys.argv:
        versions = {"Référence : BM25 seul, sans LLM": repondre_reference}
    if "--agent" in sys.argv:
        from agent import repondre_agent
        versions[f"V3 : agent LangGraph ({MODELE})"] = repondre_agent

    lignes = []
    for nom, systeme in versions.items():
        df = evaluer_systeme(nom, systeme)
        lignes.append({"version": nom, "score": round(df["correct"].mean(), 2),
                       "latence_s": round(df["latence"].mean(), 2)})

    tableau = pd.DataFrame(lignes)
    print("\n=== Tableau de résultats (à recopier dans le README) ===")
    print(tableau.to_string(index=False))
    tableau.to_csv("resultats.csv", index=False)
