# synthese.py — résumer un dossier client en sortie structurée, puis vérifier le fond par code.
#
#   Dossier   : ce que le conseiller fournit (bornes Pydantic : une entrée absurde est refusée)
#   Synthese  : ce que le modèle doit renvoyer, et rien d'autre (schéma imposé par l'appel d'outil)
#
# Deux protections :
#   - exclude={"nom"}  : le nom du client ne quitte jamais la machine
#   - verifier_synthese : le schéma garantit la FORME, le code garantit le FOND
#                         (pas de produit nommé, pas de promesse)
#
# Un seul chemin : plus de branche « faux LLM » qui fabriquait une réponse sans la vérifier.

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from llm import llm
from rag import chunks
from securite import verifier_synthese


class Dossier(BaseModel):
    nom: str = Field(min_length=1, max_length=80)
    age: int = Field(ge=18, le=110)
    revenu_mensuel: float = Field(gt=0, description="en Ariary")
    epargne_actuelle: float = Field(ge=0, description="en Ariary")
    objectif: str = Field(min_length=3, max_length=200)      # borné : coût en tokens, et injection
    horizon_annees: int = Field(ge=1, le=40)


class Synthese(BaseModel):
    # Les descriptions et les bornes sont envoyées au modèle avec le schéma : elles font
    # partie du prompt. Si le modèle renvoie 8 points, Pydantic lève une erreur claire.
    profil: str = Field(description="une phrase qui résume la situation, sans nommer le client")
    points_cles: list[str] = Field(min_length=2, max_length=5)
    questions_a_poser: list[str] = Field(min_length=1, max_length=4)
    avertissement: str = "Synthèse générée automatiquement : à vérifier par le conseiller."


# Les noms de produits à ne jamais voir dans une synthèse : les 4 premières sections du guide
# (un produit ajouté au guide est protégé sans toucher au code), plus les abréviations
# des conseillers.
PRODUITS = [c["titre"].lower() for c in chunks[:4]]
PRODUITS += ["tahiry", "soa", "dat", "pel", "livret", "assurance-vie"]

# Tout ce qui parlait du format (« uniquement du JSON... ») a disparu : le schéma l'impose.
# Il ne reste que les règles métier.
SYSTEME_SYNTHESE = (
    "Tu aides un conseiller en gestion de patrimoine à préparer un rendez-vous. "
    "Tu ne recommandes AUCUN produit et tu ne promets AUCUN rendement : tu résumes "
    "la situation et tu listes les questions à poser au client."
)

prompt_synthese = ChatPromptTemplate.from_messages([
    ("system", SYSTEME_SYNTHESE),
    ("user", "Dossier du client : {dossier}"),
])

chaine_synthese = prompt_synthese | llm.with_structured_output(Synthese)


def synthetiser(dossier: Dossier) -> Synthese:
    """Renvoie une Synthese validée (forme) et vérifiée (fond), ou lève ValueError."""
    sans_nom = dossier.model_dump_json(exclude={"nom"})       # le nom ne quitte jamais la machine
    synthese = chaine_synthese.invoke({"dossier": sans_nom})   # un objet Synthese déjà validé
    return verifier_synthese(synthese, PRODUITS)
