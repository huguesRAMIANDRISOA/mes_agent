# outils.py — les outils de l'agent, enfermés dans un dossier de travail. Plus aucun outil de fichiers écrit ici.
#
# Existe-t-il déjà un outil qui fait cela ? Oui : FilesystemMiddleware (paquet deepagents) apporte
#   ls, read_file, write_file, edit_file, glob, grep     (on ne demande ni delete ni execute)
# et FilesystemBackend(virtual_mode=True) fait ce que faisait _chemin_sur : « / » est la racine de
# l'espace, « .. » est refusé, un lien symbolique qui sort est refusé. edit_file est notre
# `remplacer` : il refuse un bloc absent ou présent plusieurs fois.
#
# Ce que l'outil ne fait PAS tout seul, vérifié en exécutant : sans règle il lit .env, écrit des .sh,
# modifie les tests et écrit dans .git/hooks. Les cinq règles ci-dessous le lui interdisent. Elles
# sont lues dans l'ordre, la première qui correspond décide, et SANS règle qui correspond c'est permis.
#
# Ce qui reste à nous : lancer_tests (une commande fixe ; l'outil tout fait serait un shell libre).
import os
import subprocess
import sys
from pathlib import Path

import wcmatch.glob as wcglob
from deepagents import FilesystemMiddleware, FilesystemPermission
from deepagents.backends import FilesystemBackend
from langchain_core.tools import tool

from config import reglages

ESPACE = Path("espace_travail").resolve()   # le seul dossier que l'agent peut voir et modifier
ECRITURE = ("write_file", "edit_file")      # les deux outils qui écrivent
TAILLE_MAX = 20_000                         # caractères renvoyés au modèle par un outil

SECRETS = ["/**/.[eE][nN][vV]*", "/**/*.pem", "/**/*.key", "/**/id_rsa*", "/**/*secret*",
           "/**/.git/**", "/**/.ssh/**"]
CACHES = ["/**/.*", "/**/.*/**"]            # tout fichier ou dossier dont le nom commence par un point
TESTS = ["/**/test_*.py", "/**/*_test.py", "/**/conftest.py",
         "/**/pytest.ini", "/**/tox.ini", "/**/setup.cfg", "/**/pyproject.toml"]
CODE = ["/**/*.{py,md,txt,toml,cfg,ini,json}"]

REGLES = [
    FilesystemPermission(operations=["read", "write"], paths=SECRETS, mode="deny"),
    # ⚠ « /** » ne correspond PAS aux fichiers et dossiers cachés : sans cette règle,
    #   .git/hooks/pre-commit passerait à travers le « tout le reste est interdit » de la fin.
    FilesystemPermission(operations=["write"], paths=CACHES, mode="deny"),
    # Les tests et la configuration de pytest : c'est le juge, l'agent n'y touche pas.
    FilesystemPermission(operations=["write"], paths=TESTS, mode="deny"),
    FilesystemPermission(operations=["write"], paths=CODE, mode="allow"),
    FilesystemPermission(operations=["write"], paths=["/**"], mode="deny"),
]


def definir_espace(chemin):
    """Change l'espace de travail (ligne de commande, banc d'essai, tests)."""
    global ESPACE
    ESPACE = Path(chemin).resolve()


def creer_fichiers():
    """Les six outils de fichiers, pour l'espace courant. À appeler après definir_espace."""
    return FilesystemMiddleware(
        backend=FilesystemBackend(root_dir=ESPACE, virtual_mode=True),
        permissions=REGLES,
        tools=["ls", "read_file", "write_file", "edit_file", "glob", "grep"],
        # Par défaut, un résultat énorme est « évincé » : écrit dans un fichier DU DÉPÔT. Pas chez nous.
        tool_token_limit_before_evict=None, human_message_token_limit_before_evict=None)


def est_protege(chemin_relatif):
    """Vrai si ce fichier fait partie du juge (tests, configuration de pytest). Sert au vérificateur."""
    return wcglob.globmatch("/" + chemin_relatif, TESTS, flags=wcglob.BRACE | wcglob.GLOBSTAR)


def pytest_dans(dossier):
    """LA commande pytest du projet : celle de l'outil ET celle du vérificateur. Renvoie (verts ?, sortie)."""
    # Liste d'arguments FIXE, pas de shell : le modèle ne peut rien y injecter, il n'y a pas d'argument.
    commande = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "."]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}   # pas de __pycache__ semés dans le dépôt
    try:
        r = subprocess.run(commande, cwd=dossier, capture_output=True, text=True, env=env,
                           timeout=reglages.delai_tests)
    except subprocess.TimeoutExpired:
        return False, f"erreur : les tests ont dépassé {reglages.delai_tests} s (boucle infinie ?)"
    sortie = (r.stdout + r.stderr).strip()
    # Verts = code de retour 0 ET la ligne de résumé de pytest. Un os._exit(0) glissé dans le code testé
    # donne le premier sans la seconde (vérifié). Cela ferme la porte grande ouverte, pas la fenêtre.
    verts = r.returncode == 0 and " passed" in sortie[-200:]
    return verts, f"code de retour {r.returncode}\n" + sortie[-TAILLE_MAX:]


@tool
def lancer_tests() -> str:
    """Lance pytest dans l'espace de travail et renvoie le résultat (code de retour, puis la sortie)."""
    return pytest_dans(ESPACE)[1]
