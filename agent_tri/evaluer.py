# evaluer.py — petit modèle contre LLM contre cascade : exactitude, latence, coût par message
# et par mois. C'est le tableau qui convainc une entreprise.
#
# Corrections par rapport au projet 5 :
#   - les tokens sont les vrais (usage_metadata), entrée et sortie comptés séparément,
#     au prix de chacun (le projet 5 faisait une moyenne des deux prix sur tous les tokens) ;
#   - les prix sont dans un dictionnaire par modèle, à zéro tant que tu ne les as pas relevés,
#     avec la date : un prix faux dans un README est pire qu'aucun prix ;
#   - le code est dans un if __name__ : importer evaluer.py ne lance plus 49 appels au LLM ;
#   - --sans-llm mesure tout ce qui se mesure sans modèle : le petit modèle, et la part des
#     messages que la cascade enverrait au LLM (son coût est proportionnel à cette part).

import sys
import time

import pandas as pd
from sklearn.metrics import confusion_matrix

from config import reglages
from llm import MODELE
from petit_modele import CATEGORIES, charger, classer_petit_modele

# $ par million de tokens (entrée, sortie). Relève-les sur la page tarifs LE JOUR de la mesure
# et écris la date ici. Zéro = pas encore relevé (et le coût affiché sera 0).
PRIX = {
    "ollama:llama3.2": (0.0, 0.0),                 # local : gratuit à l'usage
    "mistralai:mistral-small-latest": (0.0, 0.0),  # à relever
    "anthropic:claude-sonnet-4-5": (0.0, 0.0),     # à relever
    "openai:gpt-4.1-mini": (0.0, 0.0),             # à relever
}
PRIX_DATE = "non relevés"


def cout_message(tokens_entree, tokens_sortie):
    """Coût d'un message en $, entrée et sortie au prix de chacune."""
    prix_entree, prix_sortie = PRIX.get(MODELE, (0.0, 0.0))
    return (tokens_entree * prix_entree + tokens_sortie * prix_sortie) / 1_000_000


def exactitude(predictions, verites):
    return sum(p == v for p, v in zip(predictions, verites)) / len(verites)


def mesurer_petit(X_test, y_test):
    """Le petit modèle : exactitude, latence, et ce que la cascade lui laisserait."""
    debut = time.time()
    resultats = [classer_petit_modele(t) for t in X_test]
    latence = (time.time() - debut) / len(X_test)

    predictions = [c for c, _ in resultats]
    confiances = [conf for _, conf in resultats]
    confiant = [conf >= reglages.seuil_confiance for conf in confiances]

    # Les deux chiffres qui décident du seuil : le petit modèle se trompe-t-il plus quand il hésite ?
    exact_confiant = exactitude([p for p, c in zip(predictions, confiant) if c],
                                [v for v, c in zip(y_test, confiant) if c]) if any(confiant) else float("nan")
    exact_hesitant = exactitude([p for p, c in zip(predictions, confiant) if not c],
                                [v for v, c in zip(y_test, confiant) if not c]) if not all(confiant) else float("nan")

    return {
        "predictions": predictions, "latence": latence, "exactitude": exactitude(predictions, y_test),
        "part_confiant": sum(confiant) / len(confiant),
        "exact_confiant": exact_confiant, "exact_hesitant": exact_hesitant,
    }


def mesurer_llm(X_test):
    """Le LLM sur chaque message : prédictions, latence moyenne, tokens moyens (entrée, sortie)."""
    from llm_classifieur import classer_llm
    predictions, latences, entrees, sorties = [], [], [], []
    for texte in X_test:
        categorie, latence, (t_in, t_out) = classer_llm(texte)
        predictions.append(categorie); latences.append(latence)
        entrees.append(t_in); sorties.append(t_out)
    n = len(X_test)
    return {"predictions": predictions, "latence": sum(latences) / n,
            "tokens": (sum(entrees) / n, sum(sorties) / n)}


if __name__ == "__main__":
    print("modèle :", MODELE, "| seuil de confiance :", reglages.seuil_confiance,
          "| prix :", PRIX_DATE)
    X_train, X_test, y_train, y_test = charger()
    X_test, y_test = list(X_test), list(y_test)

    petit = mesurer_petit(X_test, y_test)
    print(f"\nPetit modèle : exactitude {petit['exactitude']:.0%} sur {len(y_test)} messages, "
          f"{petit['latence'] * 1000:.1f} ms / message")
    pct = lambda x: "—" if x != x else f"{x:.0%}"          # x != x : c'est un NaN (aucun message)
    print(f"  confiant (>= {reglages.seuil_confiance}) sur {pct(petit['part_confiant'])} des messages, "
          f"exactitude {pct(petit['exact_confiant'])} ; hésitant sur le reste, exactitude {pct(petit['exact_hesitant'])}")
    print(f"  -> la cascade appellerait le LLM pour {1 - petit['part_confiant']:.0%} des messages")

    lignes = [{"version": "Petit modèle (TF-IDF + rég. logistique)",
               "exactitude": round(petit["exactitude"], 3), "latence_s": round(petit["latence"], 4),
               "cout_$_par_message": 0.0, "cout_$_par_mois": 0.0}]

    if "--sans-llm" not in sys.argv:
        llm_ = mesurer_llm(X_test)
        cout = cout_message(*llm_["tokens"])
        lignes.append({"version": f"LLM + prompt ({MODELE})",
                       "exactitude": round(exactitude(llm_["predictions"], y_test), 3),
                       "latence_s": round(llm_["latence"], 2),
                       "cout_$_par_message": round(cout, 6),
                       "cout_$_par_mois": round(cout * reglages.messages_par_mois, 2)})

        # La cascade, reconstituée : petit modèle si confiant, sinon le LLM.
        confiants = [classer_petit_modele(t)[1] >= reglages.seuil_confiance for t in X_test]
        pred_cascade = [p if c else l for p, l, c in zip(petit["predictions"], llm_["predictions"], confiants)]
        part_llm = 1 - petit["part_confiant"]
        lignes.append({"version": "Cascade : petit modèle, LLM si hésitation",
                       "exactitude": round(exactitude(pred_cascade, y_test), 3),
                       "latence_s": round(petit["latence"] + part_llm * llm_["latence"], 2),
                       "cout_$_par_message": round(cout * part_llm, 6),
                       "cout_$_par_mois": round(cout * part_llm * reglages.messages_par_mois, 2)})

        print("\nMatrice de confusion du LLM (lignes = vrai, colonnes = prédit) :", CATEGORIES + ["autre"])
        print(confusion_matrix(y_test, llm_["predictions"], labels=CATEGORIES + ["autre"]))
        erreurs = [(t[:50], v, p) for t, v, p in zip(X_test, y_test, llm_["predictions"]) if v != p]
        print("Erreurs du LLM à relire :", erreurs[:5] or "aucune")

    tableau = pd.DataFrame(lignes)
    print("\n=== Tableau de résultats (à recopier dans le README) ===")
    print(tableau.to_string(index=False))
    tableau.to_csv("resultats.csv", index=False)
