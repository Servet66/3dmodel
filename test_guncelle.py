import io
import os
import subprocess
import sys
import zipfile

import pytest

import guncelle as g


@pytest.fixture
def klasor(tmp_path, monkeypatch):
    k = tmp_path / "program"
    k.mkdir()
    monkeypatch.setattr(g, "KLASOR", k)
    monkeypatch.delenv(g.ISARET, raising=False)
    monkeypatch.setattr(sys, "argv", ["svg2print.py"])
    return k


def uzak(monkeypatch, surum, dosyalar):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for ad, veri in dosyalar.items():
            z.writestr("3dmodel-main/" + ad, veri)
    monkeypatch.setattr(g, "indir", lambda url, sure=5: b.getvalue() if url.endswith(".zip")
                        else f"SURUM = {surum}\n".encode())


def test_zip_yeni_surum_yedekli_kurulur(klasor, monkeypatch, tmp_path):
    (klasor / "a.py").write_text("eski")
    (klasor / "benim.svg").write_text("kalsin")
    uzak(monkeypatch, g.SURUM + 1, {"a.py": "yeni", "alt/b.py": "b", "../kacak.py": "x"})
    assert g.guncelle()
    assert (klasor / "a.py").read_text() == "yeni" and (klasor / "alt/b.py").exists()
    assert (klasor / "yedek/a.py").read_text() == "eski"
    assert (klasor / "benim.svg").read_text() == "kalsin" and not (tmp_path / "kacak.py").exists()


@pytest.mark.parametrize("fark", [0, -1])
def test_zip_ayni_veya_eski_surume_dokunmaz(klasor, monkeypatch, fark):
    (klasor / "a.py").write_text("eski")
    uzak(monkeypatch, g.SURUM + fark, {"a.py": "yeni"})
    assert not g.guncelle() and (klasor / "a.py").read_text() == "eski"


def test_git_yalniz_temiz_main_guncellenir(tmp_path, monkeypatch):
    for a in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(a, "t")

    def c(yer, *k):
        subprocess.run(["git", "-C", str(yer), *k], check=True, capture_output=True)

    kaynak, kopya = tmp_path / "k", tmp_path / "p"
    kaynak.mkdir()
    c(kaynak, "init", "-b", "main")

    def surum(metin):
        (kaynak / "a").write_text(metin)
        c(kaynak, "add", "a")
        c(kaynak, "-c", "commit.gpgsign=false", "commit", "-m", metin)
    surum("1")
    c(tmp_path, "clone", str(kaynak), str(kopya))
    monkeypatch.setattr(g, "KLASOR", kopya)
    assert not g.guncelle()                              # zaten güncel
    surum("2")
    (kopya / "a").write_text("yerel")
    assert not g.guncelle() and (kopya / "a").read_text() == "yerel"
    c(kopya, "checkout", "a")
    c(kopya, "checkout", "-b", "dal")
    assert not g.guncelle()
    c(kopya, "checkout", "main")
    assert g.guncelle() and (kopya / "a").read_text() == "2"


def test_internetsiz_atlanir(klasor, monkeypatch):
    def yok(*a, **k):
        raise OSError("ağ yok")
    monkeypatch.setattr(g.urllib.request, "urlopen", yok)
    monkeypatch.setattr(g.subprocess, "call", lambda *a, **k: pytest.fail("çalışmamalıydı"))
    (klasor / "requirements.txt").write_text("numpy\n")
    g.baslat()
    (klasor / "requirements.txt").write_text("olmayan-paket-xyz\n")
    with pytest.raises(SystemExit, match="olmayan-paket-xyz"):
        g.baslat()


def test_eksik_kurulur(klasor, monkeypatch):
    (klasor / "requirements.txt").write_text("numpy\nolmayan-xyz\nshapely>=99\n")
    monkeypatch.setattr(g, "internet_var", lambda: True)
    monkeypatch.setattr(g, "guncelle", lambda: False)
    cagri = []
    monkeypatch.setattr(g.subprocess, "call", lambda k, **kw: cagri.append(k))
    with pytest.raises(SystemExit):
        g.baslat()
    assert cagri[0][-2:] == ["olmayan-xyz", "shapely>=99"]


def test_guncellenince_bir_kez_yeniden_baslar(klasor, monkeypatch):
    monkeypatch.setattr(g, "internet_var", lambda: True)
    monkeypatch.setattr(g, "guncelle", lambda: True)
    ortam = {}
    monkeypatch.setattr(g.subprocess, "call", lambda k, env: ortam.update(env) or 0)
    with pytest.raises(SystemExit):
        g.baslat()
    assert ortam[g.ISARET]
    monkeypatch.setattr(os, "environ", ortam)
    monkeypatch.setattr(g, "guncelle", lambda: pytest.fail("ikinci kez denendi"))
    (klasor / "requirements.txt").write_text("numpy\n")
    g.baslat()
