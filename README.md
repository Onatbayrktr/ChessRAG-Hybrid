# Satranç RAG Projesi

Bu proje, Lichess veritabanındaki satranç açılışlarını kullanarak tamamen yerel (local) çalışan bir Retrieval-Augmented Generation (RAG) uygulamasıdır. 

## Kurulum ve Çalıştırma Adımları

**1. Gerekli kütüphaneleri yükleyin:**
Proje dizininde terminali açıp bağımlılıkları kurun.
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**2. Gerekli Ollama modellerini indirin:**
```bash
ollama pull phi3
ollama pull nomic-embed-text
```

**3. Lichess satranç açılış veritabanını projeye ekleyin:**
Verilerin uygulamayla aynı klasörde olması için projeyi klonlayın.
```bash
git clone https://github.com/lichess-org/chess-openings.git
```

**4. Uygulamayı Başlatın:**
```bash
python app.py
```

## GitHub Profiline Yükleme Adımları
Projeyi `Onatbayrktr` profiline eklemek için terminalden şu komutları sırasıyla çalıştırın:
```bash
git init
git add .
git commit -m "Satranç açılışları RAG uygulaması eklendi"
git branch -M main
git remote add origin https://github.com/Onatbayrktr/<olusturdugunuz-repo-adi>.git
git push -u origin main
```
# ChessRAG-Hybrid
