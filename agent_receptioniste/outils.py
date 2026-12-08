# outils.py — ÉTAPE 5
# Rôle : les 5 actions que l'agent a le droit de faire.
# Importe : parametres.py (2), base_de_donnees.py (3), faq.py (4).
#
# @tool transforme une fonction Python en outil pour l'IA. La docstring (le texte
# entre """ """) est lue par l'IA : c'est elle qui lui explique quand utiliser l'outil.
#
# interrupt(...) (LangGraph) MET L'AGENT EN PAUSE et envoie une question au client.
# L'agent reprend quand le client répond. On s'en sert pour faire confirmer
# une réservation ou une annulation AVANT d'écrire dans la base.

import datetime

from langchain.tools import tool
from langgraph.types import interrupt

import base_de_donnees as bdd
import faq
from parametres import date_en_clair, lire_entreprise


def client_dit_oui(reponse):
    """Vrai seulement pour un « oui » net : « oui mais pas à 10h » n'est PAS un oui."""
    texte = reponse.lower().replace("’", "'")
    for signe in ",.!?":
        texte = texte.replace(signe, " ")
    mots = texte.split()
    oui = {"oui", "ok", "d'accord", "daccord", "parfait", "confirme", "eny"}
    non = {"non", "pas", "attendez", "tsia"}
    return any(m in oui for m in mots) and not any(m in non for m in mots)


def lire_date(texte):
    """« 2026-12-03 » -> date(2026, 12, 3), ou None si le format est faux."""
    try:
        return datetime.date.fromisoformat(texte.strip())
    except ValueError:
        return None


@tool
def chercher_faq(question: str) -> str:
    """Cherche la réponse à une question générale (prix, paiement, parking...)."""
    trouves = faq.chercher(question)
    if not trouves:
        return "La FAQ ne contient pas cette information."
    return "\n".join(f"Q : {q}\nR : {r}" for q, r, _ in trouves)


@tool
def voir_creneaux(date: str) -> str:
    """Donne les heures libres d'un jour. date au format AAAA-MM-JJ (ex. 2026-12-03)."""
    jour = lire_date(date)
    if jour is None:
        return "Date illisible : utilise le format AAAA-MM-JJ."
    libres = bdd.creneaux_libres(jour)
    return f"{date_en_clair(jour)} : " + (", ".join(libres) or "aucun créneau libre") + "."


@tool
def reserver_rdv(date: str, heure: str, nom: str, telephone: str, motif: str = "") -> str:
    """Réserve un rendez-vous. date au format AAAA-MM-JJ, heure au format HH:MM.
    Le client recevra automatiquement un récapitulatif à confirmer."""
    jour = lire_date(date)
    if jour is None:
        return "Date illisible : utilise le format AAAA-MM-JJ."
    probleme = bdd.probleme_de_reservation(jour, heure, nom, telephone)
    if probleme:
        return f"Pas réservé : {probleme}"

    # PAUSE : le récapitulatif est écrit par le CODE, pas par l'IA.
    reponse = interrupt(
        f"Je récapitule : rendez-vous le {date_en_clair(jour)} à {heure}, au nom de "
        f"{nom}, téléphone {bdd.nettoyer_telephone(telephone)}. Confirmez-vous ? (oui / non)")

    if not client_dit_oui(reponse):
        return ("Le client n'a pas confirmé : rien n'a été réservé. "
                "Demande-lui ce qu'il souhaite.")
    code = bdd.reserver(jour, heure, nom, telephone, motif)
    if code is None:
        return "Ce créneau vient d'être pris par quelqu'un d'autre. Propose un autre créneau."
    return (f"Réservé le {date_en_clair(jour)} à {heure}. Code du rendez-vous : {code}. "
            "Donne ce code au client : il servira pour annuler.")


@tool
def annuler_rdv(code: str, telephone: str) -> str:
    """Annule un rendez-vous. Il faut son code (RDV-XXXX) ET le téléphone utilisé
    pour réserver. Le client recevra un récapitulatif à confirmer."""
    rdv = bdd.trouver_rdv(code, telephone)
    if rdv is None:  # même message dans les deux cas : on ne révèle rien
        return "Aucun rendez-vous ne correspond à ce code et à ce téléphone."
    jour = date_en_clair(datetime.date.fromisoformat(rdv["date"]))

    reponse = interrupt(f"Je récapitule : annulation du rendez-vous {rdv['code']} du "
                        f"{jour} à {rdv['heure']}. Confirmez-vous ? (oui / non)")

    if not client_dit_oui(reponse):
        return "Le client n'a pas confirmé : le rendez-vous est maintenu."
    bdd.annuler(rdv["code"])
    return f"Rendez-vous {rdv['code']} du {jour} à {rdv['heure']} annulé."


@tool
def transmettre_a_un_humain(demande: str, telephone: str = "") -> str:
    """Crée un ticket pour un humain : client mécontent, demande de parler à quelqu'un,
    ou question que les autres outils ne permettent pas de traiter."""
    numero = bdd.creer_ticket(demande, telephone)
    humain = lire_entreprise()["entreprise"]["nom"]
    return f"Ticket T-{numero} créé. L'équipe de {humain} recontactera le client."


OUTILS = [chercher_faq, voir_creneaux, reserver_rdv, annuler_rdv, transmettre_a_un_humain]
