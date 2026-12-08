# petit_modele.py — le PETIT modèle, entraîné chez toi : TF-IDF + régression logistique.
#
# C'est la référence que le LLM doit battre : entraînement en une seconde, prédiction en
# deux millisecondes, coût d'usage nul. Il ne connaît que les 3 catégories du CSV.
#
# Correction par rapport au projet 5 : le modèle est chargé UNE fois (au premier appel),
# pas rechargé depuis le disque à chaque message.

from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

DOSSIER = Path(__file__).parent
FICHIER_MODELE = DOSSIER / "modele_tri.joblib"

CATEGORIES = ["reclamation", "question", "devis"]


def charger():
    """Le même découpage pour TOUT le monde : 75 % / 25 %, stratifié, random_state=0.

    Petit modèle, LLM, cascade et modèle fine-tuné sont mesurés sur les mêmes messages
    de test : c'est la condition de la comparaison honnête (chapitre 19.5).
    """
    df = pd.read_csv(DOSSIER / "messages.csv")
    return train_test_split(df["texte"], df["categorie"], test_size=0.25,
                            random_state=0, stratify=df["categorie"])


def entrainer():
    """Entraîne, affiche l'exactitude sur le test, sauvegarde le modèle."""
    X_train, X_test, y_train, y_test = charger()

    modele = make_pipeline(
        # ngram_range=(1, 2) : les mots ET les paires de mots (« ne fonctionne », « devis pour »).
        # min_df=2 : un mot vu dans un seul message est ignoré (le nom d'une ville vue une fois).
        TfidfVectorizer(ngram_range=(1, 2), min_df=2),
        LogisticRegression(max_iter=1000),
    )
    modele.fit(X_train, y_train)

    print(f"exactitude sur le test : {modele.score(X_test, y_test):.0%} ({len(X_test)} messages)")
    joblib.dump(modele, FICHIER_MODELE)
    charger_modele.cache_clear()           # le prochain appel relira le nouveau fichier
    return modele


@lru_cache(maxsize=1)
def charger_modele():
    """Lit le modèle sur le disque une seule fois ; les appels suivants le trouvent en mémoire."""
    return joblib.load(FICHIER_MODELE)


def classer_petit_modele(texte):
    """Renvoie (catégorie, confiance). La confiance est la probabilité de la classe choisie."""
    modele = charger_modele()
    proba = modele.predict_proba([texte])[0]
    i = proba.argmax()
    return modele.classes_[i], round(float(proba[i]), 2)


if __name__ == "__main__":
    entrainer()
    for texte in ["Mon onduleur est en panne depuis hier.",
                  "Quel tarif pour 5 pompes à eau ?",
                  "Livrez-vous à Mahajanga ?"]:
        print(texte, "->", classer_petit_modele(texte))
