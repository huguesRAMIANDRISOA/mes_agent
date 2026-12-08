# controle.py — les garde-fous de la caisse. AUCUN MODÈLE dans ce fichier.
#
# Le modèle lit la phrase du commerçant et en extrait un montant. Un modèle peut se tromper
# de chiffre, ou en inventer un. Deux règles, écrites en Python, qu'il ne peut pas contourner :
#   1. un montant n'est accepté que s'il est ÉCRIT EN CHIFFRES dans la phrase du commerçant ;
#   2. le total (quantité × prix) est calculé ici, jamais par le modèle.
import re

from config import reglages


def ar(montant):
    """285000 -> « 285 000 Ar ». Les montants sont des entiers : pas de centimes en ariary."""
    return f"{montant:,}".replace(",", " ") + " Ar"


def nombres_du_texte(texte):
    """« vendu 3 sacs à 95 000 Ar » -> {3, 95000}.

    Un espace ou un point entre des groupes de 3 chiffres est un séparateur de milliers.
    Les montants en lettres (« quinze mille ») ou abrégés (« 95k ») ne sont PAS reconnus :
    l'agent demandera de les récrire en chiffres. C'est voulu.
    """
    trouves = re.findall(r"\d{1,3}(?:[ .\u00a0\u202f]\d{3})+(?!\d)|\d+", texte)
    return {int(re.sub(r"\D", "", t)) for t in trouves}


def controler(question, montant, quantite=1, unitaire=False):
    """Vérifie ce que le modèle a extrait. Renvoie (total, None) ou (None, message d'erreur)."""
    ecrits = nombres_du_texte(question)
    if not montant or montant <= 0:
        return None, "Je n'ai pas trouvé de montant. Écrivez-le en chiffres, par exemple 15 000."
    if montant not in ecrits:
        return None, (f"Je ne retrouve pas le montant {ar(montant)} dans votre phrase. "
                      "Écrivez le montant en chiffres, par exemple 15 000.")
    quantite = quantite or 1
    if quantite < 1 or (quantite != 1 and quantite not in ecrits):
        return None, "Je n'ai pas compris la quantité. Écrivez-la en chiffres, par exemple 3."
    total = montant * quantite if unitaire else montant      # le SEUL calcul, fait par Python
    if total > reglages.plafond:
        return None, (f"{ar(total)} dépasse le plafond d'une opération "
                      f"({ar(reglages.plafond)}). Vérifiez le montant.")
    return total, None


if __name__ == "__main__":
    for phrase in ["vendu 3 sacs de riz à 95 000 Ar", "payé le loyer 200.000",
                   "reçu quinze mille de Rakoto", "vendu 1 250 000 de marchandises"]:
        print(f"{phrase:36} -> {sorted(nombres_du_texte(phrase))}")
    print(controler("vendu 3 sacs de riz à 95 000 Ar", 95000, 3, True))
    print(controler("vendu 3 sacs de riz à 95 000 Ar", 59000, 3, True))
    print(controler("vendu du riz", None))
