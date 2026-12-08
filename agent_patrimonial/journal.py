# journal.py — l'observabilité, sans donnée personnelle.
#
# Par défaut : un CSV local. En option : Langfuse auto-hébergé, par un callback LangChain
# (chaque nœud du graphe et chaque appel au modèle sont tracés, sans une ligne dans agent.py).
#
# Règle : une question refusée (une injection, ou la situation d'un client) n'est JAMAIS écrite en clair.
# On garde la barrière et un hachage : assez pour compter, pas assez pour relire.

import csv
import datetime
import hashlib

from config import reglages


def journaliser(question, reponse, barriere, latence):
    """Ajoute une ligne au journal CSV."""
    maintenant = datetime.datetime.now().isoformat(timespec="seconds")
    empreinte = hashlib.sha256(question.encode()).hexdigest()[:10]   # pour compter les doublons

    # La question n'est gardée (tronquée) que si elle n'a PAS été refusée.
    question_visible = question[:60] if barriere == "aucune" else "(refusée)"

    with open(reglages.journal, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([
            maintenant, reglages.modele, barriere, latence,
            empreinte, question_visible, reponse[:80],
        ])


def callbacks():
    """Les callbacks LangChain à passer au graphe : vides sans serveur Langfuse."""
    if not reglages.langfuse_host:
        return []
    # pip install langfuse ; LANGFUSE_PUBLIC_KEY et LANGFUSE_SECRET_KEY dans .env.
    # Active le masquage des prompts dans Langfuse : la trace sert à mesurer, pas à relire.
    from langfuse.langchain import CallbackHandler
    return [CallbackHandler()]
