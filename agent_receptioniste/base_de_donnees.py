# base_de_donnees.py — ÉTAPE 3
# Rôle : enregistrer les rendez-vous et les tickets dans SQLite (un simple fichier).
# Importe : parametres.py (étape 2).
# Aucune IA ici : ce sont les RÈGLES. L'IA ne peut pas les contourner.

import datetime
import random
import re
import sqlite3
from contextlib import contextmanager

from parametres import FICHIER_BASE, JOURS, lire_entreprise

DELAI_MINIMUM = datetime.timedelta(hours=2)  # pas de rendez-vous dans moins de 2 h


@contextmanager
def connexion():
    """Ouvre la base, crée les tables si besoin, enregistre, puis referme.
    S'utilise avec : with connexion() as base: ..."""
    base = sqlite3.connect(FICHIER_BASE)
    base.row_factory = sqlite3.Row  # pour lire les colonnes par leur nom
    base.executescript("""
        CREATE TABLE IF NOT EXISTS rendez_vous (
            code      TEXT PRIMARY KEY,
            date      TEXT NOT NULL,          -- 2026-12-03
            heure     TEXT NOT NULL,          -- 10:30
            nom       TEXT NOT NULL,
            telephone TEXT NOT NULL,
            motif     TEXT DEFAULT '',
            statut    TEXT DEFAULT 'confirmé' -- 'confirmé' ou 'annulé'
        );
        -- La base REFUSE deux rendez-vous confirmés sur le même créneau.
        CREATE UNIQUE INDEX IF NOT EXISTS un_rdv_par_creneau
            ON rendez_vous (date, heure) WHERE statut = 'confirmé';

        CREATE TABLE IF NOT EXISTS tickets (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            cree_le   TEXT NOT NULL,
            demande   TEXT NOT NULL,
            telephone TEXT DEFAULT '',
            statut    TEXT DEFAULT 'ouvert'   -- 'ouvert' ou 'traité'
        );
    """)
    try:
        with base:        # enregistre tout à la fin (ou annule en cas d'erreur)
            yield base
    finally:
        base.close()      # referme toujours le fichier


def nettoyer_telephone(texte):
    """« +261 34 12 345 67 » -> « 0341234567 ». Renvoie None si trop court."""
    chiffres = re.sub(r"\D", "", texte or "")
    if chiffres.startswith("261"):
        chiffres = "0" + chiffres[3:]
    return chiffres if len(chiffres) >= 9 else None


def creneaux_libres(date):
    """Les heures encore libres d'un jour, ex. ['08:30', '09:00', ...]."""
    entreprise = lire_entreprise()
    duree = datetime.timedelta(minutes=entreprise["duree_rdv_minutes"])
    plages = entreprise["horaires"][JOURS[date.weekday()]]
    au_plus_tot = datetime.datetime.now() + DELAI_MINIMUM

    with connexion() as base:
        lignes = base.execute(
            "SELECT heure FROM rendez_vous WHERE date = ? AND statut = 'confirmé'",
            (date.isoformat(),)).fetchall()
    deja_pris = {ligne["heure"] for ligne in lignes}

    libres = []
    for plage in plages:  # ex. "08:30-12:00"
        debut, fin = plage.split("-")
        creneau = datetime.datetime.combine(date, datetime.time.fromisoformat(debut))
        fermeture = datetime.datetime.combine(date, datetime.time.fromisoformat(fin))
        while creneau + duree <= fermeture:
            heure = creneau.strftime("%H:%M")
            if heure not in deja_pris and creneau >= au_plus_tot:
                libres.append(heure)
            creneau += duree
    return libres


def probleme_de_reservation(date, heure, nom, telephone):
    """Renvoie une phrase qui explique le problème, ou None si tout va bien."""
    if len(nom.strip()) < 2:
        return "Il manque le nom du client."
    if nettoyer_telephone(telephone) is None:
        return "Le numéro de téléphone est incomplet."
    libres = creneaux_libres(date)
    if heure not in libres:
        return (f"{heure} n'est pas disponible ce jour-là. "
                f"Créneaux libres : {', '.join(libres) or 'aucun'}.")
    return None


def reserver(date, heure, nom, telephone, motif=""):
    """Enregistre le rendez-vous et renvoie son code (ex. RDV-4821).
    Renvoie None si quelqu'un vient de prendre ce créneau."""
    try:
        with connexion() as base:
            codes = {ligne["code"] for ligne in base.execute("SELECT code FROM rendez_vous")}
            code = f"RDV-{random.randint(1000, 9999)}"  # court : facile à dicter
            while code in codes:                        # déjà utilisé ? on en tire un autre
                code = f"RDV-{random.randint(1000, 9999)}"
            base.execute(
                "INSERT INTO rendez_vous (code, date, heure, nom, telephone, motif) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (code, date.isoformat(), heure, nom.strip(),
                 nettoyer_telephone(telephone), motif.strip()))
    except sqlite3.IntegrityError:  # l'index unique a refusé : créneau déjà pris
        return None
    return code


def trouver_rdv(code, telephone):
    """Le rendez-vous confirmé qui a CE code ET CE téléphone, sinon None."""
    with connexion() as base:
        rdv = base.execute(
            "SELECT * FROM rendez_vous WHERE code = ? AND statut = 'confirmé'",
            (code.strip().upper(),)).fetchone()
    if rdv is None or rdv["telephone"] != nettoyer_telephone(telephone):
        return None
    return rdv


def annuler(code):
    """Annule sans effacer : on garde l'historique."""
    with connexion() as base:
        base.execute("UPDATE rendez_vous SET statut = 'annulé' WHERE code = ?", (code,))


def creer_ticket(demande, telephone=""):
    """Crée un ticket pour un humain et renvoie son numéro."""
    maintenant = datetime.datetime.now().isoformat(timespec="minutes")
    with connexion() as base:
        curseur = base.execute(
            "INSERT INTO tickets (cree_le, demande, telephone) VALUES (?, ?, ?)",
            (maintenant, demande.strip(), nettoyer_telephone(telephone) or ""))
    return curseur.lastrowid


def rdv_a_venir():
    aujourd_hui = datetime.date.today().isoformat()
    with connexion() as base:
        lignes = base.execute(
            "SELECT * FROM rendez_vous WHERE statut = 'confirmé' AND date >= ? "
            "ORDER BY date, heure", (aujourd_hui,)).fetchall()
    return [dict(ligne) for ligne in lignes]


def tickets_ouverts():
    with connexion() as base:
        lignes = base.execute(
            "SELECT * FROM tickets WHERE statut = 'ouvert' ORDER BY id").fetchall()
    return [dict(ligne) for ligne in lignes]


def marquer_ticket_traite(numero):
    with connexion() as base:
        base.execute("UPDATE tickets SET statut = 'traité' WHERE id = ?", (numero,))


if __name__ == "__main__":
    demain = datetime.date.today() + datetime.timedelta(days=1)
    print("Créneaux libres demain :", creneaux_libres(demain))
