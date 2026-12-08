# caisse.py — le cahier de caisse : une table SQLite et quelques fonctions.
#
# Des fonctions Python ordinaires, déterministes. Elles ne voient jamais le LLM : elles
# reçoivent un type, un montant, un nom déjà extraits et contrôlés, et rendent une phrase.
# TOUS les calculs du projet sont ici, faits par SQL (SUM), jamais par le modèle.
#
# Quatre types d'opération :
#   vente          de l'argent entre dans la caisse
#   depense        de l'argent sort de la caisse
#   credit         un client emporte la marchandise sans payer : il nous DOIT cette somme
#   remboursement  ce client paie sa dette : de l'argent entre dans la caisse
#
# Règle : on n'efface jamais une ligne. Une erreur s'annule (annulee = 1) et reste visible.
import datetime
import sqlite3
from contextlib import contextmanager

from config import reglages
from controle import ar

NOMS = {"vente": "vente", "depense": "dépense", "credit": "crédit",
        "remboursement": "remboursement"}


@contextmanager
def ouvrir():
    """Ouvre la base, crée la table au premier appel, valide les écritures, referme.

    S'utilise avec « with ouvrir() as base: ». Si une erreur survient dans le bloc,
    rien n'est écrit (c'est le rôle de « with base »).
    """
    base = sqlite3.connect(reglages.base)
    base.row_factory = sqlite3.Row            # une ligne se lit comme un dictionnaire
    base.execute("""
        CREATE TABLE IF NOT EXISTS operations (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            date     TEXT    NOT NULL,
            type     TEXT    NOT NULL
                     CHECK (type IN ('vente', 'depense', 'credit', 'remboursement')),
            libelle  TEXT    NOT NULL,
            montant  INTEGER NOT NULL CHECK (montant > 0),
            tiers    TEXT,
            annulee  INTEGER NOT NULL DEFAULT 0
        )""")
    try:
        with base:
            yield base
    finally:
        base.close()


def decrire(op):
    """Une opération en une phrase : « vente, riz, 285 000 Ar »."""
    morceaux = [NOMS[op["type"]], op["libelle"], op["tiers"], ar(op["montant"])]
    return ", ".join(m for m in morceaux if m)


# ---- Écrire --------------------------------------------------------------------------------

def enregistrer(type_, libelle, montant, tiers=None):
    """Ajoute une opération. Appelée uniquement APRÈS la confirmation (interrupt dans agent.py).

    Les montants sont des ENTIERS (ariary) : jamais de nombre à virgule pour de l'argent.
    """
    maintenant = datetime.datetime.now().isoformat(timespec="seconds")
    with ouvrir() as base:
        numero = base.execute(
            "INSERT INTO operations (date, type, libelle, montant, tiers) VALUES (?, ?, ?, ?, ?)",
            (maintenant, type_, libelle or "", montant, tiers),
        ).lastrowid
    return f"Opération n° {numero} enregistrée : {decrire(operation(numero))}."


def annuler(numero):
    """Marque une opération comme annulée. Elle reste dans la base : c'est la piste d'audit."""
    with ouvrir() as base:
        base.execute("UPDATE operations SET annulee = 1 WHERE id = ?", (numero,))
    return f"Opération n° {numero} annulée : {decrire(operation(numero))}."


# ---- Lire ----------------------------------------------------------------------------------

def operation(numero):
    with ouvrir() as base:
        return base.execute("SELECT * FROM operations WHERE id = ?", (numero,)).fetchone()


def derniere():
    """La dernière opération non annulée, ou None."""
    with ouvrir() as base:
        return base.execute(
            "SELECT * FROM operations WHERE annulee = 0 ORDER BY id DESC LIMIT 1").fetchone()


def debut(periode):
    """« aujourd'hui », « semaine », « mois » -> la date (ISO) où la période commence."""
    jour = datetime.date.today()
    if periode == "semaine":
        jour -= datetime.timedelta(days=jour.weekday())      # lundi
    elif periode == "mois":
        jour = jour.replace(day=1)
    return jour.isoformat()


def resume(periode="aujourd'hui"):
    """Entrées, sorties et solde de caisse d'une période. Un solde, PAS un bénéfice."""
    periode = periode if periode in ("aujourd'hui", "semaine", "mois") else "aujourd'hui"
    with ouvrir() as base:
        lignes = base.execute(
            "SELECT type, SUM(montant) AS total, COUNT(*) AS nombre FROM operations "
            "WHERE annulee = 0 AND date >= ? GROUP BY type", (debut(periode),)).fetchall()
    total = {ligne["type"]: ligne["total"] for ligne in lignes}
    nombre = sum(ligne["nombre"] for ligne in lignes)
    if nombre == 0:
        return f"Aucune opération enregistrée ({periode})."
    entrees = total.get("vente", 0) + total.get("remboursement", 0)
    sorties = total.get("depense", 0)
    texte = (f"Caisse ({periode}), {nombre} opération(s) : entrées {ar(entrees)}, "
             f"sorties {ar(sorties)}, solde {ar(entrees - sorties)}.")
    if total.get("credit"):
        texte += f" Ventes à crédit de la période (hors caisse) : {ar(total['credit'])}."
    return texte


# ---- Les clients qui doivent de l'argent ---------------------------------------------------

def dettes():
    """{nom du client: ce qu'il doit encore}, pour ceux dont la dette n'est pas nulle."""
    with ouvrir() as base:
        lignes = base.execute(
            "SELECT tiers, SUM(CASE WHEN type = 'credit' THEN montant ELSE -montant END) AS reste "
            "FROM operations WHERE annulee = 0 AND type IN ('credit', 'remboursement') "
            "GROUP BY tiers HAVING reste <> 0 ORDER BY reste DESC").fetchall()
    return {ligne["tiers"]: ligne["reste"] for ligne in lignes}


def nom_du_tiers(nom):
    """Le nom tel qu'il est déjà écrit dans le cahier (« rakoto » -> « Rakoto »).

    Un nom jamais vu est rendu nettoyé ; un nom vide rend None.
    """
    propre = " ".join((nom or "").split())
    if not propre:
        return None
    with ouvrir() as base:
        connus = [ligne["tiers"] for ligne in base.execute(
            "SELECT DISTINCT tiers FROM operations WHERE tiers IS NOT NULL")]
    for connu in connus:
        if connu.lower() == propre.lower():
            return connu
    return propre


def creances():
    doit = dettes()
    if not doit:
        return "Personne ne vous doit d'argent."
    detail = " ; ".join(f"{nom} : {ar(reste)}" for nom, reste in doit.items())
    return f"On vous doit {ar(sum(doit.values()))} au total. {detail}."


if __name__ == "__main__":
    import os
    import tempfile

    reglages.base = os.path.join(tempfile.mkdtemp(), "essai.db")   # une base jetable
    print(enregistrer("vente", "riz", 285000))
    print(enregistrer("depense", "loyer", 200000))
    print(enregistrer("credit", "huile", 15000, "Rakoto"))
    print(enregistrer("remboursement", "", 10000, nom_du_tiers("rakoto")))
    print(resume("aujourd'hui"))
    print(creances())
    print(annuler(2))
    print(resume("aujourd'hui"))
