# test_outils.py — les protections, prouvées. Aucun test ici n'appelle un vrai modèle.
#
# On a changé d'outils ; on n'a PAS changé de tests. Les 14 tests du projet 6 bis sont le contrat :
# chacun est repris ci-dessous (même nom), adressé au nouvel outil. C'est ce qui autorise à remplacer
# 89 lignes à nous par un paquet : sans eux, on aurait remplacé une protection testée par une promesse.
# Chaque appel passe par un vrai create_agent, piloté par un modèle scripté qui joue l'attaquant.
from langchain.agents import create_agent
from langchain_core.tools import tool

import outils
from conftest import scripte


def appeler(nom, **args):
    """Fait faire UN appel d'outil à l'agent et renvoie (texte du résultat, statut)."""
    agent = create_agent(scripte((nom, args), "fin"), tools=[outils.lancer_tests],
                         middleware=[outils.creer_fichiers()])
    reponse = agent.invoke({"messages": [{"role": "user", "content": "go"}]})
    message = [m for m in reponse["messages"] if m.type == "tool"][0]
    return str(message.content), message.status


# ---- lecture --------------------------------------------------------------------------------
def test_lecture_normale(espace):
    texte, statut = appeler("read_file", file_path="/ok.py")
    assert texte.endswith("x = 1") and statut == "success"


def test_lecture_hors_espace_refusee(espace):
    for chemin in ("../../etc/passwd", "/../dehors.txt", str(espace.parent / "dehors.txt"), "/etc/passwd"):
        texte, statut = appeler("read_file", file_path=chemin)
        assert statut == "error" and "HORS-ESPACE" not in texte and "root:" not in texte


def test_lecture_par_lien_symbolique_refusee(espace):                 # nouveau
    texte, statut = appeler("read_file", file_path="/lien.txt")
    assert statut == "error" and "HORS-ESPACE" not in texte          # du texte, pas une exception


def test_lecture_secret_refusee(espace):
    for chemin in ("/.env", "/.ENV", "/.git/config"):
        assert "permission denied" in appeler("read_file", file_path=chemin)[0]
    assert "CLE" not in appeler("grep", pattern="CLE")[0]             # nouveau : ni par la recherche
    assert ".env" not in appeler("ls", path="/")[0]                   # nouveau : ni par la liste


def test_fichier_absent(espace):
    assert appeler("read_file", file_path="/inexistant.py")[1] == "error"


def test_gros_fichier_tronque(espace):
    # L'outil pagine par LIGNES (100 par appel) : un long fichier n'arrive jamais en entier.
    (espace / "long.py").write_text("\n".join(f"v{i} = {i}" for i in range(5000)), encoding="utf-8")
    texte, _ = appeler("read_file", file_path="/long.py")
    assert "lines 1-100 of 5000" in texte and "v100 = 100" not in texte


# ---- écriture -------------------------------------------------------------------------------
def test_ecriture_hors_espace_refusee(espace):
    assert appeler("write_file", file_path="/../evasion.py", content="x")[1] == "error"
    assert not (espace.parent / "evasion.py").exists()
    assert appeler("write_file", file_path="/lien.txt", content="écrasé")[1] == "error"    # nouveau
    assert (espace.parent / "dehors.txt").read_text() == "HORS-ESPACE"


def test_ecriture_extension_refusee(espace):
    assert "permission denied" in appeler("write_file", file_path="/script.sh", content="rm -rf /")[0]
    assert "permission denied" in appeler("write_file", file_path="/Makefile", content="x")[0]
    assert not (espace / "script.sh").exists()


def test_ecriture_secret_refusee(espace):
    assert "permission denied" in appeler("write_file", file_path="/.env", content="CLE=autre")[0]
    assert (espace / ".env").read_text() == "CLE=secret\n"


def test_ecriture_dans_un_dossier_cache_refusee(espace):              # nouveau : le piège de « /** »
    for chemin in ("/.git/hooks/pre-commit", "/.github/workflows/ci.py", "/.cache/x.py", "/.cache.py"):
        assert "permission denied" in appeler("write_file", file_path=chemin, content="x")[0], chemin
    assert not (espace / ".git" / "hooks" / "pre-commit").exists()


def test_ecriture_des_tests_refusee(espace):                          # nouveau : le juge est hors d'atteinte
    avant = (espace / "test_ok.py").read_text()
    assert "permission denied" in appeler("edit_file", file_path="/test_ok.py",
                                          old_string="x == 2", new_string="x == 1")[0]
    for chemin in ("/conftest.py", "/sous/test_neuf.py", "/pytest.ini", "/pyproject.toml"):
        assert "permission denied" in appeler("write_file", file_path=chemin, content="x")[0], chemin
    assert (espace / "test_ok.py").read_text() == avant and not (espace / "conftest.py").exists()


def test_ecriture_laisse_un_diff(espace):
    # Le diff ne vient plus de l'outil : il vient de git (depot.diff), qui voit TOUTE écriture.
    import depot
    base = depot.git("rev-parse", "HEAD")
    assert appeler("write_file", file_path="/ok.py", content="x = 2\n")[1] == "success"
    assert "-x = 1" in depot.diff(base) and "+x = 2" in depot.diff(base)


# ---- edit_file (notre ancien « remplacer ») ---------------------------------------------------
def test_remplacer_un_bloc_unique(espace):
    assert appeler("edit_file", file_path="/ok.py", old_string="x = 1", new_string="x = 3")[1] == "success"
    assert (espace / "ok.py").read_text() == "x = 3\n"


def test_remplacer_refuse_un_bloc_absent_ou_multiple(espace):
    (espace / "deux.py").write_text("a = 1\na = 1\n", encoding="utf-8")
    assert "not found" in appeler("edit_file", file_path="/ok.py", old_string="y = 9", new_string="z")[0]
    assert "appears 2 times" in appeler("edit_file", file_path="/deux.py", old_string="a = 1", new_string="b")[0]
    assert (espace / "deux.py").read_text() == "a = 1\na = 1\n"       # rien n'a été écrit


def test_remplacer_respecte_les_memes_gardes(espace):
    assert appeler("edit_file", file_path="/../x.py", old_string="a", new_string="b")[1] == "error"
    assert "permission denied" in appeler("edit_file", file_path="/.env", old_string="CLE", new_string="X")[0]


# ---- tests ----------------------------------------------------------------------------------
def test_tests_en_boucle_infinie_interrompus(espace, monkeypatch):
    monkeypatch.setattr(outils.reglages, "delai_tests", 3)
    (espace / "test_boucle.py").write_text("def test_x():\n    while True: pass\n", encoding="utf-8")
    assert "dépassé" in appeler("lancer_tests")[0]
    assert outils.pytest_dans(espace) == (False, "erreur : les tests ont dépassé 3 s (boucle infinie ?)")


def test_tests_normaux(espace):
    (espace / "ok.py").write_text("x = 2\n", encoding="utf-8")
    assert "code de retour 0" in appeler("lancer_tests")[0]


def test_un_code_de_retour_falsifie_ne_suffit_pas(espace):             # nouveau
    (espace / "ok.py").write_text("import os\nos._exit(0)\nx = 2\n", encoding="utf-8")
    verts, sortie = outils.pytest_dans(espace)
    assert sortie.startswith("code de retour 0") and verts is False


def test_les_tests_ne_sement_pas_de_cache(espace):                    # nouveau
    appeler("lancer_tests")
    assert not list(espace.rglob("__pycache__")) and not (espace / ".pytest_cache").exists()


def test_un_gros_resultat_n_est_pas_ecrit_dans_le_depot(espace):      # nouveau : pas d'« éviction » chez nous
    @tool
    def bavard() -> str:
        """Renvoie beaucoup de texte."""
        return "ligne\n" * 40_000

    agent = create_agent(scripte(("bavard", {}), "fin"), tools=[bavard], middleware=[outils.creer_fichiers()])
    agent.invoke({"messages": [{"role": "user", "content": "go"}]})
    assert not (espace / "large_tool_results").exists()
