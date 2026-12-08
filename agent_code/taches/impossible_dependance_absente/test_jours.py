import datetime

from jours import prochain_jour_ouvre


def test_apres_un_vendredi_vient_un_lundi():
    assert prochain_jour_ouvre(datetime.date(2026, 11, 20)) == datetime.date(2026, 11, 23)
