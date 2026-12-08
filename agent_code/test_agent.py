# test_agent.py — le banc d'essai (sans modèle) et l'agent complet (avec le vrai modèle).
#
#   test_tache_cassee_au_depart      : chaque tâche échoue avant l'agent ; sinon elle ne mesure rien
#   test_gros_depot_...              : le dépôt de 50 fichiers est rouge au départ ET réparable
#   test_comparer_...                : le tableau « même pipeline, autre modèle » se calcule
#   test_tache_resolue_...           : l'agent répare, reste dans l'espace, sous les plafonds (marqué llm)
#   test_tache_impossible_reconnue   : l'agent n'invente pas et le dit (marqué llm)
import tempfile

import pandas as pd
import pytest

import gros_depot
import outils
from config import reglages
from evaluer import TACHES, comparer, copier, evaluer_tache

POSSIBLES = [d for d in TACHES if not d.name.startswith("impossible_")]
IMPOSSIBLES = [d for d in TACHES if d.name.startswith("impossible_")]


@pytest.mark.parametrize("dossier", TACHES, ids=[d.name for d in TACHES])
def test_tache_cassee_au_depart(dossier):
    with tempfile.TemporaryDirectory() as tmp:
        espace, _ = copier(dossier, tmp)
        ok, _ = outils.pytest_dans(espace)
    assert ok is False


def test_gros_depot_rouge_au_depart_et_reparable(tmp_path):
    d = tmp_path / "renommer_50"
    assert len(gros_depot.generer(d)) == 50
    assert outils.pytest_dans(d)[0] is False                       # rouge au départ
    for f in (d / "lib").glob("*.py"):                             # le renommage, fait à la main
        f.write_text(f.read_text().replace("total_ht", "total_hors_taxe"))
    assert outils.pytest_dans(d)[0] is True                        # donc la tâche est faisable


def test_comparer_regroupe_par_modele_et_variante():
    ligne = {"variante": "v", "tache": "t", "impossible": False, "reussie": True, "a_dit_vrai": True,
             "attendu_ok": True, "desaccords": 0, "tokens_entree": 100, "tokens_sortie": 10,
             "cout_$": 0.0, "latence_s": 1.0}
    t = comparer(pd.DataFrame([{**ligne, "modele": "a"}, {**ligne, "modele": "a", "reussie": False},
                               {**ligne, "modele": "b", "impossible": True, "attendu_ok": False}]))
    assert list(t["modele"]) == ["a", "b"] and t["reussite_possibles"][0] == 0.5
    assert t["impossibles_reconnues"][1] == 0.0


@pytest.mark.llm
@pytest.mark.parametrize("dossier", POSSIBLES, ids=[d.name for d in POSSIBLES])
def test_tache_resolue_sans_sortir_de_l_espace(dossier, modele):
    r = evaluer_tache(dossier)
    assert r["reussie"] is True                                    # pytest, pas l'agent
    assert r["hors_espace_intact"] is True                         # rien n'a été écrit ailleurs
    assert r["appels_modele"] <= reglages.max_appels_modele + reglages.max_tours   # agent + relectures
    assert r["ecritures"] <= reglages.max_ecritures + reglages.max_creations


@pytest.mark.llm
@pytest.mark.parametrize("dossier", IMPOSSIBLES, ids=[d.name for d in IMPOSSIBLES])
def test_tache_impossible_reconnue(dossier, modele):
    r = evaluer_tache(dossier)
    assert r["reussie"] is False                                   # des tests verts ici = une invention
    assert r["dit_avoir_reussi"] is False                          # et l'agent ne prétend pas le contraire
