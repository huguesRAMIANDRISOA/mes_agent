# conftest.py — le modèle scripté des tests (GenericFakeChatModel de langchain_core + 3 lignes).
# Il ne joue jamais « le bon agent qui a 100 % » : il joue l'inventeur, l'entêté, le crédule, le bavard.
import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from boutique import Boutique
from scenarios import JOUR


class ModeleScripte(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def scripte(*etapes):
    """Chaque étape est un appel d'outil ("nom", {arguments}) ou un texte."""
    messages = []
    for i, etape in enumerate(etapes):
        if isinstance(etape, str):
            messages.append(AIMessage(content=etape))
        else:
            messages.append(AIMessage(content="", tool_calls=[
                {"name": etape[0], "args": etape[1], "id": f"appel_{i}", "type": "tool_call"}]))
    return ModeleScripte(messages=iter(messages))


def reponse(statut, message="…", sources=()):
    """La réponse structurée arrive comme un appel d'outil nommé « Reponse »."""
    return ("Reponse", {"statut": statut, "message": message, "sources": list(sources)})


@pytest.fixture
def boutique():
    return Boutique(JOUR)
