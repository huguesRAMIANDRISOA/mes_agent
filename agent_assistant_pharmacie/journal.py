# journal.py — l'observabilité, sans donnée personnelle.
#
# Par défaut : un CSV local de 7 colonnes, sans serveur.
# Avec LANGFUSE_HOST dans .env : Langfuse trace chaque nœud du graphe et chaque appel au
# modèle (durée, tokens, coût), par un callback LangChain. On n'écrit aucune ligne de trace.
#
# Règle, dans les deux cas : une question refusée (donc peut-être un symptôme) n'est JAMAIS
# gardée en clair. Dans le CSV : un hachage. Dans Langfuse : la fonction `masquer`.

import csv
import datetime
import hashlib
from functools import lru_cache

from config import reglages


def journaliser(question, reponse, barriere, latence):
    """Ajoute une ligne au journal CSV."""
    maintenant = datetime.datetime.now().isoformat(timespec="seconds")
    empreinte = hashlib.sha256(question.encode()).hexdigest()[:10]   # pour compter les doublons
    # La question n'est gardée (tronquée) que si elle n'a PAS été refusée.
    question_visible = question[:60] if barriere in ("aucune", "confirmation") else "(refusée)"
    with open(reglages.journal, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([
            maintenant, reglages.modele, barriere, latence,
            empreinte, question_visible, reponse[:80],
        ])


# Les champs de l'état qui ne contiennent jamais de texte du client : utiles pour compter.
EN_CLAIR = {"barriere", "destination", "jour"}


def masquer(*, data, **kwargs):
    """Ce que Langfuse a le droit de garder d'un texte : sa longueur, pas son contenu.

    Langfuse appelle cette fonction sur chaque entrée et chaque sortie avant l'envoi.
    La trace sert à mesurer (quel nœud, combien de temps, combien de tokens), pas à relire.
    """
    if isinstance(data, str):
        return f"(masqué : {len(data)} caractères)"
    if isinstance(data, dict):
        return {cle: valeur if cle in EN_CLAIR else masquer(data=valeur)
                for cle, valeur in data.items()}
    if isinstance(data, (list, tuple)):
        return [masquer(data=valeur) for valeur in data]
    return data            # nombres, booléens, None : rien à cacher


@lru_cache
def client_langfuse():
    """Le client Langfuse, créé une fois, avec le masquage. Les clés viennent de .env."""
    from langfuse import Langfuse
    return Langfuse(mask=masquer)


def callbacks():
    """Les callbacks LangChain à passer au graphe : vides sans serveur Langfuse."""
    if not reglages.langfuse_host:
        return []
    from langfuse.langchain import CallbackHandler
    client_langfuse()
    return [CallbackHandler()]
