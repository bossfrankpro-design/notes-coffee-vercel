import random
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from supabase import create_client, Client
import requests

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SUPABASE_URL = "https://firlgkhvmynxdfvfthqu.supabase.co"
SUPABASE_KEY = ""
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

TELEGRAM_BOT_TOKEN = "8814162336:AAEp_HypQESUvr9G1Tuiyud0x3X_r6u17Kg"
TELEGRAM_CHAT_ID = "-1004296952909"

class ItemPesanan(BaseModel):
    nama_menu: str
    qty: int
    es: str
    gula: str

class DataPesanan(BaseModel):
    nama_pelanggan: str
    no_wa: str
    waktu_pengambilan: str
    metode_pesanan: str # Baru: Dine In, Pickup, atau Delivery
    alamat: str = "-" # Baru: Untuk alamat Delivery
    items: list[ItemPesanan]

KATALOG_HARGA = {
    'Iced Americano': 10000,
    'Kopi Rumahan': 12000,
    'Palm Sugar Latte': 15000,
    'Hazelnut Latte': 15000,
    'Regal Latte': 15000,
    'Butterscotch Latte': 18000
}

# FITUR BARU: Jalur untuk mengecek status toko dari web React
@app.get("/api/status")
async def cek_status():
    req_status = supabase.table("pengaturan").select("*").eq("nama_setting", "toko_buka").execute()
    status = req_status.data[0]['status'] if req_status.data else True
    return {"toko_buka": status}

@app.post("/api/pesanan")
async def buat_pesanan(pesanan: DataPesanan):
    req_status = supabase.table("pengaturan").select("*").eq("nama_setting", "toko_buka").execute()
    if req_status.data and not req_status.data[0]['status']:
        raise HTTPException(status_code=400, detail="Maaf, Notes Coffee sedang tutup. Silakan pesan kembali nanti.")
    order_id = f"ORD-{random.randint(100000, 999999)}"
    subtotal = 0
    teks_rincian = ""
    
    for item in pesanan.items:
        harga_satuan = KATALOG_HARGA.get(item.nama_menu, 0)
        total_item = harga_satuan * item.qty
        subtotal += total_item
        teks_rincian += f"- {item.qty}x {item.nama_menu} (Es: {item.es}, Gula: {item.gula})\n"

    kode_unik = random.randint(11, 99)
    # Ongkir dihilangkan dari kalkulasi. Hanya Harga Kopi + Kode Unik.
    total_tagihan = subtotal + kode_unik 

    # Logika Teks Notifikasi Telegram
    if pesanan.metode_pesanan == "Delivery":
        info_metode = f"🛵 *Metode:* Delivery Ojol\n📍 *Alamat:* {pesanan.alamat}\n⚠️ *Ongkir bayar tunai ke driver*"
    else:
        info_metode = f"🏪 *Metode:* {pesanan.metode_pesanan}"

    data_supabase = {
        "order_id": order_id,
        "nama_pelanggan": pesanan.nama_pelanggan,
        "no_wa": pesanan.no_wa,
        "waktu_pengambilan": pesanan.waktu_pengambilan,
        "rincian_pesanan": f"[{pesanan.metode_pesanan}] {teks_rincian.strip()}",
        "total_tagihan": total_tagihan,
        "alamat": pesanan.alamat,
        "status_dapur": "ANTRE"
    }
    
    try:
        supabase.table("pesanan").insert(data_supabase).execute()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal simpan: {str(e)}")

    pesan_telegram = (
        f"🔔 *PESANAN BARU MASUK!*\n"
        f"---------------------------\n"
        f"📦 ID: #{order_id}\n"
        f"👤 Pelanggan: {pesanan.nama_pelanggan}\n"
        f"📞 WA: {pesanan.no_wa}\n"
        f"⏰ Waktu: {pesanan.waktu_pengambilan}\n"
        f"{info_metode}\n"
        f"---------------------------\n"
        f"*Rincian Menu:*\n{teks_rincian}"
        f"---------------------------\n"
        f"💵 *TOTAL CEK DANA:* `Rp{total_tagihan:,}`\n"
        f"_(Termasuk kode unik: Rp{kode_unik})_\n"
    )
    
    requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage", json={
        "chat_id": TELEGRAM_CHAT_ID,
        "text": pesan_telegram,
        "parse_mode": "Markdown"
    })

    return {
        "status": "Sukses",
        "order_id": order_id,
        "total_tagihan": total_tagihan
    }