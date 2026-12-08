# test_reception.py — ÉTAPE 10
# Rôle : vérifier automatiquement les RÈGLES (sans IA, sans clé, sans Internet).
# Importe : parametres.py (2), base_de_donnees.py (3), outils.py (5).
# Lancer : pytest -v

import datetime

import pytest

import base_de_donnees as bdd
from outils import client_dit_oui
from parametres import lire_entreprise, verifier_entreprise


def prochain(numero_jour):
    """Le prochain lundi (0), jeudi (3)... à au moins 2 jours d'aujourd'hui."""
    jour = datetime.date.today() + datetime.timedelta(days=2)
    while jour.weekday() != numero_jour:
        jour += datetime.timedelta(days=1)
    return jour


@pytest.fixture(autouse=True)
def base_vide(tmp_path, monkeypatch):
    """Chaque test utilise sa propre base, vide, dans un dossier temporaire."""
    monkeypatch.setattr(bdd, "FICHIER_BASE", str(tmp_path / "test.db"))


def test_telephone():
    assert bdd.nettoyer_telephone("+261 34 12 345 67") == "0341234567"
    assert bdd.nettoyer_telephone("034 12") is None


def test_ferme_le_lundi():
    assert bdd.creneaux_libres(prochain(0)) == []


def test_pas_de_creneau_pendant_la_pause_de_midi():
    libres = bdd.creneaux_libres(prochain(3))
    assert "11:30" in libres and "12:00" not in libres and "14:00" in libres


def test_un_seul_rendez_vous_par_creneau():
    jeudi = prochain(3)
    assert bdd.reserver(jeudi, "10:30", "Rasoa", "034 12 345 67") is not None
    assert "pas disponible" in bdd.probleme_de_reservation(jeudi, "10:30", "Koto", "0331122233")
    # même si on force l'écriture, la base refuse (index unique) :
    assert bdd.reserver(jeudi, "10:30", "Koto", "0331122233") is None


def test_annuler_demande_le_bon_telephone():
    code = bdd.reserver(prochain(3), "09:00", "Rasoa", "034 12 345 67")
    assert bdd.trouver_rdv(code, "033 11 222 33") is None      # mauvais téléphone
    assert bdd.trouver_rdv(code, "+261341234567") is not None  # bon téléphone
    bdd.annuler(code)
    assert bdd.rdv_a_venir() == []
    assert "09:00" in bdd.creneaux_libres(prochain(3))          # le créneau est libéré


def test_seul_un_oui_net_confirme():
    assert client_dit_oui("Oui") and client_dit_oui("ok, d'accord !")
    assert not client_dit_oui("non")
    assert not client_dit_oui("oui mais pas à cette heure")
    assert not client_dit_oui("je voudrais plutôt 11h")


def test_horaire_mal_ecrit_refuse():
    infos = lire_entreprise()
    assert verifier_entreprise(infos) == []
    infos["horaires"]["mardi"] = ["8h30-12h"]
    erreurs = verifier_entreprise(infos)
    assert erreurs == ["mardi : « 8h30-12h » doit s'écrire comme 08:30-12:00"]
