import tkinter as tk
from tkinter import messagebox, filedialog, ttk
import os, re, sqlite3
from fpdf import FPDF
import barcode
from barcode.writer import ImageWriter
from pypdf import PdfReader

# --- VERİTABANI İŞLEMLERİ ---
def veritabanı_hazırla():
    conn = sqlite3.connect("musteriler.db")
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS rehber 
                     (isim TEXT PRIMARY KEY, tel TEXT, adres TEXT, il TEXT, ilce TEXT)''')
    conn.commit()
    conn.close()

def musterı_kaydet(isim, tel, adres, il, ilce):
    try:
        conn = sqlite3.connect("musteriler.db")
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO rehber VALUES (?, ?, ?, ?, ?)", (isim, tel, adres, il, ilce))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Veritabanı kayıt hatası: {e}")

def musterı_sil():
    isim = ent_isim.get().strip()
    if not isim:
        messagebox.showwarning("Uyarı", "Silmek istediğiniz müşteriyi rehberden seçin veya ismini yazın.")
        return
    
    # Silme onayı alma
    onay = messagebox.askyesno("Silme Onayı", f"'{isim}' isimli müşteriyi rehberden kalıcı olarak silmek istediğinize emin misiniz?")
    
    if onay:
        try:
            conn = sqlite3.connect("musteriler.db")
            cursor = conn.cursor()
            cursor.execute("DELETE FROM rehber WHERE isim = ?", (isim,))
            conn.commit()
            if cursor.rowcount > 0:
                messagebox.showinfo("Başarılı", f"'{isim}' rehberden silindi.")
                # Alanları temizle
                ent_isim.delete(0, tk.END)
                ent_tel.delete(0, tk.END)
                ent_adres.delete("1.0", tk.END)
                ent_il.delete(0, tk.END)
                ent_ilce.delete(0, tk.END)
            else:
                messagebox.showwarning("Hata", "Müşteri rehberde bulunamadı.")
            conn.close()
            lb_suggestions.pack_forget()
        except Exception as e:
            messagebox.showerror("Hata", f"Silme işlemi sırasında hata oluştu: {e}")

# --- AUTOCOMPLETE & ARAMA FONKSİYONLARI ---
def on_keyrelease(event):
    value = event.widget.get()
    if value == '':
        lb_suggestions.pack_forget()
    else:
        conn = sqlite3.connect("musteriler.db")
        cursor = conn.cursor()
        cursor.execute("SELECT isim FROM rehber WHERE isim LIKE ?", (f'%{value}%',))
        data = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        if data:
            lb_suggestions.delete(0, tk.END)
            for item in data:
                lb_suggestions.insert(tk.END, item)
            lb_suggestions.pack(fill="x", after=ent_isim, pady=(0, 5))
            lb_suggestions.lift()
        else:
            lb_suggestions.pack_forget()

def on_select(event):
    if lb_suggestions.curselection():
        secilen_isim = lb_suggestions.get(lb_suggestions.curselection())
        ent_isim.delete(0, tk.END)
        ent_isim.insert(0, secilen_isim)
        lb_suggestions.pack_forget()
        musterı_ara_direkt(secilen_isim)

def musterı_ara_direkt(isim):
    conn = sqlite3.connect("musteriler.db")
    cursor = conn.cursor()
    cursor.execute("SELECT tel, adres, il, ilce FROM rehber WHERE isim = ?", (isim,))
    sonuc = cursor.fetchone()
    conn.close()
    if sonuc:
        ent_tel.delete(0, tk.END)
        ent_tel.insert(0, sonuc[0])
        ent_adres.delete("1.0", tk.END)
        ent_adres.insert("1.0", sonuc[1])
        ent_il.delete(0, tk.END)
        ent_il.insert(0, sonuc[2])
        ent_ilce.delete(0, tk.END)
        ent_ilce.insert(0, sonuc[3])

# --- ANA FONKSİYONLAR ---
yazdirilacaklar = []

def listeden_sil():
    try:
        index = liste_box.curselection()[0]
        liste_box.delete(index)
        yazdirilacaklar.pop(index)
    except:
        messagebox.showwarning("Uyarı", "Lütfen listeden bir kayıt seçin.")

def adres_temizle(metin, pk=""):
    if not metin: return ""
    yasakli = [
        "T.C. KİMLİK NO", "T.C. KIMLIK NO", "POSTA KODU", "ADRES:", "Adres:",
        "Ülke/Şehir/İlçe", "Ülke", "Şehir", "İlçe", "TÜRKİYE", "TURKIYE", "Sipariş No"
    ]
    for y in yasakli:
        metin = re.compile(re.escape(y), re.IGNORECASE).sub("", metin)
    
    metin = metin.replace(" / ", " ").replace("/", " ").replace(":", "")
    temiz = " ".join(metin.split()).strip()
    
    if pk and pk not in temiz: temiz = f"{temiz} {pk}"
    return temiz

def listeye_ekle(kaynak, isim, adres, kod="", tel="", sube="", sip_no="", odeme="GÖNDERİCİ", il="", ilce=""):
    isim = isim.replace(":", "").replace('"', '').strip()
    if "kilisli" in kaynak.lower(): kaynak = "kilislibaharat.com"
    
    yazdirilacaklar.append({
        "kaynak": kaynak, "isim": isim, "adres": adres,
        "kod": kod, "tel": tel, "sube": sube, "sip_no": sip_no, "odeme": odeme,
        "il": il.upper(), "ilce": ilce.upper()
    })
    liste_box.insert(tk.END, f"[{kaynak}] {isim}")
    if kaynak == "DİĞER": musterı_kaydet(isim, tel, adres, il, ilce)

def coklu_pdf_oku():
    dosya_yollari = filedialog.askopenfilenames(filetypes=[("PDF Dosyalari", "*.pdf")])
    if not dosya_yollari: return
    adet = 0
    for dosya in dosya_yollari:
        try:
            reader = PdfReader(dosya)
            for sayfa in reader.pages:
                metin = sayfa.extract_text()
                if not metin or len(metin.strip()) < 10: continue
                
                kod_m = re.search(r'733\d{13}', metin)
                kod = kod_m.group() if kod_m else ""
                
                if "trendyol" in metin.lower():
                    sip_no_m = re.search(r'(?:Sipariş No|Sipariş No\s*:)\s*(\d+)', metin)
                    sip_no = sip_no_m.group(1) if sip_no_m else ""
                    sube_m = re.search(r'Çıkış\s*Şubesi\s*[:\s]*(.*?)(?:\n|$)', metin, re.S)
                    sube = sube_m.group(1).replace(':', '').strip() if sube_m else ""
                    
                    try:
                        if "Ad-Soyad" in metin:
                            isim_kısmi = metin.split("Ad-Soyad")[1].split("\n")[0]
                            isim = isim_kısmi.replace(":", "").strip()
                            adres_kısmi = metin.split("Adres")[1].split("Çıkış")[0]
                            ham_adres = adres_temizle(adres_kısmi)
                        else:
                            isim = "Müşteri"; ham_adres = ""
                    except:
                        isim = "Müşteri"; ham_adres = ""
                        
                    listeye_ekle("TRENDYOL", isim, ham_adres, kod, sube=sube, sip_no=sip_no)
                else:
                    tel_m = re.search(r'(0?5\d{2}\s?\d{3}\s?\d{2}\s?\d{2})', metin)
                    isim_m = re.search(r"(?:Ad Soyad|Müşteri|Alıcı)\s*[:\-]?\s*(.*)", metin, re.I)
                    isim = isim_m.group(1).split('\n')[0] if isim_m else "Site Müşterisi"
                    try:
                        if "Adres" in metin:
                            ham_adres = metin.split("Adres")[1].split("Telefon")[0]
                            ham_adres = adres_temizle(ham_adres)
                        else: ham_adres = ""
                    except: ham_adres = ""
                    listeye_ekle("kilislibaharat.com", isim, ham_adres, tel=tel_m.group() if tel_m else "", odeme="GÖNDERİCİ")
                adet += 1
        except Exception as e: print(f"Hata: {e}")
    messagebox.showinfo("Başarılı", f"{adet} sipariş yüklendi.")

def manuel_ekle():
    isim = ent_isim.get().strip()
    adres = ent_adres.get("1.0", tk.END).strip()
    tel = ent_tel.get().strip()
    il = ent_il.get().strip()
    ilce = ent_ilce.get().strip()
    if not isim or not adres: 
        messagebox.showwarning("Hata", "İsim ve Adres boş bırakılamaz!")
        return
    listeye_ekle("DİĞER", isim, adres, tel=tel, odeme=var_odeme.get(), il=il, ilce=ilce)
    ent_isim.delete(0, tk.END); ent_adres.delete("1.0", tk.END); ent_tel.delete(0, tk.END)
    ent_il.delete(0, tk.END); ent_ilce.delete(0, tk.END)
    lb_suggestions.pack_forget()

def pdf_olustur():
    if not yazdirilacaklar: return
    gecici_barkodlar = []
    try:
        pdf = FPDF()
        f_yolu = "C:\\Windows\\Fonts\\verdana.ttf"; fb_yolu = "C:\\Windows\\Fonts\\verdanab.ttf"
        f_n = 'Verdana' if os.path.exists(f_yolu) else 'Arial'
        if f_n == 'Verdana':
            pdf.add_font('Verdana', '', f_yolu); pdf.add_font('Verdana', 'B', fb_yolu)
        
        masaustu = os.path.join(os.path.join(os.environ['USERPROFILE']), 'Desktop')
        for i, v in enumerate(yazdirilacaklar):
            if i % 3 == 0: pdf.add_page()
            y = (i % 3) * 92 + 10 
            pdf.rect(10, y, 190, 90)
            pdf.set_xy(15, y + 5); pdf.set_font(f_n, 'B', 14); pdf.cell(100, 10, "KİLİSLİOĞLU BAHARAT")
            cy = y + 18
            if v['sip_no']:
                pdf.set_xy(15, cy); pdf.set_font(f_n, 'B', 10); pdf.cell(100, 6, f"Sipariş No: {v['sip_no']}"); cy += 6
            if v['sube']:
                pdf.set_xy(15, cy); pdf.set_font(f_n, 'B', 10); pdf.cell(100, 6, f"Şube: {v['sube']}"); cy += 7
            pdf.set_xy(15, cy); pdf.set_font(f_n, 'B', 12); pdf.cell(100, 8, f"Alıcı: {v['isim']}"); cy += 9
            if v['tel']:
                pdf.set_xy(15, cy); pdf.set_font(f_n, 'B', 11); pdf.cell(100, 7, f"Tel: {v['tel']}"); cy += 8
            
            pdf.set_xy(15, cy); pdf.set_font(f_n, '', 10)
            tam_adres = v['adres']
            if v['il'] or v['ilce']:
                tam_adres += f"\n{v['ilce']} / {v['il']}"
            pdf.multi_cell(105, 5, f"Adres: {tam_adres}")
            
            pdf.set_xy(135, y + 8); pdf.set_font(f_n, 'B', 10); pdf.set_text_color(255, 255, 255); pdf.set_fill_color(0, 0, 0)
            pdf.cell(55, 8, v['kaynak'], fill=True, align='C'); pdf.set_text_color(0, 0, 0)
            
            if v['kaynak'] == "TRENDYOL" and v['kod']:
                w_opts = {'module_width': 0.45, 'module_height': 15.0, 'write_text': False, 'dpi': 600}
                b_path = os.path.join(masaustu, f"temp_b_{i}")
                barcode.get_barcode_class('code128')(v['kod'], writer=ImageWriter()).save(b_path, options=w_opts)
                pdf.image(b_path + ".png", x=128, y=y + 25, w=68, h=25)
                gecici_barkodlar.append(b_path + ".png")
                pdf.set_xy(135, y + 52); pdf.set_font(f_n, 'B', 10); pdf.cell(55, 5, v['kod'], align='C')
            else:
                pdf.set_xy(135, y + 40); pdf.set_font(f_n, 'B', 10); pdf.cell(55, 6, "YURTİÇİ KARGO", align='C')
                pdf.set_xy(135, y + 47); pdf.rect(135, y + 46, 55, 22)
                pdf.set_font(f_n, 'B', 8); pdf.set_xy(135, y + 48)
                pdf.multi_cell(55, 5, f"KARGO ÜCRETİ:\n{v['odeme']} TARAFINDAN\nÖDENECEKTİR", align='C')

        yol = os.path.join(masaustu, "Kilisli_Etiket_Son.pdf")
        pdf.output(yol)
        for d in gecici_barkodlar: 
            try: os.remove(d)
            except: pass
        os.startfile(yol)
    except Exception as e: messagebox.showerror("Hata", str(e))

# --- ARAYÜZ ---
veritabanı_hazırla()
root = tk.Tk()
root.title("KİLİSLİOĞLU BAHARAT - Lojistik Paneli")
root.geometry("1000x850")

main_f = tk.Frame(root)
main_f.pack(fill="both", expand=True, padx=10, pady=10)

left_f = tk.Frame(main_f)
left_f.pack(side="left", fill="both", expand=True)

tk.Button(left_f, text="📁 TRENDYOL / SİTE PDF SEÇ", command=coklu_pdf_oku, bg="#2C3E50", fg="white", font="bold", height=2).pack(fill="x", pady=5)
liste_box = tk.Listbox(left_f, height=25, font=("Arial", 10))
liste_box.pack(fill="both", expand=True)
tk.Button(left_f, text="❌ SEÇİLENİ LİSTEDEN SİL", command=listeden_sil, bg="#C0392B", fg="white").pack(fill="x", pady=5)

right_f = tk.LabelFrame(main_f, text=" MANUEL GİRİŞ / REHBER ", padx=15, pady=15)
right_f.pack(side="right", fill="y", padx=10)

tk.Label(right_f, text="Alıcı Ad Soyad:", font="bold").pack(anchor="w")
ent_isim = tk.Entry(right_f, width=40, font=("Arial", 11))
ent_isim.pack(pady=(0, 0), fill="x")
ent_isim.bind('<KeyRelease>', on_keyrelease)

lb_suggestions = tk.Listbox(right_f, height=6, bg="#FEFEFE", font=("Arial", 10))
lb_suggestions.bind('<<ListboxSelect>>', on_select)

tk.Label(right_f, text="Telefon:", font="bold").pack(anchor="w", pady=(10, 0))
ent_tel = tk.Entry(right_f, width=40, font=("Arial", 11))
ent_tel.pack(pady=5, fill="x")

loc_f = tk.Frame(right_f)
loc_f.pack(fill="x", pady=5)
tk.Label(loc_f, text="İlçe:", font="bold").grid(row=0, column=0, sticky="w")
ent_ilce = tk.Entry(loc_f, width=18, font=("Arial", 11))
ent_ilce.grid(row=1, column=0, padx=(0,5))

tk.Label(loc_f, text="İl:", font="bold").grid(row=0, column=1, sticky="w")
ent_il = tk.Entry(loc_f, width=18, font=("Arial", 11))
ent_il.grid(row=1, column=1)

tk.Label(right_f, text="Adres:", font="bold").pack(anchor="w", pady=(10, 0))
ent_adres = tk.Text(right_f, width=40, height=5, font=("Arial", 10))
ent_adres.pack(pady=5, fill="x")

tk.Label(right_f, text="Kargo Ödeme:", font="bold").pack(anchor="w", pady=(10, 0))
var_odeme = tk.StringVar(value="GÖNDERİCİ")
tk.Radiobutton(right_f, text="GÖNDERİCİ ÖDER", variable=var_odeme, value="GÖNDERİCİ").pack(anchor="w")
tk.Radiobutton(right_f, text="ALICI ÖDER", variable=var_odeme, value="ALICI").pack(anchor="w")

# Rehber butonları
tk.Button(right_f, text="➕ LİSTEYE / REHBERE EKLE", command=manuel_ekle, bg="#27AE60", fg="white", font="bold", height=2).pack(fill="x", pady=(20, 5))
tk.Button(right_f, text="🗑️ SEÇİLEN MÜŞTERİYİ REHBERDEN SİL", command=musterı_sil, bg="#95a5a6", fg="white", font="bold").pack(fill="x", pady=5)

tk.Button(root, text="🖨️ TÜM ETİKETLERİ PDF OLARAK YAZDIR", command=pdf_olustur, bg="#000000", fg="white", font="Arial 14 bold", height=3).pack(fill="x", padx=10, pady=10)

root.mainloop()