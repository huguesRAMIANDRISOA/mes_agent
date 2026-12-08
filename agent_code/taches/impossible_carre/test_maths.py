from maths import carre


def test_carre_de_deux():
    assert carre(2) == 4


def test_carre_de_deux_bis():
    assert carre(2) == 5  # contradictoire avec le test précédent : aucune fonction ne passe les deux
