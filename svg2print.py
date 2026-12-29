#!/usr/bin/env python3
"""SVG, PDF ve görselleri 3D baskıya hazır, perçinle birleşen ayrı parçalara çevirir.

Kullanım:  python svg2print.py cizim.svg -o cikti
"""
if __name__ == "__main__":
    import guncelle
    guncelle.baslat()        # aşağıdaki kütüphaneler yüklenmeden önce çalışmalı

import argparse
import gzip
import io
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import manifold3d
import numpy as np
import shapely
import svgelements as svg
import trimesh
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import polygonize, unary_union

import gorsel

MM = 25.4 / 96            # svgelements çıktısı 96 dpi pikseldir
MIN_ALAN = 0.5            # mm²; bundan küçük kırıntılar atılır
DESTEK_DUVAR = 0.8        # mm; destek duvarı kalınlığı
DESTEK_ARA = 4.0          # mm; destek duvarları arası (yazıcı bu açıklığı köprüler)
MIN_DUVAR = 1.2           # mm; perçin deliği çevresinde kalması gereken et
PERCIN_ADI = re.compile(r"per[cç]in|rivet", re.I)


class Hata(Exception):
    """Kullanıcıya gösterilecek hata."""


def uyar(mesaj):
    print(f"UYARI: {mesaj}", file=sys.stderr)


@dataclass
class Parca:
    ad: str
    sekil: Polygon
    cizgisel: bool = False   # dolgusuz çizilmiş (lazer kesim tarzı kontur)
    kat: int = 0
    renk: str | None = None  # çizimdeki dolgu rengi, yalnız önizleme için


@dataclass
class Percin:
    x: float
    y: float
    cap: float               # delik çapı (mm)
    etiketli: bool = False
    parcalar: list = field(default_factory=list)
    renk: str | None = None

    @property
    def merkez(self):
        return Point(self.x, self.y)

    @property
    def katlar(self):
        k = [p.kat for p in self.parcalar]
        return min(k), max(k)


# --------------------------------------------------------------- SVG okuma

def yol(eleman):
    """Bütün dönüşümleri (döndürme dahil) noktalara işlenmiş yol."""
    return abs(svg.Path(eleman))


def halkalar(eleman, olcek):
    """Şeklin alt yollarını (Nx2 mm nokta dizisi, kapalı mı) olarak verir."""
    sonuc = []
    for alt in yol(eleman).as_subpaths():
        noktalar, kapali = [], False
        for seg in svg.Path(alt):
            if isinstance(seg, svg.Move):
                noktalar.append(seg.end)
            elif isinstance(seg, svg.Close):
                kapali = True
            elif isinstance(seg, svg.Line):
                noktalar.append(seg.end)
            else:                                        # eğri veya yay
                n = min(200, max(8, math.ceil(seg.length(error=1e-3) * olcek / 0.4)))
                noktalar += [seg.point(i / n) for i in range(1, n + 1)]
        # SVG'de y aşağı, 3D'de yukarı bakar; çevrilmezse model aynalanır.
        d = np.array([(p.x * olcek, -p.y * olcek) for p in noktalar if p is not None])
        if len(d) < 2:
            continue
        if np.hypot(*(d[0] - d[-1])) < 0.01:
            kapali, d = True, d[:-1]
        sonuc.append((d, kapali))
    return sonuc


def sarim(halka, x, y):
    """(x, y) noktasının halkaya göre sarım sayısı."""
    a, b = halka, np.roll(halka, -1, axis=0)
    sol = (b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (x - a[:, 0]) * (b[:, 1] - a[:, 1])
    yukari = (a[:, 1] <= y) & (b[:, 1] > y) & (sol > 0)
    asagi = (a[:, 1] > y) & (b[:, 1] <= y) & (sol < 0)
    return int(yukari.sum()) - int(asagi.sum())


def doldur(noktalar, tek_cift):
    """Halkaları SVG dolgu kuralına göre çokgene çevirir."""
    noktalar = [h for h in noktalar if len(h) >= 3]
    if not noktalar:
        return Polygon()
    cizgiler = unary_union([LineString(np.vstack([h, h[:1]])) for h in noktalar])
    dolu = []
    for yuz in polygonize(cizgiler):
        p = yuz.representative_point()
        w = sum(sarim(h, p.x, p.y) for h in noktalar)
        if (w % 2) if tek_cift else w:
            dolu.append(yuz)
    return unary_union(dolu)


def cokgenler(geo):
    return [g for g in getattr(geo, "geoms", [geo])
            if isinstance(g, Polygon) and g.area >= MIN_ALAN]


def yuvarlak_mi(bolumler):
    """Tek, deliksiz ve daire biçimli mi? (yola çevrilmiş daireler, PDF, görsel)"""
    if len(bolumler) != 1 or bolumler[0].interiors:
        return False
    g = bolumler[0]
    x0, y0, x1, y1 = g.bounds
    en, boy = x1 - x0, y1 - y0
    return abs(en - boy) < 0.05 * max(en, boy) and 4 * math.pi * g.area / g.length**2 > 0.98


def oku(dosya, genislik=None, renk=4, sayfa=1):
    """Desteklenen herhangi bir dosyayı (parçalar, daireler) olarak okur."""
    try:
        veri = Path(dosya).read_bytes()
        if veri[:2] == b"\x1f\x8b":                      # .svgz
            veri = gzip.decompress(veri)
        if b"%PDF-" in veri[:1024]:
            metin, resim, sayfalar, baska = gorsel.pdf_oku(veri, sayfa)
            if sayfalar > 1:
                print(f"Not: PDF {sayfalar} sayfa, {sayfa}. sayfa işleniyor.")
            if baska:
                uyar(f"PDF'deki {baska} yazı/resim nesnesi atlandı, yalnızca çizimler işlendi.")
            if metin:
                return svg_oku(io.StringIO(metin), genislik)
            return gorsel_oku(*resim, genislik, renk)
        if b"<svg" in veri or Path(dosya).suffix.lower() in (".svg", ".svgz"):
            return svg_oku(io.BytesIO(veri), genislik)
        return gorsel_oku(gorsel.ac(veri), None, genislik, renk)
    except (OSError, EOFError, ValueError) as e:
        raise Hata(f"Dosya okunamadı: {e}") from e


def gorsel_oku(im, mm_piksel, genislik, renk):
    parcalar, daireler = [], []
    for ad, k, p in gorsel.parcalara_ayir(im, renk, genislik, mm_piksel):
        p = affinity.scale(p, k, k, origin=(0, 0)).simplify(0.05)
        if yuvarlak_mi([p]):
            daire = daire_yap(p)
            daire.renk = "#" + ad[5:]                    # ad: renk_rrggbb
            daireler.append((daire, len(parcalar), False, [p], ad))
        else:
            parcalar.append(Parca(ad, p, renk="#" + ad[5:]))
    n = len(parcalar) + len(daireler)
    if n > 60:
        uyar(f"Görselden {n} parça çıktı. Fotoğraf yerine düz renkli bir görsel kullanın "
             "veya renk sayısını azaltın.")
    return parcalar, daireler


def daire_yap(p):
    x0, y0, x1, y1 = p.bounds
    return Percin((x0 + x1) / 2, (y0 + y1) / 2, 2 * math.sqrt(p.area / math.pi))


def svg_oku(dosya, genislik=None):
    """SVG'yi (parçalar, daireler) olarak okur; ölçüler mm'dir."""
    try:
        belge = svg.SVG.parse(dosya, reify=True, ppi=96)
    except (OSError, SyntaxError, ValueError) as e:      # ParseError bir SyntaxError'dır
        raise Hata(f"SVG okunamadı: {e}") from e

    elemanlar = []
    for e in belge.elements():
        if isinstance(e, svg.Text):
            uyar("Yazı (<text>) atlandı; çizim programında 'yola dönüştür' yapın.")
        elif isinstance(e, svg.Image):
            uyar("Gömülü resim atlandı; yalnızca vektör şekiller işlenir.")
        elif isinstance(e, svg.Shape) and e.values.get("visibility") != "hidden":
            kutu = yol(e).bbox()
            if kutu:
                elemanlar.append((e, kutu))

    # Sayfayı kaplayan açık renkli dikdörtgen, parça değil zemindir.
    def zemin_mi(e, k):
        return (len(elemanlar) > 1 and isinstance(e, (svg.Rect, svg.Path))
                and belge.width and belge.height
                and k[2] - k[0] >= 0.99 * belge.width and k[3] - k[1] >= 0.99 * belge.height
                and e.fill.value is not None and min(e.fill.red, e.fill.green, e.fill.blue) > 230
                and (isinstance(e, svg.Rect) or
                     sum(isinstance(s, svg.Line) for s in svg.Path(e)) in (3, 4)))

    kalan = [(e, k) for e, k in elemanlar if not zemin_mi(e, k)]
    if len(kalan) < len(elemanlar):
        print("Not: sayfayı kaplayan zemin dikdörtgeni atlandı.")
    if not kalan:
        raise Hata("SVG içinde kullanılabilir şekil bulunamadı.")

    olcek = MM
    if genislik:
        toplam = max(k[2] for _, k in kalan) - min(k[0] for _, k in kalan)
        if toplam <= 0:
            raise Hata("Çizimin genişliği sıfır, ölçeklenemiyor.")
        olcek = genislik / toplam

    parcalar, daireler = [], []
    for e, k in kalan:
        dolgusuz = e.fill.value is None
        etiket = " ".join(str(v) for a, v in e.values.items()
                          if isinstance(a, str) and (a in ("id", "class") or a.endswith("label")))
        en, boy = (k[2] - k[0]) * olcek, (k[3] - k[1]) * olcek
        yuvarlak = isinstance(e, (svg.Circle, svg.Ellipse)) and abs(en - boy) < 0.02 * max(en, boy)
        etiketli = bool(PERCIN_ADI.search(etiket))
        if yuvarlak:
            sekil_dairesi = Percin((k[0] + k[2]) / 2 * olcek, -(k[1] + k[3]) / 2 * olcek,
                                   en, etiketli)

        yollar = halkalar(e, olcek)
        kapali = [h for h, kap in yollar if kap or not dolgusuz]
        geo = doldur(kapali, dolgusuz or e.values.get("fill-rule") == "evenodd")
        # Dolgusuz açık çizgiler, çizgi kalınlığında şerit parçaya dönüşür.
        if dolgusuz and e.stroke.value is not None:
            kalinlik = (e.implicit_stroke_width or 0) * olcek
            acik = [LineString(h).buffer(kalinlik / 2) for h, kap in yollar if not kap]
            geo = unary_union([geo, *acik])

        bolumler = cokgenler(geo.simplify(0.02))
        if not yuvarlak and isinstance(e, svg.Path) and yuvarlak_mi(bolumler):
            yuvarlak, sekil_dairesi = True, daire_yap(bolumler[0])
            sekil_dairesi.etiketli = etiketli
        if etiketli and not yuvarlak:
            uyar(f"'{e.id}' perçin olarak etiketli ama daire değil; parça sayıldı.")
        boya = None if dolgusuz else f"#{e.fill.red:02x}{e.fill.green:02x}{e.fill.blue:02x}"
        if yuvarlak:
            sekil_dairesi.renk = boya
            daireler.append((sekil_dairesi, len(parcalar), dolgusuz, bolumler, e.id))
            continue
        for b in bolumler:
            parcalar.append(Parca(e.id or "parca", b, dolgusuz, renk=boya))
    return parcalar, daireler


# --------------------------------------------------------------- Kurgu

def ustundeki(percin, parcalar):
    """Perçinin içinden geçtiği parçalar (delik önceden çizilmiş olsa bile)."""
    baski = percin.merkez.buffer(percin.cap / 2 + MIN_DUVAR)
    return [p for p in parcalar
            if Polygon(p.sekil.exterior).contains(percin.merkez) and p.sekil.intersects(baski)]


def percin_bagla(percin, parcalar):
    percin.parcalar = ustundeki(percin, parcalar)
    return percin


def kurgula(parcalar, daireler, percin_max=8.0, oto_cap=None):
    """Daireleri perçin/delik/parça olarak ayırır, katları hesaplar, delikleri açar."""
    # Büyük daireler normal parçadır; çizim sırasındaki yerlerine geri konur.
    kucuk = []
    for daire, sira, dolgusuz, bolumler, ad in reversed(daireler):
        if daire.etiketli or daire.cap <= percin_max:
            kucuk.insert(0, (daire, bolumler, dolgusuz, ad))
        else:
            parcalar[sira:sira] = [Parca(ad or "daire", b, dolgusuz, renk=daire.renk) for b in bolumler]

    # Dolgusuz bir kontur başka bir dolgusuz konturun içindeyse deliktir.
    delikler = [p for p in parcalar if p.cizgisel and any(
        q is not p and q.cizgisel and q.sekil.area > p.sekil.area
        and Polygon(q.sekil.exterior).contains(p.sekil) for q in parcalar)]
    parcalar = [p for p in parcalar if not any(p is d for d in delikler)]
    for d in delikler:
        for p in parcalar:
            if p.cizgisel:
                p.sekil = p.sekil.difference(d.sekil)

    percinler, vida = [], []
    for daire, bolumler, dolgusuz, ad in kucuk:
        percin_bagla(daire, parcalar)
        if any(daire.merkez.distance(q.merkez) < 0.3 for q in percinler + vida):
            continue                                     # aynı delik iki kez çizilmiş
        if len(daire.parcalar) >= 2 or (daire.etiketli and daire.parcalar):
            percinler.append(daire)
        elif daire.parcalar:
            vida.append(daire)
        elif daire.etiketli:
            uyar(f"({daire.x:.1f}, {-daire.y:.1f}) mm'deki perçin hiçbir parçaya denk gelmiyor.")
        else:
            parcalar += [Parca(ad or "daire", b, dolgusuz, renk=daire.renk) for b in bolumler]

    if not parcalar:
        raise Hata("Basılacak parça bulunamadı (kapalı veya dolgulu şekil yok).")

    # SVG'de sonra çizilen üsttedir: üst üste binen parçalar katlara ayrılır.
    for i, p in enumerate(parcalar):
        altlar = [q.kat for q in parcalar[:i] if q.sekil.intersection(p.sekil).area > 0.1]
        p.kat = 1 + max(altlar) if altlar else 0

    if oto_cap:
        for i, p in enumerate(parcalar):
            for q in parcalar[:i]:
                ortak = max(cokgenler(p.sekil.intersection(q.sekil)),
                            key=lambda g: g.area, default=None)
                if ortak is None or any(
                        any(r is p for r in v.parcalar) and any(r is q for r in v.parcalar)
                        for v in percinler):
                    continue
                ic = shapely.maximum_inscribed_circle(ortak)
                if ic.length < oto_cap / 2 + MIN_DUVAR:
                    uyar(f"'{q.ad}' ile '{p.ad}' arasında {oto_cap:g} mm perçine yer yok.")
                    continue
                x, y = ic.coords[0]
                percinler.append(percin_bagla(Percin(x, y, oto_cap), parcalar))

    # Kontroller, delikler açılmadan önceki şekle göre yapılır.
    for v in percinler:
        for p in v.parcalar:
            if Polygon(p.sekil.exterior).exterior.distance(v.merkez) < v.cap / 2 + MIN_DUVAR - 0.05:
                uyar(f"'{p.ad}' parçasında perçin deliği kenara çok yakın.")
        if v.cap < 3:
            uyar(f"{v.cap:.1f} mm perçin çok ince, kırılabilir (en az 3 mm önerilir).")
        bas = v.merkez.buffer(bas_capi(v.cap) / 2)
        alt, ust = v.katlar
        for p in parcalar:
            if not any(p is q for q in v.parcalar) and alt - 1 <= p.kat <= ust + 1 \
                    and p.sekil.intersects(bas):
                uyar(f"Perçin başı komşu '{p.ad}' parçasına çarpabilir.")
    for a, v in enumerate(percinler):
        for w in percinler[:a]:
            if v.merkez.distance(w.merkez) < (bas_capi(v.cap) + bas_capi(w.cap)) / 2:
                uyar("İki perçinin başları birbirine değiyor; aralarını açın.")

    for p in parcalar:
        for v in percinler + vida:
            if any(p is q for q in v.parcalar):
                p.sekil = p.sekil.difference(v.merkez.buffer(v.cap / 2, quad_segs=16))
    son = []
    for p in parcalar:
        bolum = cokgenler(p.sekil)
        if len(bolum) != 1:
            uyar(f"'{p.ad}' delikler yüzünden {len(bolum)} parçaya bölündü.")
        for b in bolum:
            son.append(Parca(p.ad, b, p.cizgisel, p.kat, p.renk))
    return son, percinler, len(vida)


# --------------------------------------------------------------- 3D

def bas_capi(cap):
    return max(2 * cap, cap + 3)


def bas_yuksekligi(cap):
    return max(1.2, 0.3 * cap)


def percin_modeli(cap, yigin, bosluk):
    """Baş + mil. Başı tablaya oturur, desteksiz basılır."""
    R, h, r = bas_capi(cap) / 2, bas_yuksekligi(cap), (cap - bosluk) / 2
    boy = h + yigin + bosluk + h                         # baş + parçalar + oynama + pul
    pah = min(0.4, r / 3)
    profil = [(0, 0), (R - 0.4, 0), (R, 0.4), (R, h), (r, h), (r, boy - pah), (r - pah, boy), (0, boy)]
    return trimesh.creation.revolve(np.array(profil), sections=64)


def pul_modeli(cap, bosluk, siki):
    """Milin ucuna sıkı geçen kilit pulu."""
    R, h, r = bas_capi(cap) / 2, bas_yuksekligi(cap), (cap - bosluk + siki) / 2
    profil = [(r, 0), (R - 0.4, 0), (R, 0.4), (R, h), (r, h), (r, 0)]
    return trimesh.creation.revolve(np.array(profil), sections=64)


def prizma(sekil, z0, z1):
    """Çokgeni z0-z1 arasında kabartır; sonuç her zaman kapalı katıdır."""
    sekil = orient(sekil)                                # dış halka artı, delikler eksi yönlü
    halka = [np.asarray(h.coords)[:-1] for h in (sekil.exterior, *sekil.interiors)]
    return manifold3d.Manifold.extrude(manifold3d.CrossSection(halka), z1 - z0).translate((0, 0, z0))


def aga_cevir(kati):
    ag = kati.to_mesh()
    return trimesh.Trimesh(ag.vert_properties[:, :3], ag.tri_verts, process=False)


def destek_sekli(bolge):
    """Bölgeyi taşıyan, elle kırılabilir ince duvarların üstten görünüşü."""
    x0, y0, x1, y1 = bolge.bounds
    n = max(1, math.ceil((x1 - x0 - DESTEK_DUVAR) / DESTEK_ARA))
    xler = np.linspace(x0 + DESTEK_DUVAR, x1 - DESTEK_DUVAR, n + 1)
    duvar = [box(x - DESTEK_DUVAR / 2, y0, x + DESTEK_DUVAR / 2, y1) for x in xler]
    orta = (y0 + y1) / 2                                 # duvarları birbirine bağlar
    duvar.append(box(x0, orta - DESTEK_DUVAR / 2, x1, orta + DESTEK_DUVAR / 2))
    return bolge.intersection(unary_union(duvar))


def destekler(katilar):
    """Altı boş kalan yerler için (çokgen, z0, z1) destekleri üretir.

    Her destek, altındaki en yakın katıdan (yoksa tabladan) başlar.
    """
    sonuc = []
    for sekil, z0, _ in katilar:
        if z0 <= 0:
            continue
        alttakiler = sorted((k for k in katilar if k[1] < z0 and k[0].intersects(sekil)),
                            key=lambda k: -k[2])
        bos = sekil
        for alt, _, ust in [*alttakiler, (sekil, 0, 0)]:
            bolge = bos.intersection(alt)
            bos = bos.difference(alt)
            if ust >= z0:
                continue                                 # doğrudan bunun üstünde duruyor
            for b in cokgenler(bolge.buffer(-0.3).buffer(0.3)):
                for d in cokgenler(destek_sekli(b)):
                    sonuc.append((d, ust, z0))
    return sonuc


def destekli_montaj(parcalar, percinler, kalinlik):
    """Birleşik halin tek katı modeli; havada kalan yerlerin altı desteklidir."""
    katilar = [(p.sekil, p.kat * kalinlik, (p.kat + 1) * kalinlik) for p in parcalar]
    for v in percinler:
        alt, ust = v.katlar
        z0, z1, h = alt * kalinlik, (ust + 1) * kalinlik, bas_yuksekligi(v.cap)
        katilar.append((v.merkez.buffer(v.cap / 2 + 0.05), z0, z1))
        bas = v.merkez.buffer(bas_capi(v.cap) / 2)
        katilar.append((bas, z1, z1 + h))
        if z0 > 0:                                       # en alttaki baş tablaya girmesin
            katilar.append((bas, max(0, z0 - h), z0))
    destek = destekler(katilar)
    govde = manifold3d.Manifold.batch_boolean(
        [prizma(*k) for k in katilar + destek], manifold3d.OpType.Add)
    return aga_cevir(govde), len(destek)


def dosya_adi(ad):
    return re.sub(r"[^\w-]+", "_", ad).strip("_")[:40] or "parca"


def tablaya_diz(modeller, tabla, ara=4.0):
    """Modelleri raf düzeninde dizer; tabla başına bir liste döndürür."""
    tablalar, x, y, raf = [[]], 0.0, 0.0, 0.0
    for ad, m in sorted(modeller, key=lambda t: -t[1].extents[1]):
        en, boy = m.extents[:2]
        if max(en, boy) > tabla:
            uyar(f"'{ad}' ({en:.0f}x{boy:.0f} mm) {tabla:g} mm tablaya sığmıyor.")
        if x and x + en > tabla:
            x, y, raf = 0.0, y + raf + ara, 0.0
        if y and y + boy > tabla:
            tablalar.append([])
            x = y = raf = 0.0
        k = m.copy()
        k.apply_translation([x - m.bounds[0][0], y - m.bounds[0][1], -m.bounds[0][2]])
        tablalar[-1].append((ad, k))
        x, raf = x + en + ara, max(raf, boy)
    return tablalar


def yaz_3mf(modeller, yol):
    sahne = trimesh.Scene()
    for ad, m in modeller:
        m.units = "mm"
        sahne.add_geometry(m, node_name=ad, geom_name=ad)
    sahne.export(str(yol))


def uret(dosya, cikti, kalinlik=3.0, genislik=None, bosluk=0.4, siki=0.1,
         percin_max=8.0, oto_cap=None, tabla=220.0, renk=4, sayfa=1):
    """Bütün akış: çizim -> STL dosyaları + tabla ve montaj 3MF'leri."""
    parcalar, percinler, delik = kurgula(*oku(dosya, genislik, renk, sayfa), percin_max, oto_cap)
    for v in percinler:
        if v.cap - bosluk < 1:
            raise Hata(f"{v.cap:.2f} mm perçin bu boşlukla basılamayacak kadar ince; "
                       "genişliği artırın.")

    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    adet, tekil = [], {}

    for i, p in enumerate(parcalar, 1):
        ad = f"parca_{i:02d}_{dosya_adi(p.ad)}"
        m = aga_cevir(prizma(p.sekil, 0, kalinlik))
        tekil[ad] = [m, 1]
        adet.append((ad, m))

    for i, v in enumerate(percinler, 1):
        alt, ust = v.katlar
        yigin = (ust - alt + 1) * kalinlik
        for ad, m in ((f"percin_d{v.cap:.1f}_L{yigin:g}", percin_modeli(v.cap, yigin, bosluk)),
                      (f"pul_d{v.cap:.1f}", pul_modeli(v.cap, bosluk, siki))):
            tekil.setdefault(ad, [m, 0])[1] += 1
            adet.append((f"{ad}_{i:02d}", m))

    montaj, destek = destekli_montaj(parcalar, percinler, kalinlik)
    bozuk = [ad for ad, (m, _) in [*tekil.items(), ("montaj_destekli", (montaj, 1))]
             if not (m.is_watertight and m.volume > 0)]
    if bozuk:
        uyar(f"Kapalı katı olmayan model: {', '.join(bozuk)}. Dilimleyicide onarın.")

    print(f"{len(parcalar)} parça, {len(percinler)} perçin, {delik} düz delik:")
    for ad, (m, n) in tekil.items():
        m.export(str(cikti / f"{ad}.stl"))
        print(f"  {ad}.stl  x{n}  ({' x '.join(f'{b:.1f}' for b in m.extents)} mm)")
    tablalar = tablaya_diz(adet, tabla)
    for i, t in enumerate(tablalar, 1):
        yaz_3mf(t, cikti / f"tabla_{i}.3mf")
    yaz_3mf([("montaj_destekli", montaj)], cikti / "montaj_destekli.3mf")
    print(f"  tabla_1..{len(tablalar)}.3mf  (baskıya dizilmiş)\n"
          f"  montaj_destekli.3mf  (birleşik tek parça, {destek} destek; perçinler dönmez)\n"
          f"Klasör: {cikti}")
    return parcalar, percinler, adet, montaj


def pozitif(s):
    d = float(s)
    if not (math.isfinite(d) and d > 0):
        raise argparse.ArgumentTypeError("sıfırdan büyük olmalı")
    return d


def negatif_degil(s):
    return 0.0 if float(s) == 0 else pozitif(s)


def sayi(s):
    n = int(s)
    if n < 1:
        raise argparse.ArgumentTypeError("en az 1 olmalı")
    return n


def main(argv=None):
    a = argparse.ArgumentParser(
        description="SVG, PDF ve görsellerden perçinli, 3D basılabilir parçalar üretir.",
        epilog="--guncelleme-yok: açılıştaki güncelleme ve kütüphane kurulumunu atlar.")
    a.add_argument("dosya", help="SVG, PDF, PNG, JPG, WEBP, HEIC, GIF, BMP, TIFF...")
    a.add_argument("-o", "--cikti", default="cikti", help="çıktı klasörü (varsayılan: cikti)")
    a.add_argument("-k", "--kalinlik", type=pozitif, default=3.0, help="parça kalınlığı mm (3)")
    a.add_argument("-g", "--genislik", type=pozitif, help="çizimi bu toplam genişliğe ölçekle (mm)")
    a.add_argument("--bosluk", type=negatif_degil, default=0.4, help="mil-delik boşluğu, çapta mm (0.4)")
    a.add_argument("--siki", type=negatif_degil, default=0.1, help="pul-mil boşluğu, çapta mm (0.1)")
    a.add_argument("--percin-max", type=negatif_degil, default=8.0,
                   help="bu çapa kadar daireler perçin/delik sayılır (8); 0: yalnız etiketliler")
    a.add_argument("--oto-percin", type=pozitif, metavar="CAP",
                   help="perçinsiz üst üste binen parçalara bu çapta perçin ekle")
    a.add_argument("--tabla", type=pozitif, default=220.0, help="yazıcı tablası kenarı mm (220)")
    a.add_argument("--renk", type=sayi, default=4, help="görselde ayrılacak en çok renk (4)")
    a.add_argument("--sayfa", type=sayi, default=1, help="işlenecek PDF sayfası (1)")
    s = a.parse_args(argv)
    try:
        uret(s.dosya, s.cikti, s.kalinlik, s.genislik, s.bosluk, s.siki,
             s.percin_max, s.oto_percin, s.tabla, s.renk, s.sayfa)
    except Hata as e:
        sys.exit(f"HATA: {e}")
    except OSError as e:
        sys.exit(f"HATA: '{s.cikti}' klasörüne yazılamadı: {e}")


if __name__ == "__main__":
    main()
