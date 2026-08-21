import csv
import chromadb
import ollama
import os
import sys
import sqlite3
import re  # Noktalama işaretlerini temizlemek için eklendi

# Veritabanı ve Lichess veri yolları
DB_PATH = "./chroma_db"
SQLITE_PATH = "./chess_data.db"
DATA_DIR = "./chess-openings"

def init_dbs():
    # 1. ChromaDB (Vektör Veritabanı) Başlat
    client = chromadb.PersistentClient(path=DB_PATH)
    collection = client.get_or_create_collection(name="chess_openings")
    
    # 2. SQLite (Metin Veritabanı) Başlat
    conn = sqlite3.connect(SQLITE_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS openings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            eco TEXT,
            name TEXT,
            pgn TEXT
        )
    ''')
    conn.commit()
    
    return collection, conn

def load_and_embed_data(collection, conn):
    files_to_load = ['a.tsv', 'b.tsv', 'c.tsv', 'd.tsv', 'e.tsv']
    
    if not os.path.exists(DATA_DIR):
        print(f"HATA: Veri klasörü bulunamadı -> {DATA_DIR}")
        sys.exit(1)

    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM openings")
    sql_count = cursor.fetchone()[0]

    if collection.count() == 0 or sql_count == 0:
        print("Tüm satranç açılışları SQL ve ChromaDB'ye kaydediliyor. (Bu işlem birkaç dakika sürebilir)...")
        
        global_id = 0
        docs, metadatas, ids, embeddings = [], [], [], []
        
        for file_name in files_to_load:
            file_path = os.path.join(DATA_DIR, file_name)
            if not os.path.exists(file_path):
                continue
                
            print(f"-> {file_name} dosyası işleniyor...")
            with open(file_path, 'r', encoding='utf-8') as file:
                reader = csv.reader(file, delimiter='\t')
                next(reader) 
                
                for row in reader:
                    if len(row) >= 3:
                        eco, name, pgn = row[0], row[1], row[2]
                        
                        # 1. SQL'e Ekle
                        cursor.execute("INSERT INTO openings (eco, name, pgn) VALUES (?, ?, ?)", (eco, name, pgn))
                        
                        # 2. ChromaDB için Hazırla
                        doc_text = f"Açılış Adı: {name}, ECO Kodu: {eco}, Hamleler: {pgn}"
                        emb = ollama.embeddings(model="nomic-embed-text", prompt=doc_text)["embedding"]
                        
                        docs.append(doc_text)
                        metadatas.append({"eco": eco, "name": name})
                        ids.append(str(global_id))
                        embeddings.append(emb)
                        global_id += 1
                        
                        if len(docs) >= 500:
                            collection.add(ids=ids, embeddings=embeddings, documents=docs, metadatas=metadatas)
                            conn.commit()
                            docs, metadatas, ids, embeddings = [], [], [], []
        
        if len(docs) > 0:
            collection.add(ids=ids, embeddings=embeddings, documents=docs, metadatas=metadatas)
            conn.commit()
            
        print(f"\nTOPLAM {global_id} adet açılış başarıyla her iki veritabanına da kaydedildi!")
    else:
        print(f"Veriler veritabanlarında zaten mevcut (SQL: {sql_count}, Chroma: {collection.count()}).")

def ask_question(collection, conn, query):
    # KORUMA 1: BOŞLUK VEYA ENTER KONTROLÜ (Sistemin donmasını engeller)
    if not query.strip():
        print("\n[SİSTEM UYARISI] Lütfen geçerli bir hamle dizilimi veya açılış adı girin.\n")
        return
        
    cursor = conn.cursor()
    
    # 1. ADIM: ÖNCE SQL'DE KESİN EŞLEŞME ARA (LIKE ile)
    cursor.execute("SELECT name, eco, pgn FROM openings WHERE pgn LIKE ?", (query + '%',))
    sql_results = cursor.fetchall()
    
    if len(sql_results) > 0:
        print("\n[SİSTEM] Kesin eşleşme SQL veritabanında bulundu! (Hızlı ve Net Sonuç)")
        context_lines = []
        for res in sql_results[:1]: 
            context_lines.append(f"Açılış Adı: {res[0]}, ECO Kodu: {res[1]}, Hamleler: {res[2]}")
        context = "\n".join(context_lines)
    
    # 2. ADIM: SQL'DE YOKSA CHROMA'YA (VEKTÖRE) GEÇ
    else:
        print("\n[SİSTEM] SQL'de kesin eşleşme bulunamadı. Vektör (ChromaDB) aramasına geçiliyor...")
        query_emb = ollama.embeddings(model="nomic-embed-text", prompt=query)["embedding"]
        
        results = collection.query(query_embeddings=[query_emb], n_results=1)
        context = results['documents'][0][0]
    
    print("\n--- Veritabanından Gelen Veri ---")
    print(context)
    print("---------------------------------")
    
    # KOD SEVİYESİNDE GÜVENLİK DUVARI (Regex ile Tam Temizlik ve Tolerans)
    query_clean = re.sub(r'[^a-zA-Z0-9]', '', query).lower()
    context_clean = re.sub(r'[^a-zA-Z0-9]', '', context).lower()
    
    if query_clean not in context_clean:
        print("\n[SİSTEM GÜVENLİĞİ] Yapay zekanın uydurması engellendi. Python doğrudan yanıt veriyor...")
        print("\nAsistanın Cevabı:")
        print("Açılış Adı: Bilinmiyor")
        print("ECO Kodu: Yok")
        print("Açıklama: Bu hamle dizilimi veya giriş veritabanında bulunamadı.\n")
        return 

    # EĞER VERİ GERÇEKTEN VARSA PHI-3'E GÖNDER (Anti-Gevezelik ve Kopyalama Yasağı Kilitli)
    prompt = f"""Sen katı kuralları olan bir veri analizi asistanısın. Görevin, verilen hamleleri SADECE aşağıdaki veritabanında aramaktır.
    
VERİTABANI:
{context}
    
SORULAN HAMLELER: {query}
    
KESİN KURALLAR:
- Aşağıdaki etiketleri ASLA değiştirme, kelimesi kelimesine aynı yaz ("Açılış Adı:", "ECO Kodu:", "Açıklama:").
- Asla kendi kendine giriş cümleleri kurma, yorum yapma veya prompt içindeki metinleri (VERİTABANI, SORULAN HAMLELER vb.) cevaba kopyalama.
- Sadece aşağıda istenen formatı çıktı ver.

CEVAP FORMATI:
Açılış Adı: [Açılışın adını buraya yaz]
ECO Kodu: [ECO kodunu buraya yaz]
Açıklama: Bu açılış {query} hamleleriyle başlar veya bu isimle bilinir.
"""
    
    print("\nOllama (Phi-3) düşünüyor...")
    response = ollama.chat(
        model='phi3', 
        messages=[{'role': 'user', 'content': prompt}],
        options={'temperature': 0.0} 
    )
    print("\nAsistanın Cevabı:\n" + response['message']['content'] + "\n")

if __name__ == "__main__":
    collection, conn = init_dbs()
    load_and_embed_data(collection, conn)
    
    print("\n=======================================================")
    print(" SATRANÇ ASİSTANI (HİBRİT SQL+VEKTÖR + KORUMALI) HAZIR!")
    print(" Çıkmak için 'q', 'quit' veya 'çıkış' yazabilirsiniz.")
    print("=======================================================")
    
    while True:
        kullanici_sorusu = input("\nHamleleri yazın (Örn: 1. e4 e5 Nf3 Nc6) veya sorunuzu sorun:\n> ")
        
        if kullanici_sorusu.lower() in ['q', 'quit', 'çıkış', 'exit']:
            print("Asistandan çıkış yapılıyor. Başarılar!")
            conn.close()
            break
            
        ask_question(collection, conn, kullanici_sorusu)