# outils.py — les « services » de la pharmacie : stock, garde, commande, rendez-vous.
#
# Des fonctions Python ordinaires, déterministes, sur des données fictives.
# Elles ne voient jamais le LLM : elles reçoivent un produit, un jour, une quantité
# déjà extraits par le routeur, et rendent une phrase. Aucune ne donne de conseil.
#
# Ce fichier est la SEULE source des services. Deux façons de les appeler :
#   - l'agent (agent.py) les importe directement : c'est le chemin de production ;
#   - le serveur MCP (serveur_mcp.py) les expose à d'autres programmes : pour apprendre.

import csv
import datetime
import json
import secrets
from pathlib import Path

DOSSIER = Path(__file__).parent

# Données fictives, à remplacer par l'export du logiciel de la pharmacie.
STOCK = json.loads((DOSSIER / "stock.json").read_text(encoding="utf-8"))
GARDES = json.loads((DOSSIER / "gardes.json").read_text(encoding="utf-8"))
CRENEAUX = json.loads((DOSSIER / "creneaux.json").read_text(encoding="utf-8"))

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def jour_normalise(jour):
    """« Jeudi », « aujourd'hui », « ce soir » ou None -> un nom de jour en minuscules."""
    j = (jour or "aujourd'hui").lower().strip()
    if j in ("aujourd'hui", "ce soir"):
        j = JOURS[datetime.date.today().weekday()]
    return j


def numero_et_date():
    """Un numéro à donner au comptoir (ex. "4196D8") et l'heure : aucune donnée personnelle."""
    return secrets.token_hex(3).upper(), datetime.datetime.now().isoformat(timespec="seconds")


# ---- Stock ---------------------------------------------------------------------------------
def trouver_produit(produit):
    """Le nom exact du catalogue pour ce que le client (ou le routeur) a écrit, ou None.

    « thermomètres » -> « Thermomètre digital ». Un produit vide ou inconnu -> None :
    c'est le garde-fou de la commande, écrit une seule fois.
    """
    p = (produit or "").lower().strip().rstrip("s")
    if not p:
        return None
    for nom in STOCK:
        if p in nom.lower() or nom.lower() in p:
            return nom
    return None


def verifier_stock(produit: str) -> str:
    """Dit si un produit est en stock, et son prix. Un prix et une quantité : pas un conseil."""
    nom = trouver_produit(produit)
    if nom is None:
        return f"« {produit} » n'est pas dans le catalogue : demandez au comptoir."
    fiche = STOCK[nom]
    if fiche["quantite"] == 0:
        return f"{nom} est en rupture ; il peut être commandé (délai 48 h)."
    mention = " (sur ordonnance)" if fiche["ordonnance"] else ""
    return f"{nom} est en stock : {fiche['prix']} Ariary{mention}."


# ---- Garde ---------------------------------------------------------------------------------
def pharmacie_de_garde(jour: str = "aujourd'hui") -> str:
    """Pharmacie de garde pour un jour donné (calendrier fictif : à remplacer par l'officiel)."""
    j = jour_normalise(jour)
    garde = GARDES.get(j)
    if garde is None:
        return f"Pas de calendrier pour « {jour} »."
    return f"{j.capitalize()} : pharmacie de garde {garde}."


# ---- Commande ------------------------------------------------------------------------------
def enregistrer_commande(produit: str, quantite: int) -> str:
    """Enregistre une commande SANS donnée personnelle.

    Appelée uniquement APRÈS la confirmation du client (interrupt dans agent.py,
    elicitation dans serveur_mcp.py).
    """
    numero, maintenant = numero_et_date()
    with open(DOSSIER / "commandes.csv", "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([maintenant, numero, produit, quantite])
    return (f"Commande n° {numero} enregistrée : {quantite} × {produit}. "
            f"Prête sous 48 h, à retirer au comptoir avec ce numéro.")


# ---- Rendez-vous de vaccination (suite n° 4) -----------------------------------------------
def creneaux_libres(jour: str) -> list[str]:
    """Les heures de vaccination d'un jour. Calendrier fictif et fixe : un créneau réservé
    n'est pas retiré (comme le stock, qui ne baisse pas après une commande). Voir le piège
    de l'étape 5 avant de brancher le vrai agenda."""
    return CRENEAUX.get(jour_normalise(jour), [])


def reserver_rdv(jour: str, heure: str) -> str:
    """Réserve un créneau de vaccination. Même règle : un numéro, pas de nom, après accord."""
    j = jour_normalise(jour)
    numero, maintenant = numero_et_date()
    with open(DOSSIER / "rdv.csv", "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([maintenant, numero, j, heure])
    return (f"Rendez-vous n° {numero} : vaccination {j} à {heure}. "
            f"Présentez ce numéro au comptoir.")
