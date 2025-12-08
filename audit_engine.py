# audit_engine.py
import requests, re, io, os, csv
from bs4 import BeautifulSoup
from PyPDF2 import PdfReader
from datetime import datetime
from dotenv import load_dotenv

# Muat variabel dari file .env
load_dotenv()

# ===== LOGIKA KUNCI API (SEARCHAPI.IO) =====
api_keys_str = os.getenv("SEARCHAPI_IO_KEYS", "")
API_KEYS_LIST = [key.strip() for key in api_keys_str.split(',') if key.strip()]

if not API_KEYS_LIST:
    raise ValueError("SEARCHAPI_IO_KEYS tidak ditemukan di .env.")

current_key_index = 0

# Regex "Greedy" yang mengizinkan spasi/enter di tengah URL
# butuh ini untuk menangkap link yang putus baris, 
# tapi akan memecah jika ada 2 link bergabung di dalamnya.
GOOGLE_LINK_PATTERN = re.compile(r"https://(?:docs|drive)\.google\.com/[a-zA-Z0-9\-\._~:/?#\[\]@!$&'()*+,;=%\s]+")

# Dilanjutkan dengan fungsi extract_google_links pada Gamabar 4.7

def extract_google_links(url):
    """
    Ekstraksi Canggih: Regex Toleran Spasi + Link Splitter (Pemisah Link Ganda).
    """
    try:                                        # 4. Focused Crawling (Metode Utama)
        resp = requests.get(url, timeout=20)    # 4. Focused Crawling (Metode Utama)
        resp.raise_for_status()                 # 4. Focused Crawling (Metode Utama)
    except:
        return []

    links = set()
    ctype = resp.headers.get("Content-Type", "").lower()

    if "text/html" in ctype:            # 5. Ekstraksi Link
        try:
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "docs.google.com" in href or "drive.google.com" in href:
                    links.add(sanitize_google_url(href))
        except:
            pass

    elif "application/pdf" in ctype:    # 5. Ekstraksi Link
        try:
            pdf = PdfReader(io.BytesIO(resp.content))
            for page in pdf.pages:
                # METODE 1: Metadata
                if "/Annots" in page:
                    try:
                        for annot in page["/Annots"]:
                            obj = annot.get_object()
                            if "/A" in obj and "/URI" in obj["/A"]:
                                uri = obj["/A"]["/URI"]
                                if "google.com" in uri:
                                    links.add(sanitize_google_url(uri))
                    except Exception:
                        pass

                # METODE 2: Text Extraction dengan "Link Splitter"
                text = page.extract_text() or ""
                
                # Regex menangkap string panjang (mungkin berisi 2 link: "Link1...Link2")
                raw_matches = GOOGLE_LINK_PATTERN.findall(text)
                
                for raw_link in raw_matches:
                    # --- LOGIKA SPLITTER ---
                    # Kalo ada 'https://' muncul ulang di tengah string (indeks > 0),
                    # berarti ini adalah 2 link yang tergabung. Harus dipisahkan.
                    
                    # Trik: Ganti "https://" dengan tanda pemisah unik, lalu split
                    if raw_link.find("https://", 1) != -1:
                        # Sisipkan pemisah sebelum https kedua, ketiga, dst
                        split_candidates = raw_link.replace("https://", "|||https://").split("|||")
                        candidates = [c for c in split_candidates if c.strip()]
                    else:
                        candidates = [raw_link]

                    # Proses setiap pecahan link
                    for cand in candidates:
                        clean_link = sanitize_google_url(cand)
                        # Validasi panjang minimal & domain
                        if len(clean_link) > 25 and "google.com" in clean_link: 
                            links.add(clean_link)
                    
        except Exception as e:
            print(f"Error parsing PDF {url}: {e}")
            pass

    return list(links)

def google_search(query, num=5):
    global current_key_index
    num_keys = len(API_KEYS_LIST)
    
    for i in range(num_keys):
        key_to_try = API_KEYS_LIST[current_key_index]
        
        # --- DEBUG PRINT ---
        print(f"[*] Mencoba search dengan Key indeks {current_key_index}...")
        
        url = "https://www.searchapi.io/api/v1/search"
        params = {"api_key": key_to_try, "engine": "google", "q": query, "num": num}
        
        try:
            r = requests.get(url, params=params)
            
            # --- DEBUG PRINT ERROR ---
            if r.status_code != 200:
                print(f"[!] ERROR API: {r.status_code} - {r.text}")
            # ----------------------------------------------

            r.raise_for_status() 
            return r.json().get("organic_results", [])

        except requests.exceptions.RequestException as e:
            print(f"[!] Exception terjadi: {e}") # Print error Python
            current_key_index = (current_key_index + 1) % num_keys 
            
    print("[!!!] SEMUA KEY GAGAL.") # Info jika semua key mati
    return []

def sanitize_google_url(url):
    """
    Membersihkan URL dari spasi, newline, dan 'sampah' teks PDF.
    """
    # 1. Hapus semua spasi/newline/tab
    url = re.sub(r'\s+', '', url)

    # 2. Pembersihan Sampah Spesifik
    # Kalo ada "..." di akhir (sisa pemisahan link), potong
    if "..." in url:
        url = url.split("...")[0]

    # 3. LOGIKA GID (Google Sheets)
    if "gid=" in url:
        try:
            base_part, gid_part = url.split("gid=", 1)
            match = re.match(r'^(\d+)', gid_part)
            if match:
                return f"{base_part}gid={match.group(1)}"
        except:
            pass

    # 4. LOGIKA UMUM (Stop di Titik + Huruf Besar)
    match_dot_cap = re.search(r'(\.[A-Z][a-z]+)', url)
    if match_dot_cap:
        url = url[:match_dot_cap.start()]

    # 5. LOGIKA LIST (Stop di Titik + Angka + Titik)
    match_list_item = re.search(r'(\.\d+\.)', url)
    if match_list_item:
        url = url[:match_list_item.start()]
        
    # 6. Pembersihan Akhir (Hapus titik/koma di ujung)
    url = url.rstrip('.,;')

    return url

def check_public_access(url):
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            text = resp.text.lower()
            denied_keywords = [
                "anda memerlukan akses", "minta akses", "akses ditolak", 
                "url yang diminta tidak ditemukan", "you need permission", 
                "request access", "access denied", "404 error", "not found",
                "halaman tidak ditemukan", "page not found"
            ]
            if any(err in text for err in denied_keywords):
                return "Tidak bisa diakses (Akses ditolak/404)"
            return "Publik"
        return f"Tidak bisa diakses ({resp.status_code})"
    except:
        return "Tidak bisa diakses (Error)"

def detect_sde_risk(title, url, content_snippet=""):
    keywords = [
        "username", 
        "password", 
        "email", 
        "phone", 
        "confidential", 
        "internal", 
        "employee", 
        "private", 
        "client", 
        "credentials", 
        "secret", 
        "admin", 
        "login"
    ]
    keyword_risks = []
    access_risks = []
    combined = (title + " " + url + " " + content_snippet).lower()
    
    for kw in keywords:
        if kw in combined:
            keyword_risks.append(f"Kata sensitif: '{kw}'")
    
    if "/edit" in url:
        access_risks.append("Mode akses: EDIT (potensi tinggi)")
    elif "/comment" in url:
        access_risks.append("Mode akses: COMMENT")
    elif "/view" in url:
        access_risks.append("Mode akses: VIEW")
        
    if not keyword_risks:
        keyword_risks.append("Tidak ada risiko SDE terdeteksi") 
        
    return keyword_risks + access_risks

def normalize_google_id(url):
    patterns = [
        r"/d/([a-zA-Z0-9-_]+)", 
        r"id=([a-zA-Z0-9-_]+)", 
        r"/file/d/([a-zA-Z0-9-_]+)",
        r"/folders/([a-zA-Z0-9-_]+)",
        r"key=([a-zA-Z0-9-_]+)"
    ]
    for p in patterns:
        match = re.search(p, url)
        if match:
            return match.group(1)
    return url

def filter_links_smart(links_list):
    if not links_list:
        return []
        
    grouped = {}
    for link, status, flags in links_list:
        gid = normalize_google_id(link)
        if gid not in grouped:
            grouped[gid] = []
        grouped[gid].append((link, status, flags))
    
    final_ids = set(grouped.keys())
    ids_to_remove = set()
    sorted_ids = sorted(final_ids, key=len, reverse=True)
    
    for i in range(len(sorted_ids)):
        long_id = sorted_ids[i]
        for j in range(i + 1, len(sorted_ids)):
            short_id = sorted_ids[j]
            if short_id in long_id and short_id != long_id:
                ids_to_remove.add(short_id)
                
    cleaned_list = []
    for gid, items in grouped.items():
        if gid in ids_to_remove:
            continue
        items.sort(key=lambda x: len(x[0]), reverse=True)
        cleaned_list.append(items[0])
        
    return cleaned_list

def duster(data):
    """
    Deduplikasi data dan mengembalikan (data_bersih, konten_log_string)
    """
    seen_ids = set()
    cleaned = []
    
    # Gunakan List sebagai buffer log di memori
    log_buffer = []
    log_buffer.append(f"=== Log Duster: Duplikat yang Dihapus ({datetime.now()}) ===")
    
    for item in data:
        unique_links = []
        if "google_links" not in item: continue
        
        item_links_filtered = filter_links_smart(item["google_links"])  # 7. Deduplikasi dan Dokumentasi
        
        # 7. Deduplikasi dan Dokumentasi
        for link, status, sde_flags in item_links_filtered:
            file_id = normalize_google_id(link)
            if file_id not in seen_ids:
                seen_ids.add(file_id)
                unique_links.append((link, status, sde_flags))
            else:
                log_buffer.append(f"- Duplicate Removed: {link} (ID: {file_id})")
        
        if unique_links:
            item["google_links"] = unique_links
            cleaned.append(item)
            
    # Gabungkan list menjadi satu string panjang dengan baris baru
    log_content = "\n".join(log_buffer)
    return cleaned, log_content

def generate_txt_content(data, domain):
    """
    Menghasilkan string konten untuk file TXT (tanpa menyimpan file)
    """
    output = io.StringIO()
    output.write(f"=== LAPORAN AUDIT DORKWATCH: {domain} ===\n")
    
    for item in data:
        output.write(f"\n[{item['category']}] {item['title']}\n")
        output.write(f"Sumber: {item['url']}\n")
        if "google_links" in item:
            for link, status, flags in item["google_links"]:
                output.write(f"  -> {link}\n")
                output.write(f"     Status: {status}\n")
                for flag in flags:
                    output.write(f"     ⚠️ {flag}\n")
        output.write("-" * 40 + "\n")
        
    return output.getvalue()

def generate_csv_content(data):
    """
    Menghasilkan string konten untuk file CSV (tanpa menyimpan file)
    """
    output = io.StringIO()
    # Gunakan delimiter titik koma agar rapi di Excel Indonesia
    writer = csv.writer(output, delimiter=';')
    
    writer.writerow(["Kategori", "Judul", "URL Sumber", "Link Google Docs/Drive", "Status", "Risiko SDE"])
    for item in data:
        if "google_links" in item:
            for link, status, flags in item["google_links"]:
                writer.writerow([item["category"], item["title"], item["url"], link, status, " | ".join(flags)])
                
    return output.getvalue()

def run_audit(domain, limit=10):
    queries = [
        ("Docs Exposure", f"site:{domain} docs.google.com/spreadsheets"),
        ("Docs Exposure", f"site:{domain} docs.google.com/document/d/"),
        ("Drive Exposure", f"site:{domain} drive.google.com/file"),
        ("Drive Exposure", f"site:{domain} drive.google.com/drive/folders"),
        ("Drive Exposure", f"site:{domain} drive.google.com/open?id=")
    ] # 2. Eksekusi Query Dork

    hasil = []
    total = 0
    
    for category, query in queries:
        if total >= limit: break
        results = google_search(query, num=limit - total)
        
        for item in results:
            if total >= limit: break
            
            links_from_snippet = GOOGLE_LINK_PATTERN.findall(item.get('snippet', ''))
            links_from_page = extract_google_links(item['link'])
            
            g_links_raw = list(set(
                [sanitize_google_url(l) for l in links_from_snippet] + 
                links_from_page
            )) 
            
            g_links = []
            for gl in g_links_raw:
                if "google.com" not in gl: continue
                
                # Cek Status HTTP (200/404/403)
                status = check_public_access(gl)                                        # 6. Analisis Risiko
                flags = detect_sde_risk(item['title'], gl, item.get('snippet', ''))     # 6. Analisis Risiko
                g_links.append((gl, status, flags))
                
            if g_links:
                hasil.append({
                    "category": category,
                    "title": item['title'],
                    "url": item['link'],
                    "google_links": g_links
                })
                total += 1

    # Proses In-Memory (Tanpa simpan file)
    hasil, log_content = duster(hasil)
    
    if not hasil:
        return [], None, None, None
        
    txt_content = generate_txt_content(hasil, domain)
    csv_content = generate_csv_content(hasil)
    
    return hasil, txt_content, csv_content, log_content