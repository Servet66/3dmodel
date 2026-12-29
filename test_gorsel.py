import gzip
import io

import pytest
from PIL import Image, ImageDraw

import svg2print as s


def cizim(kip="RGB", zemin="white"):
    """Kırmızı 600x300 levha, içinde mavi kare ve zemine açılan delik."""
    im = Image.new(kip, (800, 500), zemin)
    d = ImageDraw.Draw(im)
    d.rectangle((100, 100, 699, 399), fill="red")
    d.rectangle((150, 150, 349, 349), fill="blue")
    d.rectangle((450, 200, 549, 299), fill=zemin)
    return im


def kaydet(im, yol, tur, **kw):
    im.save(yol, tur, **kw)
    return yol


@pytest.mark.parametrize("tur", ["PNG", "JPEG", "WEBP", "BMP", "GIF", "TIFF", "HEIF", "AVIF", "TGA", "PPM"])
def test_gorsel_turleri(tmp_path, tur):
    # Uzantı bilerek yanlış: tür içerikten anlaşılmalı
    f = kaydet(cizim(), tmp_path / "x.veri", tur)
    p, d = s.oku(f, genislik=60)
    assert len(p) == 2 and not d
    levha, kare = p
    assert levha.sekil.area == pytest.approx(60 * 30 - 100, rel=.02) and len(levha.sekil.interiors) == 1
    assert kare.sekil.area == pytest.approx(400, rel=.02)
    kat, *_ = s.kurgula(p, d)
    assert [q.kat for q in kat] == [0, 1]
    # Aynalanmamış: mavi kare solda
    assert kare.sekil.centroid.x < levha.sekil.centroid.x


def test_saydam_zemin_beyaz_sekli_korur(tmp_path):
    im = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    ImageDraw.Draw(im).rectangle((100, 100, 299, 199), fill="white")
    p, _ = s.oku(kaydet(im, tmp_path / "a.png", "PNG"))
    x0, y0, x1, y1 = p[0].sekil.bounds
    assert len(p) == 1 and (x1 - x0, y1 - y0) == pytest.approx((100, 50), abs=.5)


def test_yan_yana_renkler_ayni_katta(tmp_path):
    im = Image.new("RGB", (900, 500), "white")
    d = ImageDraw.Draw(im)
    for i, r in enumerate(("red", "green", "blue")):
        d.polygon([(100 + 200 * i, 100), (300 + 200 * i, 100), (330 + 200 * i, 400), (130 + 200 * i, 400)], fill=r)
    p, v, _ = s.kurgula(*s.oku(kaydet(im, tmp_path / "a.png", "PNG")))
    assert [q.kat for q in p] == [0, 0, 0]


def test_gorselde_daire_deliktir(tmp_path):
    im = Image.new("RGB", (800, 500), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((100, 100, 699, 399), fill="red")
    d.ellipse((380, 230, 420, 270), fill="black")
    p, _, delik = s.kurgula(*s.oku(kaydet(im, tmp_path / "a.png", "PNG")))
    assert len(p) == 1 and delik == 1


def test_bos_ve_taninmayan(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("merhaba")
    for yol in (f, kaydet(Image.new("RGB", (50, 50), "white"), tmp_path / "b.png", "PNG"), tmp_path / "yok"):
        with pytest.raises(s.Hata):
            s.oku(yol)


def test_svgz(tmp_path):
    f = tmp_path / "a.svgz"
    f.write_bytes(gzip.compress(b'<svg xmlns="http://www.w3.org/2000/svg" width="10mm" height="10mm" '
                                b'viewBox="0 0 10 10"><rect width="4" height="4"/></svg>'))
    assert s.oku(f)[0][0].sekil.area == pytest.approx(16, abs=.01)


def test_pdf_vektor_percinli_ve_olculu(tmp_path):
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    c = canvas.Canvas(str(tmp_path / "a.pdf"), pagesize=(300, 300))
    mm = 72 / 25.4
    c.setFillColorRGB(1, 1, 1)
    c.rect(0, 0, 300, 300, stroke=0, fill=1)             # beyaz zemin
    c.setFillColorRGB(1, 0, 0)
    c.saveState()
    c.scale(mm, mm)
    c.rect(10, 10, 40, 20, stroke=0, fill=1)
    c.setFillColorRGB(0, 0, 1)
    c.rect(35, 10, 40, 20, stroke=0, fill=1)
    c.setFillColorRGB(0, 0, 0)
    c.circle(42.5, 20, 2.5, stroke=0, fill=1)
    c.restoreState()
    c.showPage()
    c.drawString(100, 100, "x")
    c.showPage()
    c.save()
    p, v, _ = s.kurgula(*s.oku(tmp_path / "a.pdf"))
    assert [q.kat for q in p] == [0, 1] and len(v) == 1
    assert v[0].cap == pytest.approx(5, abs=.05)
    x0, y0, x1, y1 = p[0].sekil.bounds
    assert (x1 - x0, y1 - y0) == pytest.approx((40, 20), abs=.02)
    with pytest.raises(s.Hata, match="sayfa"):
        s.oku(tmp_path / "a.pdf", sayfa=3)


def test_taranmis_pdf_gercek_olcude(tmp_path):
    f = kaydet(cizim(), tmp_path / "a.pdf", "PDF", resolution=254)     # 10 piksel = 1 mm
    p, _ = s.oku(f)
    x0, _, x1, _ = p[0].sekil.bounds
    assert len(p) == 2 and x1 - x0 == pytest.approx(60, abs=.5)
