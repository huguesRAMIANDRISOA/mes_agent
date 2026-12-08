# premiere_pause.py — s'arrêter pour demander « oui / non », puis reprendre. SANS modèle.
#
# Trois pièces, toujours les mêmes :
#   interrupt(question)   dans un nœud : le graphe s'arrête ICI et rend la question ;
#   un checkpointer       garde l'état du graphe pendant que l'humain réfléchit ;
#   Command(resume=...)   relance le graphe : la valeur devient le résultat de interrupt().
# Le thread_id dit QUEL graphe arrêté on reprend : un par conversation.
from typing import TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class Etat(TypedDict, total=False):
    montant: int
    reponse: str


def demander(etat: Etat):
    print("   (le nœud « demander » démarre)")
    ok = interrupt(f"Enregistrer {etat['montant']} Ar ? (oui / non)")
    return {"reponse": "enregistré" if ok else "abandonné"}


g = StateGraph(Etat)
g.add_node("demander", demander)
g.add_edge(START, "demander")
g.add_edge("demander", END)
graphe = g.compile(checkpointer=MemorySaver())

if __name__ == "__main__":
    fil = {"configurable": {"thread_id": "essai"}}

    print("1. premier appel")
    etat = graphe.invoke({"montant": 5000}, fil)
    print("   le graphe rend :", etat["__interrupt__"][0].value)
    print("   nœud en attente :", graphe.get_state(fil).next)

    print("2. reprise avec « oui »")
    etat = graphe.invoke(Command(resume=True), fil)
    print("   le graphe rend :", etat["reponse"])
    print("   nœud en attente :", graphe.get_state(fil).next)
