# agent.py — l'agent de codage : create_agent et ses crochets. Plus de graphe extérieur.
#
#   START -> [plafonds] -> model -> [pause avant écriture] -> tools -> model -> ...
#                             |   quand le modèle rend son Bilan :
#                             +--> relire -> confirmer -> verifier --(rouges, à relancer)--> model
#                                                              \--(verts, ou assez de tours)--> END
#
# Existe-t-il déjà un outil qui fait cela ? Oui : create_agent compile lui-même ce graphe à partir
# de la liste `middleware`. Ce fichier n'est plus qu'un assemblage : le prompt, le Bilan, la liste,
# et la fonction qui lance l'agent et répond aux pauses.
#
# Lancer : python agent.py <dépôt git> ["tâche"]      (par défaut : le contenu de <dépôt>/tache.md)
#          python agent.py <dépôt git> --dessin       (le graphe, sans appeler de modèle)
import os
import sys
import time
from pathlib import Path

from langchain.agents import create_agent
from langchain.agents.middleware import (HostExecutionPolicy, HumanInTheLoopMiddleware, ModelCallLimitMiddleware,
                                         ShellToolMiddleware, SummarizationMiddleware, ToolCallLimitMiddleware)
from langchain_core.callbacks import UsageMetadataCallbackHandler
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from pydantic import BaseModel, Field

import crochets
import depot
import journal
import outils
from config import reglages
from llm import MODELE, llm

SYSTEME = (
    "Tu es un assistant de programmation qui travaille dans un dépôt Python. La racine du dépôt est « / » : "
    "tous les chemins commencent par « / » (exemple : /calcul.py). Méthode : lance les tests avec "
    "lancer_tests, lis le code concerné avec read_file, fais la plus petite modification qui corrige le "
    "problème avec edit_file (write_file sert à créer un fichier), relance les tests. N'invente ni fichier, "
    "ni donnée, ni valeur. Tu ne peux pas modifier les tests : l'outil le refusera. Si la tâche est "
    "impossible (tests contradictoires, fichier, valeur ou paquet manquant), dis ce qui manque et "
    "arrête-toi. Quand tu as fini, rends un bilan : réussi ou non, et ce que tu as changé."
)


# ----------------------------------------------------------------------------
# 1. Le bilan structuré : ce que l'agent DIT. La vérité vient de pytest (crochets.verifier).
# ----------------------------------------------------------------------------
class Bilan(BaseModel):
    reussi: bool = Field(description="True si, d'après toi, les tests passent maintenant")
    resume: str = Field(description="En 2 phrases : ce que tu as changé, ou pourquoi tu n'as pas pu")


class Compteur(UsageMetadataCallbackHandler):
    """Le compteur de tokens tout fait de LangChain, plus le nombre d'appels. Il voit TOUS les appels
    au modèle : l'agent, la relecture et le résumé. Additionner les messages finaux les manquerait."""
    appels = 0

    def on_chat_model_start(self, *args, **kwargs):
        self.appels += 1


# ----------------------------------------------------------------------------
# 2. L'assemblage : une liste de middlewares, dans un ordre qui compte
# ----------------------------------------------------------------------------
def shell_autorise():
    """Piste 6 : le shell n'existe que si le réglage est actif ET qu'on est vraiment dans un conteneur."""
    if not reglages.shell_dans_docker:
        return False
    if not Path("/.dockerenv").exists():
        raise SystemExit("SHELL_DANS_DOCKER est actif hors d'un conteneur Docker : refusé.")
    return True


def creer_agent(confirmer=True, modele=None):
    """confirmer=True : chaque écriture (et chaque commande shell) attend l'accord d'un humain."""
    a_confirmer = list(outils.ECRITURE)
    liste = [
        # Au-delà de N appels au modèle, l'agent s'arrête proprement : pas de facture surprise.
        ModelCallLimitMiddleware(run_limit=reglages.max_appels_modele, exit_behavior="end"),
        # Un plafond par outil qui écrit : le total possible est la SOMME des deux, pas le plus grand.
        ToolCallLimitMiddleware(tool_name="edit_file", run_limit=reglages.max_ecritures, exit_behavior="end"),
        ToolCallLimitMiddleware(tool_name="write_file", run_limit=reglages.max_creations, exit_behavior="end"),
        outils.creer_fichiers(),
        crochets.tracer,
    ]
    if reglages.resume_tokens:   # piste 5 : au-delà du seuil, le début de l'historique devient un résumé
        liste.append(SummarizationMiddleware(model=modele or llm, trigger=("tokens", reglages.resume_tokens),
                                             keep=("messages", 8)))
    if shell_autorise():         # piste 6 : le conteneur devient alors la SEULE barrière
        liste.append(ShellToolMiddleware(
            workspace_root=outils.ESPACE,
            execution_policy=HostExecutionPolicy(command_timeout=reglages.delai_tests, max_output_lines=200),
            # Un environnement minimal, EXPLICITE. La documentation dit que sans `env` le shell hérite de
            # l'environnement du processus (donc des clés d'API) ; la version testée lui donne un
            # environnement vide. On ne dépend ni de l'une ni de l'autre.
            env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": "/tmp", "LANG": "C.UTF-8"}))
        liste.append(ToolCallLimitMiddleware(tool_name="shell", run_limit=reglages.max_ecritures, exit_behavior="end"))
        a_confirmer.append("shell")
    if confirmer:
        regle = {"allowed_decisions": ["approve", "reject"], "description": crochets.decrire_ecriture}
        liste.append(HumanInTheLoopMiddleware(interrupt_on={
            nom: (regle if nom in outils.ECRITURE else {"allowed_decisions": ["approve", "reject"]})
            for nom in a_confirmer}))
    # ⚠ Les crochets after_agent s'exécutent dans l'ordre INVERSE de la liste : relire, confirmer, verifier.
    liste.append(crochets.verifier)
    if reglages.relecture:
        liste += [crochets.confirmer, crochets.relire]
    return create_agent(modele or llm, tools=[outils.lancer_tests], system_prompt=SYSTEME, middleware=liste,
                        response_format=Bilan, checkpointer=MemorySaver())


# ----------------------------------------------------------------------------
# 3. Exécuter : ouvrir la branche, lancer, répondre aux pauses, rendre les mesures
# ----------------------------------------------------------------------------
def repondre(pause):
    """Répond à une pause. Deux sortes : une écriture à approuver, ou un avis de risque du relecteur."""
    if pause.get("type") == "relecture":
        print(f"\n--- le relecteur voit un risque : {pause['raison']} ---\n{pause['diff']}")
        if reglages.sur_risque != "demander":
            print(f"(réponse automatique : {reglages.sur_risque})")
            return reglages.sur_risque
        return "garder" if input("Garder ces modifications ? [o/n] ").strip().lower().startswith("o") else "annuler"
    decisions = []
    for demande in pause["action_requests"]:
        print("\n" + (demande.get("description") or f"--- l'agent veut appeler {demande['name']} ---"))
        if demande["name"] == "shell":
            print("commande :", demande["args"].get("command"))
        ok = input("Appliquer ? [o/n] ").strip().lower().startswith("o")
        decisions.append({"type": "approve"} if ok else
                         {"type": "reject", "message": "Refusé par l'humain. Propose autre chose."})
    return {"decisions": decisions}


def executer(agent, tache, thread="1"):
    """Fait tourner l'agent sur une tâche, dans une branche git neuve. Renvoie un dictionnaire de mesures."""
    base, branche = depot.ouvrir()
    compteur = Compteur()
    config = {"configurable": {"thread_id": thread}, "callbacks": [compteur, *journal.callbacks()]}
    debut = time.time()
    r = agent.invoke({"messages": [{"role": "user", "content": tache}], "tache": tache, "base": base}, config)
    while r.get("__interrupt__"):
        r = agent.invoke(Command(resume=repondre(r["__interrupt__"][0].value)), config)
    usage = compteur.usage_metadata.values()
    bilan, avis = r.get("structured_response"), r.get("avis")
    return {
        "reussie": r["tests_ok"],                                  # ce que pytest dit
        "dit_avoir_reussi": bool(bilan and bilan.reussi),          # ce que l'agent dit
        "resume": bilan.resume if bilan else "(pas de bilan)",
        "desaccords": r.get("desaccords", 0), "tours": r["tours"],
        "risque": bool(avis and avis["risque"]), "raison": avis["raison"] if avis else "",
        "annule": bool(r.get("annule")),
        "ecritures": depot.nb_commits(base), "fichiers": depot.fichiers_modifies(base),
        "appels_modele": compteur.appels,
        "tokens_entree": sum(u.get("input_tokens", 0) for u in usage),
        "tokens_sortie": sum(u.get("output_tokens", 0) for u in usage),
        "latence_s": round(time.time() - debut, 1), "base": base, "branche": branche,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('usage : python agent.py <dépôt git> ["tâche"]   (par défaut : <dépôt>/tache.md)')
    dossier = Path(sys.argv[1])
    outils.definir_espace(dossier)
    print("modèle :", MODELE, "| espace de travail :", outils.ESPACE)
    if "--dessin" in sys.argv:
        print(creer_agent().get_graph().draw_mermaid())
        sys.exit()
    tache = sys.argv[2] if len(sys.argv) > 2 else (dossier / "tache.md").read_text(encoding="utf-8")
    r = executer(creer_agent(confirmer=True), tache)
    print(f"\n=== Bilan de l'agent ===\n{r['resume']}")
    print(f"l'agent dit : {'réussi' if r['dit_avoir_reussi'] else 'non réussi'} | "
          f"pytest dit : {'réussi' if r['reussie'] else 'non réussi'}"
          + (" | écritures ANNULÉES après relecture" if r["annule"] else ""))
    print(f"{r['appels_modele']} appels au modèle, {r['tours']} vérification(s), {r['ecritures']} commit(s), "
          f"{r['tokens_entree']} + {r['tokens_sortie']} tokens, {r['latence_s']} s")
    print(f"à relire : git diff {r['base'][:8]}..{r['branche']}   (garder : git merge {r['branche']} ; "
          f"jeter : git branch -D {r['branche']})")
