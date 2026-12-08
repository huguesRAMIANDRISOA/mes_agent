# agent.py — l'agent LangGraph.
#
# Un agent, ici, c'est un graphe dessiné par nous :
#
#   START -> filtre ---(médical)---> refus -> END
#                  \--(sinon)-----> routeur -> faq | stock | garde | commande | rdv -> END
#
# Le LLM remplit deux cases : le juge (dans le filtre) et le routeur. Tout le reste est du code.
# Règle : tout nouveau nœud se branche APRÈS le filtre, jamais avant.
#
# Ce que LangGraph fait pour nous, et qu'on n'écrit donc pas :
#   StateGraph + arêtes   l'ordre des étapes (le filtre ne peut pas être sauté)
#   interrupt + Command   s'arrêter pour demander « oui / non », puis reprendre
#   MemorySaver           garder l'état 30 secondes entre la question et le « oui »
#   draw_mermaid          le dessin du README
#   callbacks             la trace Langfuse de chaque nœud, sans une ligne ici

from typing import Literal, Optional, TypedDict

from langchain_core.prompts import ChatPromptTemplate
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

from config import reglages
from journal import callbacks
from llm import llm
from outils import (creneaux_libres, enregistrer_commande, jour_normalise, pharmacie_de_garde,
                    reserver_rdv, trouver_produit, verifier_stock)
from rag import repondre_sans_filtre
from securite import MESSAGE_REFUS, est_demande_medicale


# ----------------------------------------------------------------------------
# 1. L'état : tout ce que les nœuds se passent. total=False : tout est optionnel au départ.
# ----------------------------------------------------------------------------
class Etat(TypedDict, total=False):
    question: str
    historique: list[str]    # textes des 2 derniers échanges ; jamais stockés côté serveur
    barriere: str            # "mots-clés" | "llm" | "aucune"
    destination: str         # "faq" | "stock" | "garde" | "commande" | "rdv"
    produit: Optional[str]
    quantite: int
    jour: str
    reponse: str
    ids: list[int]           # positions des passages du guide utilisés (faq seulement)
    latence: float           # temps de rédaction de la réponse (faq seulement)


# ----------------------------------------------------------------------------
# 2. Le routeur : une sortie structurée, pas un agent libre.
#    Literal[...] rend une destination inventée impossible.
# ----------------------------------------------------------------------------
class Routage(BaseModel):
    destination: Literal["faq", "stock", "garde", "commande", "rdv"] = Field(
        description=(
            "faq : question sur le guide (horaires, livraison, paiement, délais...) ; "
            "stock : disponibilité ou prix d'un produit ; "
            "garde : pharmacie de garde ; "
            "commande : le client veut commander un produit maintenant ; "
            "rdv : le client veut un rendez-vous de vaccination"
        )
    )
    produit: Optional[str] = Field(default=None, description="Nom du produit, s'il y en a un")
    quantite: int = Field(default=1, description="Quantité demandée")
    jour: str = Field(default="aujourd'hui", description="Jour demandé (garde ou rendez-vous)")


prompt_routeur = ChatPromptTemplate.from_messages([
    ("system",
     "Tu es l'accueil d'une pharmacie. Classe la demande du client (en français ou en "
     "malgache) dans une destination et extrais le produit, la quantité et le jour s'ils "
     "sont présents. Écris le jour en français. Ne réponds pas à la question."),
    ("user", "{question}"),
])
routeur = prompt_routeur | llm.with_structured_output(Routage)


# ----------------------------------------------------------------------------
# 3. Les nœuds. Chacun reçoit l'état complet et renvoie SEULEMENT les clés qu'il change.
# ----------------------------------------------------------------------------
def noeud_filtre(etat: Etat):
    """Premier nœud : le filtre médical de securite.py. Aucune logique à lui."""
    medical, barriere = est_demande_medicale(etat["question"], etat.get("historique", []))
    return {"barriere": barriere}


def noeud_refus(etat: Etat):
    """Le refus est un texte fixe : aucun modèle ne le rédige."""
    return {"reponse": MESSAGE_REFUS, "ids": [], "latence": 0.0}


def noeud_routeur(etat: Etat):
    """Le LLM classe la demande et extrait les arguments des outils."""
    r = routeur.invoke({"question": etat["question"]})
    return {"destination": r.destination, "produit": r.produit,
            "quantite": r.quantite, "jour": r.jour}


def noeud_faq(etat: Etat):
    """Question sur le guide : le RAG (ou, suite n° 5, un agent ReAct si FAQ_REACT=true)."""
    if reglages.faq_react:
        from faq_react import repondre_react
        texte, ids, latence = repondre_react(etat["question"])
    else:
        texte, ids, latence = repondre_sans_filtre(etat["question"])
    return {"reponse": texte, "ids": ids, "latence": latence}


def noeud_stock(etat: Etat):
    return {"reponse": verifier_stock(etat.get("produit")), "ids": [], "latence": 0.0}


def noeud_garde(etat: Etat):
    return {"reponse": pharmacie_de_garde(etat.get("jour")), "ids": [], "latence": 0.0}


def noeud_commande(etat: Etat):
    """Une commande = une écriture. Donc : vérifier, demander confirmation, puis écrire."""
    # Garde-fou par code : le produit extrait par le LLM doit exister dans le catalogue.
    nom = trouver_produit(etat.get("produit"))
    if nom is None:
        return {"reponse": "Je n'ai pas trouvé ce produit dans le catalogue. "
                           "Quel produit souhaitez-vous commander, et en quelle quantité ?",
                "ids": [], "latence": 0.0}

    # interrupt : le graphe s'arrête ici et attend la réponse du client (human-in-the-loop).
    # À la reprise, le nœud repart du DÉBUT : rien d'irréversible ne précède cette ligne.
    ok = interrupt(f"Confirmez-vous la commande de {etat['quantite']} × {nom} ? (oui / non)")

    if not ok:
        return {"reponse": "Commande annulée.", "ids": [], "latence": 0.0}
    return {"reponse": enregistrer_commande(nom, etat["quantite"]), "ids": [], "latence": 0.0}


def noeud_rdv(etat: Etat):
    """Suite n° 4 : un rendez-vous de vaccination. Même rituel que la commande."""
    jour = jour_normalise(etat.get("jour"))
    libres = creneaux_libres(jour)
    if not libres:
        return {"reponse": f"Pas de créneau de vaccination libre {jour}. "
                           "La vaccination a lieu le mardi, le jeudi et le samedi.",
                "ids": [], "latence": 0.0}

    heure = libres[0]
    ok = interrupt(f"Confirmez-vous un rendez-vous de vaccination {jour} à {heure} ? (oui / non)")

    if not ok:
        return {"reponse": "Rendez-vous annulé.", "ids": [], "latence": 0.0}
    return {"reponse": reserver_rdv(jour, heure), "ids": [], "latence": 0.0}


# ----------------------------------------------------------------------------
# 4. Le graphe : les arêtes forcent l'ordre. La seule arête depuis START va vers « filtre ».
# ----------------------------------------------------------------------------
DESTINATIONS = ["faq", "stock", "garde", "commande", "rdv"]


def construire_graphe():
    g = StateGraph(Etat)

    noeuds = [
        ("filtre", noeud_filtre), ("refus", noeud_refus), ("routeur", noeud_routeur),
        ("faq", noeud_faq), ("stock", noeud_stock), ("garde", noeud_garde),
        ("commande", noeud_commande), ("rdv", noeud_rdv),
    ]
    for nom, fonction in noeuds:
        g.add_node(nom, fonction)

    g.add_edge(START, "filtre")

    # Arête conditionnelle : la fonction lit l'état et rend le nom du nœud suivant.
    g.add_conditional_edges(
        "filtre",
        lambda e: "refus" if e["barriere"] != "aucune" else "routeur",
        ["refus", "routeur"],
    )
    g.add_conditional_edges("routeur", lambda e: e["destination"], DESTINATIONS)

    for nom in ["refus"] + DESTINATIONS:
        g.add_edge(nom, END)

    # Le checkpointer sert uniquement à reprendre après un interrupt.
    # En mémoire : perdu au redémarrage, c'est voulu.
    return g.compile(checkpointer=MemorySaver())


graphe = construire_graphe()


# ----------------------------------------------------------------------------
# Les fonctions d'entrée, avec le même contrat que repondre() dans rag.py
# ----------------------------------------------------------------------------
def configuration(thread_id):
    """Le thread_id (pour reprendre après interrupt) et les callbacks (Langfuse, si configuré)."""
    return {"configurable": {"thread_id": thread_id}, "callbacks": callbacks()}


def repondre_agent(question, historique=(), thread_id="demo"):
    """Renvoie (réponse, ids, latence, barrière).

    barrière = "confirmation" : le graphe s'est arrêté et la réponse est la question
    posée au client ; il faut appeler confirmer() avec le même thread_id.
    """
    etat = graphe.invoke({"question": question, "historique": list(historique)},
                         configuration(thread_id))
    if "__interrupt__" in etat:
        return etat["__interrupt__"][0].value, [], 0.0, "confirmation"
    return etat["reponse"], etat.get("ids", []), etat.get("latence", 0.0), etat["barriere"]


def en_attente(thread_id):
    """True si ce fil attend un « oui / non » (une commande ou un rendez-vous)."""
    return bool(graphe.get_state(configuration(thread_id)).next)


def confirmer(oui: bool, thread_id="demo"):
    """Reprend un graphe arrêté sur interrupt : `oui` devient la valeur rendue par interrupt()."""
    if not en_attente(thread_id):
        raise LookupError("rien à confirmer pour ce thread_id")
    etat = graphe.invoke(Command(resume=oui), configuration(thread_id))
    return etat["reponse"], [], 0.0, etat["barriere"]


if __name__ == "__main__":
    import sys

    # Le dessin du graphe (à coller dans le README) et un refus par la barrière 1 :
    # aucun modèle appelé.
    print(graphe.get_graph().draw_mermaid())
    print("Q : J'ai mal à la tête, je prends quoi ?   (barrière 1 : aucun modèle appelé)")
    print("R :", repondre_agent("J'ai mal à la tête, je prends quoi ?"), "\n")
    if "--sans-llm" in sys.argv:
        sys.exit()

    # La suite passe par le routeur et les outils : il faut un modèle.
    for q in ["Livrez-vous à domicile ?",
              "Avez-vous du paracétamol ?",
              "Quelle est la pharmacie de garde dimanche ?"]:
        print("Q :", q)
        print("R :", repondre_agent(q), "\n")

    print("Q : Je voudrais commander 2 thermomètres")
    print("R :", repondre_agent("Je voudrais commander 2 thermomètres", thread_id="t1"))
    print("-> confirmation : oui")
    print("R :", confirmer(True, thread_id="t1"), "\n")

    print("Q : Je voudrais un rendez-vous de vaccination jeudi")
    print("R :", repondre_agent("Je voudrais un rendez-vous de vaccination jeudi", thread_id="t2"))
    print("-> confirmation : non")
    print("R :", confirmer(False, thread_id="t2"), "\n")

    print("Q : et pour un enfant ?   (après « vendez-vous du paracétamol ? »)")
    print("R :", repondre_agent("et pour un enfant ?",
                                ["Vendez-vous du paracétamol ?",
                                 "Paracétamol 500 mg est en stock : 2500 Ariary."]))
