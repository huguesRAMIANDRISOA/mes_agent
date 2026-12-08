from tarifs import charger_tarifs


def test_douze_formules():
    assert len(charger_tarifs()) == 12


def test_prix_de_la_formule_premium():
    assert charger_tarifs()["premium"] == 49.9
