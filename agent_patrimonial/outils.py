# outils.py — les outils de l'agent : du code déterministe, qui LIT le guide. Jamais un conseil.
#
#   simuler             : capital final à intérêts composés, avec le taux lu dans le guide
#                         (par regex, dans la section du produit), et la section citée
#   enregistrer_demande : pré-remplit une demande de souscription, sans nom (référence de dossier)
#
# Pourquoi du code et pas une question au modèle ? Le 1 bis l'écrit : « une réponse fluide
# avec 6,5 % au lieu de 6 % est pire qu'un refus ». Un calcul d'intérêts est déterministe.

import csv
import datetime
import re
import secrets
from pathlib import Path

from rag import chunks

DOSSIER = Path(__file__).parent

AVERTISSEMENT = (" Simulation indicative à partir du guide, hors fiscalité : "
                 "ce n'est pas une recommandation.")

# produit -> (numéro de la section du guide, regex qui attrape le taux dans son texte).
# Les chiffres viennent du guide, pas du code : si le guide change, la simulation suit.
TAUX = {
    "livret":      (0, r"taux est de (\d+) %"),
    "dat 6 mois":  (1, r"(\d+) % par an pour 6 mois"),
    "dat 12 mois": (1, r"(\d+) % pour 12 mois"),
    "dat 24 mois": (1, r"(\d+) % pour 24 mois"),
    "pel":         (2, r"rémunérée à (\d+) %"),
}


def _fr(montant):
    """1234567 -> '1 234 567' (séparateur de milliers français)."""
    return f"{montant:,.0f}".replace(",", " ")


def simuler(produit: str, montant: float, annees: int) -> str:
    """Capital final, cité. Refuse ce que le guide ne chiffre pas (l'assurance-vie n'a pas de taux)."""
    # Le routeur renvoie le nom tel que le client l'a dit : on normalise les deux formes longues.
    p = (produit or "").lower()
    p = p.replace("dépôt à terme", "dat").replace("plan épargne logement", "pel")

    cle = next((k for k in TAUX if k in p or (k == "livret" and "soa" in p)), None)
    if cle is None or montant <= 0 or annees <= 0:
        return f"Je ne peux pas simuler « {produit} » : le guide ne donne pas de taux pour ce produit."

    section, motif = TAUX[cle]
    taux = int(re.search(motif, chunks[section]["texte"]).group(1))
    final = montant * (1 + taux / 100) ** annees

    return (f"{_fr(montant)} Ariary à {taux} % par an pendant {annees} an(s) : "
            f"environ {_fr(final)} Ariary [source {section}]." + AVERTISSEMENT)


def enregistrer_demande(produit: str, montant: float, reference_dossier: str) -> str:
    """Pré-remplit une demande SANS donnée personnelle : la référence interne du dossier, pas le nom.

    Appelée uniquement APRÈS la confirmation du conseiller (voir noeud_souscription dans agent.py).
    Le CSV est un échafaudage de démo : la vraie destination est le système de la banque.
    """
    numero = secrets.token_hex(3).upper()
    maintenant = datetime.datetime.now().isoformat(timespec="seconds")

    with open(DOSSIER / "demandes.csv", "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([maintenant, numero, reference_dossier, produit, montant])

    return (f"Demande n° {numero} pré-remplie : {produit}, {_fr(montant)} Ariary, "
            f"dossier {reference_dossier}. À signer en agence.")


if __name__ == "__main__":
    print(simuler("dépôt à terme 12 mois", 5_000_000, 1))
    print(simuler("livret soa", 1_000_000, 3))
    print(simuler("assurance-vie tahiry", 1_000_000, 3))
