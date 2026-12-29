import shutil
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
import arayuz


@pytest.fixture
def uyg(tmp_path):
    try:
        pencere = tk.Tk()
    except tk.TclError:
        pytest.skip("ekran yok")
    u = arayuz.Arayuz(pencere)
    pencere.update()
    shutil.copy(Path(__file__).parent / "ornek/kol.svg", tmp_path / "kol.svg")
    u.dosya_ayarla(tmp_path / "kol.svg")
    yield u
    pencere.destroy()


def test_onizleme_dosya_yazmaz(uyg):
    assert "3 parça, 2 perçin" in uyg.kayit.get("1.0", "end")
    assert uyg.tuval.find_all() and not Path(uyg.cikti.get()).exists()


def test_uret_ayarlari_kullanir(uyg):
    uyg.alan["kalinlik"].set("4,5")                      # virgüllü ondalık
    assert uyg.uret()
    assert (Path(uyg.cikti.get()) / "percin_d5.0_L9.stl").exists()
    assert str(uyg.ac["state"]) == "normal"


@pytest.mark.parametrize("deger", ["abc", "", "-1", "0", "nan"])
def test_gecersiz_ayar_mesaj_verir(uyg, deger):
    uyg.alan["kalinlik"].set(deger)
    assert not uyg.uret()
    assert "Parça kalınlığı" in uyg.kayit.get("1.0", "end")


def test_eksik_dosya(uyg):
    uyg.dosya.set("yok.svg")
    assert not uyg.onizle() and "HATA" in uyg.kayit.get("1.0", "end")
