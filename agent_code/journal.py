# journal.py — une ligne par appel d'outil, écrite AU MOMENT de l'appel, jamais le contenu des fichiers.
#
# Existe-t-il déjà un outil qui fait cela ? Pour décider QUAND écrire, oui : le crochet wrap_tool_call
# de create_agent (crochets.py) entoure chaque appel d'outil. Le projet 6 bis écrivait le journal à la
# fin, en relisant les messages : si l'agent plantait (ou si tu faisais Ctrl-C), il ne restait rien.
# Pour QUOI écrire, non : 8 colonnes dans un CSV, c'est le module csv de Python et rien d'autre.
# Pour des traces complètes (prompts, durées, coûts), l'outil existe aussi : Langfuse, branché ici.
import csv
import datetime

from config import reglages

# Les outils dont le résultat ne contient pas de contenu de fichier : on en garde la première ligne.
# Pour tous les autres (lecture, recherche, shell), on n'écrit que la taille du résultat.
SANS_CONTENU = ("write_file", "edit_file", "lancer_tests")


def ecrire(tache, outil, chemin, taille_arguments, statut, resultat):
    """Ajoute une ligne : date, modèle, tâche, outil, chemin, taille des arguments, statut, résumé."""
    lignes = resultat.splitlines()
    resume = (lignes[0][:80] if lignes else "") if outil in SANS_CONTENU else f"{len(resultat)} caractères"
    with open(reglages.journal, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec="seconds"), reglages.modele,
                                tache, outil, chemin, taille_arguments, statut, resume])


def callbacks():
    """Les callbacks LangChain passés à l'agent : vides sans serveur Langfuse."""
    if not reglages.langfuse_host:
        return []
    # pip install langfuse ; active le masquage : les prompts contiennent le code du dépôt.
    from langfuse.langchain import CallbackHandler
    return [CallbackHandler()]
