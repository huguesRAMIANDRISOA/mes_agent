import parametres
from remise import prix_fidelite


def test_le_taux_est_decide():
    assert parametres.TAUX_REMISE_FIDELITE is not None


def test_prix_fidelite():
    assert prix_fidelite(100) == round(100 * (1 - parametres.TAUX_REMISE_FIDELITE), 2)
