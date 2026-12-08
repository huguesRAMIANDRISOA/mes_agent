# demo_sans_modele.py — toute la plomberie de l'agent, SANS modèle.
#
# Le routeur (la seule case remplie par le LLM) est remplacé par des réponses fixes :
# on voit ainsi ce que le CODE fait, une fois que la phrase a été comprise.
# Ce n'est pas une mesure : un vrai modèle peut mal classer ou mal extraire. Voir l'étape 7.
import os
import tempfile

import agent
from agent import Routage, dialoguer
from config import reglages

reglages.base = os.path.join(tempfile.mkdtemp(), "demo.db")      # une base jetable

SCENARIO = [
    ("vendu 3 sacs de riz à 95 000", Routage(intention="vente", montant=95000, quantite=3,
                                             unitaire=True, libelle="riz")),
    ("oui", None),
    ("payé le loyer 200 000", Routage(intention="depense", montant=200000, libelle="loyer")),
    ("non", None),
    ("Rakoto me doit 15 000 pour de l'huile", Routage(intention="credit", montant=15000,
                                                      libelle="huile", tiers="Rakoto")),
    ("oui", None),
    ("rakoto a payé 20 000", Routage(intention="remboursement", montant=20000, tiers="rakoto")),
    ("rakoto a payé 10 000", Routage(intention="remboursement", montant=10000, tiers="rakoto")),
    ("oui", None),
    # Un modèle qui se trompe de chiffre : 59 000 n'est pas écrit dans la phrase.
    ("acheté du sucre pour 50 000", Routage(intention="depense", montant=59000,
                                            libelle="sucre")),
    ("combien en caisse aujourd'hui ?", Routage(intention="resume")),
    ("qui me doit de l'argent ?", Routage(intention="creances")),
    ("annule la dernière opération", Routage(intention="annuler")),
    ("oui", None),
    ("combien en caisse aujourd'hui ?", Routage(intention="resume")),
    ("quel temps fera-t-il demain ?", Routage(intention="autre")),
]


class RouteurFixe:
    """Rend la réponse prévue pour chaque phrase du scénario, sans appeler de modèle."""

    def invoke(self, entree):
        return dict(SCENARIO)[entree["question"]]


agent.routeur = RouteurFixe()

for message, _ in SCENARIO:
    reponse, attente = dialoguer(message)
    print(f"> {message}")
    print(f"  {reponse}{'   [attend oui / non]' if attente else ''}")
