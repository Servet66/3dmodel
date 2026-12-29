import manifold3d
import numpy as np
import pytest
import trimesh

import svg2print as s


def calistir(tmp_path, icerik, **kw):
    f = tmp_path / "a.svg"
    f.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" '
                 f'viewBox="0 0 100 100">{icerik}</svg>')
    return s.uret(f, tmp_path / "c", **kw)


IKI = '<rect id="a" x="10" y="10" width="40" height="20"/><rect id="b" x="35" y="10" width="40" height="20"/>'
DAIRE = '<circle cx="42.5" cy="20" r="2.5"/>'


def test_percinli_iki_parca(tmp_path):
    parcalar, percinler, adet, montaj = calistir(tmp_path, IKI + DAIRE)
    assert [p.kat for p in parcalar] == [0, 1]
    assert len(percinler) == 1 and percinler[0].cap == pytest.approx(5, abs=.01)
    for p in parcalar:
        assert p.sekil.area == pytest.approx(800 - np.pi * 2.5**2, abs=.1)
    # Diskteki her dosya kapalı katı ve z=0'da olmalı
    stl = list((tmp_path / "c").glob("*.stl"))
    assert len(stl) == 4
    for f in stl:
        m = trimesh.load(f)
        assert m.is_watertight and m.volume > 0 and m.bounds[0][2] == pytest.approx(0)
    mil = dict(adet)["percin_d5.0_L6_01"]
    assert mil.extents[2] == pytest.approx(1.5 + 6 + .4 + 1.5)


def desteksiz_alan(m, z):
    """z düzeyinde başlayan malzemenin, altındaki malzemeden 2 mm'den uzak kısmı."""
    k = manifold3d.Manifold(manifold3d.Mesh(m.vertices.astype("f4"), m.faces.astype("u4")))
    alt = k.slice(z - .05).offset(2.1, manifold3d.JoinType.Round)
    return (k.slice(z + .05) - alt).area()


KOPRU = ('<rect id="a" x="0" y="0" width="20" height="20"/><rect id="b" x="60" y="0" width="20" height="20"/>'
         '<rect id="k" x="5" y="5" width="70" height="10"/>')


@pytest.mark.parametrize("icerik", [IKI + DAIRE, KOPRU,
    KOPRU + '<rect x="60" y="0" width="20" height="30"/>'])
def test_montajda_havada_yer_kalmaz(tmp_path, icerik):
    parcalar, _, _, m = calistir(tmp_path, icerik)
    assert m.is_watertight and m.bounds[0][2] == pytest.approx(0)
    for kat in {p.kat for p in parcalar} - {0}:
        assert desteksiz_alan(m, kat * 3) < 0.1
    assert len(list(trimesh.load(tmp_path / "c/montaj_destekli.3mf").geometry)) == 1


def test_tabla_3mf_ayri_nesneler_ve_cakismaz(tmp_path):
    calistir(tmp_path, IKI + DAIRE)
    g = list(trimesh.load(tmp_path / "c/tabla_1.3mf").dump())
    assert len(g) == 4
    for i, a in enumerate(g):
        for b in g[:i]:
            assert (a.bounds[1][:2] < b.bounds[0][:2]).any() or (b.bounds[1][:2] < a.bounds[0][:2]).any()


def test_aynalanmaz_ve_olcek(tmp_path):
    p, *_ = calistir(tmp_path, '<path d="M0 0h40v10h-30v30h-10z"/>', genislik=80)
    x0, y0, x1, y1 = p[0].sekil.bounds
    assert x1 - x0 == pytest.approx(80, abs=.01)
    assert p[0].sekil.contains(s.Point(70, -5))          # uzun kol yukarıda sağda


@pytest.mark.parametrize("kural,alan", [("evenodd", 300), ("nonzero", 400)])
def test_dolgu_kurali(tmp_path, kural, alan):
    p, *_ = calistir(tmp_path, f'<path fill-rule="{kural}" d="M0 0h20v20h-20z M5 5h10v10h-10z"/>')
    assert p[0].sekil.area == pytest.approx(alan, abs=.1)


def test_cizgisel_ic_kontur_deliktir(tmp_path):
    st = 'fill="none" stroke="red"'
    p, *_ = calistir(tmp_path, f'<rect {st} width="20" height="20"/><rect {st} x="5" y="5" width="10" height="10"/>')
    assert len(p) == 1 and p[0].sekil.area == pytest.approx(300, abs=.1)


def test_onceden_delinmis_parcalar(tmp_path):
    d = '<path fill-rule="evenodd" d="M%d 10h40v20h-40z M40 17.5h5v5h-5z"/>'
    p, v, *_ = calistir(tmp_path, d % 10 + d % 35 + DAIRE)
    assert len(p) == 2 and len(v) == 1


def test_tek_parcada_daire_duz_deliktir(tmp_path):
    p, v, *_ = calistir(tmp_path, '<rect width="30" height="30"/><circle cx="15" cy="15" r="2"/>')
    assert len(p) == 1 and not v and len(p[0].sekil.interiors) == 1


def test_oto_percin(tmp_path):
    _, v, *_ = calistir(tmp_path, IKI, oto_cap=4)
    assert len(v) == 1 and len(v[0].parcalar) == 2


def test_buyuk_daire_sirasini_korur(tmp_path):
    p, *_ = calistir(tmp_path, '<rect id="r1" width="40" height="40"/><circle id="c" cx="20" cy="20" r="15"/>'
                               '<rect id="r2" x="15" y="15" width="40" height="10"/>')
    assert [(q.ad, q.kat) for q in p] == [("r1", 0), ("c", 1), ("r2", 2)]


def test_zemin_ve_acik_cizgi(tmp_path):
    p, *_ = calistir(tmp_path, '<rect width="100" height="100" fill="white"/>'
                               '<path fill="none" stroke="black" stroke-width="4" d="M10 10h50"/>')
    assert len(p) == 1 and p[0].sekil.bounds[3] - p[0].sekil.bounds[1] == pytest.approx(4, abs=.05)


@pytest.mark.parametrize("icerik", ["", "<text>x</text>", "<rect"])
def test_bos_veya_bozuk_svg_acik_hata(tmp_path, icerik):
    with pytest.raises(s.Hata):
        calistir(tmp_path, icerik)


@pytest.mark.parametrize("sekil", ['<rect %s width="40" height="10"/>', '<path %s d="M0 0h40v10h-40z"/>',
                                   '<g %s><rect width="40" height="10"/></g>'])
def test_donusumler_uygulanir(tmp_path, sekil):
    p, *_ = calistir(tmp_path, sekil % 'transform="translate(50 10) rotate(90) scale(2)"')
    x0, y0, x1, y1 = p[0].sekil.bounds
    assert (x0, y0, x1, y1) == pytest.approx((30, -90, 50, -10), abs=.02)


@pytest.mark.parametrize("sekil", ['<line x1="0" y1="0" x2="30" y2="0" %s/>', '<path d="M0 0h30" %s/>'])
def test_cizgi_kalinligi_dondurulunce_korunur(tmp_path, sekil):
    p, *_ = calistir(tmp_path, sekil % 'fill="none" stroke="red" stroke-width="2" transform="translate(50 10) rotate(90) scale(2)"')
    x0, _, x1, _ = p[0].sekil.bounds
    assert x1 - x0 == pytest.approx(4, abs=.05)


def test_montaj_testi_desteksizi_yakalar(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "destekler", lambda k: [])
    *_, m = calistir(tmp_path, KOPRU)
    assert desteksiz_alan(m, 3) > 100
