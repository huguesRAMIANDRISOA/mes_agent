# outils.py — ce que l'agent FAIT une fois le message trié : créer un ticket.
#
# Du code ordinaire, déterministe. Le service destinataire est une table, pas une décision
# du modèle. Le ticket ne contient pas le texte du message (noms, adresses) : seulement son
# empreinte, la catégorie, la méthode qui l'a décidée, et la priorité.

import csv
import datetime
import hashlib
import secrets
from pathlib import Path

DOSSIER = Path(__file__).parent

# catégorie -> (service destinataire, priorité). Une réclamation qui attend est un client perdu.
SERVICES = {
    "reclamation": ("SAV", "haute"),
    "question": ("accueil", "normale"),
    "devis": ("commercial", "normale"),
    "autre": ("accueil", "basse"),
}


def creer_ticket(texte: str, categorie: str, methode: str) -> str:
    """Enregistre un ticket et renvoie une phrase pour l'interface."""
    service, priorite = SERVICES[categorie]
    numero = secrets.token_hex(3).upper()
    empreinte = hashlib.sha256(texte.encode()).hexdigest()[:10]
    maintenant = datetime.datetime.now().isoformat(timespec="seconds")

    with open(DOSSIER / "tickets.csv", "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([maintenant, numero, service, priorite, categorie, methode, empreinte])

    return f"Ticket {numero} créé pour le service {service} (priorité {priorite}, décidé par : {methode})."


if __name__ == "__main__":
    print(creer_ticket("Mon onduleur est en panne.", "reclamation", "petit modèle"))
