# parametres.py — ÉTAPE 2
# Rôle : lire les réglages (.env) et les informations de l'entreprise (entreprise.json).
# Ce fichier n'importe AUCUN autre fichier du projet : c'est la fondation.

import json
import os
import re

from dotenv import load_dotenv

load_dotenv()  # copie le contenu de .env dans les variables d'environnement

# ---- 1. Les réglages techniques (viennent de .env) ----
MODELE = os.getenv("MODELE", "mistralai:mistral-small-latest")
EMBEDDINGS = os.getenv("EMBEDDINGS", "mistralai:mistral-embed")
SEUIL_FAQ = float(os.getenv("SEUIL_FAQ", "0.75"))
FICHIER_BASE = os.getenv("FICHIER_BASE", "reception.db")
FICHIER_ENTREPRISE = os.getenv("FICHIER_ENTREPRISE", "entreprise.json")
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY", "")
DEEPGRAM_ECOUTE = os.getenv("DEEPGRAM_ECOUTE", "nova-3")
DEEPGRAM_VOIX = os.getenv("DEEPGRAM_VOIX", "flux-camille-fr")

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]


# ---- 2. Les informations de l'entreprise (viennent de entreprise.json) ----
def lire_entreprise():
    """Relit entreprise.json à chaque appel : une modification du back office
    est prise en compte tout de suite, sans relancer le programme."""
    with open(FICHIER_ENTREPRISE, encoding="utf-8") as fichier:
        return json.load(fichier)


def verifier_entreprise(donnees):
    """Renvoie la liste des erreurs (liste vide = tout est correct)."""
    erreurs = []
    if len(donnees["entreprise"]["nom"].strip()) < 2:
        erreurs.append("Le nom de l'entreprise est vide.")
    if len(donnees["agent"]["nom"].strip()) < 2:
        erreurs.append("Le nom de l'agent est vide.")
    for jour in JOURS:
        for plage in donnees["horaires"].get(jour, []):
            if not re.fullmatch(r"\d{2}:\d{2}-\d{2}:\d{2}", plage):
                erreurs.append(f"{jour} : « {plage} » doit s'écrire comme 08:30-12:00")
            elif plage[:5] >= plage[6:]:
                erreurs.append(f"{jour} : « {plage} » finit avant de commencer")
    if not 10 <= int(donnees["duree_rdv_minutes"]) <= 240:
        erreurs.append("La durée d'un rendez-vous doit être entre 10 et 240 minutes.")
    return erreurs


def enregistrer_entreprise(donnees):
    """Vérifie puis écrit entreprise.json. Refuse d'écrire un fichier faux."""
    erreurs = verifier_entreprise(donnees)
    if not erreurs:
        with open(FICHIER_ENTREPRISE, "w", encoding="utf-8") as fichier:
            json.dump(donnees, fichier, ensure_ascii=False, indent=2)
    return erreurs


def date_en_clair(date):
    """date(2026, 12, 3) -> « jeudi 3 décembre 2026 »"""
    return f"{JOURS[date.weekday()]} {date.day} {MOIS[date.month - 1]} {date.year}"


if __name__ == "__main__":
    entreprise = lire_entreprise()
    erreurs = verifier_entreprise(entreprise)
    print("Modèle :", MODELE)
    print("Entreprise :", entreprise["entreprise"]["nom"],
          "- agent :", entreprise["agent"]["nom"])
    print("entreprise.json :", "correct" if not erreurs else erreurs)
