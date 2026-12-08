# client_mcp.py — un client MCP minimal, pour voir ce qui circule. POUR APPRENDRE.
#
#   python client_mcp.py            lance serveur_mcp.py, liste ses outils, les appelle
#   python client_mcp.py --oui      idem, et répond « oui » à la confirmation de commande
#
# Deux parties :
#   1. le SDK officiel `mcp` : la session brute (découvrir, appeler, répondre à une elicitation)
#   2. langchain-mcp-adapters : les mêmes outils, transformés en outils LangChain en une ligne

import asyncio
import sys

from langchain_mcp_adapters.client import MultiServerMCPClient
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client

SERVEUR = StdioServerParameters(command=sys.executable, args=["serveur_mcp.py"])
OUI = "--oui" in sys.argv


async def confirmation(contexte, demande: types.ElicitRequestParams) -> types.ElicitResult:
    """Appelée quand le SERVEUR pose une question (elicitation). Un vrai client afficherait
    une fenêtre ; ici, la réponse vient de l'option --oui."""
    print("   [le serveur demande]", demande.message, "->", "oui" if OUI else "non")
    return types.ElicitResult(action="accept", content={"confirmer": OUI})


async def partie_1_sdk():
    # stdio_client lance le serveur comme un sous-processus et lui parle par stdin / stdout.
    async with stdio_client(SERVEUR) as (lecture, ecriture):
        async with ClientSession(lecture, ecriture, elicitation_callback=confirmation) as session:
            await session.initialize()

            print("Outils découverts :")
            for outil in (await session.list_tools()).tools:
                print(f"   {outil.name}({', '.join(outil.inputSchema['properties'])})"
                      f"   lecture seule : {outil.annotations.readOnlyHint}")

            print("Ressources :", [str(r.uri) for r in (await session.list_resources()).resources])

            for nom, arguments in [
                ("verifier_stock", {"produit": "paracétamol"}),
                ("pharmacie_de_garde", {"jour": "dimanche"}),
                ("commander", {"produit": "thermomètres", "quantite": 2}),
                ("commander", {"produit": "licorne", "quantite": 1}),
            ]:
                resultat = await session.call_tool(nom, arguments)
                print(f"{nom}({arguments}) ->", resultat.content[0].text)

            guide = await session.read_resource("guide://pharmacie")
            print("guide://pharmacie ->", guide.contents[0].text.splitlines()[0], "...")


async def partie_2_langchain():
    client = MultiServerMCPClient({
        "pharmacie": {"transport": "stdio", "command": sys.executable, "args": ["serveur_mcp.py"]},
    })
    outils = await client.get_tools()            # des outils LangChain ordinaires
    print("\nOutils LangChain :", [o.name for o in outils])
    stock = next(o for o in outils if o.name == "verifier_stock")
    resultat = await stock.ainvoke({"produit": "couches"})     # une liste de blocs de contenu
    print("verifier_stock.ainvoke ->", resultat[0]["text"])

    # Ce client-ci n'a pas de fonction de confirmation : le serveur doit refuser d'écrire.
    commander = next(o for o in outils if o.name == "commander")
    resultat = await commander.ainvoke({"produit": "thermomètre", "quantite": 1})
    print("commander.ainvoke (sans confirmation possible) ->", resultat[0]["text"])
    # À partir d'ici, create_agent(llm, outils) donnerait un agent « libre » branché sur la
    # pharmacie. C'est exactement ce qu'on a écarté pour la production (étape 5) : à essayer
    # pour comprendre, pas à mettre devant un client.


if __name__ == "__main__":
    asyncio.run(partie_1_sdk())
    asyncio.run(partie_2_langchain())
