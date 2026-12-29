# svg2print

[English](#english) · [Türkçe](#türkçe)

## English

Turns an SVG drawing into **separate, 3D-printable parts** joined by rivets.
Output is STL and 3MF. The program's window and messages are in Turkish.

### Installing Python (if you don't have it)

You need Python 3.10 or newer. To check, open a terminal (on Windows: Start menu, type `cmd`, press Enter) and run
`py --version` on Windows or `python3 --version` on macOS and Linux.
If you see a version number of 3.10 or higher, skip to [Installing the program](#installing-the-program).

**Windows**

1. Open a terminal and run:
   ```
   winget install Python.Python.3.13
   ```
   If `winget` isn't available, download the 64-bit Windows installer for Python 3.13 from
   [python.org/downloads/windows](https://www.python.org/downloads/windows/) and run it.
   Tick **Add python.exe to PATH** on the first screen, then click **Install Now**.
2. Close the terminal, open a new one and check: `py --version`

pip (the package installer) and tkinter (the window toolkit) come with it.

**macOS**

1. Download the macOS installer from [python.org/downloads](https://www.python.org/downloads/) and run it.
   It includes pip and tkinter.
2. Open a new Terminal window and check: `python3 --version`

**Linux (Ubuntu / Debian)**

```
sudo apt update
sudo apt install python3 python3-pip python3-venv python3-tk
```

### Installing the program

1. On the GitHub page choose **Code → Download ZIP** and extract it.
2. Open a terminal in the extracted folder, the one that contains `arayuz.py`.
   On Windows: open the folder, click the address bar, type `cmd`, press Enter.
3. Install the required packages.

   Windows:
   ```
   py -m pip install -r requirements.txt
   ```
   macOS / Linux:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```
   On macOS and Linux, run the `source` line again whenever you open a new terminal.

**If something goes wrong**

| Problem | Fix |
|---|---|
| `py` or `python` not found | Open a new terminal. If it persists, reinstall Python with **Add python.exe to PATH** ticked |
| Typing `python` opens the Microsoft Store | Type `py` instead |
| `No module named 'tkinter'` | Linux: `sudo apt install python3-tk`. Windows: re-run the Python installer, choose **Modify** and tick **tcl/tk and IDLE** |
| `No module named 'shapely'` (or similar) | Repeat step 3 |

### Usage

On Windows, type `py` wherever this page says `python`.

With a window (easiest):

```
python arayuz.py
```

Pick your SVG with **Seç…** (Choose), check the parts and rivets (red rings) in the preview,
then press **Dosyaları üret** (Generate files). **Önizle** refreshes the preview after you change a setting.

From the command line:

```
python svg2print.py ornek/kol.svg -o cikti
```

### How to draw the SVG

- Every shape becomes its own part. Where shapes overlap, the one drawn later goes on top.
- **Rivet:** put a circle up to 8 mm across where two parts overlap.
  For a larger one, give the circle an `id` such as `rivet-1`. The diameter you draw is the hole diameter.
- A small circle over a single part becomes a plain hole, with no rivet.
- In outline-only drawings (no fill), an outline inside another outline is a hole.
- Convert text to paths first; text is skipped.
- A white rectangle covering the whole page is treated as background and skipped.

### Output files

| File | Contents |
|---|---|
| `parca_XX_name.stl` | Each part, with its holes |
| `percin_dDIAMETER_LLENGTH.stl` | Rivet with a head (the number needed is printed on screen) |
| `pul_dDIAMETER.stl` | Locking cap that presses onto the end of the rivet |
| `tabla_N.3mf` | Everything in the right quantity, laid out as separate objects: **print this** |
| `montaj_onizleme.3mf` | Assembled view, not for printing |

Assembly: push the rivet through from below and press the cap onto its end. Parts turn around the rivet.
Use two rivets for a rigid joint.

### Settings

| Option | Default | Description |
|---|---|---|
| `-k` | 3 | Part thickness (mm) |
| `-g` | – | Scales the drawing to this total width (mm); rivet diameters scale too |
| `--bosluk` | 0.4 | Gap between rivet and hole; increase if parts are hard to turn |
| `--siki` | 0.1 | Gap between cap and rivet; increase if the cap won't go on, decrease if it falls off |
| `--percin-max` | 8 | Circles up to this diameter count as rivets or holes; 0 means only labelled ones |
| `--oto-percin DIAMETER` | – | Adds rivets to overlapping parts that have none |
| `--tabla` | 220 | Side length of the printer bed (mm) |

Tests: first `python -m pip install pytest`, then `python -m pytest`

---

## Türkçe

SVG çizimini 3D yazıcıda basılabilir, perçinle birleşen **ayrı parçalara** çevirir.
Çıktılar STL ve 3MF'dir.

### Python kurulumu (bilgisayarınızda yoksa)

Python 3.10 veya daha yenisi gerekir. Kontrol etmek için bir terminal açın
(Windows'ta Başlat menüsüne `cmd` yazıp Enter'a basın) ve Windows'ta `py --version`,
macOS ve Linux'ta `python3 --version` yazın.
3.10 veya üstü bir sürüm numarası görüyorsanız [Programın kurulumu](#programın-kurulumu) bölümüne geçin.

**Windows**

1. Terminalde şunu çalıştırın:
   ```
   winget install Python.Python.3.13
   ```
   `winget` yoksa [python.org/downloads/windows](https://www.python.org/downloads/windows/) adresinden
   Python 3.13'ün 64-bit Windows kurulum dosyasını indirip çalıştırın. İlk ekranda
   **Add python.exe to PATH** kutusunu işaretleyin, sonra **Install Now**'a basın.
2. Terminali kapatıp yenisini açın ve kontrol edin: `py --version`

pip (paket kurucu) ve tkinter (pencere kütüphanesi) birlikte gelir.

**macOS**

1. [python.org/downloads](https://www.python.org/downloads/) adresinden macOS kurulum dosyasını indirip çalıştırın.
   pip ve tkinter içindedir.
2. Yeni bir Terminal penceresi açıp kontrol edin: `python3 --version`

**Linux (Ubuntu / Debian)**

```
sudo apt update
sudo apt install python3 python3-pip python3-venv python3-tk
```

### Programın kurulumu

1. GitHub sayfasında **Code → Download ZIP** ile indirip ZIP'i açın.
2. Çıkan klasörde, yani `arayuz.py` dosyasının bulunduğu yerde bir terminal açın.
   Windows'ta: klasörü açın, adres çubuğuna tıklayıp `cmd` yazın ve Enter'a basın.
3. Gerekli paketleri kurun.

   Windows:
   ```
   py -m pip install -r requirements.txt
   ```
   macOS / Linux:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```
   macOS ve Linux'ta her yeni terminalde `source` satırını tekrar çalıştırın.

**Sorun çıkarsa**

| Sorun | Çözüm |
|---|---|
| `py` veya `python` bulunamadı | Yeni bir terminal açın. Düzelmezse Python'u **Add python.exe to PATH** işaretli olarak yeniden kurun |
| `python` yazınca Microsoft Store açılıyor | Onun yerine `py` yazın |
| `No module named 'tkinter'` | Linux: `sudo apt install python3-tk`. Windows: Python kurulum dosyasını yeniden çalıştırıp **Modify** deyin ve **tcl/tk and IDLE** kutusunu işaretleyin |
| `No module named 'shapely'` (veya benzeri) | 3. adımı tekrarlayın |

### Kullanım

```
python svg2print.py ornek/kol.svg -o cikti
```

Windows'ta bu sayfadaki `python` yerine `py` yazın.

#### Pencereli kullanım (en kolayı)

```
python arayuz.py
```

SVG'yi seçin, önizlemede parçaları ve perçinleri (kırmızı halka) kontrol edin, "Dosyaları üret"e basın.

### SVG nasıl çizilmeli?

- Her şekil ayrı bir parçadır. Üst üste binen şekillerde sonra çizilen üst kata gelir.
- **Perçin:** iki parçanın üst üste bindiği yere çapı en çok 8 mm olan bir daire koyun.
  Daha büyük daireler için `id` değerini `percin-1` gibi verin. Çizdiğiniz çap delik çapıdır.
- Tek parçanın üzerindeki küçük daire düz delik olur, perçin üretilmez.
- Dolgusuz (yalnız çizgi) çizimlerde, bir konturun içindeki kontur deliktir.
- Yazıları önce "yola dönüştür" ile şekle çevirin.
- Sayfayı kaplayan beyaz dikdörtgen zemin sayılıp atlanır.

### Çıktılar

| Dosya | İçerik |
|---|---|
| `parca_XX_ad.stl` | Her parça, delikleri açılmış |
| `percin_dÇAP_LBOY.stl` | Başlı perçin (kaç adet gerektiği ekrana yazılır) |
| `pul_dÇAP.stl` | Perçinin ucuna sıkı geçen kilit pulu |
| `tabla_N.3mf` | Hepsi gereken adette, tablaya dizilmiş ayrı nesneler: **bunu basın** |
| `montaj_onizleme.3mf` | Birleşmiş görünüm, basmak için değildir |

Montaj: perçini alttan geçirin, ucuna pulu bastırın. Parçalar perçin etrafında döner.
Sabit kalması için iki perçin kullanın.

### Ayarlar

| Seçenek | Varsayılan | Açıklama |
|---|---|---|
| `-k` | 3 | Parça kalınlığı (mm) |
| `-g` | – | Çizimi bu toplam genişliğe ölçekler (mm); perçin çapları da ölçeklenir |
| `--bosluk` | 0.4 | Mil ile delik arasındaki boşluk; parça zor dönüyorsa artırın |
| `--siki` | 0.1 | Pul ile mil arasındaki boşluk; pul girmiyorsa artırın, düşüyorsa azaltın |
| `--percin-max` | 8 | Bu çapa kadar daireler perçin veya delik sayılır; 0 ise yalnız etiketliler |
| `--oto-percin ÇAP` | – | Perçin çizilmemiş, üst üste binen parçalara kendisi perçin ekler |
| `--tabla` | 220 | Yazıcı tablasının kenarı (mm) |

Test: önce `python -m pip install pytest`, sonra `python -m pytest`
