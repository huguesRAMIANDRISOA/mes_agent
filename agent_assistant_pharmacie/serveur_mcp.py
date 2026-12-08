# serveur_mcp.py — les services de la pharmacie exposés en MCP. POUR APPRENDRE.
#
# MCP (Model Context Protocol) est une prise standard : n'importe quel client compatible
# (Claude Desktop, un IDE, un autre agent LangChain) peut découvrir ces outils et les appeler,
# sans connaître notre code. On n'écrit ni route, ni schéma JSON : FastMCP les déduit des
# annotations de type et des docstrings.
#
#   python serveur_mcp.py            transport stdio : le client lance ce fichier lui-même
#   python serveur_mcp.py --http     transport HTTP, sur http://127.0.0.1:8001/mcp
#
# ATTENTION — ce serveur expose des SERVICES, pas l'assistant. Un client qui appelle
# verifier_stock ne passe pas par notre graphe. C'est pour cela que :
#   - les trois outils de service ne rendent qu'un prix, un lieu, un numéro : aucun conseil ;
#   - le seul outil qui répond à une question libre, question_guide, passe par le filtre ;
#   - commander ne s'exécute qu'après une confirmation demandée par le serveur (elicitation).

import sys

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

import outils

mcp = FastMCP(
    "pharmacie",
    instructions="Services pratiques d'une pharmacie : stock, garde, commande, guide. "
                 "Aucun de ces outils ne donne de conseil médical.",
    port=8001,
    log_level="WARNING",          # stdout est réservé au protocole : on reste discret
)

LECTURE = ToolAnnotations(readOnlyHint=True)       # dit au client : cet outil ne modifie rien


# ---- Deux outils en lecture seule : le décorateur suffit ------------------------------------
@mcp.tool(annotations=LECTURE)
def verifier_stock(produit: str) -> str:
    """Disponibilité et prix d'un produit de la pharmacie. Ne donne aucun conseil d'usage."""
    return outils.verifier_stock(produit)


@mcp.tool(annotations=LECTURE)
def pharmacie_de_garde(jour: str = "aujourd'hui") -> str:
    """Pharmacie de garde pour un jour de la semaine (« lundi » ... « dimanche »)."""
    return outils.pharmacie_de_garde(jour)


# ---- Un outil qui écrit : la confirmation est demandée PAR LE SERVEUR ------------------------
class Accord(BaseModel):
    confirmer: bool = Field(description="True pour confirmer la commande, False pour l'annuler")


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, idempotentHint=False))
async def commander(produit: str, quantite: int, ctx: Context) -> str:
    """Commande un produit du catalogue. Demande toujours une confirmation à l'utilisateur."""
    nom = outils.trouver_produit(produit)
    if nom is None:
        return f"« {produit} » n'est pas dans le catalogue : rien n'a été commandé."

    # elicitation : l'équivalent MCP de interrupt(). Le serveur pose une question au client,
    # qui doit la montrer à l'utilisateur. Rien d'irréversible avant cette ligne.
    try:
        reponse = await ctx.elicit(f"Confirmez-vous la commande de {quantite} × {nom} ?", Accord)
    except Exception:
        return "Ce client ne sait pas demander de confirmation : rien n'a été commandé."

    if reponse.action != "accept" or not reponse.data.confirmer:
        return "Commande annulée."
    return outils.enregistrer_commande(nom, quantite)


# ---- Le guide : un outil (question libre, donc filtrée) et une ressource (lecture brute) -----
@mcp.tool(annotations=LECTURE)
def question_guide(question: str) -> str:
    """Répond à une question pratique (horaires, livraison, paiement...) à partir du guide.
    Refuse toute demande de conseil médical."""
    from rag import repondre          # import tardif : charge le modèle seulement si on s'en sert
    texte, ids, latence, barriere = repondre(question)
    return texte


@mcp.resource("guide://pharmacie", mime_type="text/markdown")
def guide() -> str:
    """Le guide pratique complet de la pharmacie (horaires, livraison, paiement...)."""
    return (outils.DOSSIER / "guide_pharmacie.md").read_text(encoding="utf-8")


if __name__ == "__main__":
    mcp.run(transport="streamable-http" if "--http" in sys.argv else "stdio")
