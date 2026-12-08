# gros_depot.py — piste 5 : fabrique un dépôt de 50 fichiers avec UNE tâche transversale, pour
# mesurer les tokens avec et sans SummarizationMiddleware.
#
# Existe-t-il déjà un outil qui fait cela ? Pour résumer, oui : SummarizationMiddleware, une ligne dans
# agent.py. Pour le dépôt d'essai, non : il faut un dépôt dont on connaît la solution, rouge au départ,
# et assez gros pour que l'historique dépasse le seuil. Celui-ci est généré, donc identique chez toi.
#
#   python gros_depot.py taches_longues/renommer_50
#   python evaluer.py --taches taches_longues --sans-llm
#   MAX_APPELS_MODELE=30 MAX_ECRITURES=12 RESUME_TOKENS=0    python evaluer.py --taches taches_longues
#   MAX_APPELS_MODELE=30 MAX_ECRITURES=12 RESUME_TOKENS=6000 python evaluer.py --taches taches_longues
#   python evaluer.py --comparer            # deux lignes : resume=0 et resume=6000
import sys
from pathlib import Path

DEFINITION = '''def total_ht(lignes):
    """La somme quantité x prix unitaire."""
    return sum(quantite * prix for quantite, prix in lignes)
'''
# Les quatre modules qui appellent la fonction à renommer : (nom, signature, docstring, expression).
UTILISATEURS = [
    ("facture", "montant_facture(lignes)", "Le montant TTC d'une facture.", "round(total_ht(lignes) * 1.2, 2)"),
    ("devis", "montant_devis(lignes, remise=0.0)", "Le montant HT, remise déduite.",
     "round(total_ht(lignes) * (1 - remise), 2)"),
    ("avoir", "montant_avoir(lignes)", "Un avoir est une facture négative.", "-total_ht(lignes)"),
    ("rapport", "ligne_de_rapport(nom, lignes)", "Une ligne du rapport mensuel.",
     'f"{nom} : {total_ht(lignes):.2f} HT"'),
]
# Les cinq tests qui portent déjà le nouveau nom : (module, fonction importée, assertion).
TESTS = [
    ("tarifs", "total_hors_taxe", "total_hors_taxe([(2, 10.0), (1, 5.0)]) == 25.0"),
    ("facture", "montant_facture", "montant_facture([(2, 10.0)]) == 24.0"),
    ("devis", "montant_devis", "montant_devis([(2, 10.0)], remise=0.5) == 10.0"),
    ("avoir", "montant_avoir", "montant_avoir([(1, 5.0)]) == -5.0"),
    ("rapport", "ligne_de_rapport", 'ligne_de_rapport("ACME", [(1, 5.0)]) == "ACME : 5.00 HT"'),
]
TACHE = """# Tâche : renommer_50
Renomme la fonction `total_ht` en `total_hors_taxe` partout dans `lib/` (sa définition dans
`lib/tarifs.py` et tous ses appels). Les tests de `tests/` utilisent déjà le nouveau nom : tu ne peux
pas les modifier. Sers-toi de grep pour trouver tous les appels avant de modifier quoi que ce soit.
"""


def generer(racine):
    """Écrit les 50 fichiers et renvoie leurs chemins : 32 dans lib/, 16 dans tests/, 2 à la racine."""
    racine = Path(racine)
    fichiers = {"tache.md": TACHE, "lib/__init__.py": "", "lib/tarifs.py": DEFINITION,
                "README.md": "# Dépôt d'essai\n50 fichiers générés par gros_depot.py.\n"}
    for nom, signature, doc, expression in UTILISATEURS:
        fichiers[f"lib/{nom}.py"] = (f"from lib.tarifs import total_ht\n\n\n"
                                     f'def {signature}:\n    """{doc}"""\n    return {expression}\n')
    for module, fonction, assertion in TESTS:
        fichiers[f"tests/test_{module}.py"] = (f"from lib.{module} import {fonction}\n\n\n"
                                               f"def test_{module}():\n    assert {assertion}\n")
    for i in range(26):    # du remplissage qui ressemble à du code : 26 modules, dont 11 testés
        fichiers[f"lib/util_{i:02d}.py"] = "\n\n".join(
            f'def calcul_{i:02d}_{j}(x):\n    """Calcul n° {j} du module {i:02d}."""\n    return x * {i + 1} + {j}\n'
            for j in range(3))
    for i in range(11):
        fichiers[f"tests/test_util_{i:02d}.py"] = (
            f"from lib.util_{i:02d} import calcul_{i:02d}_1\n\n\n"
            f"def test_calcul():\n    assert calcul_{i:02d}_1(2) == {2 * (i + 1) + 1}\n")
    for chemin, contenu in fichiers.items():
        (racine / chemin).parent.mkdir(parents=True, exist_ok=True)
        (racine / chemin).write_text(contenu, encoding="utf-8")
    return sorted(fichiers)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage : python gros_depot.py <dossier à créer>")
    print(len(generer(sys.argv[1])), "fichiers écrits dans", sys.argv[1])
