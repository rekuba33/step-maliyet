from stepmaliyet import settings as S
from stepmaliyet.prices import default_pricebook


def test_convert_roundtrip():
    pb = default_pricebook()
    eur = pb.convert(1500, "TL", "EUR")
    assert abs(eur - 1500 / pb.eur) < 1e-9
    assert abs(pb.convert(eur, "EUR", "TL") - 1500) < 1e-9
    assert abs(pb.convert(10, "USD", "EUR") - 10 * pb.usd / pb.eur) < 1e-9


def test_company_rates_and_migration():
    pb = default_pricebook()
    assert (pb.machines["DIK"].rate, pb.machines["DIK"].unit) == (28, "EUR/saat")
    assert pb.machines["BESEKSEN"].rate == 42
    d = S.Settings().to_dict()
    d["version"] = 2
    for m in d["prices"]["machines"]:
        if m["code"] == "DIK":
            m["rate"], m["unit"] = 1500, "TL/saat"
        if m["code"] == "TORNA":
            m["rate"], m["unit"] = 999, "TL/saat"      # kullanıcı değiştirmiş: dokunulmaz
    s = S.Settings.from_dict(d)
    assert (s.prices.machines["DIK"].rate, s.prices.machines["DIK"].unit) == (28, "EUR/saat")
    assert s.prices.machines["TORNA"].rate == 999
