"""Piksel görselleri renk bölgelerine, PDF sayfalarını SVG'ye çevirir."""
import ctypes
import io

import contourpy
import numpy as np
import pypdfium2 as pdfium
import pypdfium2.raw as pdf
from PIL import Image, ImageFilter, ImageOps
from shapely.geometry import Polygon
from shapely.ops import unary_union

try:
    import pillow_heif
    pillow_heif.register_heif_opener()                   # iPhone fotoğrafları (HEIC)
except ImportError:
    pass

KENAR = 1400              # işlenen görselin uzun kenarı (piksel)
UZUNLUK = 100.0           # genişlik verilmezse uzun kenar (mm)


def ac(veri):
    """Bayt dizisini Pillow görseline çevirir; tanınmazsa ValueError verir."""
    try:
        im = Image.open(io.BytesIO(veri))
        return ImageOps.exif_transpose(im).convert("RGBA")
    except (OSError, SyntaxError, Image.DecompressionBombError) as e:
        raise ValueError(f"dosya türü tanınmadı veya görsel bozuk ({e})") from e


def etiketle(im, renk_sayisi):
    """Her piksele bir renk numarası verir; 0 zemindir."""
    saydam = np.asarray(im.getchannel("A")) < 128
    q = im.convert("RGB").quantize(48, dither=Image.Dither.NONE)
    palet = np.array(q.getpalette(), int).reshape(-1, 3)
    dizin = np.asarray(q)
    sayi = np.bincount(dizin[~saydam], minlength=len(palet))

    def uzak(c, digerleri, esik):
        return all(np.linalg.norm(palet[c] - palet[d]) > esik for d in digerleri)

    zemin = []
    if not saydam.any():
        cerceve = np.concatenate([dizin[0], dizin[-1], dizin[:, 0], dizin[:, -1]])
        n = np.bincount(cerceve, minlength=len(palet))
        aday = int(n.argmax())
        yakin = [c for c in range(len(palet)) if not uzak(c, [aday], 40)]
        if n[yakin].sum() >= 0.5 * n.sum():              # kenarların çoğu aynı renk
            zemin = [aday]
    secilen = []
    for c in map(int, np.argsort(-sayi)):
        if len(secilen) < renk_sayisi and sayi[c] > 0.002 * dizin.size \
                and uzak(c, zemin + secilen, 60):
            secilen.append(c)
    merkez = zemin + secilen
    if not secilen:
        raise ValueError("görselde zeminden ayrılan bir şekil bulunamadı")
    tablo = np.array([np.argmin([np.linalg.norm(p - palet[m]) for m in merkez]) for p in palet])
    etiket = tablo[dizin] + (0 if zemin else 1)
    etiket[saydam] = 0
    adlar = ["renk_%02x%02x%02x" % tuple(palet[c]) for c in secilen]
    # Kenar yumuşatmadan kalan ince ara renkleri çoğunluğa kat.
    duzgun = Image.fromarray(etiket.astype(np.uint8)).filter(ImageFilter.ModeFilter(5))
    return np.asarray(duzgun), adlar


def bolgeler(maske):
    """Doğru/yanlış maskesinin kenarı yumuşatılmış çokgenleri (piksel, y yukarı)."""
    g = Image.fromarray(np.pad(maske, 3).astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(1.2))
    uretec = contourpy.contour_generator(z=np.asarray(g, float), fill_type="OuterOffset")
    sonuc = []
    for nokta, bas in zip(*uretec.filled(127.5, 1e9)):
        halka = [nokta[a:b] * (1, -1) for a, b in zip(bas[:-1], bas[1:])]
        sonuc.append(Polygon(halka[0], halka[1:]).buffer(0))
    return unary_union(sonuc)


def parcalara_ayir(im, renk_sayisi=4, genislik=None, mm_piksel=None):
    """Görseli [(ad, çokgen)] listesine çevirir; alttaki parça önce gelir.

    Bir rengin içinde kalan başka renkler, SVG'deki gibi onun üstüne konmuş sayılır.
    """
    oran = KENAR / max(im.size)
    boyut = [max(1, round(k * oran)) for k in im.size]
    im = im.resize(boyut, Image.Resampling.LANCZOS)
    etiket, adlar = etiketle(im, renk_sayisi)
    on_plan = bolgeler(etiket > 0)
    if on_plan.is_empty:
        raise ValueError("görselde zeminden ayrılan bir şekil bulunamadı")
    x0, y0, x1, y1 = on_plan.bounds
    if genislik:
        k = genislik / (x1 - x0)
    else:
        k = mm_piksel / oran if mm_piksel else UZUNLUK / max(x1 - x0, y1 - y0)

    en_az = max(2.0 / k**2, 0.0005 * on_plan.area)       # daha küçük lekeler basılmaz
    ince = 0.25 / k
    adaylar = []
    for no, ad in enumerate(adlar, 1):
        b = bolgeler(etiket == no)
        b = b.buffer(-ince).buffer(ince)                 # yarım mm'den ince kıymıkları at
        for p in getattr(b, "geoms", [b]):
            if p.area >= en_az:
                adaylar.append((ad, Polygon(p.exterior).intersection(on_plan)))
    adaylar.sort(key=lambda a: -a[1].area)

    sonuc = []
    for ad, p in adaylar:
        for _, alt in sonuc:
            # İç içe değil yan yana duran komşular üst üste binmemeli.
            if p.intersects(alt) and p.intersection(alt).area < 0.8 * p.area:
                p = p.difference(alt.buffer(0.1 / k))
        for g in getattr(p, "geoms", [p]):
            if isinstance(g, Polygon) and g.area >= en_az:
                sonuc.append((ad, g))
    return [(ad, k, p) for ad, p in sonuc]


# --------------------------------------------------------------- PDF

def _yollar(sayi, al, donusum):
    """Sayfadaki (ve iç içe formlardaki) çizimleri SVG <path> olarak üretir."""
    baska = 0
    satirlar = []
    for i in range(sayi):
        o = al(i)
        m = pdf.FS_MATRIX()
        pdf.FPDFPageObj_GetMatrix(o, m)
        d = f"{donusum} matrix({m.a} {m.b} {m.c} {m.d} {m.e} {m.f})"
        tur = pdf.FPDFPageObj_GetType(o)
        if tur == pdf.FPDF_PAGEOBJ_FORM:
            ic, b = _yollar(pdf.FPDFFormObj_CountObjects(o),
                            lambda j, o=o: pdf.FPDFFormObj_GetObject(o, j), d)
            satirlar += ic
            baska += b
            continue
        if tur != pdf.FPDF_PAGEOBJ_PATH:
            baska += 1
            continue
        yol, bekleyen = [], []
        for j in range(pdf.FPDFPath_CountSegments(o)):
            s = pdf.FPDFPath_GetPathSegment(o, j)
            x, y = ctypes.c_float(), ctypes.c_float()
            pdf.FPDFPathSegment_GetPoint(s, x, y)
            t, n = pdf.FPDFPathSegment_GetType(s), f"{x.value} {y.value}"
            if t == pdf.FPDF_SEGMENT_BEZIERTO:
                bekleyen.append(n)
                if len(bekleyen) == 3:
                    yol.append("C" + " ".join(bekleyen))
                    bekleyen = []
            else:
                yol.append(("M" if t == pdf.FPDF_SEGMENT_MOVETO else "L") + n)
            if pdf.FPDFPathSegment_GetClose(s):
                yol.append("Z")
        kural, cizgi = ctypes.c_int(), ctypes.c_int()
        pdf.FPDFPath_GetDrawMode(o, kural, cizgi)
        if not (kural.value or cizgi.value):
            continue                                     # görünmez (kırpma) yolu
        r, g, b, a = (ctypes.c_uint() for _ in range(4))
        pdf.FPDFPageObj_GetFillColor(o, r, g, b, a)
        w = ctypes.c_float()
        pdf.FPDFPageObj_GetStrokeWidth(o, w)
        satirlar.append(
            f'<path transform="{d}" d="{" ".join(yol)}" '
            f'fill="{f"rgb({r.value},{g.value},{b.value})" if kural.value else "none"}" '
            f'fill-rule="{"evenodd" if kural.value == pdf.FPDF_FILLMODE_ALTERNATE else "nonzero"}" '
            f'stroke="{"black" if cizgi.value else "none"}" stroke-width="{w.value}"/>')
    return satirlar, baska


def pdf_oku(veri, sayfa_no=1):
    """(svg metni, None) veya çizim yoksa (None, (görsel, mm/piksel)) ve sayfa bilgisi."""
    try:
        belge = pdfium.PdfDocument(veri)
    except pdfium.PdfiumError as e:
        raise ValueError(f"PDF açılamadı; bozuk veya parolalı olabilir ({e})") from e
    try:
        if not 1 <= sayfa_no <= len(belge):
            raise ValueError(f"PDF {len(belge)} sayfa; {sayfa_no}. sayfa yok")
        sayfa = belge[sayfa_no - 1]
        x0, y0, x1, y1 = sayfa.get_bbox()
        satirlar, baska = _yollar(pdf.FPDFPage_CountObjects(sayfa),
                                  lambda i: pdf.FPDFPage_GetObject(sayfa, i),
                                  f"matrix(1 0 0 -1 {-x0} {y1})")
        if satirlar:
            en, boy = x1 - x0, y1 - y0
            metin = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{en}pt" height="{boy}pt" '
                     f'viewBox="0 0 {en} {boy}">{"".join(satirlar)}</svg>')
            return metin, None, len(belge), baska
        dpi = 200
        im = sayfa.render(scale=dpi / 72).to_pil().convert("RGBA")
        return None, (im, 25.4 / dpi), len(belge), 0
    finally:
        belge.close()
