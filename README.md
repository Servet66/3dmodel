# svg2print

[English](#english) · [Türkçe](#türkçe)

## English

Turns SVG drawings, PDFs and images into **separate, 3D-printable parts** joined by rivets.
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
3. Install the required packages. On Windows you can skip this: the program installs them
   the first time it starts.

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

Click the green mat or **Dosya seç** (Choose file). The mat shows the parts at real scale, with rivets as steel heads;
point at a part to see its size and layer. The preview follows your settings as you type:
**Genişlik** is the total width, **Parça kalınlığı** the part thickness, and **Eksik perçinleri ekle** adds missing rivets.
Choose where to save with **Klasör seç** (Choose folder); each drawing gets its own `<name>_cikti` folder there.
Then press **Baskı dosyalarını oluştur** (Create print files) and **Klasörü aç** (Open folder).

From the command line:

```
python svg2print.py ornek/kol.svg -o cikti
```

### Supported files

| Type | How it is read |
|---|---|
| SVG, SVGZ | Shapes exactly as drawn |
| PDF with drawings | Shapes exactly as drawn, at real size. Text and pictures on such a page are skipped. Choose the page with `--sayfa` |
| Scanned PDF | Read as an image, at real size |
| PNG, JPG, WEBP, HEIC, AVIF, GIF, BMP, TIFF, ICO, TGA, PSD, JP2... | Each colour area becomes a part. The longest side is 100 mm unless you set `-g` |

Images work best with a few flat colours on a plain or transparent background; photos break into hundreds of pieces.
A colour surrounded by another one is placed on top of it. An image doesn't show what lies underneath,
so rivets between overlapping arms need an SVG or PDF. To rivet stacked colours, use `--oto-percin`.

### Updates

Every time the program or its window starts, it gets the newest version from GitHub and installs missing packages.
Without an internet connection both steps are skipped. If you edited program files in a ZIP copy, your versions are kept in `yedek/`.
A git copy is updated only on the `main` branch with no local changes. To skip: `--guncelleme-yok`.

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
| `montaj_destekli.3mf` | The assembled model as one solid piece. Thin break-away walls support everything that would hang in the air. Rivets don't turn in this one |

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
| `--renk` | 4 | Most colours to separate in an image |
| `--sayfa` | 1 | PDF page |

Tests: first `python -m pip install pytest`, then `python -m pytest`.
When releasing to `main`, increase `SURUM` in `guncelle.py`; ZIP copies update only when it grows.

---

## Türkçe

SVG çizimlerini, PDF'leri ve görselleri 3D yazıcıda basılabilir, perçinle birleşen **ayrı parçalara** çevirir.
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
3. Gerekli paketleri kurun. Windows'ta bu adımı atlayabilirsiniz: program ilk açılışta kendisi kurar.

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

Yeşil mata veya **Dosya seç** düğmesine tıklayın. Mat, parçaları gerçek ölçüsüyle, perçinleri çelik başlarıyla gösterir;
bir parçanın üstüne gelince boyutu ve katı yazar. Ayarları değiştirdikçe önizleme kendiliğinden yenilenir.
**Klasör seç** ile kayıt yerini seçin; her çizim orada kendi `<ad>_cikti` klasörüne yazılır.
Sonra **Baskı dosyalarını oluştur**'a ve **Klasörü aç**'a basın.

### Desteklenen dosyalar

| Tür | Nasıl okunur? |
|---|---|
| SVG, SVGZ | Şekiller çizildiği gibi |
| Çizim içeren PDF | Şekiller çizildiği gibi, gerçek ölçüsünde. Bu sayfalardaki yazı ve resimler atlanır. Sayfa `--sayfa` ile seçilir |
| Taranmış PDF | Görsel olarak, gerçek ölçüsünde |
| PNG, JPG, WEBP, HEIC, AVIF, GIF, BMP, TIFF, ICO, TGA, PSD, JP2... | Her renk bölgesi bir parça olur. `-g` verilmezse uzun kenar 100 mm'dir |

Görsellerde en iyi sonucu düz veya saydam zemin üzerinde az sayıda düz renk verir; fotoğraflar yüzlerce parçaya bölünür.
Başka bir rengin içinde kalan renk onun üstüne konur. Görselde alttaki parçanın devamı görünmediği için
üst üste binen kolları perçinlemek istiyorsanız SVG veya PDF kullanın. Üst üste konan renkleri `--oto-percin` perçinler.

### Güncelleme

Program veya penceresi her açıldığında GitHub'daki yeni sürümü alır ve eksik kütüphaneleri kurar.
İnternet yoksa iki adım da atlanır. ZIP kopyasında program dosyalarını değiştirdiyseniz eski halleri `yedek/` klasöründe kalır.
Git kopyası yalnız `main` dalında ve yerel değişiklik yokken güncellenir. Atlamak için: `--guncelleme-yok`.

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
| `montaj_destekli.3mf` | Birleşik hali, tek katı parça olarak. Havada kalan yerlerin altında elle kırılabilen ince destek duvarları vardır. Bunda perçinler dönmez |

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
| `--renk` | 4 | Görselde ayrılacak en çok renk |
| `--sayfa` | 1 | PDF sayfası |

Test: önce `python -m pip install pytest`, sonra `python -m pytest`.
`main`'e yeni sürüm koyarken `guncelle.py` içindeki `SURUM` değerini artırın; ZIP kopyaları ancak o zaman güncellenir.
