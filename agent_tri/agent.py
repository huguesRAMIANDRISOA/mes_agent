# agent.py — la cascade, en graphe LangGraph (amélioration n° 3 du projet 5).
#
#   START -> petit --(confiant)--------------------------------> ticket -> END
#                  \-(hésite)-> llm --(d'accord avec petit)----> ticket -> END
#                                    \-(désaccord, ou « autre »)-> humain (interrupt) -> ticket -> END
#
# Ce que ça achète : le petit modèle (gratuit) traite la majorité des messages ; le LLM (payant)
# n'est appelé que quand il hésite ; et un humain tranche quand les deux ne sont pas d'accord.
# Ce que le modèle décide : une catégorie, quand on la lui demande. Ce que le code décide :
# qui on appelle, quand on s'arrête, et où va le ticket.

from typing import Optional, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from config import reglages
from llm_classifieur import classer_llm
from outils import creer_ticket
from petit_modele import classer_petit_modele


# ----------------------------------------------------------------------------
# 1. L'état
# ----------------------------------------------------------------------------
class Etat(TypedDict, total=False):
    texte: str
    categorie_petit: str
    confiance: float
    categorie_llm: Optional[str]
    categorie: str            # la décision finale
    methode: str              # "petit modèle" | "cascade" | "humain"
    a_verifier: bool          # True = un humain a dû (ou doit) trancher
    reponse: str


# ----------------------------------------------------------------------------
# 2. Les nœuds
# ----------------------------------------------------------------------------
def noeud_petit(etat: Etat):
    """Toujours en premier : gratuit, 2 ms."""
    categorie, confiance = classer_petit_modele(etat["texte"])
    return {"categorie_petit": categorie, "confiance": confiance,
            "categorie": categorie, "methode": "petit modèle", "a_verifier": False}


def noeud_llm(etat: Etat):
    """Appelé seulement si le petit modèle hésite. Le LLM peut dire « autre »."""
    categorie, _, _ = classer_llm(etat["texte"])
    if categorie == etat["categorie_petit"]:
        # Les deux sont d'accord : on retient la catégorie, et on note que le LLM a servi.
        return {"categorie_llm": categorie, "categorie": categorie, "methode": "cascade"}
    return {"categorie_llm": categorie, "a_verifier": True}


def noeud_humain(etat: Etat):
    """Désaccord : le graphe s'arrête et attend qu'une personne choisisse la catégorie."""
    choix = interrupt(
        f"Le petit modèle dit « {etat['categorie_petit']} » ({etat['confiance']:.0%}), "
        f"le LLM dit « {etat['categorie_llm']} ». Quelle catégorie ? "
        "(reclamation / question / devis / autre)"
    )
    return {"categorie": choix, "methode": "humain", "a_verifier": True}


def noeud_ticket(etat: Etat):
    """La seule écriture du graphe : toujours en dernier, jamais avant une décision."""
    reponse = creer_ticket(etat["texte"], etat["categorie"], etat["methode"])
    return {"reponse": reponse}


# ----------------------------------------------------------------------------
# 3. Le graphe
# ----------------------------------------------------------------------------
def apres_petit(etat: Etat):
    return "ticket" if etat["confiance"] >= reglages.seuil_confiance else "llm"


def apres_llm(etat: Etat):
    return "humain" if etat["a_verifier"] else "ticket"


def construire_graphe():
    g = StateGraph(Etat)
    for nom, fonction in [("petit", noeud_petit), ("llm", noeud_llm),
                          ("humain", noeud_humain), ("ticket", noeud_ticket)]:
        g.add_node(nom, fonction)

    g.add_edge(START, "petit")
    g.add_conditional_edges("petit", apres_petit, ["ticket", "llm"])
    g.add_conditional_edges("llm", apres_llm, ["humain", "ticket"])
    g.add_edge("humain", "ticket")
    g.add_edge("ticket", END)

    # Le checkpointer sert uniquement à reprendre après interrupt ; en mémoire, c'est voulu.
    return g.compile(checkpointer=MemorySaver())


graphe = construire_graphe()


# ----------------------------------------------------------------------------
# 4. Les deux fonctions d'entrée
# ----------------------------------------------------------------------------
def trier_agent(texte, thread_id="demo"):
    """Renvoie (catégorie, méthode, a_verifier, réponse).

    méthode = "humain ?" : le graphe attend qu'une personne tranche ; la réponse est la
    question posée, et il faut appeler confirmer() avec le même thread_id.
    """
    config = {"configurable": {"thread_id": thread_id}}
    etat = graphe.invoke({"texte": texte}, config)

    if "__interrupt__" in etat:
        return None, "humain ?", True, etat["__interrupt__"][0].value
    return etat["categorie"], etat["methode"], etat["a_verifier"], etat["reponse"]


def confirmer(categorie, thread_id="demo"):
    """Reprend un graphe arrêté sur interrupt avec la catégorie choisie par l'humain."""
    config = {"configurable": {"thread_id": thread_id}}
    etat = graphe.invoke(Command(resume=categorie), config)
    return etat["categorie"], etat["methode"], etat["a_verifier"], etat["reponse"]


if __name__ == "__main__":
    import sys

    print(graphe.get_graph().draw_mermaid())

    # Ces deux messages sont classés avec confiance >= seuil : le LLM n'est pas appelé.
    for texte in ["Je souhaite un devis pour 3 onduleurs pour notre bureau de Toamasina.",
                  "Mon climatiseur livré il y a une semaine ne fonctionne plus, c'est inadmissible."]:
        print("M :", texte)
        print("R :", trier_agent(texte), "\n")

    if "--sans-llm" in sys.argv:
        sys.exit()

    # Celui-ci hésite (confiance 0.41) : le LLM est appelé.
    print("M : Livrez-vous à Mahajanga ?")
    print("R :", trier_agent("Livrez-vous à Mahajanga ?", thread_id="t1"))
    print("M : Merci beaucoup pour votre aide, bonne journée !   (le petit modèle ne connaît pas « autre »)")
    r = trier_agent("Merci beaucoup pour votre aide, bonne journée !", thread_id="t2")
    print("R :", r)
    if r[1] == "humain ?":
        print("-> l'humain choisit : autre")
        print("R :", confirmer("autre", thread_id="t2"))
