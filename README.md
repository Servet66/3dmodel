# svg2print

SVG çizimini 3D yazıcıda basılabilir, perçinle birleşen **ayrı parçalara** çevirir.
Çıktılar STL ve 3MF'dir.

## Kurulum ve kullanım

```
pip install -r requirements.txt
python svg2print.py ornek/kol.svg -o cikti
```

### Pencereli kullanım

```
python arayuz.py
```

SVG'yi seçin, önizlemede parçaları ve perçinleri (kırmızı halka) kontrol edin, "Dosyaları üret"e basın.
Windows ve macOS'ta python.org kurulumu yeterlidir. Linux'ta `tkinter` eksikse:
`sudo apt install python3-tk`.

## SVG nasıl çizilmeli?

- Her şekil ayrı bir parçadır. Üst üste binen şekillerde sonra çizilen üst kata gelir.
- **Perçin:** iki parçanın üst üste bindiği yere çapı en çok 8 mm olan bir daire koyun.
  Daha büyük daireler için `id` değerini `percin-1` gibi verin. Çizdiğiniz çap delik çapıdır.
- Tek parçanın üzerindeki küçük daire düz delik olur, perçin üretilmez.
- Dolgusuz (yalnız çizgi) çizimlerde, bir konturun içindeki kontur deliktir.
- Yazıları önce "yola dönüştür" ile şekle çevirin.
- Sayfayı kaplayan beyaz dikdörtgen zemin sayılıp atlanır.

## Çıktılar

| Dosya | İçerik |
|---|---|
| `parca_XX_ad.stl` | Her parça, delikleri açılmış |
| `percin_dÇAP_LBOY.stl` | Başlı perçin (kaç adet gerektiği ekrana yazılır) |
| `pul_dÇAP.stl` | Perçinin ucuna sıkı geçen kilit pulu |
| `tabla_N.3mf` | Hepsi gereken adette, tablaya dizilmiş ayrı nesneler: **bunu basın** |
| `montaj_onizleme.3mf` | Birleşmiş görünüm, basmak için değildir |

Montaj: perçini alttan geçirin, ucuna pulu bastırın. Parçalar perçin etrafında döner.
Sabit kalması için iki perçin kullanın.

## Ayarlar

| Seçenek | Varsayılan | Açıklama |
|---|---|---|
| `-k` | 3 | Parça kalınlığı (mm) |
| `-g` | – | Çizimi bu toplam genişliğe ölçekler (mm); perçin çapları da ölçeklenir |
| `--bosluk` | 0.4 | Mil ile delik arasındaki boşluk; parça zor dönüyorsa artırın |
| `--siki` | 0.1 | Pul ile mil arasındaki boşluk; pul girmiyorsa artırın, düşüyorsa azaltın |
| `--percin-max` | 8 | Bu çapa kadar daireler perçin veya delik sayılır; 0 ise yalnız etiketliler |
| `--oto-percin ÇAP` | – | Perçin çizilmemiş, üst üste binen parçalara kendisi perçin ekler |
| `--tabla` | 220 | Yazıcı tablasının kenarı (mm) |

Test: `pip install pytest && python -m pytest`
