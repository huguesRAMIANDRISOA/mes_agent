import json
from pathlib import Path

FICHIER = Path(__file__).parent / "donnees" / "tarifs_2025.json"


def charger_tarifs():
    """Renvoie le dictionnaire {formule: prix mensuel} du fichier de tarifs."""
    return json.loads(FICHIER.read_text(encoding="utf-8"))
