import shutil
import time
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
import arayuz

ORNEK = Path(__file__).parent / "ornek/kol.svg"


def bekle(u):
    """Arka plandaki iş ve bekleyen önizleme bitene kadar pencereyi işletir."""
    son = time.time() + 20
    while u.mesgul or u.zamanlayici or u.bekleyen:
        assert time.time() < son, "iş bitmedi"
        u.update()
        time.sleep(.01)
    u.update()


@pytest.fixture
def bos():
    try:
        pencere = tk.Tk()
    except tk.TclError:
        pytest.skip("ekran yok")
    u = arayuz.Arayuz(pencere)
    pencere.update()
    yield u
    pencere.destroy()


@pytest.fixture
def uyg(bos, tmp_path):
    shutil.copy(ORNEK, tmp_path / "kol.svg")
    bos.dosya_ayarla(tmp_path / "kol.svg")
    bekle(bos)
    return bos


def notlar(u):
    return u.kayit.get("1.0", "end")


def test_dosyasiz_acilis(bos):
    assert bos.uret_dugme.instate(["disabled"])
    assert any("seçin" in bos.tuval.itemcget(i, "text") for i in bos.tuval.find_all()
               if bos.tuval.type(i) == "text")


def test_onizleme_dosya_yazmaz(uyg):
    assert uyg.durum["text"] == "3 parça, 2 perçin"
    assert uyg.boyut["text"] == "132,0 x 55,0 mm"
    assert [p.renk for p in uyg.kurgu[0]] == ["#4a6fa5", "#e0a030", "#b04040"]
    assert not Path(uyg.cikti.get()).exists() and not uyg.ac.winfo_ismapped()


def test_uret_ayarlari_kullanir(uyg):
    uyg.alan["kalinlik"].set("4,5")                      # virgüllü ondalık
    uyg.uret()
    bekle(uyg)
    assert (Path(uyg.cikti.get()) / "percin_d5.0_L9.stl").exists()
    assert uyg.ac.winfo_ismapped() and "oluşturuldu" in uyg.durum["text"]


def test_ayar_degisince_onizleme_yenilenir(uyg):
    uyg.alan["genislik"].set("66")
    bekle(uyg)
    assert uyg.boyut["text"].startswith("66,0")


@pytest.mark.parametrize("deger", ["abc", "", "-1", "0", "nan"])
def test_gecersiz_ayar_mesaj_verir(uyg, deger):
    uyg.alan["kalinlik"].set(deger)
    uyg.uret()
    bekle(uyg)
    assert "Parça kalınlığı" in notlar(uyg) and not Path(uyg.cikti.get()).exists()


def test_is_surerken_istenen_onizleme_kaybolmaz(uyg):
    uyg.onizle()
    uyg.alan["genislik"].set("44")
    uyg.onizle()
    bekle(uyg)
    assert uyg.boyut["text"].startswith("44,0")


def test_ture_gore_ayarlar(uyg, tmp_path):
    assert not uyg.gorsel.winfo_ismapped() and not uyg.pdf.winfo_ismapped()
    uyg.dosya_ayarla(tmp_path / "yok.png")
    bekle(uyg)
    assert uyg.gorsel.winfo_ismapped() and not uyg.pdf.winfo_ismapped()
    assert "okunamadı" in notlar(uyg) and not uyg.kurgu[0]
    uyg.dosya_ayarla(tmp_path / "yok.pdf")
    bekle(uyg)
    assert uyg.pdf.winfo_ismapped()


def test_cikti_klasoru_secilir_ve_korunur(uyg, tmp_path, monkeypatch):
    hedef = tmp_path / "baskilar"
    hedef.mkdir()
    monkeypatch.setattr(arayuz.filedialog, "askdirectory", lambda **k: str(hedef))
    uyg.klasor_sec()
    assert uyg.klasor["text"] == str(hedef / "kol_cikti")
    uyg.uret()
    bekle(uyg)
    assert (hedef / "kol_cikti/tabla_1.3mf").exists() and not (tmp_path / "kol_cikti").exists()
    shutil.copy(ORNEK, tmp_path / "ikinci.svg")
    uyg.dosya_ayarla(tmp_path / "ikinci.svg")
    bekle(uyg)
    assert uyg.cikti.get() == str(hedef / "ikinci_cikti")
    monkeypatch.setattr(arayuz.filedialog, "askdirectory", lambda **k: "")   # vazgeçildi
    uyg.klasor_sec()
    assert uyg.ana_klasor == str(hedef)


def test_yazilamayan_klasor(uyg, tmp_path):
    (tmp_path / "dosya").write_text("")
    uyg.ana_klasor = str(tmp_path / "dosya")
    uyg.cikti_guncelle()
    uyg.uret()
    bekle(uyg)
    assert "başka bir klasör seçin" in notlar(uyg)
