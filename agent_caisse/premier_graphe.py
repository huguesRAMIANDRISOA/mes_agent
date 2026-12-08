# premier_graphe.py — LangGraph en une trentaine de lignes, SANS modèle. Pour apprendre.
#
# Trois mots à retenir :
#   l'état   un dictionnaire que les nœuds se passent ;
#   un nœud  une fonction Python : elle reçoit l'état, elle rend les clés qu'elle change ;
#   une arête  « après ce nœud, va à celui-là ». Conditionnelle : une fonction choisit.
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from controle import ar, nombres_du_texte


class Etat(TypedDict, total=False):
    texte: str
    nombres: list[int]
    reponse: str


def lire(etat: Etat):
    return {"nombres": sorted(nombres_du_texte(etat["texte"]))}


def avec_montant(etat: Etat):
    return {"reponse": "Plus grand nombre lu : " + ar(max(etat["nombres"]))}


def sans_montant(etat: Etat):
    return {"reponse": "Je ne vois aucun nombre dans cette phrase."}


g = StateGraph(Etat)
g.add_node("lire", lire)
g.add_node("avec_montant", avec_montant)
g.add_node("sans_montant", sans_montant)
g.add_edge(START, "lire")
g.add_conditional_edges("lire", lambda e: "avec_montant" if e["nombres"] else "sans_montant",
                        ["avec_montant", "sans_montant"])
g.add_edge("avec_montant", END)
g.add_edge("sans_montant", END)
graphe = g.compile()

if __name__ == "__main__":
    print(graphe.invoke({"texte": "vendu 3 sacs de riz à 95 000 Ar"}))
    print(graphe.invoke({"texte": "bonjour"}))
