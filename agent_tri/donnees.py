# donnees.py — fabrique messages.csv : un jeu de messages de service client.
#
# SYNTHÉTIQUE : des phrases à trous, remplies au hasard. Il sert à vérifier que la chaîne
# fonctionne, et à rien d'autre. Le projet commence quand tu remplaces ce fichier par de
# vrais messages anonymisés et étiquetés. Inchangé par rapport au projet 5 (même seed, mêmes
# phrases) : les chiffres restent comparables.

import random

import pandas as pd

random.seed(5)

PRODUITS = ["climatiseur", "réfrigérateur", "panneau solaire", "groupe électrogène",
            "pompe à eau", "onduleur"]
VILLES = ["Antananarivo", "Toamasina", "Antsirabe", "Mahajanga", "Fianarantsoa"]
DELAIS = ["3 jours", "une semaine", "deux semaines", "un mois"]

MODELES = {
    "reclamation": [
        "Bonjour, mon {produit} livré il y a {delai} ne fonctionne plus, c'est inadmissible.",
        "Je n'ai toujours pas reçu ma commande de {produit} après {delai}, que se passe-t-il ?",
        "Le technicien n'est jamais venu installer le {produit}, j'attends depuis {delai}.",
        "Votre {produit} est tombé en panne au bout de {delai}, je veux un remboursement.",
        "La facture du {produit} ne correspond pas au prix annoncé, merci de corriger.",
        "Deuxième message sans réponse concernant mon {produit} défectueux. Très déçu.",
        "J'ai reçu un {produit} abîmé à {ville}. Le carton était ouvert.",
    ],
    "question": [
        "Bonjour, le {produit} est-il disponible en magasin à {ville} ?",
        "Quelle est la durée de garantie du {produit} ?",
        "Faites-vous l'installation du {produit} à {ville} ?",
        "Quel est le délai de livraison pour un {produit} à {ville} ?",
        "Le {produit} fonctionne-t-il avec le réseau électrique de {ville} ?",
        "Proposez-vous un paiement en plusieurs fois pour le {produit} ?",
        "Avez-vous des pièces de rechange pour le {produit} ?",
    ],
    "devis": [
        "Je souhaite un devis pour 3 {produit}s pour notre bureau de {ville}.",
        "Pouvez-vous m'envoyer une proposition de prix pour un {produit}, livraison à {ville} ?",
        "Merci de me chiffrer l'installation complète d'un {produit} à {ville}.",
        "Nous sommes une entreprise à {ville} : quel tarif pour 10 {produit}s avec installation ?",
        "Combien coûterait un {produit} avec livraison et pose à {ville} ? Devis svp.",
        "Demande de devis : {produit} pour une maison à {ville}, budget à préciser.",
    ],
}

if __name__ == "__main__":
    lignes = []
    for categorie, phrases in MODELES.items():
        for _ in range(100):
            texte = random.choice(phrases).format(
                produit=random.choice(PRODUITS), ville=random.choice(VILLES),
                delai=random.choice(DELAIS),
            )
            lignes.append({"texte": texte, "categorie": categorie})

    # Les doublons sont retirés (d'où moins de 300 lignes), puis tout est mélangé.
    df = pd.DataFrame(lignes).drop_duplicates().sample(frac=1, random_state=0)
    df.to_csv("messages.csv", index=False)
    print(len(df), "messages")
    print(df["categorie"].value_counts())
