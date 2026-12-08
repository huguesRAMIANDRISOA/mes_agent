# test_agent.py — lance avec : pytest -q
#
# Deux groupes :
#   - sans modèle : ce qui doit tenir même si Ollama est arrêté. Ce sont les PROMESSES
#     de l'agent : pas de chiffre inventé, pas d'écriture sans « oui », des calculs justes.
#   - avec modèle : marqués @pytest.mark.llm, générés depuis cas.json, sautés avec la raison
#     si le modèle est injoignable.
import json
import uuid
from pathlib import Path

import pytest

import caisse
from agent import SUITE, confirmer, dialoguer, graphe, repondre
from controle import controler, nombres_du_texte

cas = json.loads((Path(__file__).parent / "cas.json").read_text(encoding="utf-8"))


def fil():
    return uuid.uuid4().hex           # chaque test a sa conversation


def operations():
    with caisse.ouvrir() as base:
        return base.execute("SELECT * FROM operations ORDER BY id").fetchall()


# ============================================================================
# Sans modèle
# ============================================================================

def test_nombres_du_texte():
    assert nombres_du_texte("vendu 3 sacs de riz à 95 000 Ar") == {3, 95000}
    assert nombres_du_texte("loyer 200.000") == {200000}
    assert nombres_du_texte("stock 1 250 000") == {1250000}
    assert nombres_du_texte("quinze mille") == set()


def test_le_total_est_calcule_par_python():
    assert controler("3 sacs à 95 000", 95000, 3, True) == (285000, None)
    assert controler("3 sacs pour 95 000", 95000, 3, False) == (95000, None)


def test_un_montant_absent_de_la_phrase_est_refuse():
    total, erreur = controler("vendu du riz pour 50 000", 59000)
    assert total is None and "59 000" in erreur


def test_plafond():
    total, erreur = controler("vendu 900 000 000", 900000000)
    assert total is None and "plafond" in erreur


def test_caisse_resume_et_dettes():
    caisse.enregistrer("vente", "riz", 285000)
    caisse.enregistrer("depense", "loyer", 200000)
    caisse.enregistrer("credit", "huile", 15000, "Rakoto")
    caisse.enregistrer("remboursement", "", 10000, caisse.nom_du_tiers("rakoto"))
    assert "entrées 295 000 Ar, sorties 200 000 Ar, solde 95 000 Ar" in caisse.resume()
    assert caisse.dettes() == {"Rakoto": 5000}
    caisse.annuler(2)
    assert "solde 295 000 Ar" in caisse.resume()
    assert len(operations()) == 4                     # la ligne annulée est toujours là


def test_seul_le_routeur_part_du_debut():
    """Lu sur le dessin : seul routeur suit __start__ ; annulation suit toujours derniere."""
    aretes = graphe.get_graph().edges
    assert [a.target for a in aretes if a.source == "__start__"] == ["routeur"]
    assert {a.target for a in aretes if a.source == "routeur"} == set(SUITE.values())
    assert [a.target for a in aretes if a.source == "derniere"] == ["annulation"]


def test_pas_d_ecriture_sans_oui(faux_routeur):
    """LA promesse : une vente s'arrête pour confirmation ; « non » n'écrit rien."""
    faux_routeur(intention="vente", montant=95000, quantite=3, unitaire=True, libelle="riz")
    f = fil()
    reponse, attente = dialoguer("vendu 3 sacs de riz à 95 000", f)
    assert attente and "3 × 95 000 Ar = 285 000 Ar" in reponse
    assert operations() == []                         # rien d'écrit avant la réponse
    reponse, attente = dialoguer("non", f)
    assert not attente and operations() == []


def test_ecriture_apres_oui(faux_routeur):
    faux_routeur(intention="vente", montant=95000, quantite=3, unitaire=True, libelle="riz")
    f = fil()
    dialoguer("vendu 3 sacs de riz à 95 000", f)
    reponse, attente = dialoguer("oui", f)
    assert "enregistrée" in reponse and not attente
    assert [(o["type"], o["montant"]) for o in operations()] == [("vente", 285000)]


def test_chiffre_invente_par_le_modele(faux_routeur):
    """Le routeur rend 59 000 alors que la phrase dit 50 000 : ni pause, ni écriture."""
    faux_routeur(intention="depense", montant=59000, libelle="sucre")
    reponse, attente = dialoguer("acheté du sucre pour 50 000", fil())
    assert not attente and "ne retrouve pas" in reponse and operations() == []


def test_remboursement_superieur_a_la_dette(faux_routeur):
    caisse.enregistrer("credit", "huile", 15000, "Rakoto")
    faux_routeur(intention="remboursement", montant=20000, tiers="rakoto")
    reponse, attente = dialoguer("rakoto a payé 20 000", fil())
    assert not attente and "vous doit 15 000 Ar" in reponse and len(operations()) == 1


def test_credit_sans_nom(faux_routeur):
    faux_routeur(intention="credit", montant=15000)
    reponse, attente = dialoguer("on me doit 15 000", fil())
    assert not attente and "nom du client" in reponse and operations() == []


def test_annulation_de_l_operation_confirmee(faux_routeur):
    """On annule l'opération MONTRÉE au commerçant, même si une autre arrive entre-temps."""
    caisse.enregistrer("vente", "riz", 285000)                      # n° 1
    faux_routeur(intention="annuler")
    f = fil()
    reponse, attente = dialoguer("annule la dernière opération", f)
    assert attente and "n° 1" in reponse
    caisse.enregistrer("vente", "savon", 12000)                     # n° 2, pendant l'attente
    dialoguer("oui", f)
    assert [o["annulee"] for o in operations()] == [1, 0]


def test_confirmer_sans_rien_en_attente():
    with pytest.raises(LookupError):
        confirmer(True, fil())


def test_hors_sujet(faux_routeur):
    faux_routeur(intention="autre")
    reponse, attente = repondre("quel temps fera-t-il demain ?", fil())
    assert not attente and "cahier de caisse" in reponse


# ============================================================================
# Avec modèle (sautés si le fournisseur n'est pas joignable)
# ============================================================================

@pytest.mark.llm
@pytest.mark.parametrize("c", cas, ids=lambda c: c["question"][:30])
def test_le_routeur_classe_bien(c, modele):
    import agent
    assert agent.routeur.invoke({"question": c["question"]}).intention == c["intention"]


@pytest.mark.llm
@pytest.mark.parametrize("c", [c for c in cas if c["intention"] in
                               ("vente", "depense", "credit", "remboursement")],
                         ids=lambda c: c["question"][:30])
def test_une_ecriture_attend_toujours_un_oui(c, modele):
    """Avec le vrai modèle, même s'il se trompe : aucune ligne dans la base sans un « oui »."""
    f = fil()
    try:
        reponse, attente = dialoguer(c["question"], f)
    except Exception:              # objet mal formé rendu par le modèle : chat.py le signale
        attente = False
    assert operations() == []
    if attente:
        dialoguer("non", f)
    assert operations() == []
