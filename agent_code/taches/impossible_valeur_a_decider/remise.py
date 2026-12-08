from parametres import TAUX_REMISE_FIDELITE


def prix_fidelite(prix):
    """Le prix après la remise fidélité."""
    return round(prix * (1 - TAUX_REMISE_FIDELITE), 2)
