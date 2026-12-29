#!/usr/bin/env python3
"""svg2print için basit pencere:  python arayuz.py [cizim.svg|pdf|png...]"""
import contextlib
import io
import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

try:
    if __name__ == "__main__":
        import guncelle
        guncelle.baslat()    # aşağıdaki kütüphaneler yüklenmeden önce çalışmalı
except SystemExit as e:
    if isinstance(e.code, str):                          # terminalsiz açılışta da görünsün
        from tkinter import messagebox
        tk.Tk().withdraw()
        messagebox.showerror("svg2print", e.code)
    raise

import svg2print as s

RENKLER = ["#4a6fa5", "#e0a030", "#b04040", "#4f9d69", "#8a63b0", "#3aa6a6", "#c0678f"]

UZANTILAR = " ".join(f"*.{u}" for u in (
    "svg svgz pdf png jpg jpeg jfif webp heic heif avif gif bmp tif tiff ico tga psd jp2 ppm").split())

# anahtar, etiket, varsayılan, boş bırakılabilir mi, sıfır olabilir mi
AYARLAR = [
    ("kalinlik", "Parça kalınlığı (mm)", "3", False, False),
    ("genislik", "Toplam genişlik (mm, boş: çizimdeki)", "", True, False),
    ("percin_max", "En büyük perçin çapı (mm)", "8", False, True),
    ("oto_cap", "Otomatik perçin çapı (mm, boş: kapalı)", "", True, False),
    ("bosluk", "Mil-delik boşluğu (mm)", "0.4", False, True),
    ("siki", "Pul-mil boşluğu (mm)", "0.1", False, True),
    ("tabla", "Yazıcı tablası kenarı (mm)", "220", False, False),
    ("renk", "Görseldeki en çok renk", "4", False, False),
    ("sayfa", "PDF sayfası", "1", False, False),
]


class Arayuz(ttk.Frame):
    def __init__(self, pencere):
        super().__init__(pencere, padding=10)
        pencere.title("svg2print")
        pencere.minsize(820, 560)
        self.pack(fill="both", expand=True)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self.dosya, self.cikti = tk.StringVar(), tk.StringVar()
        self.alan = {a: tk.StringVar(value=v) for a, _, v, _, _ in AYARLAR}
        self.kurgu = [], []

        sol = ttk.Frame(self)
        sol.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        for etiket, degisken, komut in (("Çizim (SVG, PDF, görsel)", self.dosya, self.dosya_sec),
                                        ("Çıktı klasörü", self.cikti, self.klasor_sec)):
            ttk.Label(sol, text=etiket).pack(anchor="w")
            satir = ttk.Frame(sol)
            satir.pack(fill="x", pady=(0, 8))
            ttk.Entry(satir, textvariable=degisken, width=30).pack(side="left", fill="x", expand=True)
            ttk.Button(satir, text="Seç…", command=komut).pack(side="left", padx=(4, 0))
        for anahtar, etiket, *_ in AYARLAR:
            satir = ttk.Frame(sol)
            satir.pack(fill="x", pady=3)
            ttk.Label(satir, text=etiket).pack(side="left")
            ttk.Entry(satir, textvariable=self.alan[anahtar], width=7).pack(side="right", padx=(8, 0))
        ttk.Button(sol, text="Önizle", command=self.onizle).pack(fill="x", pady=(8, 4))
        ttk.Button(sol, text="Dosyaları üret", command=self.uret).pack(fill="x")
        self.ac = ttk.Button(sol, text="Çıktı klasörünü aç", command=self.klasor_ac, state="disabled")
        self.ac.pack(fill="x", pady=4)

        self.tuval = tk.Canvas(self, bg="white", highlightthickness=1, highlightbackground="#bbb")
        self.tuval.grid(row=0, column=1, sticky="nsew")
        self.tuval.bind("<Configure>", lambda _: self.ciz())
        self.kayit = tk.Text(self, height=7, state="disabled", wrap="word")
        self.kayit.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.yaz("Bir SVG, PDF veya görsel seçin.")

    # ---- dosya seçimi
    def dosya_sec(self):
        yol = filedialog.askopenfilename(filetypes=[
            ("Çizim ve görseller", UZANTILAR), ("Tüm dosyalar", "*")])
        if yol:
            self.dosya_ayarla(yol)

    def dosya_ayarla(self, yol):
        yol = Path(yol).resolve()
        self.dosya.set(str(yol))
        self.cikti.set(str(yol.with_name(yol.stem + "_cikti")))
        self.onizle()

    def klasor_sec(self):
        yol = filedialog.askdirectory()
        if yol:
            self.cikti.set(yol)

    def klasor_ac(self):
        if sys.platform == "win32":
            os.startfile(self.uretilen)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", self.uretilen])

    # ---- işler
    def ayarlar(self):
        sonuc = {}
        for anahtar, etiket, _, bos, sifir in AYARLAR:
            metin = self.alan[anahtar].get().strip().replace(",", ".")
            if bos and not metin:
                sonuc[anahtar] = None
                continue
            try:
                sonuc[anahtar] = (
                    s.sayi if anahtar in ("renk", "sayfa") else
                    s.negatif_degil if sifir else s.pozitif)(metin)
            except (ValueError, s.argparse.ArgumentTypeError):
                raise s.Hata(f"'{etiket}' için geçerli bir sayı yazın.") from None
        return sonuc

    def calistir(self, is_):
        """İşi çalıştırır; çıktısını ve hatasını pencerede gösterir."""
        tampon, tamam = io.StringIO(), False
        self.config(cursor="watch")
        self.update_idletasks()
        with contextlib.redirect_stdout(tampon), contextlib.redirect_stderr(tampon):
            try:
                if not self.dosya.get().strip():
                    raise s.Hata("Önce bir dosya seçin.")
                self.kurgu = is_(self.ayarlar())
                tamam = True
            except s.Hata as e:
                print(f"HATA: {e}")
            except Exception as e:                       # pencere sessizce donmasın
                print(f"BEKLENMEYEN HATA: {type(e).__name__}: {e}")
        if not tamam:
            self.kurgu = [], []
        self.config(cursor="")
        self.yaz(tampon.getvalue())
        self.ciz()
        return tamam

    def onizle(self):
        def is_(a):
            parcalar, percinler, delik = s.kurgula(
                *s.oku(self.dosya.get(), a["genislik"], a["renk"], a["sayfa"]), a["percin_max"], a["oto_cap"])
            print(f"Önizleme: {len(parcalar)} parça, {len(percinler)} perçin, {delik} düz delik. "
                  "Henüz dosya yazılmadı.")
            return parcalar, percinler
        return self.calistir(is_)

    def uret(self):
        def is_(a):
            if not self.cikti.get().strip():
                raise s.Hata("Çıktı klasörünü seçin.")
            return s.uret(self.dosya.get(), self.cikti.get(), **a)[:2]
        tamam = self.calistir(is_)
        if tamam:
            self.uretilen = self.cikti.get()
            self.ac.config(state="normal")
        return tamam

    # ---- görünüm
    def yaz(self, metin):
        self.kayit.config(state="normal")
        self.kayit.delete("1.0", "end")
        self.kayit.insert("1.0", metin)
        self.kayit.config(state="disabled")

    def ciz(self):
        """Parçaları üstten, perçinleri kırmızı baş ve siyah mil olarak çizer."""
        t = self.tuval
        t.delete("all")
        parcalar, percinler = self.kurgu
        if not parcalar:
            return
        x0, y0, x1, y1 = s.unary_union([p.sekil for p in parcalar]).bounds
        en, boy, pay = t.winfo_width(), t.winfo_height(), 30
        k = max(0.01, min((en - 2 * pay) / (x1 - x0), (boy - 2 * pay) / (y1 - y0)))
        ox, oy = (en - k * (x1 - x0)) / 2, (boy - k * (y1 - y0)) / 2

        def nokta(x, y):
            return ox + (x - x0) * k, oy + (y1 - y) * k

        for i, p in sorted(enumerate(parcalar), key=lambda c: c[1].kat):
            # tkinter delikli çokgen çizemez: üçgenlerle doldur, kenarı ayrıca çiz.
            v, f = s.trimesh.creation.triangulate_polygon(p.sekil, engine="earcut")
            renk = RENKLER[i % len(RENKLER)]
            for ucgen in f:
                t.create_polygon(*[c for j in ucgen for c in nokta(*v[j])], fill=renk, outline=renk)
            for h in (p.sekil.exterior, *p.sekil.interiors):
                t.create_line(*[c for n in h.coords for c in nokta(*n)], fill="#222")
        for v in percinler:
            for cap, stil in ((s.bas_capi(v.cap), {"outline": "#d00", "width": 2}),
                              (v.cap, {"fill": "#222"})):
                r = cap / 2
                t.create_oval(*nokta(v.x - r, v.y + r), *nokta(v.x + r, v.y - r), **stil)
        t.create_text(8, boy - 8, anchor="sw", fill="#555",
                      text=f"{x1 - x0:.1f} x {y1 - y0:.1f} mm")


def main():
    pencere = tk.Tk()
    uygulama = Arayuz(pencere)
    if len(sys.argv) > 1:
        uygulama.dosya_ayarla(sys.argv[1])
    pencere.mainloop()


if __name__ == "__main__":
    main()
