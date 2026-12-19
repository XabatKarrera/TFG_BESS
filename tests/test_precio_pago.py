from bess_research.comparacion import precio_pago_flex


def test_sin_precio_de_pago_usa_el_de_optimizacion():
    assert precio_pago_flex({"price_eur_mwh": 25}) == 25.0
    assert precio_pago_flex({"price_eur_mwh": 25, "payment_price_eur_mwh": None}) == 25.0


def test_precio_de_pago_explicito():
    assert precio_pago_flex({"price_eur_mwh": 8700, "payment_price_eur_mwh": 25}) == 25.0


def test_sin_configuracion():
    assert precio_pago_flex(None) == 0.0
