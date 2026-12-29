"""Açılışta yeni sürümü GitHub'dan alır ve eksik kütüphaneleri kurar.

Yalnızca standart kütüphaneyi kullanır; çünkü diğerleri henüz kurulu olmayabilir.
İnternet yoksa iki adım da atlanır.
"""
import importlib.metadata
import io
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

SURUM = 1                 # main'e her yeni sürüm konduğunda bir artırın
DEPO = "Servet66/3dmodel"
KLASOR = Path(__file__).resolve().parent
ATLA = "--guncelleme-yok"
ISARET = "SVG2PRINT_GUNCELLENDI"


def indir(url, sure=5):
    istek = urllib.request.Request(url, headers={"User-Agent": "svg2print"})
    with urllib.request.urlopen(istek, timeout=sure) as yanit:
        return yanit.read()


def internet_var():
    try:
        indir("https://github.com/robots.txt", 3)
        return True
    except urllib.error.HTTPError:
        return True                                      # sunucu yanıt verdi
    except OSError:
        return False


def git(*komut):
    ortam = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    s = subprocess.run(["git", "-C", str(KLASOR), *komut], capture_output=True, text=True,
                       timeout=30, env=ortam)
    return s.stdout.strip() if s.returncode == 0 else None


def git_guncelle():
    """Yalnız main dalında, yerel değişiklik yokken ve ileri sarılabiliyorsa günceller."""
    if git("rev-parse", "--abbrev-ref", "HEAD") != "main" \
            or git("status", "--porcelain", "--untracked-files=no") != "":
        return False
    if git("fetch", "--quiet", "origin", "main") is None:
        return False
    onceki = git("rev-parse", "HEAD")
    return git("merge", "--ff-only", "--quiet", "FETCH_HEAD") is not None \
        and git("rev-parse", "HEAD") != onceki


def zip_guncelle():
    """ZIP olarak indirilmiş kopyayı günceller; değişen dosyaların eskisi yedek/ altında kalır."""
    try:
        uzak = indir(f"https://raw.githubusercontent.com/{DEPO}/main/guncelle.py").decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 404:                                # main'de henüz sürüm bilgisi yok
            return False
        raise
    m = re.search(r"^SURUM = (\d+)", uzak, re.M)
    if not m or int(m[1]) <= SURUM:
        return False
    arsiv = zipfile.ZipFile(io.BytesIO(
        indir(f"https://github.com/{DEPO}/archive/refs/heads/main.zip", 30)))
    if arsiv.testzip():
        raise OSError("indirilen dosya bozuk")
    yeniler = []
    for bilgi in arsiv.infolist():
        ad = bilgi.filename.partition("/")[2]            # ilk klasör GitHub'ın eklediği
        hedef = (KLASOR / ad).resolve()
        if ad and not bilgi.is_dir() and hedef.is_relative_to(KLASOR):
            veri = arsiv.read(bilgi)
            if not hedef.exists() or hedef.read_bytes() != veri:
                yeniler.append((ad, hedef, veri))
    # guncelle.py en son yazılır: yarıda kalırsa sürüm eski görünür, yeniden denenir.
    for ad, hedef, veri in sorted(yeniler, key=lambda y: y[0] == "guncelle.py"):
        if hedef.exists():
            yedek = KLASOR / "yedek" / ad
            yedek.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(hedef, yedek)
        hedef.parent.mkdir(parents=True, exist_ok=True)
        gecici = hedef.with_name(hedef.name + ".yeni")
        gecici.write_bytes(veri)
        os.replace(gecici, hedef)
    return bool(yeniler)


def guncelle():
    if (KLASOR / ".git").exists():
        return bool(shutil.which("git")) and git_guncelle()
    return zip_guncelle()


def eksikler():
    """requirements.txt içinde kurulu olmayan veya eski kalan paketler."""
    def sayilar(s):
        return [int(x) for x in re.findall(r"\d+", s)[:3]]
    sonuc = []
    for satir in (KLASOR / "requirements.txt").read_text(encoding="utf-8").split():
        ad, _, en_az = satir.partition(">=")
        try:
            if sayilar(importlib.metadata.version(ad)) < sayilar(en_az):
                sonuc.append(satir)
        except importlib.metadata.PackageNotFoundError:
            sonuc.append(satir)
    return sonuc


def baslat():
    """Programın en başında, diğer kütüphaneler yüklenmeden önce çağrılır."""
    atla = ATLA in sys.argv
    if atla:
        sys.argv.remove(ATLA)
    guncellendi = ISARET in os.environ                   # az önce güncellenip yeniden açıldık
    cevrimici = guncellendi or (not atla and internet_var())

    if cevrimici and not guncellendi:
        try:
            if guncelle():
                print("Yeni sürüm kuruldu, program yeniden başlatılıyor.")
                sys.exit(subprocess.call([sys.executable, *sys.argv],
                                         env={**os.environ, ISARET: "1"}))
        except (OSError, subprocess.SubprocessError, zipfile.BadZipFile) as e:
            print(f"Güncelleme yapılamadı, eldeki sürümle devam ediliyor: {e}", file=sys.stderr)

    eksik = eksikler()
    if eksik and cevrimici:
        print(f"Eksik kütüphaneler kuruluyor: {', '.join(eksik)}")
        subprocess.call([sys.executable, "-m", "pip", "install",
                         "--disable-pip-version-check", *eksik])
        importlib.invalidate_caches()
        eksik = eksikler()
    if eksik:
        sys.exit(f"Eksik kütüphane: {', '.join(eksik)}\n"
                 "İnternete bağlanıp programı yeniden açın veya şunu çalıştırın:\n"
                 f"{sys.executable} -m pip install -r requirements.txt")
