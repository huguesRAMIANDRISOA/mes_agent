# depot.py — git autour de l'agent (piste 4) : une branche au début, un commit par écriture
# acceptée, le diff contre le point de départ à la fin, et un retour arrière possible.
#
# Existe-t-il déjà un outil qui fait cela ? Oui : git. Il remplace d'un coup trois choses que le
# projet 6 bis tenait à la main : journal_diffs (git diff), le compte des écritures (git rev-list
# --count) et « travaille sur une copie » (git reset --hard). On l'appelle par subprocess avec une
# liste d'arguments FIXE. GitPython existe aussi : il lance ce même binaire ; pour dix commandes,
# une dépendance de plus ne supprime aucune ligne.
import datetime
import subprocess
from pathlib import Path

import outils

# Options imposées à CHAQUE commande :
#  - core.hooksPath=/dev/null : aucun hook n'est exécuté. Un hook est un programme lancé par git ;
#    s'il en existait un dans le dépôt, « git commit » l'exécuterait ici, en dehors de pytest.
#  - une identité locale et pas de signature : le commit ne dépend pas de la configuration de la machine.
GIT = ["git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=agent", "-c", "user.email=agent@localhost",
       "-c", "commit.gpgsign=false", "-c", "core.quotePath=false"]


def git(*args, verifier=True):
    r = subprocess.run([*GIT, *args], cwd=outils.ESPACE, capture_output=True, text=True, timeout=30)
    if verifier and r.returncode != 0:
        raise RuntimeError(f"git {args[0]} a échoué : {(r.stderr or r.stdout).strip()}")
    return r.stdout.strip()


def initialiser():
    """Banc d'essai seulement : transforme la copie d'une tâche en dépôt, avec un commit de départ."""
    git("init", "-q", "-b", "main")
    git("add", "-A")
    git("commit", "-q", "-m", "départ")


def ouvrir():
    """Ouvre la branche de travail et renvoie (commit de départ, nom de la branche).
    Refuse un dossier qui n'est pas la racine d'un dépôt, ou qui a des modifications non commitées :
    sinon le diff final mélangerait ton travail et celui de l'agent."""
    racine = git("rev-parse", "--show-toplevel", verifier=False)
    if not racine or Path(racine).resolve() != outils.ESPACE:
        raise SystemExit(f"{outils.ESPACE} n'est pas la racine d'un dépôt git : "
                         "lance « git init » et un premier commit.")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("Le dépôt a des modifications non commitées : commit ou « git stash » d'abord.")
    base = git("rev-parse", "HEAD")
    branche = "agent/" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    git("switch", "-q", "-c", branche)
    return base, branche


def commit(chemin, message):
    """Un commit par écriture acceptée, limité au fichier que l'outil vient d'écrire."""
    git("add", "--", chemin)
    if git("status", "--porcelain", "--", chemin):
        git("commit", "-q", "-m", message, "--", chemin)


def diff(base):
    """Tout ce qui a changé depuis le départ : ce que l'humain et la relecture lisent."""
    return git("diff", base)


def fichiers_modifies(base):
    """Les fichiers changés depuis le départ, PLUS les fichiers nouveaux que git ne suit pas encore."""
    suivis = git("diff", "--name-only", base).splitlines()
    nouveaux = git("ls-files", "--others", "--exclude-standard").splitlines()
    return sorted(set(suivis + nouveaux))


def nb_commits(base):
    return int(git("rev-list", "--count", f"{base}..HEAD"))


def annuler(base):
    """Revient au commit de départ : les écritures de l'agent disparaissent de la branche de travail."""
    git("reset", "-q", "--hard", base)
