# agent.py — l'agent LangGraph de la caisse.
#
# Un agent, ici, c'est un graphe dessiné par nous :
#
#   START -> routeur --> ecriture   (vente, dépense, crédit, remboursement : PAUSE, écriture)
#                   |--> resume     (lecture)
#                   |--> creances   (lecture)
#                   |--> derniere -> annulation   (PAUSE, puis annulation)
#                   |--> aide       (texte fixe)
#
# Le LLM remplit UNE case : le routeur. Il lit la phrase et rend un petit objet
# (intention, montant, quantité...). Tout le reste est du code :
#   - le montant est contrôlé par controle.py ; le total est calculé par Python ;
#   - rien n'est écrit dans la base sans un « oui » du commerçant (interrupt) ;
#   - les phrases de réponse sont fabriquées par caisse.py, pas rédigées par le modèle.
from typing import Literal, Optional, TypedDict

from langchain_core.prompts import ChatPromptTemplate
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

import caisse
from controle import ar, controler
from llm import llm

AIDE = ("Je tiens votre cahier de caisse. Dites-moi par exemple : « vendu 3 sacs de riz à "
        "95 000 », « payé le loyer 200 000 », « Rakoto me doit 15 000 », « Rakoto a payé "
        "10 000 », « combien en caisse aujourd'hui ? », « qui me doit de l'argent ? », "
        "« annule la dernière opération ».")


# ----------------------------------------------------------------------------
# 1. L'état : tout ce que les nœuds se passent. total=False : tout est optionnel au départ.
# ----------------------------------------------------------------------------
class Etat(TypedDict, total=False):
    question: str
    intention: str          # ce que le routeur a compris (voir Routage)
    montant: Optional[int]  # le montant ÉCRIT dans la phrase (pas le total)
    quantite: int
    unitaire: bool          # True : le montant est un prix à l'unité
    libelle: str
    tiers: Optional[str]    # le client, pour un crédit ou un remboursement
    periode: str
    cible: Optional[int]    # numéro de l'opération à annuler
    reponse: str


# ----------------------------------------------------------------------------
# 2. Le routeur : une sortie structurée, pas un agent libre.
#    Literal[...] rend une intention inventée impossible.
#    La description de chaque champ est envoyée au modèle : elle fait partie du prompt.
# ----------------------------------------------------------------------------
class Routage(BaseModel):
    intention: Literal["vente", "depense", "credit", "remboursement",
                       "resume", "creances", "annuler", "autre"] = Field(
        description=(
            "vente : le commerçant a vendu et a été payé ; "
            "depense : il a payé quelque chose (achat de stock, loyer, transport, salaire...) ; "
            "credit : un client a pris de la marchandise sans payer, il doit de l'argent ; "
            "remboursement : un client paie une dette ; "
            "resume : il demande où en est la caisse (recettes, dépenses, solde) ; "
            "creances : il demande qui lui doit de l'argent ; "
            "annuler : il veut annuler la dernière opération ; "
            "autre : tout le reste"
        )
    )
    montant: Optional[int] = Field(
        default=None,
        description="Le montant en ariary tel qu'il est écrit dans la phrase, sans espace : "
                    "« 95 000 » donne 95000. Ne fais aucun calcul.")
    quantite: int = Field(default=1, description="La quantité, si elle est écrite ; sinon 1")
    unitaire: bool = Field(
        default=False,
        description="True si le montant est un prix à l'unité (« 3 sacs à 95 000 », "
                    "« 500 la pièce ») ; False si c'est le total (« pour 120 000 », "
                    "« en tout »)")
    libelle: str = Field(default="", description="Ce qui est vendu ou payé, en 1 à 3 mots")
    tiers: Optional[str] = Field(default=None, description="Le nom du client, s'il y en a un")
    periode: Literal["aujourd'hui", "semaine", "mois"] = Field(
        default="aujourd'hui", description="La période demandée pour un résumé")


prompt_routeur = ChatPromptTemplate.from_messages([
    ("system",
     "Tu es l'assistant de caisse d'un petit commerce à Madagascar. Classe la phrase du "
     "commerçant dans une intention et extrais les informations présentes. "
     "Ne calcule rien, n'invente rien, ne réponds pas à la question."),
    ("user", "{question}"),
])

# La « chaîne » : le prompt rempli entre dans le modèle, qui renvoie un objet Routage.
routeur = prompt_routeur | llm.with_structured_output(Routage)


# ----------------------------------------------------------------------------
# 3. Les nœuds. Chacun reçoit l'état complet et renvoie SEULEMENT les clés qu'il change.
# ----------------------------------------------------------------------------
def noeud_routeur(etat: Etat):
    """Le seul nœud qui appelle le modèle."""
    r = routeur.invoke({"question": etat["question"]})
    return {"intention": r.intention, "montant": r.montant, "quantite": r.quantite,
            "unitaire": r.unitaire, "libelle": r.libelle, "tiers": r.tiers,
            "periode": r.periode}


def noeud_ecriture(etat: Etat):
    """Une opération = une écriture. Donc : contrôler, demander confirmation, puis écrire."""
    type_, libelle = etat["intention"], etat.get("libelle", "")

    # Garde-fou 1 : le montant doit être écrit dans la phrase ; le total est calculé ici.
    total, erreur = controler(etat["question"], etat.get("montant"),
                              etat.get("quantite", 1), etat.get("unitaire", False))
    if erreur:
        return {"reponse": erreur}

    # Garde-fou 2 : un crédit ou un remboursement a besoin d'un client ; on ne rembourse
    # pas plus que la dette.
    tiers = None
    if type_ in ("credit", "remboursement"):
        tiers = caisse.nom_du_tiers(etat.get("tiers"))
        if tiers is None:
            return {"reponse": "Je n'ai pas compris le nom du client. "
                               "Écrivez par exemple : « Rakoto me doit 15 000 »."}
    if type_ == "remboursement":
        dette = caisse.dettes().get(tiers, 0)
        if total > dette:
            return {"reponse": f"{tiers} vous doit {ar(dette)} : je ne peux pas enregistrer "
                               f"un remboursement de {ar(total)}."}

    # La phrase montrée au commerçant : il voit le calcul avant de dire oui.
    detail = ar(total)
    if etat.get("unitaire") and etat.get("quantite", 1) > 1:
        detail = f"{etat['quantite']} × {ar(etat['montant'])} = {ar(total)}"
    quoi = ", ".join(m for m in [caisse.NOMS[type_], libelle, tiers] if m)

    # interrupt : le graphe s'arrête ici et attend la réponse du commerçant.
    # À la reprise, le nœud repart du DÉBUT : rien d'irréversible ne précède cette ligne.
    ok = interrupt(f"Enregistrer : {quoi}, {detail} ? (oui / non)")
    if not ok:
        return {"reponse": "Rien n'a été enregistré."}
    return {"reponse": caisse.enregistrer(type_, libelle, total, tiers)}


def noeud_resume(etat: Etat):
    return {"reponse": caisse.resume(etat.get("periode", "aujourd'hui"))}


def noeud_creances(etat: Etat):
    return {"reponse": caisse.creances()}


def noeud_derniere(etat: Etat):
    """Cherche l'opération à annuler et range son NUMÉRO dans l'état (piège de l'étape 5)."""
    op = caisse.derniere()
    return {"cible": op["id"] if op else None}


def noeud_annulation(etat: Etat):
    """Annuler est aussi une écriture : même rituel, sur le numéro rangé dans l'état."""
    if etat.get("cible") is None:
        return {"reponse": "Aucune opération à annuler."}
    op = caisse.operation(etat["cible"])
    ok = interrupt(f"Annuler l'opération n° {op['id']} ({caisse.decrire(op)}) ? (oui / non)")
    if not ok:
        return {"reponse": "Rien n'a été annulé."}
    return {"reponse": caisse.annuler(op["id"])}


def noeud_aide(etat: Etat):
    """Hors sujet ou incompris : un texte fixe. Aucun modèle ne le rédige."""
    return {"reponse": AIDE}


# ----------------------------------------------------------------------------
# 4. Le graphe. Le routeur rend une intention ; ce dictionnaire dit quel nœud la traite.
# ----------------------------------------------------------------------------
SUITE = {"vente": "ecriture", "depense": "ecriture", "credit": "ecriture",
         "remboursement": "ecriture", "resume": "resume", "creances": "creances",
         "annuler": "derniere", "autre": "aide"}


def construire_graphe():
    g = StateGraph(Etat)
    noeuds = [("routeur", noeud_routeur), ("ecriture", noeud_ecriture),
              ("resume", noeud_resume), ("creances", noeud_creances),
              ("derniere", noeud_derniere), ("annulation", noeud_annulation),
              ("aide", noeud_aide)]
    for nom, fonction in noeuds:
        g.add_node(nom, fonction)

    g.add_edge(START, "routeur")
    # Arête conditionnelle : la fonction lit l'état et rend le nom du nœud suivant.
    g.add_conditional_edges("routeur", lambda e: SUITE[e["intention"]],
                            sorted(set(SUITE.values())))
    g.add_edge("derniere", "annulation")
    for nom in ["ecriture", "resume", "creances", "annulation", "aide"]:
        g.add_edge(nom, END)

    # Le checkpointer garde l'état d'un fil pendant que le commerçant répond oui ou non.
    # En mémoire : perdu au redémarrage (une confirmation en attente est alors à refaire).
    return g.compile(checkpointer=MemorySaver())


graphe = construire_graphe()


# ----------------------------------------------------------------------------
# 5. Les fonctions d'entrée : c'est tout ce qu'une interface a besoin de connaître.
# ----------------------------------------------------------------------------
def configuration(fil):
    """Le thread_id : un par conversation. C'est lui qui permet de reprendre après interrupt."""
    return {"configurable": {"thread_id": fil}}


def en_attente(fil="demo"):
    """True si ce fil attend un « oui / non »."""
    return bool(graphe.get_state(configuration(fil)).next)


def repondre(question, fil="demo"):
    """Renvoie (réponse, attente). attente=True : la réponse est une question oui / non."""
    etat = graphe.invoke({"question": question}, configuration(fil))
    if "__interrupt__" in etat:
        return etat["__interrupt__"][0].value, True
    return etat["reponse"], False


def confirmer(oui, fil="demo"):
    """Reprend un graphe arrêté : `oui` devient la valeur rendue par interrupt()."""
    if not en_attente(fil):
        raise LookupError("rien à confirmer pour ce fil")
    etat = graphe.invoke(Command(resume=bool(oui)), configuration(fil))
    return etat["reponse"], False


OUI = {"oui", "o", "ok", "yes", "eny"}      # « eny » : oui en malgache


def dialoguer(message, fil="demo"):
    """Le point d'entrée unique : si une question oui / non attend, le message y répond."""
    if en_attente(fil):
        mots = message.lower().replace(",", " ").replace(".", " ").split()
        return confirmer(bool(mots) and mots[0] in OUI, fil)
    return repondre(message, fil)


if __name__ == "__main__":
    # Le dessin du graphe, à coller dans le README. Aucun modèle appelé.
    print(graphe.get_graph().draw_mermaid())
