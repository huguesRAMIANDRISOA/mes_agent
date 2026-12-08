import calendrier_bancaire_zz  # paquet interne, absent de cet environnement


def prochain_jour_ouvre(date):
    """Le prochain jour où la banque est ouverte."""
    return calendrier_bancaire_zz.suivant(date)
