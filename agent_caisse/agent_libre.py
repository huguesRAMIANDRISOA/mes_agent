# agent_libre.py — l'AUTRE forme d'agent : la boucle d'outils. POUR COMPARER.
#
# Ici, c'est le modèle qui décide : on lui donne des outils, il choisit lequel appeler,
# lit le résultat, et recommence jusqu'à pouvoir répondre. Le graphe n'a que deux nœuds :
#
#   START -> modele --(il demande un outil)--> outils -> modele -> ... -> END
#
# On ne lui donne que des outils de LECTURE. Les écritures restent dans agent.py, derrière
# le contrôle et la confirmation : dans une boucle, rien n'empêche le modèle d'appeler
# deux fois « enregistrer », ni de rédiger un chiffre absent du résultat de l'outil.
from typing import Literal

from langchain_core.messages import SystemMessage
from langchain_core.tools import tool
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

import caisse
from llm import llm


# @tool : le nom, les arguments et la docstring sont envoyés au modèle. C'est sa « notice ».
@tool
def resume_caisse(periode: Literal["aujourd'hui", "semaine", "mois"] = "aujourd'hui") -> str:
    """Entrées, sorties et solde de la caisse sur une période."""
    return caisse.resume(periode)


@tool
def qui_me_doit() -> str:
    """La liste des clients qui doivent de l'argent, et combien."""
    return caisse.creances()


OUTILS = [resume_caisse, qui_me_doit]
CONSIGNE = SystemMessage(
    "Tu es l'assistant de caisse d'un petit commerce. Pour tout chiffre, appelle un outil et "
    "recopie son résultat sans le modifier. Ne calcule jamais toi-même.")

modele = llm.bind_tools(OUTILS)             # le modèle connaît maintenant les outils


def noeud_modele(etat: MessagesState):
    """Le modèle lit toute la conversation et rend : un appel d'outil, OU une réponse."""
    return {"messages": [modele.invoke([CONSIGNE] + etat["messages"])]}


g = StateGraph(MessagesState)               # état tout fait : une liste de messages
g.add_node("modele", noeud_modele)
g.add_node("tools", ToolNode(OUTILS))       # exécute les outils demandés par le modèle
g.add_edge(START, "modele")
g.add_conditional_edges("modele", tools_condition)     # un outil demandé ? -> tools, sinon END
g.add_edge("tools", "modele")
graphe_libre = g.compile()

if __name__ == "__main__":
    etat = graphe_libre.invoke({"messages": [("user", "Fais-moi le point du jour.")]})
    for message in etat["messages"]:
        print(f"{message.type:8}{message.content or message.tool_calls}")
