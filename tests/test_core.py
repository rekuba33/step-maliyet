import os
from importlib import resources

import pytest

from stepmaliyet import calibration, prices, settings as setmod
from stepmaliyet.analysis import analyse_file

SAMPLES = resources.files("stepmaliyet.data.ornekler")


def sample(name):
    return str(SAMPLES.joinpath(name))


@pytest.fixture(autouse=True)
def cfg(tmp_path, monkeypatch):
    monkeypatch.setenv("STEPMALIYET_CONFIG_DIR", str(tmp_path))


@pytest.fixture(scope="module")
def S():
    return setmod.Settings()


@pytest.fixture(scope="module")
def block(S):
    return analyse_file(sample("ornek_cepli_blok.step"), S)


@pytest.fixture(scope="module")
def shaft(S):
    return analyse_file(sample("ornek_mil.step"), S)


# ---------------------------------------------------------------- fiyat dosyası
def test_sample_txt_parses_cleanly():
    pb = prices.parse_text(prices.sample_text())
    assert "C45" in pb.materials and "DIK" in pb.machines and "KESKIN_KOSE" in pb.extras
    assert pb.material_tl_per_kg("C45") == pytest.approx(0.90 * pb.usd)
    assert 20 in pb.bars and 25 in pb.plates


def test_txt_roundtrip():
    pb = prices.default_pricebook()
    pb.machines["DIK"].rate = 1234.5
    pb2 = prices.parse_text(prices.to_text(pb))
    assert pb2.machines["DIK"].rate == pytest.approx(1234.5)
    assert set(pb2.materials) == set(pb.materials)


def test_partial_txt_updates_only_given_rows(tmp_path):
    base = prices.default_pricebook()
    f = tmp_path / "f.txt"
    f.write_text("[TEZGAH]\nTORNA ; CNC Torna ; 1.250,50 ; TL/saat\nbozuk satır\n[GENEL]\nUSD_KUR = 40\n",
                 encoding="utf-8")
    pb, warnings = prices.parse_file(f, base=base)
    assert pb.machines["TORNA"].rate == pytest.approx(1250.5)
    assert pb.machines["TORNA"].setup_min == base.machines["TORNA"].setup_min   # korunur
    assert pb.usd == 40 and pb.materials.keys() == base.materials.keys()
    assert len(warnings) == 1


def test_settings_save_and_load():
    s = setmod.Settings()
    s.prices.materials["C45"].price = 9.99
    s.mode = setmod.MODE_OPTIMIZED
    setmod.save(s)
    s2 = setmod.load()
    assert s2.prices.materials["C45"].price == 9.99 and s2.mode == setmod.MODE_OPTIMIZED
    setmod.save_samples([{"name": "x"}])
    assert setmod.load().samples == [{"name": "x"}]
    assert setmod.load().prices.materials["C45"].price == 9.99


# ---------------------------------------------------------------- tanıma
def test_block_recognition(block):
    R = block.rec
    assert R.part_class == "prizmatik"
    assert [round(x) for x in R.extents] == [100, 60, 20]
    assert len(R.holes) == 1 and R.holes[0].thread == "M8" and R.holes[0].through
    assert len(R.corners) == 4            # cebin 4 dik köşesi (taban kenarları değil)
    assert all(abs(c.length - 8) < 1e-6 for c in R.corners)


def test_shaft_recognition(shaft):
    R = shaft.rec
    assert R.part_class == "donel"
    assert R.stock.kind == "cubuk" and R.stock.dims[0] == 45
    coax = [h for h in R.holes if h.coaxial]
    cross = [h for h in R.holes if not h.coaxial]
    assert len(coax) == 1 and coax[0].thread == "M10" and not coax[0].through
    assert len(cross) == 1 and cross[0].through


# ---------------------------------------------------------------- maliyet
def test_cost_decreases_with_quantity(block, S):
    ev = block.evaluate(S, "AL6061", 10)
    costs = [c for _, c, _ in ev.qty_table]
    assert costs == sorted(costs, reverse=True)
    assert ev.best.unit_price == pytest.approx(ev.best.unit_cost * (1 + S.prices.profit))


def test_sharp_corner_adds_extra_only_when_selected(block, S):
    base = block.evaluate(S, "AL6061", 10).best.unit_cost
    block.rec.corners[0].keep_sharp = True
    try:
        with_sharp = block.evaluate(S, "AL6061", 10).best.unit_cost
    finally:
        block.rec.corners[0].keep_sharp = False
    e = S.prices.extras["KESKIN_KOSE"]
    assert with_sharp - base == pytest.approx(e.amount)


def test_harder_material_takes_longer(block, S):
    al = block.evaluate(S, "AL6061", 10).results
    st = block.evaluate(S, "AISI304", 10).results
    t_al = {r.route.name: r.total_minutes for r in al}
    t_st = {r.route.name: r.total_minutes for r in st}
    assert all(t_st[k] > t_al[k] for k in t_al)


def test_calibration_learns(block, shaft, S):
    s = setmod.Settings()
    samples = []
    for pa, mat, q in ((block, "AL6061", 10), (shaft, "C45", 20), (block, "C45", 5)):
        ev = pa.evaluate(s, mat, q, mode="manuel")
        # gerçek maliyet: işleme 1,5 kat pahalı
        known = ev.best.unit_cost + 0.5 * ev.best.machining_cost
        samples.append(calibration.sample_from_cost(f"{pa.name}{mat}", pa.path, mat, q, known, ev.best,
                                                    pa.rec.stock.volume, pa.geom.volume, pa.geom.area, 0, []))
    res = calibration.fit(samples, s.prices)
    assert res.n == 3
    assert res.err_after < res.err_before
    assert res.global_k == pytest.approx(1.5, rel=0.05)
    s.samples = samples
    manual = block.evaluate(s, "AL6061", 10, mode="manuel").best.unit_cost
    opt = block.evaluate(s, "AL6061", 10, mode="optimize").best.unit_cost
    assert opt > manual


def test_reports(block, S, tmp_path):
    from stepmaliyet import report
    ev = block.evaluate(S, "AL6061", 10)
    ctx = report.ReportContext(block, ev, S, "AL6061", 10)
    report.write_pdf(ctx, str(tmp_path / "r.pdf"))
    report.write_xlsx(ctx, str(tmp_path / "r.xlsx"))
    assert os.path.getsize(tmp_path / "r.pdf") > 10_000
    assert os.path.getsize(tmp_path / "r.xlsx") > 3_000


@pytest.mark.parametrize("name", ["nist_ctc_01_asme1_ap242-e1.stp", "nist_ftc_10_asme1_ap242-e2.stp"])
def test_nist_benchmark(name, S):
    pa = analyse_file(sample(name), S)
    ev = pa.evaluate(S, "AL6061", 10)
    assert pa.rec.part_class == "prizmatik"
    assert ev.best.unit_cost > 0 and len(pa.rec.holes) >= 10


# ---------------------------------------------------------------- dişler
def test_thread_tables():
    from stepmaliyet import threads
    assert threads.coarse_pitch("M3") == 0.5
    assert threads.coarse_pitch("M8") == 1.25
    assert threads.from_hole_diameter(6.8)[0] == "M8"
    assert threads.from_hole_diameter(2.5)[0] == "M3"


def test_partial_thread_reduces_tap_time(S):
    pa = analyse_file(sample("ornek_cepli_blok.step"), S)
    h = next(h for h in pa.rec.holes if h.thread)
    assert h.thread == "M8" and h.drill_d == pytest.approx(6.75, abs=0.06)
    base = pa.evaluate(S, "AL6061", 10).best.unit_cost
    h.set_thread("M8", 1.25, 3.0)
    assert h.thread_len == 3.0 and "M8 × 1,25 – 3" in h.thread_text()
    pa.routes.clear()
    shorter = pa.evaluate(S, "AL6061", 10).best.unit_cost
    assert shorter < base
    h.set_thread(None)
    assert h.thread is None and h.drill_d == h.diameter


def test_blind_default_thread_length():
    import numpy as np
    from stepmaliyet.recognition import Hole
    h = Hole(5.0, 10.0, np.array([0, 0, 1.0]), np.zeros(3), [])
    h.set_thread("M6")
    assert h.pitch == 1.0 and h.thread_len == 7.0
    h.set_thread("M6", 1.0, 9.5)
    assert h.thread_warning()


# ---------------------------------------------------------------- işlem ağacı
def test_stages_for_shaft(S, shaft):
    from stepmaliyet.stages import build_stages
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    ev = shaft.evaluate(S, "C45", 10)
    st = build_stages(shaft, ev.best, ev)
    kinds = [s.kind for s in st]
    assert kinds[0] == "ham" and kinds[-1] == "son" and "proses" in kinds
    assert all(s.alternatives for s in st if s.kind == "proses")
    if "ara" in kinds:
        ara = st[kinds.index("ara")].shape
        p = GProp_GProps()
        BRepGProp.VolumeProperties_s(ara, p)
        assert p.Mass() == pytest.approx(87051, rel=0.1)


def test_squared_block_route_has_intermediate(S, block):
    from stepmaliyet.stages import build_stages
    ev = block.evaluate(S, "AL6061", 10)
    r = next(r for r in ev.results if r.route.machines == ["FREZE", "DIK"])
    st = [s for s in build_stages(block, r, ev) if s.kind != "op"]
    assert [s.kind for s in st] == ["ham", "proses", "ara", "proses", "son"]
    assert st[2].title == "Freze Sonrası" and st[2].shape is not None


def _vol(shape):
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, p)
    return p.Mass()


def test_op_intermediates_show_holes_only_after_drilling(S, block):
    from stepmaliyet.stages import build_stages, op_shape
    ev = block.evaluate(S, "AL6061", 10)
    r = next(r for r in ev.results if r.route.machines == ["DIK"])
    st = build_stages(block, r, ev)
    ops = [s for s in st if s.kind == "op"]
    proses = next(i for i, s in enumerate(st) if s.kind == "proses")
    assert ops and all(o.parent == proses for o in ops) and st[proses].n_ops == len(ops)
    names = [r.route.ops[o.op_index].name for o in ops]
    k_rough = next(o.op_index for o in ops if r.route.ops[o.op_index].name == "Kaba Boşaltma")
    k_hole = max(o.op_index for o in ops if r.route.ops[o.op_index].holes)
    v_final = _vol(block.geom.shape)
    v_face = _vol(op_shape(block, r.route, 0))
    v_rough = _vol(op_shape(block, r.route, k_rough))
    v_hole = _vol(op_shape(block, r.route, k_hole))
    assert v_face > v_rough > v_final, names       # alın → blok; kaba → cep açık ama delik dolu
    assert v_hole == pytest.approx(v_final, rel=1e-3)   # son delik işleminden sonra bitmiş parça


def test_add_hole_from_face(S):
    from stepmaliyet.recognition import hole_from_face
    from stepmaliyet import threads
    pa = analyse_file(sample("ornek_cepli_blok.step"), S)
    h0 = pa.rec.holes.pop()                     # program tanımamış gibi
    fi = h0.faces[0]
    h = hole_from_face(pa.geom, pa.rec, fi)
    assert h is not None and h not in pa.rec.holes
    assert h.diameter == pytest.approx(h0.diameter) and h.depth == pytest.approx(h0.depth)
    assert threads.guess(h.diameter)[0] == "M8"
    assert threads.guess(8.0)[0] == "M8"         # diş üst çapında modellenmiş delik
    flat = next(f.index for f in pa.geom.faces if f.stype == "plane")  # düzlem: delik değil
    assert hole_from_face(pa.geom, pa.rec, flat) is None


def test_add_corner_from_edge(S):
    from stepmaliyet.recognition import corner_from_edge
    pa = analyse_file(sample("ornek_cepli_blok.step"), S)
    known = {c.edge for c in pa.rec.corners}
    e = next(e for e in pa.geom.edges if e.concavity == "concave" and e.index not in known)
    base = pa.evaluate(S, "AL6061", 10).best.unit_cost
    c = corner_from_edge(pa.geom, pa.rec, e.index)
    assert c and c.keep_sharp and c.user_added
    pa.rec.corners.append(c)
    assert pa.evaluate(S, "AL6061", 10).best.unit_cost > base
    convex = next(e for e in pa.geom.edges if e.concavity == "convex")
    assert corner_from_edge(pa.geom, pa.rec, convex.index) is None


def test_settings_v1_migrates_to_usd_and_new_prices():
    from stepmaliyet.settings import Settings
    from stepmaliyet.prices import default_pricebook
    old = Settings().to_dict()
    old["version"] = 1
    old["currency"] = "TL"
    old["prices"]["usd"] = 35.0
    for m in old["prices"]["materials"]:
        if m["code"] == "AL6061":
            m["price"] = 4.20          # eski varsayılan -> güncellenir
        if m["code"] == "C45":
            m["price"] = 1.33          # kullanıcı değiştirmiş -> korunur
    for e in old["prices"]["extras"]:
        if e["code"] == "ELOKSAL":
            e["name"] = "Eloksal"
    s = Settings.from_dict(old)
    new = default_pricebook()
    assert s.currency == "USD"
    assert s.prices.usd == new.usd
    assert s.prices.materials["AL6061"].price == new.materials["AL6061"].price
    assert s.prices.materials["C45"].price == 1.33
    assert s.prices.extras["ELOKSAL"].name == "Eloksal Kaplama"
    assert Settings().currency == "USD"


def test_cut_plate_for_thick_parts():
    from stepmaliyet.recognition import choose_plate
    from stepmaliyet.settings import Params
    plates = [3, 5, 10, 20, 50, 100, 120, 150, 200]
    p = Params()
    assert choose_plate(155, plates, p) == (155.0, True, 1.1)       # lama 200 yerine kesilmiş 155
    assert choose_plate(20, plates, p) == (20.0, False, 1.0)        # standart tam oturuyor
    p.plate_mode = "standart"
    assert choose_plate(155, plates, p) == (200.0, False, 1.0)
    p.plate_mode = "olcuye"
    assert choose_plate(18, plates, p) == (20.0, True, 1.1)


def test_refresh_stock_follows_plate_mode():
    from importlib import resources
    from stepmaliyet.analysis import analyse_file
    from stepmaliyet.settings import Settings
    S = Settings()
    pa = analyse_file(str(resources.files("stepmaliyet.data.ornekler").joinpath("nist_ctc_01_asme1_ap242-e1.stp")), S)
    assert pa.rec.stock.cut_plate and pa.rec.stock.dims[2] < 200
    cheap = pa.evaluate(S, "AL6061", 10).best.material_cost
    S.params.plate_mode = "standart"
    ev = pa.evaluate(S, "AL6061", 10)
    assert pa.rec.stock.dims[2] == 200 and not pa.rec.stock.cut_plate
    assert ev.best.material_cost > cheap
