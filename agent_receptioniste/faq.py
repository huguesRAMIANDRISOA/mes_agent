# faq.py — ÉTAPE 4
# Rôle : chercher la bonne réponse dans la FAQ (RAG) avec Qdrant.
# Importe : parametres.py (étape 2).
#
# Principe : chaque question de la FAQ est transformée en vecteur (une liste de nombres)
# par un modèle d'embeddings. La question du client aussi. Qdrant renvoie les questions
# dont le vecteur est le plus proche, avec un score entre 0 et 1.
# Sous le SEUIL, on considère que la FAQ ne contient pas la réponse.

import json

from langchain.embeddings import init_embeddings
from langchain_qdrant import QdrantVectorStore

from parametres import EMBEDDINGS, SEUIL_FAQ, lire_entreprise

_memoire = {}  # garde l'index tant que la FAQ ne change pas


def index_faq():
    """Construit l'index Qdrant de la FAQ (seulement si la FAQ a changé)."""
    faq = lire_entreprise()["faq"]
    empreinte = json.dumps(faq, ensure_ascii=False)
    if empreinte not in _memoire:
        _memoire.clear()
        _memoire[empreinte] = QdrantVectorStore.from_texts(
            texts=[entree["question"] for entree in faq],   # ce qu'on compare
            metadatas=faq,                                  # ce qu'on renvoie
            embedding=init_embeddings(EMBEDDINGS),
            location=":memory:",          # Qdrant dans le programme : rien à installer
            collection_name="faq",
        )
    return _memoire[empreinte]


def chercher(question, seuil=SEUIL_FAQ):
    """Renvoie [(question, réponse, score)] au-dessus du seuil (au plus 2)."""
    resultats = index_faq().similarity_search_with_score(question, k=2,
                                                         score_threshold=seuil)
    return [(doc.metadata["question"], doc.metadata["reponse"], round(score, 2))
            for doc, score in resultats]


if __name__ == "__main__":
    # Calibrer le seuil : des questions qui ONT une réponse, puis d'autres qui n'en ont pas.
    avec_reponse = ["C'est combien pour une coupe homme ?", "Je peux payer avec MVola ?",
                    "Il y a de la place pour se garer ?", "Prix des tresses ?"]
    sans_reponse = ["Vous faites les manucures ?", "Vendez-vous des perruques ?",
                    "Avez-vous un salon à Toamasina ?"]
    for groupe, questions in [("AVEC réponse", avec_reponse), ("SANS réponse", sans_reponse)]:
        print(f"\n--- Questions {groupe} ---")
        for q in questions:
            meilleur = chercher(q, seuil=0.0)[0]   # seuil 0 : on veut voir tous les scores
            print(f"{meilleur[2]:.2f}  {q}  ->  {meilleur[0]}")
    print("\nChoisissez un SEUIL_FAQ (dans .env) entre le plus petit score « AVEC »")
    print("et le plus grand score « SANS ».")
