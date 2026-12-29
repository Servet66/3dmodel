#!/usr/bin/env python3
"""svg2print penceresi:  python arayuz.py [cizim.svg|pdf|png...]"""
import contextlib
import io
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font, ttk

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

UZANTILAR = " ".join(f"*.{u}" for u in (
    "svg svgz pdf png jpg jpeg jfif webp heic heif avif gif bmp tif tiff ico tga psd jp2 ppm").split())

# Renkler: kesim matı yeşili, soluk çalışma masası, uyarı sarısı düğme, çelik perçin
MAT, MAT_CIZGI, MAT_ANA, GOLGE = "#1f5c50", "#2c6d60", "#4a8a7c", "#123c34"
MASA, MUREKKEP, SOLUK, KENAR = "#e9efec", "#17332d", "#536b64", "#b7c6c0"
SARI, SARI_KOYU, CELIK, HATA_RENGI = "#f4bd2b", "#dba512", "#cfd6d4", "#a32020"
YEDEK_RENKLER = ["#f2c14e", "#e4674a", "#8ec9e8", "#b497d6", "#f2a7b8", "#f08a4b"]

# anahtar, etiket, varsayılan, birim, boş bırakılabilir mi, sıfır olabilir mi
TEMEL = [
    ("genislik", "Genişlik (isteğe bağlı)", "", "mm", True, False),
    ("kalinlik", "Parça kalınlığı", "3", "mm", False, False),
]
GORSEL = [("renk", "Renk sayısı", "4", "", False, False)]
PDF = [("sayfa", "PDF sayfası", "1", "", False, False)]
AYRINTI = [
    ("bosluk", "Perçin ile delik arası boşluk", "0.4", "mm", False, True),
    ("siki", "Pul ile perçin arası boşluk", "0.1", "mm", False, True),
    ("percin_max", "Perçin sayılan en büyük daire", "8", "mm", False, True),
    ("tabla", "Yazıcı tablasının kenarı", "220", "mm", False, False),
]
AYARLAR = TEMEL + GORSEL + PDF + AYRINTI


class Arayuz(ttk.Frame):
    def __init__(self, pencere):
        self.stil(pencere)
        super().__init__(pencere, padding=20)
        pencere.title("svg2print")
        pencere.minsize(self.b(860), self.b(600))
        self.pack(fill="both", expand=True)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self.dosya, self.cikti = tk.StringVar(), tk.StringVar()
        self.oto, self.oto_cap = tk.BooleanVar(), tk.StringVar(value="5")
        self.alan = {a: tk.StringVar(value=v) for a, _, v, *_ in AYARLAR}
        self.kurgu = [], []
        self.mesgul = self.bekleyen = False
        self.zamanlayici = None
        self.uretilen = None
        self.ana_klasor = None                           # kullanıcının seçtiği yer

        self.sol_panel().grid(row=0, column=0, rowspan=2, sticky="ns", padx=(0, 20))
        self.tuval = tk.Canvas(self, bg=MAT, highlightthickness=2, highlightbackground=MAT,
                               highlightcolor=SARI, takefocus=True, width=self.b(560), height=self.b(420))
        self.tuval.grid(row=0, column=1, sticky="nsew")
        self.tuval.bind("<Configure>", lambda _: self.ciz())
        for olay in ("<Button-1>", "<Return>", "<space>"):
            self.tuval.bind(olay, lambda _: None if self.dosya.get() else self.dosya_sec())
        self.alt_panel().grid(row=1, column=1, sticky="ew", pady=(12, 0))

        for degisken in (*self.alan.values(), self.oto, self.oto_cap):
            degisken.trace_add("write", lambda *_: self.degisti())
        self.dosyaya_gore_goster()

    # ---- görünüm kurulumu
    def b(self, piksel):
        return round(piksel * self.olcek)

    def stil(self, pencere):
        self.olcek = max(1.0, pencere.winfo_fpixels("1i") / 96)
        pencere.configure(bg=MASA)
        # Teknik resim yazısı (DIN) varsa başlık ve düğmelerde o kullanılır.
        govde = font.nametofont("TkDefaultFont").actual("family")
        eldeki = set(font.families(pencere))
        din = next((f for f in ("Bahnschrift", "DIN Alternate") if f in eldeki), govde)
        self.yazi = {"govde": (govde, 10), "kucuk": (govde, 9), "ad": (din, 14, "bold"),
                     "dugme": (din, 12, "bold"), "bos": (din, 20, "bold"),
                     "bag": (govde, 10, "underline")}
        st = ttk.Style(pencere)
        st.theme_use("clam")
        st.configure(".", background=MASA, foreground=MUREKKEP,
                     font=self.yazi["govde"], focuscolor=MUREKKEP)
        st.configure("Ad.TLabel", font=self.yazi["ad"])
        st.configure("Soluk.TLabel", foreground=SOLUK, font=self.yazi["kucuk"])
        st.configure("Hata.TLabel", foreground=HATA_RENGI)
        st.configure("TEntry", fieldbackground="white", bordercolor=KENAR, lightcolor="white", padding=4)
        st.map("TEntry", bordercolor=[("focus", MUREKKEP)], lightcolor=[("focus", "white")])
        st.configure("TCheckbutton", indicatorbackground="white", indicatorforeground=MUREKKEP)
        st.map("TCheckbutton", background=[("active", MASA)])
        duz = {"bordercolor": KENAR, "lightcolor": "white", "darkcolor": "white", "relief": "flat"}
        st.configure("TButton", background="white", padding=(12, 6), **duz)
        st.map("TButton", background=[("active", "#dbe5e1")], foreground=[("disabled", SOLUK)])
        st.configure("Ana.TButton", background=SARI, font=self.yazi["dugme"], padding=(16, 11),
                     bordercolor=SARI, lightcolor=SARI, darkcolor=SARI)
        st.map("Ana.TButton", background=[("disabled", "#d5dcd9"), ("active", SARI_KOYU)],
               bordercolor=[("disabled", "#d5dcd9")], lightcolor=[("disabled", "#d5dcd9")],
               darkcolor=[("disabled", "#d5dcd9")], foreground=[("disabled", SOLUK)])
        st.configure("Metin.TButton", background=MASA, font=self.yazi["bag"], padding=(0, 4), anchor="w",
                     bordercolor=MASA, lightcolor=MASA, darkcolor=MASA)
        st.map("Metin.TButton", background=[("active", MASA)], foreground=[("active", SOLUK)])

    def satirlar(self, ust, ayarlar):
        cerceve = ttk.Frame(ust)
        cerceve.columnconfigure(0, weight=1)
        for i, (anahtar, etiket, _, birim, *_) in enumerate(ayarlar):
            self.satir(cerceve, i, ttk.Label(cerceve, text=etiket), self.alan[anahtar], birim)
        return cerceve

    def satir(self, cerceve, i, sol, degisken, birim):
        sol.grid(row=i, column=0, sticky="w", pady=4)
        alan = ttk.Entry(cerceve, textvariable=degisken, width=7, justify="right")
        alan.grid(row=i, column=1, padx=(12, 4))
        ttk.Label(cerceve, text=birim, width=3, style="Soluk.TLabel").grid(row=i, column=2)
        return alan

    def sol_panel(self):
        p = ttk.Frame(self)
        self.dosya_adi = ttk.Label(p, style="Ad.TLabel", wraplength=self.b(270))
        self.dosya_adi.pack(anchor="w")
        self.boyut = ttk.Label(p, style="Soluk.TLabel")
        self.boyut.pack(anchor="w", pady=(2, 8))
        ttk.Button(p, text="Dosya seç", command=self.dosya_sec).pack(fill="x", pady=(0, 16))

        self.temel = self.satirlar(p, TEMEL)
        self.temel.pack(fill="x")
        self.gorsel, self.pdf = self.satirlar(p, GORSEL), self.satirlar(p, PDF)
        percin = self.percin = ttk.Frame(p)
        percin.columnconfigure(0, weight=1)
        percin.pack(fill="x")
        kutu = ttk.Checkbutton(percin, text="Eksik perçinleri ekle", variable=self.oto)
        self.oto_alan = self.satir(percin, 0, kutu, self.oto_cap, "mm")

        self.ayrinti_dugme = ttk.Button(p, style="Metin.TButton", command=self.ayrinti_degistir)
        self.ayrinti_dugme.pack(fill="x", pady=(10, 0))
        self.ayrinti = self.satirlar(p, AYRINTI)
        self.ayrinti_acik = True
        self.ayrinti_degistir()

        alt = ttk.Frame(p)
        alt.pack(side="bottom", fill="x")
        ttk.Label(alt, text="Dosyaların kaydedileceği klasör").pack(anchor="w")
        self.klasor = ttk.Label(alt, style="Soluk.TLabel", wraplength=self.b(270))
        self.klasor.pack(anchor="w")
        ttk.Button(alt, text="Klasör seç", command=self.klasor_sec).pack(fill="x", pady=(6, 14))
        self.uret_dugme = ttk.Button(alt, text="Baskı dosyalarını oluştur", style="Ana.TButton",
                                     command=self.uret)
        self.uret_dugme.pack(fill="x")
        return p

    def alt_panel(self):
        p = ttk.Frame(self)
        p.columnconfigure(0, weight=1)
        self.durum = ttk.Label(p, font=self.yazi["dugme"])
        self.durum.grid(row=0, column=0, sticky="w")
        self.ac = ttk.Button(p, text="Klasörü aç", command=self.klasor_ac)
        self.ac.grid(row=0, column=1, sticky="e")
        self.ac.grid_remove()
        self.kayit = tk.Text(p, height=4, wrap="word", state="disabled", relief="flat", bg=MASA,
                             fg=MUREKKEP, font=self.yazi["govde"], highlightthickness=0, takefocus=False)
        self.kayit.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        return p

    def ayrinti_degistir(self):
        self.ayrinti_acik = not self.ayrinti_acik
        if self.ayrinti_acik:
            self.ayrinti.pack(fill="x", after=self.ayrinti_dugme)
        else:
            self.ayrinti.pack_forget()
        self.ayrinti_dugme.config(text="Ayrıntılı ayarları gizle" if self.ayrinti_acik
                                  else "Ayrıntılı ayarları göster")

    def dosyaya_gore_goster(self):
        """Yalnızca seçilen dosya türünde işe yarayan ayarları gösterir."""
        yol = self.dosya.get()
        tur = Path(yol).suffix.lower()
        self.dosya_adi.config(text=Path(yol).name if yol else "Dosya seçilmedi")
        for cerceve, goster in ((self.gorsel, yol and tur not in (".svg", ".svgz")),
                                (self.pdf, tur == ".pdf")):
            cerceve.pack_forget()
            if goster:
                cerceve.pack(fill="x", before=self.percin)
        self.uret_dugme.state(["!disabled" if yol else "disabled"])
        self.cikti_guncelle()

    def cikti_guncelle(self):
        """Her çizim kendi alt klasörüne yazılır; aynı adlı dosyalar birbirini ezmez."""
        yol = self.dosya.get()
        if yol:
            ana = Path(self.ana_klasor or Path(yol).parent)
            self.cikti.set(str(ana / (Path(yol).stem + "_cikti")))
        self.klasor.config(text=self.cikti.get() or self.ana_klasor or "Çizimin bulunduğu klasör")

    # ---- dosya seçimi
    def dosya_sec(self):
        yol = filedialog.askopenfilename(title="Çizim veya görsel seçin", filetypes=[
            ("Çizim ve görseller", UZANTILAR), ("Tüm dosyalar", "*")])
        if yol:
            self.dosya_ayarla(yol)

    def dosya_ayarla(self, yol):
        yol = Path(yol).resolve()
        self.dosya.set(str(yol))
        self.alan["sayfa"].set("1")
        self.dosyaya_gore_goster()
        self.onizle()

    def klasor_sec(self):
        yol = filedialog.askdirectory(title="Dosyaların kaydedileceği klasörü seçin",
                                      initialdir=self.ana_klasor)
        if yol:
            self.ana_klasor = str(Path(yol))
            self.cikti_guncelle()

    def klasor_ac(self):
        if sys.platform == "win32":
            os.startfile(self.uretilen)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", self.uretilen])

    # ---- işler
    def ayarlar(self):
        def oku(etiket, metin, tur):
            try:
                return tur(metin.strip().replace(",", "."))
            except (ValueError, s.argparse.ArgumentTypeError):
                raise s.Hata(f"“{etiket}” için geçerli bir sayı yazın.") from None
        sonuc = {}
        for anahtar, etiket, _, _, bos, sifir in AYARLAR:
            metin = self.alan[anahtar].get()
            tur = (s.sayi if anahtar in ("renk", "sayfa") else
                   s.negatif_degil if sifir else s.pozitif)
            sonuc[anahtar] = None if bos and not metin.strip() else oku(etiket, metin, tur)
        sonuc["oto_cap"] = oku("Eksik perçinleri ekle", self.oto_cap.get(), s.pozitif) \
            if self.oto.get() else None
        return sonuc

    def degisti(self):
        """Yazma bitince önizlemeyi yeniler."""
        if self.zamanlayici:
            self.after_cancel(self.zamanlayici)
        self.zamanlayici = self.after(500, self.onizle) if self.dosya.get() else None

    def calistir(self, is_, bitince, mesaj):
        """İşi arka planda yapar; pencere bu sırada donmaz."""
        if self.zamanlayici:
            self.after_cancel(self.zamanlayici)
            self.zamanlayici = None
        try:
            ayar = self.ayarlar()
        except s.Hata as e:
            self.yaz("Bir ayar eksik veya hatalı", str(e), hata=True)
            return
        self.mesgul = True
        self.uret_dugme.state(["disabled"])
        self.ac.grid_remove()
        self.yaz(mesaj)
        tampon, sonuc = io.StringIO(), {}

        def arkada():
            with contextlib.redirect_stdout(tampon), contextlib.redirect_stderr(tampon):
                try:
                    sonuc["kurgu"] = is_(ayar)
                except s.Hata as e:
                    sonuc["hata"] = str(e)
                except OSError as e:
                    sonuc["hata"] = f"Klasöre yazılamadı, başka bir klasör seçin. ({e})"
                except Exception as e:                   # pencere sessizce takılmasın
                    sonuc["hata"] = f"Beklenmeyen hata: {type(e).__name__}: {e}"

        is_parcacigi = threading.Thread(target=arkada, daemon=True)
        is_parcacigi.start()

        def bak():
            if is_parcacigi.is_alive():
                self.after(40, bak)
                return
            self.mesgul = False
            self.uret_dugme.state(["!disabled"])
            self.kurgu = sonuc.get("kurgu", ([], []))
            if "hata" in sonuc:
                self.yaz("İşlem tamamlanamadı", sonuc["hata"], hata=True)
            else:
                satir = dict.fromkeys(tampon.getvalue().splitlines())    # yinelenenleri at
                bitince("\n".join(x.partition(": ")[2] for x in satir
                                  if x.startswith(("UYARI: ", "Not: "))))
            self.ciz()
            if self.bekleyen:
                self.bekleyen = False
                self.onizle()
        bak()

    def onizle(self):
        if self.mesgul:
            self.bekleyen = True
            return
        dosya = self.dosya.get()

        def is_(a):
            return s.kurgula(*s.oku(dosya, a["genislik"], a["renk"], a["sayfa"]),
                             a["percin_max"], a["oto_cap"])[:2]
        self.calistir(is_, lambda notlar: self.yaz(self.ozet(), notlar), "Önizleme hazırlanıyor…")

    def uret(self):
        if self.mesgul:
            return
        dosya, cikti = self.dosya.get(), self.cikti.get()

        def bitince(notlar):
            self.uretilen = cikti
            self.yaz(f"Baskı dosyaları oluşturuldu ({self.ozet()})",
                     "Dilimleyicide tabla_1.3mf dosyasını açın.\n" + notlar)
            self.ac.grid()
        self.calistir(lambda a: s.uret(dosya, cikti, **a)[:2], bitince, "Baskı dosyaları oluşturuluyor…")

    def ozet(self):
        parcalar, percinler = self.kurgu
        return f"{len(parcalar)} parça, {len(percinler)} perçin"

    # ---- çizim
    def yaz(self, durum, notlar="", hata=False):
        self.durum.config(text=durum, style="Hata.TLabel" if hata else "TLabel")
        self.kayit.config(state="normal")
        self.kayit.delete("1.0", "end")
        self.kayit.insert("1.0", notlar)
        self.kayit.config(state="disabled")

    def ciz(self):
        """Parçaları gerçek ölçülü, 10 mm kareli kesim matının üstüne çizer."""
        t = self.tuval
        t.delete("all")
        en, boy, pay = t.winfo_width(), t.winfo_height(), self.b(44)
        parcalar, percinler = self.kurgu
        if parcalar:
            x0, y0, x1, y1 = s.unary_union([p.sekil for p in parcalar]).bounds
        else:
            x0, y0, x1, y1 = 0, 0, 120, 90
        k = max(0.01, min((en - 2 * pay) / (x1 - x0), (boy - 2 * pay) / (y1 - y0)))
        ox, oy = (en - k * (x1 - x0)) / 2, (boy - k * (y1 - y0)) / 2

        # Kareler ve cetvel, çizimin sol alt köşesinden başlar.
        kare = next((a for a in (10, 50, 100, 500, 1000) if a * k >= self.b(9)), 5000)
        for eksen, bas, uzun in ((0, ox, en), (1, boy - oy, boy)):
            yon = 1 if eksen == 0 else -1
            for i in range(-int(uzun / (kare * k)) - 1, int(uzun / (kare * k)) + 2):
                c = bas + yon * i * kare * k
                if not 0 < c < uzun:
                    continue
                cizgi = (c, 0, c, boy) if eksen == 0 else (0, c, en, c)
                t.create_line(*cizgi, fill=MAT_ANA if i % 5 == 0 else MAT_CIZGI)
                if parcalar and i % 5 == 0 and i >= 0:
                    yer = (c + 4, boy - 4) if eksen == 0 else (4, c - 2)
                    t.create_text(*yer, anchor="sw", text=i * kare, fill="#c4dcd5", font=self.yazi["kucuk"])

        if not parcalar:
            self.boyut.config(text="")
            if not self.dosya.get():
                self.bos_ekran(en / 2, boy / 2)
            return
        self.boyut.config(text=f"{x1 - x0:.1f} x {y1 - y0:.1f} mm".replace(".", ","))

        def noktalar(koordinat, kay=0):
            return [c for x, y, *_ in koordinat for c in (ox + (x - x0) * k + kay, oy + (y1 - y) * k + kay)]

        for i, p in sorted(enumerate(parcalar), key=lambda c: c[1].kat):
            v, ucgenler = s.trimesh.creation.triangulate_polygon(p.sekil, engine="earcut")
            renk, ad = p.renk or YEDEK_RENKLER[i % len(YEDEK_RENKLER)], f"p{i}"
            # tkinter delikli çokgen çizemez: gölge ve dolgu üçgenlerle yapılır.
            for kay, boya in ((self.b(3), GOLGE), (0, renk)):
                for u in ucgenler:
                    t.create_polygon(*noktalar(v[u], kay), fill=boya, outline=boya, tags=ad)
            for h in (p.sekil.exterior, *p.sekil.interiors):
                t.create_line(*noktalar(h.coords), fill=MUREKKEP)
            px0, py0, px1, py1 = p.sekil.bounds
            bilgi = f"{p.ad}: {px1 - px0:.1f} x {py1 - py0:.1f} mm, {p.kat + 1}. kat".replace(".", ",", 2)
            t.tag_bind(ad, "<Enter>", lambda _, b=bilgi: self.ipucu(b))
            t.tag_bind(ad, "<Leave>", lambda _: self.ipucu(""))
        for v in percinler:                              # çelik perçin başı
            for oran, kayma, boya in ((1, .06, GOLGE), (1, 0, CELIK), (.62, -.06, "#e9eeec"), (.25, -.16, "white")):
                r, m = s.bas_capi(v.cap) / 2 * oran, s.bas_capi(v.cap) * kayma
                t.create_oval(*noktalar([(v.x - r + m, v.y + r - m), (v.x + r + m, v.y - r - m)]),
                              fill=boya, outline=MUREKKEP if oran == 1 and not kayma else boya)

    def bos_ekran(self, x, y):
        t = self.tuval
        t.create_text(x, y - self.b(16), text="Çizim veya görsel seçin", fill="white", font=self.yazi["bos"])
        t.create_text(x, y + self.b(16), text="SVG, PDF, PNG, JPG ve diğer görseller. Açmak için mata tıklayın.",
                      fill="#c4dcd5", font=self.yazi["govde"])

    def ipucu(self, metin):
        t = self.tuval
        t.delete("ipucu")
        if metin:
            yazi = t.create_text(t.winfo_width() - 14, 14, anchor="ne", text=metin, fill="white",
                                 font=self.yazi["govde"], tags="ipucu")
            x0, y0, x1, y1 = t.bbox(yazi)
            t.create_rectangle(x0 - 8, y0 - 5, x1 + 8, y1 + 5, fill=GOLGE, outline=GOLGE, tags="ipucu")
            t.tag_raise(yazi)


def main():
    if sys.platform == "win32":                          # yüksek çözünürlükte bulanık olmasın
        import ctypes
        with contextlib.suppress(AttributeError, OSError):
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
    pencere = tk.Tk()
    uygulama = Arayuz(pencere)
    if len(sys.argv) > 1:
        uygulama.dosya_ayarla(sys.argv[1])
    pencere.mainloop()


if __name__ == "__main__":
    main()
