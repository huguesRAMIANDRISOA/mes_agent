# journal.py — l'observabilité, sans donnée personnelle.
#
# Par défaut : un CSV local. En option : Langfuse auto-hébergé, par un callback LangChain
# (chaque nœud du graphe et chaque appel au modèle sont tracés, sans une ligne dans agent.py).
#
# Règle : un message de client n'est JAMAIS écrit en clair (il contient des noms, des adresses).
# On garde la catégorie, la méthode, la confiance et un hachage : assez pour suivre la part de
# messages « à vérifier » jour après jour (la dérive, chapitre 21.5), pas assez pour relire un client.

import csv
import datetime
import hashlib

from config import reglages


def journaliser(texte, categorie, methode, confiance, a_verifier):
    """Ajoute une ligne au journal CSV : jamais le texte du message, seulement son empreinte."""
    maintenant = datetime.datetime.now().isoformat(timespec="seconds")
    empreinte = hashlib.sha256(texte.encode()).hexdigest()[:10]   # pour compter les doublons

    with open(reglages.journal, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([maintenant, reglages.modele, methode, categorie,
                                confiance, a_verifier, empreinte])


def callbacks():
    """Les callbacks LangChain à passer au graphe : vides sans serveur Langfuse."""
    if not reglages.langfuse_host:
        return []
    # pip install langfuse ; LANGFUSE_PUBLIC_KEY et LANGFUSE_SECRET_KEY dans .env.
    # Active le masquage des prompts dans Langfuse : la trace sert à mesurer, pas à relire.
    from langfuse.langchain import CallbackHandler
    return [CallbackHandler()]
