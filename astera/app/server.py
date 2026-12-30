#!/usr/bin/env python3
"""
Astera Management — 3D baskı stok ve üretim takibi.
Sadece Python standart kütüphanesi ile çalışır (Python 3.9+). Ek kurulum gerekmez.

Çalıştırma:  python server.py            (varsayılan port 8080)
             python server.py --port 9000
"""
import argparse
import base64
import gzip
import hashlib
import io
import json
import math
import mimetypes
import os
import shutil
import re
import secrets
import socket
import sqlite3
import threading
import time
import traceback
import uuid
import urllib.request
import zipfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import sys

# pythonw (arka plan) ile çalışırken konsol yok; çıktıyı dosyaya yönlendir
if sys.stdout is None or sys.stderr is None:
    _log = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "atolye.log"), "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log
else:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

import trendyol
import bambu
import alarm
import profil
import wa
import kuyruk
import hata
import renk
import notify
import yedek
import etiket
import finans
import musteri
import asama
import isler
import kisiler
import paket
import makine
import ha
import yorum
import kargo
import gunler
import hepsiburada
import push
import canli
import auth
import updater
import diag
import gdrive
import demo

# Windows kayıt defterindeki bozuk MIME eşlemelerine karşı
for _ext, _type in ((".js", "application/javascript"), (".css", "text/css"), (".svg", "image/svg+xml"),
                    (".webp", "image/webp"), (".png", "image/png"), (".jpg", "image/jpeg"), (".html", "text/html")):
    mimetypes.add_type(_type, _ext)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
DATA_DIR = os.environ.get("ATOLYE_DATA_DIR") or os.path.join(BASE_DIR, "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
DB_PATH = os.path.join(DATA_DIR, "atolye.db")

os.makedirs(UPLOAD_DIR, exist_ok=True)

DB_LOCK = threading.RLock()
_conn = None


def db():
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA foreign_keys = ON")
        _conn.execute("PRAGMA journal_mode = WAL")
    return _conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    print_type TEXT NOT NULL DEFAULT 'FDM',
    thumbnail TEXT,
    grams REAL DEFAULT 0,
    print_minutes INTEGER DEFAULT 0,
    pieces_per_print INTEGER DEFAULT 1,
    file_name TEXT,
    stock INTEGER DEFAULT 0,
    min_stock INTEGER DEFAULT 0,
    barcodes TEXT,
    category TEXT,
    set_size INTEGER DEFAULT 1,
    parts_same_color INTEGER DEFAULT 1,
    notes TEXT,
    archived INTEGER DEFAULT 0,
    created_at INTEGER,
    updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS product_materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    position INTEGER DEFAULT 0,
    color_hex TEXT,
    color_name TEXT,
    brand TEXT
);
CREATE TABLE IF NOT EXISTS print_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER REFERENCES products(id),
    order_id INTEGER REFERENCES custom_orders(id),
    print_type TEXT,
    quantity INTEGER NOT NULL,
    printer TEXT,
    note TEXT,
    started_at INTEGER NOT NULL,
    ends_at INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'printing',
    good_quantity INTEGER,
    finished_at INTEGER
);
CREATE TABLE IF NOT EXISTS stock_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER REFERENCES products(id),
    delta INTEGER NOT NULL,
    stock_after INTEGER,
    reason TEXT,
    ref TEXT,
    note TEXT,
    created_at INTEGER
);
CREATE TABLE IF NOT EXISTS custom_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT,
    last_name TEXT,
    phone TEXT,
    title TEXT,
    details TEXT,
    quantity INTEGER DEFAULT 1,
    price REAL,
    paid REAL,
    order_date TEXT,
    due_date TEXT,
    print_minutes INTEGER,
    printer TEXT,
    status TEXT DEFAULT 'new',
    image TEXT,
    file_name TEXT,
    resin TEXT,
    created_at INTEGER,
    updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS ty_products (
    barcode TEXT PRIMARY KEY,
    stock_code TEXT,
    content_id TEXT,
    main_id TEXT,
    title TEXT,
    sale_price REAL,
    list_price REAL,
    commission REAL,
    images TEXT,
    category TEXT,
    color TEXT,
    url TEXT,
    on_sale INTEGER,
    archived INTEGER,
    updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS ty_buybox (
    barcode TEXT PRIMARY KEY,
    buybox_order INTEGER,
    buybox_price REAL,
    second_price REAL,
    third_price REAL,
    multi INTEGER,
    our_price REAL,
    checked_at INTEGER,
    changed_at INTEGER,
    lost_since INTEGER
);
CREATE TABLE IF NOT EXISTS ty_buybox_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    barcode TEXT,
    buybox_order INTEGER,
    buybox_price REAL,
    second_price REAL,
    our_price REAL,
    at INTEGER
);
CREATE INDEX IF NOT EXISTS idx_bblog ON ty_buybox_log(barcode, at);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS ty_back (
    package_id TEXT PRIMARY KEY,
    at INTEGER
);
CREATE TABLE IF NOT EXISTS ty_com_fix (
    order_number TEXT PRIMARY KEY,
    pct REAL,
    amount REAL,
    updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS ty_notes (
    order_number TEXT PRIMARY KEY,
    note TEXT NOT NULL,
    updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS ty_returns (
    line_key TEXT PRIMARY KEY,
    order_number TEXT,
    product_id INTEGER,
    qty INTEGER,
    decision TEXT,
    decided_at INTEGER
);
CREATE TABLE IF NOT EXISTS ty_lines (
    line_key TEXT PRIMARY KEY,
    order_number TEXT,
    package_id TEXT,
    order_date INTEGER,
    barcode TEXT,
    merchant_sku TEXT,
    product_name TEXT,
    quantity INTEGER,
    ty_status TEXT,
    state TEXT,
    product_id INTEGER,
    updated_at INTEGER,
    packed_at INTEGER
);
CREATE TABLE IF NOT EXISTS product_parts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    position INTEGER DEFAULT 0,
    name TEXT NOT NULL,
    per_unit INTEGER NOT NULL DEFAULT 1,
    minutes INTEGER,
    grams REAL,
    stock INTEGER NOT NULL DEFAULT 0,
    color_hex TEXT,
    color_name TEXT,
    brand TEXT
);
CREATE TABLE IF NOT EXISTS components (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    thumbnail TEXT,
    print_type TEXT DEFAULT 'FDM',
    stock INTEGER NOT NULL DEFAULT 0,
    min_stock INTEGER DEFAULT 0,
    print_minutes INTEGER DEFAULT 0,
    grams REAL DEFAULT 0,
    color_hex TEXT,
    color_name TEXT,
    brand TEXT,
    file_name TEXT,
    notes TEXT,
    archived INTEGER DEFAULT 0,
    created_at INTEGER,
    updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS spools (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    brand TEXT,
    material TEXT DEFAULT 'PLA',
    color_hex TEXT,
    color_name TEXT,
    net_weight REAL DEFAULT 1000,
    remaining REAL DEFAULT 1000,
    tare REAL,
    photo TEXT,
    notes TEXT,
    archived INTEGER DEFAULT 0,
    created_at INTEGER,
    updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS spool_shapes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    svg TEXT NOT NULL,
    created_at INTEGER
);
CREATE TABLE IF NOT EXISTS spool_shape_brands (
    brand_key TEXT PRIMARY KEY,
    brand TEXT NOT NULL,
    shape_id INTEGER NOT NULL REFERENCES spool_shapes(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS job_spools (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES print_jobs(id) ON DELETE CASCADE,
    spool_id INTEGER NOT NULL REFERENCES spools(id),
    grams REAL,
    used REAL
);
CREATE TABLE IF NOT EXISTS spool_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spool_id INTEGER NOT NULL,
    delta REAL NOT NULL,
    remaining_after REAL,
    reason TEXT,
    ref TEXT,
    created_at INTEGER
);
CREATE INDEX IF NOT EXISTS idx_job_spools ON job_spools(job_id);
CREATE INDEX IF NOT EXISTS idx_spool_log ON spool_log(spool_id, created_at);
CREATE TABLE IF NOT EXISTS job_parts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES print_jobs(id) ON DELETE CASCADE,
    part_id INTEGER,
    part_name TEXT,
    quantity INTEGER NOT NULL,
    good_quantity INTEGER
);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON print_jobs(status);
CREATE INDEX IF NOT EXISTS idx_job_parts ON job_parts(job_id);
CREATE INDEX IF NOT EXISTS idx_log_created ON stock_log(created_at);
CREATE INDEX IF NOT EXISTS idx_ty_state ON ty_lines(state);
"""


def _columns(table):
    return {r["name"]: r for r in db().execute(f"PRAGMA table_info({table})")}


def migrate():
    """Eski sürümle oluşturulmuş veritabanlarını verileri koruyarak günceller."""
    c = db()
    cols = _columns("print_jobs")
    if "order_id" not in cols:
        # product_id artık boş olabilir (özel sipariş baskıları); SQLite'ta tablo yeniden kurulur
        c.execute("PRAGMA foreign_keys = OFF")
        c.executescript("""
            ALTER TABLE print_jobs RENAME TO print_jobs_old;
            CREATE TABLE print_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER REFERENCES products(id),
                order_id INTEGER REFERENCES custom_orders(id),
                print_type TEXT,
                quantity INTEGER NOT NULL,
                printer TEXT,
                note TEXT,
                started_at INTEGER NOT NULL,
                ends_at INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'printing',
                good_quantity INTEGER,
                finished_at INTEGER
            );
            INSERT INTO print_jobs(id,product_id,quantity,printer,note,started_at,ends_at,status,good_quantity,finished_at)
                SELECT id,product_id,quantity,printer,note,started_at,ends_at,status,good_quantity,finished_at FROM print_jobs_old;
            DROP TABLE print_jobs_old;
            CREATE INDEX IF NOT EXISTS idx_jobs_status ON print_jobs(status);
        """)
        c.execute("PRAGMA foreign_keys = ON")
    ppcols = _columns("product_parts")
    for col, typ in (("color_hex", "TEXT"), ("color_name", "TEXT"), ("brand", "TEXT"), ("component_id", "INTEGER")):
        if col not in ppcols:
            c.execute(f"ALTER TABLE product_parts ADD COLUMN {col} {typ}")
    if "grams" not in _columns("product_materials"):
        c.execute("ALTER TABLE product_materials ADD COLUMN grams REAL")
    pcols = _columns("products")
    for col, typ in (("category", "TEXT"), ("set_size", "INTEGER DEFAULT 1"), ("parts_same_color", "INTEGER DEFAULT 1"),
                     ("group_id", "INTEGER"), ("variant_label", "TEXT"),
                     ("sale_price", "REAL"), ("cargo_fee", "REAL"), ("extra_cost", "REAL"), ("commission_pct", "REAL"),
                     ("ty_commission", "REAL"), ("ty_title", "TEXT"), ("ty_url", "TEXT"), ("ty_barcode", "TEXT"), ("shelf", "TEXT"),
                     ("plan_off", "INTEGER DEFAULT 0")):
        if col not in pcols:
            c.execute(f"ALTER TABLE products ADD COLUMN {col} {typ}")
    jcols = _columns("print_jobs")
    for col, typ in (("bambu_task", "TEXT"), ("bambu_state", "TEXT"), ("bambu_percent", "INTEGER"), ("bambu_layer", "TEXT"),
                     ("component_id", "INTEGER"), ("file_grams", "REAL"), ("order_items", "TEXT"), ("batch", "TEXT")):
        if col not in jcols:
            c.execute(f"ALTER TABLE print_jobs ADD COLUMN {col} {typ}")
    if "price" not in _columns("spools"):
        c.execute("ALTER TABLE spools ADD COLUMN price REAL")
    for col in ("opened_at", "dried_at"):   # kurutma takibi: açıldığı ve son kurutulduğu gün (YYYY-AA-GG)
        if col not in _columns("spools"):
            c.execute(f"ALTER TABLE spools ADD COLUMN {col} TEXT")
    ocols = _columns("custom_orders")
    for col, typ in (("grams", "REAL"), ("print_type", "TEXT DEFAULT 'SLA'"), ("items", "TEXT"), ("item_opts", "TEXT")):
        if col not in ocols:
            c.execute(f"ALTER TABLE custom_orders ADD COLUMN {col} {typ}")
    # kind: 'pool' = ortak parça (havuz stoğu), 'misc' = diğer amaçlı (dükkan malzemesi vs., stok tutulmaz)
    if "kind" not in _columns("components"):
        c.execute("ALTER TABLE components ADD COLUMN kind TEXT DEFAULT 'pool'")
    if "packed_at" not in _columns("ty_lines"):
        c.execute("ALTER TABLE ty_lines ADD COLUMN packed_at INTEGER")
    lcols = _columns("stock_log")
    for col, typ in (("shortfall", "INTEGER DEFAULT 0"), ("resolved", "INTEGER DEFAULT 0")):
        if col not in lcols:
            c.execute(f"ALTER TABLE stock_log ADD COLUMN {col} {typ}")
    # Önceki sürümlerden kalan eksi stokları sıfırla; farkı kontrol listesine koy
    for r in c.execute("SELECT id, stock FROM products WHERE stock<0").fetchall():
        c.execute("UPDATE products SET stock=0 WHERE id=?", (r["id"],))
        c.execute("""INSERT INTO stock_log(product_id,delta,stock_after,reason,note,created_at,shortfall)
                     VALUES(?,?,0,'adjust','Eksi stok sıfırlandı (önceki sürüm)',?,?)""", (r["id"], -r["stock"], int(time.time()), -r["stock"]))
    tcols = _columns("ty_lines")
    for col, typ in (("unit_price", "REAL"), ("pkg_total", "REAL"), ("customer", "TEXT"), ("city", "TEXT"),
                     ("deadline", "INTEGER"), ("line_id", "TEXT"), ("cargo_no", "TEXT"), ("cargo_provider", "TEXT"),
                     ("cargo_link", "TEXT"), ("label_at", "INTEGER"), ("commission", "REAL"), ("district", "TEXT"), ("discounts", "TEXT"), ("customer_id", "TEXT"), ("shipped_at", "INTEGER"), ("ded_qty", "INTEGER"), ("micro", "TEXT")):
        if col not in tcols:
            c.execute(f"ALTER TABLE ty_lines ADD COLUMN {col} {typ}")
    if "delivery" not in _columns("ty_products"):   # Trendyol'daki termin (sevkiyat süresi, gün)
        c.execute("ALTER TABLE ty_products ADD COLUMN delivery INTEGER")
    c.execute("""CREATE TABLE IF NOT EXISTS tm_profiles (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, color TEXT,
                 items TEXT, created_at INTEGER, updated_at INTEGER, applied_at INTEGER)""")
    if "auto" not in _columns("ty_back"):   # Trendyol'da kendiliğinden İşleme alınan (burada hâlâ Yeni) paketler
        c.execute("ALTER TABLE ty_back ADD COLUMN auto INTEGER DEFAULT 0")
    if "ded_qty" not in tcols:
        # Stok yetmezken düşülen satırlar: gerçekte stoktan çıkan adet (stok sıfırın altına inmez). Hâlâ açık olan
        # (kargoya verilmemiş) satırlar için stok kaydındaki "sistemde yoktu" adediyle geriye dönük hesaplanır;
        # yoksa Hazırla listesi olmayan ürünü "raftan" sayıyordu.
        open_rows = c.execute("""SELECT line_key, order_number, product_id, quantity FROM ty_lines WHERE state='deducted' AND product_id IS NOT NULL
                                 AND COALESCE(ty_status,'') IN ('Created','Awaiting','Picking','Invoiced','ReadyToShip','Repack','UnPacked')
                                 ORDER BY order_number, line_key""").fetchall()
        short = {}
        for r in open_rows:
            k = (r["order_number"], r["product_id"])
            if k not in short:
                short[k] = c.execute("SELECT COALESCE(SUM(shortfall),0) FROM stock_log WHERE reason='trendyol' AND ref=? AND product_id=? AND delta<=0",
                                     k).fetchone()[0] or 0
            miss = min(short[k], r["quantity"] or 0)
            short[k] -= miss
            c.execute("UPDATE ty_lines SET ded_qty=? WHERE line_key=?", ((r["quantity"] or 0) - miss, r["line_key"]))
    ocols = _columns("custom_orders")
    # printed_adj: basılan adede elle yapılan düzeltme (baskı kaydı olmadan basılan / yanlış sayılan)
    # pm_folder: Astera Print Manager'daki müşteri klasörü (iki program bu siparişi bu klasörle eşleştirir)
    for col, typ in (("order_date", "TEXT"), ("print_minutes", "INTEGER"), ("printer", "TEXT"), ("printed_adj", "INTEGER DEFAULT 0"), ("pm_folder", "TEXT")):
        if col not in ocols:
            c.execute(f"ALTER TABLE custom_orders ADD COLUMN {col} {typ}")
            if col == "order_date":
                c.execute("UPDATE custom_orders SET order_date=date(created_at,'unixepoch','localtime') WHERE order_date IS NULL")
    # no: özel sipariş numarası (PO-1001 …); eski siparişler geliş sırasıyla numaralanır
    if "no" not in _columns("custom_orders"):
        c.execute("ALTER TABLE custom_orders ADD COLUMN no TEXT")
    po_backfill(c)
    c.commit()


# Sık aranan alanlara dizin: sipariş listesi tarih aralığıyla, paket / sipariş no ile, baskılar ürün / sipariş ile süzülür.
# Veri büyüdükçe bu sorgular tüm tabloyu taramasın. Sütun yoksa (eski şema) o dizin atlanır.
INDEXES = (("idx_tyl_date", "ty_lines(order_date)"), ("idx_tyl_pkg", "ty_lines(package_id)"), ("idx_tyl_ono", "ty_lines(order_number)"),
           ("idx_tyl_packed", "ty_lines(packed_at)"), ("idx_tyl_pid", "ty_lines(product_id)"), ("idx_jobs_pid", "print_jobs(product_id)"),
           ("idx_jobs_oid", "print_jobs(order_id)"), ("idx_jobs_fin", "print_jobs(finished_at)"), ("idx_notif_res", "notifications(resolved_at)"),
           ("idx_co_status", "custom_orders(status)"))


def _indexes():
    for name, on in INDEXES:
        try:
            db().execute(f"CREATE INDEX IF NOT EXISTS {name} ON {on}")
        except sqlite3.OperationalError:
            pass
    db().commit()


def init_db():
    with DB_LOCK:
        db().executescript(SCHEMA)
        finans.migrate(db())
        musteri.migrate(db())
        migrate()
        asama.init(db, get_setting, set_setting)
        asama.migrate(db())
        asama.normalize_all()
        isler.init(db)
        profil.init(db)
        canli.init(db, DB_LOCK)
        _indexes()
        isler.migrate(db())
        kisiler.init(db)
        kisiler.migrate(db())
        paket.init(db)
        paket.migrate(db())
        makine.init(db, get_setting)
        makine.migrate(db())
        ha.migrate(db())
        yorum.migrate(db())
        kargo.migrate(db())
        gunler.init(db, get_setting)
        hepsiburada.migrate(db())
        gunler.migrate(db())
        profil.migrate(db())   # ty_lines.channel sütunundan sonra gelmeli
        sync_part_grams()
        for col in ("order_date", "due_date"):   # eski örnek veriler tarihi saniye olarak yazmıştı → YYYY-AA-GG
            db().execute(f"UPDATE custom_orders SET {col}=date(CAST({col} AS INTEGER),'unixepoch','localtime') "
                         f"WHERE {col} IS NOT NULL AND {col} NOT LIKE '%-%' AND length({col}) >= 9")
        db().commit()


def now():
    return int(time.time())


# ---------------------------------------------------------------- helpers

class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


PO_START = 1001


def po_backfill(c):
    """Numarası olmayan özel siparişlere geliş sırasıyla numara verir."""
    if not c.execute("SELECT 1 FROM custom_orders WHERE no IS NULL OR no='' LIMIT 1").fetchone():
        return
    pre = (c.execute("SELECT value FROM settings WHERE key='po_prefix'").fetchone() or ["PO-"])[0]
    nx = int((c.execute("SELECT value FROM settings WHERE key='po_next'").fetchone() or [PO_START])[0])
    for (oid,) in c.execute("SELECT id FROM custom_orders WHERE no IS NULL OR no='' ORDER BY COALESCE(order_date,''), created_at, id").fetchall():
        while c.execute("SELECT 1 FROM custom_orders WHERE no=?", (_po_fmt(pre, nx),)).fetchone():
            nx += 1
        c.execute("UPDATE custom_orders SET no=? WHERE id=?", (_po_fmt(pre, nx), oid))
        nx += 1
    c.execute("INSERT OR REPLACE INTO settings(key, value) VALUES('po_next', ?)", (str(nx),))


def _po_fmt(prefix, n):
    return f"{prefix}{int(n):04d}"


def next_po():
    """Sıradaki özel sipariş numarasını verir ve sayacı ilerletir (DB_LOCK altında çağrılır)."""
    pre = get_setting("po_prefix") if get_setting("po_prefix") is not None else "PO-"
    try:
        nx = int(get_setting("po_next") or PO_START)
    except ValueError:
        nx = PO_START
    while db().execute("SELECT 1 FROM custom_orders WHERE no=?", (_po_fmt(pre, nx),)).fetchone():
        nx += 1
    set_setting("po_next", str(nx + 1))
    return _po_fmt(pre, nx)


def get_setting(key, default=None):
    row = db().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key, value):
    db().execute(
        "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, None if value is None else str(value)),
    )


# Bu nedenlerle stok 0'ın altına inmek isterse ürün fiziken rafta vardı demektir (paketlendi / satıldı):
# stok 0'da durur, eksik adet "sayım farkı" olarak kaydedilir ve panoda kontrol listesine düşer.
SHORTFALL_REASONS = {"trendyol", "sale", "scan", "order"}


def change_stock(product_id, delta, reason, ref=None, note=None):
    """Tek yerden stok değişimi; log kaydı tutar. Kilit altında çağrılmalı. Stok asla 0'ın altına inmez."""
    p = db().execute("SELECT stock FROM products WHERE id=?", (product_id,)).fetchone()
    if not p:
        raise ApiError("Ürün bulunamadı", 404)
    old = p["stock"] or 0
    want = old + int(delta)
    new_stock, shortfall = want, 0
    if want < 0:
        new_stock = max(0, min(old, want)) if old < 0 else 0
        if reason in SHORTFALL_REASONS:
            shortfall = -want if old >= 0 else -int(delta)
            note = f"{note + ' · ' if note else ''}{shortfall} adet sistemde yoktu (sayım farkı)"
    applied = new_stock - old
    if applied == 0 and not shortfall:
        return new_stock   # değişiklik yok (ör. stok 0'ken elle azaltma): kayıt tutma
    db().execute("UPDATE products SET stock=?, updated_at=? WHERE id=?", (new_stock, now(), product_id))
    db().execute(
        "INSERT INTO stock_log(product_id,delta,stock_after,reason,ref,note,created_at,shortfall) VALUES(?,?,?,?,?,?,?,?)",
        (product_id, applied, new_stock, reason, ref, note, now(), shortfall),
    )
    return new_stock


def split_codes(s):
    return [c.strip().lower() for c in re.split(r"[,\s;]+", s or "") if c.strip()]


def product_dict(row, materials, in_production):
    d = dict(row)
    # İstemci her yerde "name" gösterir: varyantlarda "Ad — Varyant"; düzenleme için ham ad base_name'de
    d["base_name"] = row["name"]
    if row["variant_label"]:
        d["name"] = f"{row['name']} — {row['variant_label']}"
    d["materials"] = materials.get(row["id"], [])
    d["in_production"] = in_production.get(row["id"], 0)
    return d


def load_products(include_archived=False, pid=None):
    q = "SELECT * FROM products"
    args = []
    cond = []
    if not include_archived:
        cond.append("archived=0")
    if pid is not None:
        cond.append("id=?")
        args.append(pid)
    if cond:
        q += " WHERE " + " AND ".join(cond)
    q += " ORDER BY name COLLATE NOCASE"
    rows = db().execute(q, args).fetchall()
    mats = {}
    for m in db().execute("SELECT * FROM product_materials ORDER BY product_id, position"):
        mats.setdefault(m["product_id"], []).append(
            {"color_hex": m["color_hex"], "color_name": m["color_name"], "brand": m["brand"], "grams": m["grams"]}
        )
    prod = {}
    for r in db().execute(
        "SELECT product_id, SUM(quantity) q FROM print_jobs WHERE status='printing' AND product_id IS NOT NULL GROUP BY product_id"
    ):
        prod[r["product_id"]] = r["q"]
    parts = load_parts()
    try:
        plate_sum, queued = kuyruk.summary()
    except sqlite3.Error:
        plate_sum, queued = {}, {}
    last_order = {r["product_id"]: r["m"] for r in db().execute(
        "SELECT product_id, MAX(order_date) m FROM ty_lines WHERE product_id IS NOT NULL AND state NOT IN ('cancelled') GROUP BY product_id")}
    sold30 = {r["product_id"]: -r["s"] for r in db().execute(
        """SELECT product_id, SUM(delta - COALESCE(shortfall,0)) s FROM stock_log WHERE reason IN ('trendyol','sale','scan') AND created_at>=?
           GROUP BY product_id""", (now() - 30 * 86400,))}
    last_sale = {r["product_id"]: r["m"] for r in db().execute(
        """SELECT product_id, MAX(created_at) m FROM stock_log WHERE reason IN ('trendyol','sale','scan') AND delta<0
           AND product_id IS NOT NULL GROUP BY product_id""")}
    printed90 = {r["product_id"]: r["q"] for r in db().execute(
        """SELECT product_id, SUM(quantity) q FROM print_jobs WHERE product_id IS NOT NULL AND started_at>=?
           AND status<>'cancelled' GROUP BY product_id""", (now() - 90 * 86400,))}
    kwh = ha.product_kwh()
    accc = paket.acc_costs()
    lw = [x["watt"] for k, x in ha.learned().items() if k and x.get("watt")]
    avg_w = sum(lw) / len(lw) if lw else ha.DEFAULT_W
    out = []
    for r in rows:
        d = product_dict(r, mats, prod)
        d["kwh_unit"] = kwh.get(r["id"])   # ölçülen (ölçer prizden), 1 adet
        d["acc_cost"] = accc.get(r["id"]) or 0
        if r["print_minutes"]:
            d["kwh_est"] = round(r["print_minutes"] / 60 * avg_w / 1000 / max(1, r["pieces_per_print"] or 1), 4)
        d["last_order_at"] = last_order.get(r["id"])
        d["sold_30"] = max(0, sold30.get(r["id"], 0) or 0)
        d["printed_90"] = printed90.get(r["id"], 0)
        d["last_sale_at"] = last_sale.get(r["id"])
        d["plates"] = plate_sum.get(r["id"], [])     # Bambu'ya doğrudan baskı dosyaları: [[model, adet], …]
        d["queued"] = queued.get(r["id"], 0)        # kuyrukta bekleyen tablaların adedi
        pl = parts.get(r["id"], [])
        d["parts"] = pl
        if pl:
            d.update(parts_summary(pl))
            d["in_production"] = d["sets_after_print"] - d["sets_now"]
        out.append(d)
    return out


def component_in_print():
    """Ortak parçadan baskıda olan adet: tek başına basılanlar + ürün baskılarında bu ortak parçaya bağlı olanlar."""
    out = {}
    for r in db().execute("SELECT component_id, SUM(quantity) q FROM print_jobs WHERE status='printing' AND component_id IS NOT NULL GROUP BY component_id"):
        out[r["component_id"]] = r["q"]
    for r in db().execute("""SELECT pp.component_id, SUM(jp.quantity) q FROM job_parts jp
                             JOIN print_jobs j ON j.id=jp.job_id AND j.status='printing'
                             JOIN product_parts pp ON pp.id=jp.part_id
                             WHERE pp.component_id IS NOT NULL GROUP BY pp.component_id"""):
        out[r["component_id"]] = out.get(r["component_id"], 0) + r["q"]
    return out


def load_parts(pid=None):
    inprint = {}
    for r in db().execute("""SELECT jp.part_id, SUM(jp.quantity) q FROM job_parts jp
                             JOIN print_jobs j ON j.id=jp.job_id AND j.status='printing'
                             WHERE jp.part_id IS NOT NULL GROUP BY jp.part_id"""):
        inprint[r["part_id"]] = r["q"]
    comps = {r["id"]: dict(r) for r in db().execute("SELECT * FROM components")}
    cprint = component_in_print() if comps else {}
    q, args = "SELECT * FROM product_parts", []
    if pid is not None:
        q += " WHERE product_id=?"
        args.append(pid)
    out = {}
    for r in db().execute(q + " ORDER BY product_id, position, id", args):
        d = dict(r)
        d["in_print"] = inprint.get(r["id"], 0)
        c = comps.get(r["component_id"]) if r["component_id"] else None
        if c:
            # Ortak parça: stok ve baskıdaki adet havuzdan gelir; renk ortak parçanınki
            d.update(stock=c["stock"], in_print=cprint.get(c["id"], 0), shared=True, component_name=c["name"],
                     color_hex=c["color_hex"], color_name=c["color_name"], brand=c["brand"])
            d["name"] = d["name"] or c["name"]
        out.setdefault(r["product_id"], []).append(d)
    return out


def parts_summary(pl):
    """Bir set = her parçadan per_unit adet. Sonraki set için eksikleri ve baskılar bitince durumu hesaplar."""
    total = sum(p["per_unit"] for p in pl)
    sets_now = min(p["stock"] // p["per_unit"] for p in pl)
    sets_after = min((p["stock"] + p["in_print"]) // p["per_unit"] for p in pl)
    # sonraki (henüz tamamlanmamış) set için: stokta artan parçalar ve baskıdakiler
    have_now = sum(min(p["per_unit"], p["stock"] - sets_now * p["per_unit"]) for p in pl)
    have_after = sum(min(p["per_unit"], p["stock"] + p["in_print"] - sets_after * p["per_unit"]) for p in pl)
    return {
        "parts_total": total,
        "sets_now": sets_now,
        "sets_after_print": sets_after,
        "parts_ready": have_now,              # sonraki set için elde hazır parça
        "parts_missing": total - have_now,     # sonraki set için eksik
        "parts_missing_after_print": total - have_after,
    }


def save_parts(pid, parts):
    if not isinstance(parts, list):
        raise ApiError("Parça listesi geçersiz")
    if len(parts) == 1:
        raise ApiError("Çok parçalı ürün için en az 2 parça girin; tek parçaysa parça listesini boş bırakın")
    if len(parts) > 40:
        raise ApiError("En fazla 40 parça tanımlanabilir")
    existing = {r["id"] for r in db().execute("SELECT id FROM product_parts WHERE product_id=?", (pid,))}
    keep = set()
    for i, p in enumerate(parts):
        comp = int(p.get("component_id") or 0) or None
        if comp and not db().execute("SELECT 1 FROM components WHERE id=? AND archived=0", (comp,)).fetchone():
            raise ApiError("Seçilen ortak parça bulunamadı")
        cname = db().execute("SELECT name FROM components WHERE id=?", (comp,)).fetchone()["name"] if comp else None
        name = (p.get("name") or "").strip() or cname or f"Parça {i + 1}"
        per = max(1, int(p.get("per_unit") or 1))
        mins = int(p["minutes"]) if p.get("minutes") not in (None, "") else None
        grams = float(p["grams"]) if p.get("grams") not in (None, "") else None
        stock = 0 if comp else max(0, int(p.get("stock") or 0))   # ortak parçanın stoğu havuzdadır
        hexv = None if comp else ((p.get("color_hex") or "").strip() or None)
        if hexv and not re.fullmatch(r"#[0-9a-fA-F]{6}|transparent", hexv):
            raise ApiError("Parça rengi geçersiz")
        cname_c = None if comp else ((p.get("color_name") or "").strip() or None)
        brand = None if comp else ((p.get("brand") or "").strip() or None)
        pid_ = int(p.get("id") or 0)
        if pid_ in existing:
            db().execute("""UPDATE product_parts SET position=?, name=?, per_unit=?, minutes=?, grams=?, stock=?,
                            color_hex=?, color_name=?, brand=?, component_id=? WHERE id=?""",
                         (i, name, per, mins, grams, stock, hexv, cname_c, brand, comp, pid_))
            keep.add(pid_)
        else:
            db().execute("""INSERT INTO product_parts(product_id,position,name,per_unit,minutes,grams,stock,color_hex,color_name,brand,component_id)
                            VALUES(?,?,?,?,?,?,?,?,?,?,?)""", (pid, i, name, per, mins, grams, stock, hexv, cname_c, brand, comp))
    for gone in existing - keep:
        db().execute("DELETE FROM product_parts WHERE id=?", (gone,))
        db().execute("UPDATE job_parts SET part_id=NULL WHERE part_id=?", (gone,))
    sync_part_grams(pid)


def sync_part_grams(pid=None):
    """Parçalı üründe parçaların gramı girilmişse ürünün (bir setin) gramı = Σ parça gramı × set başına adet."""
    q = """SELECT pp.product_id, SUM(pp.per_unit * COALESCE(pp.grams, c.grams, 0)) g
           FROM product_parts pp LEFT JOIN components c ON c.id=pp.component_id"""
    rows = db().execute(q + (" WHERE pp.product_id=?" if pid else "") + " GROUP BY pp.product_id", (pid,) if pid else ()).fetchall()
    for r in rows:
        if r["g"] and r["g"] > 0:
            db().execute("UPDATE products SET grams=? WHERE id=? AND ABS(COALESCE(grams,0)-?)>0.05",
                         (round(r["g"], 1), r["product_id"], round(r["g"], 1)))


def parts_from_totals(pid, parts):
    """Düzenleyicide "Elde" = toplam parça sayısı (sete dönüşmüş olanlar dahil).
    Toplamlar değişmediyse eldeki (sete dönmemiş) sayıya çevirip döner, ürün stoğuna dokunmaz (None).
    Değiştiyse sayım parçalardan yapılmış sayılır: kaç tam set çıktığı hesaplanır, ürün stoğu o olur,
    artanlar elde kalır; ortak parçalarda havuz set farkı kadar düzeltilir. (parçalar, yeni ürün stoğu|None) döner."""
    row = db().execute("SELECT stock FROM products WHERE id=?", (pid,)).fetchone()
    cur = max(0, (row["stock"] if row else 0) or 0)
    old = {r["id"]: r for r in db().execute("SELECT * FROM product_parts WHERE product_id=?", (pid,))}
    if not old:   # ürün ilk kez parçalı yapılıyor: girilen sayılar zaten eldeki parçalardır
        return parts, None
    out, changed = [], False
    for p in parts:
        q = dict(p)
        per = max(1, int(q.get("per_unit") or 1))
        o = old.get(int(q.get("id") or 0))
        if q.get("component_id"):
            if not o or o["component_id"] != int(q["component_id"]) or o["per_unit"] != per:
                changed = True
        else:
            total = max(0, int(q.get("stock") or 0))
            if not o or o["component_id"] or o["per_unit"] != per or total != (o["stock"] or 0) + cur * per:
                changed = True
        q["_per"], q["_total"] = per, max(0, int(q.get("stock") or 0))
        out.append(q)
    if len(out) != len([o for o in old.values()]):
        changed = True
    if not changed:
        for q in out:
            q["stock"] = 0 if q.get("component_id") else max(0, q["_total"] - cur * q["_per"])
        return out, None
    limits = []
    for q in out:
        if q.get("component_id"):
            c = db().execute("SELECT stock FROM components WHERE id=?", (int(q["component_id"]),)).fetchone()
            was = cur * q["_per"] if (o := old.get(int(q.get("id") or 0))) and o["component_id"] == int(q["component_id"]) else 0
            limits.append(((c["stock"] if c else 0) + was) // q["_per"])
        else:
            limits.append(q["_total"] // q["_per"])
    sets = max(0, min(limits)) if limits else 0
    for q in out:
        if q.get("component_id"):
            o = old.get(int(q.get("id") or 0))
            was = cur * q["_per"] if o and o["component_id"] == int(q["component_id"]) else 0
            db().execute("UPDATE components SET stock=stock-?, updated_at=? WHERE id=?", (sets * q["_per"] - was, now(), int(q["component_id"])))
            q["stock"] = 0
        else:
            q["stock"] = q["_total"] - sets * q["_per"]
    return out, sets


def assemble(pid, ref=None):
    """Elde tam set oluşturan parçaları birleştirip ürün stoğuna ekler. Eklenen set sayısını döner."""
    pl = load_parts(pid).get(pid, [])
    if not pl:
        return 0
    sets = min(p["stock"] // p["per_unit"] for p in pl)
    if sets <= 0:
        return 0
    for p in pl:
        if p.get("component_id"):
            db().execute("UPDATE components SET stock=stock-?, updated_at=? WHERE id=?", (sets * p["per_unit"], now(), p["component_id"]))
        else:
            db().execute("UPDATE product_parts SET stock=stock-? WHERE id=?", (sets * p["per_unit"], p["id"]))
    change_stock(pid, sets, "print", ref=ref, note="Parçalar tamamlandı")
    return sets


def assemble_component(cid, ref=None):
    """Havuza ortak parça eklenince, bu parçayı kullanan ürünlerden tamamlanabilenleri birleştirir.
    Stoğu en düşük ürünlere öncelik verilir. {ürün adı: eklenen set} döner."""
    done = {}
    for r in db().execute("""SELECT DISTINCT p.id, p.name, p.variant_label, p.stock - COALESCE(p.min_stock,0) gap FROM products p
                             JOIN product_parts pp ON pp.product_id=p.id
                             WHERE pp.component_id=? AND p.archived=0 ORDER BY gap, p.id""", (cid,)).fetchall():
        n = assemble(r["id"], ref=ref)
        if n:
            done[r["name"] + (f" — {r['variant_label']}" if r["variant_label"] else "")] = n
    return done


DEFAULT_CATEGORIES = [
    {"name": "Figür", "no_materials": True, "no_parts": False},
    {"name": "Kitap ayracı", "no_materials": False, "no_parts": True},
    {"name": "Dekor", "no_materials": False, "no_parts": False},
]


def get_categories():
    """Kategoriler Ayarlar'dan düzenlenir. no_materials: filament seçilmez (boyanan figürler gibi),
    no_parts: çok parçalı olamaz (ayraçlar gibi)."""
    try:
        v = json.loads(get_setting("categories") or "null")
    except Exception:
        v = None
    return v if isinstance(v, list) and v else DEFAULT_CATEGORIES


def category_flags(name):
    return next((c for c in get_categories() if c["name"] == name), {"no_materials": False, "no_parts": False})


def save_materials(pid, materials, optional=False):
    """Figürler basılıp boyandığı için filament seçimi zorunlu değil (optional=True)."""
    if not isinstance(materials, list) or len(materials) > 6 or (len(materials) < 1 and not optional):
        raise ApiError("Hammadde sayısı 1 ile 6 arasında olmalı")
    db().execute("DELETE FROM product_materials WHERE product_id=?", (pid,))
    for i, m in enumerate(materials):
        hexv = (m.get("color_hex") or "").strip()
        if not re.fullmatch(r"#[0-9a-fA-F]{6}|transparent", hexv):
            raise ApiError("Renk seçimi geçersiz")
        g = m.get("grams")
        db().execute(
            "INSERT INTO product_materials(product_id,position,color_hex,color_name,brand,grams) VALUES(?,?,?,?,?,?)",
            (pid, i, hexv, (m.get("color_name") or "").strip(), (m.get("brand") or "").strip(),
             float(g) if g not in (None, "") else None),
        )


PRODUCT_FIELDS = ["name", "print_type", "thumbnail", "grams", "print_minutes", "pieces_per_print",
                  "file_name", "min_stock", "barcodes", "notes", "category", "set_size", "parts_same_color", "variant_label",
                  "sale_price", "cargo_fee", "extra_cost", "commission_pct", "shelf", "plan_off"]
# Renk varyantlarında ortak tutulan alanlar (renk, görsel, stok, barkod varyanta özeldir)
VARIANT_SHARED = ["name", "print_type", "grams", "print_minutes", "file_name", "notes", "category", "set_size", "parts_same_color",
                 "sale_price", "cargo_fee", "extra_cost", "commission_pct", "plan_off"]


def clean_product(body, partial=False):
    out = {}
    for f in PRODUCT_FIELDS:
        if f in body:
            out[f] = body[f]
    if not partial or "name" in out:
        if not str(out.get("name") or "").strip():
            raise ApiError("Ürün adı boş olamaz")
        out["name"] = str(out["name"])
        out["name"] = out["name"].strip()
    if "print_type" in out and out["print_type"] not in ("FDM", "SLA"):
        raise ApiError("Baskı türü FDM veya SLA olmalı")
    for f in ("grams",):
        if f in out:
            out[f] = float(out[f] or 0)
    for f in ("print_minutes", "min_stock"):
        if f in out:
            out[f] = int(out[f] or 0)
    if "plan_off" in out:
        out["plan_off"] = 1 if out["plan_off"] else 0
    if "pieces_per_print" in out:
        out["pieces_per_print"] = max(1, int(out["pieces_per_print"] or 1))
    for f in ("sale_price", "cargo_fee", "extra_cost", "commission_pct"):
        if f in out:   # boş = ayarlardaki varsayılan
            try:
                out[f] = round(max(0.0, float(str(out[f]).replace(",", "."))), 2) if out[f] not in (None, "") else None
            except ValueError:
                raise ApiError("Fiyat alanları sayı olmalı")
            if f == "commission_pct" and out[f] is not None and out[f] >= 100:
                raise ApiError("Komisyon oranı 100'den küçük olmalı")
    if "variant_label" in out:
        out["variant_label"] = (out["variant_label"] or "").strip() or None
    if "shelf" in out:   # raf yeri (QR etiketinde yazar)
        out["shelf"] = str(out["shelf"] or "").strip()[:20] or None
    if "parts_same_color" in out:
        out["parts_same_color"] = 1 if out["parts_same_color"] else 0
    if "set_size" in out:
        out["set_size"] = max(1, min(99, int(out["set_size"] or 1)))
    if "category" in out:
        out["category"] = out["category"] if out["category"] in {c["name"] for c in get_categories()} else None
    return out


# ---------------------------------------------------------------- 3MF parsing

def parse_3mf(data):
    """Dilimlenmiş (Bambu/Orca) 3MF'den küçük resim, süre, gram ve filament renklerini okur."""
    result = {"thumbnail_bytes": None, "print_minutes": None, "grams": None, "materials": []}
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ApiError("Bu dosya geçerli bir 3MF değil")
    names = z.namelist()
    lower = {n.lower(): n for n in names}
    for cand in ("metadata/plate_1.png", "metadata/thumbnail.png", "metadata/top_1.png",
                 "auxiliaries/.thumbnails/thumbnail_middle.png", "auxiliaries/.thumbnails/thumbnail_3mf.png",
                 "metadata/plate_1_small.png"):
        if cand in lower:
            result["thumbnail_bytes"] = z.read(lower[cand])
            break
    if result["thumbnail_bytes"] is None:
        pngs = [n for n in names if n.lower().endswith(".png")]
        if pngs:
            result["thumbnail_bytes"] = z.read(max(pngs, key=lambda n: z.getinfo(n).file_size))

    if "metadata/slice_info.config" in lower:
        txt = z.read(lower["metadata/slice_info.config"]).decode("utf-8", "ignore")
        vendors = []
        if "metadata/project_settings.config" in lower:
            try:
                ps = json.loads(z.read(lower["metadata/project_settings.config"]).decode("utf-8", "ignore"))
                vendors = ps.get("filament_vendor") or []
            except Exception:
                vendors = []
        plates = []
        for n, plate in enumerate([p for p in txt.split("</plate>") if "<plate" in p], start=1):
            info = {"index": n, "minutes": None, "grams": None, "objects": None, "materials": [], "thumb": None}
            m = re.search(r'key="index"\s+value="(\d+)"', plate)
            if m:
                info["index"] = int(m.group(1))
            m = re.search(r'key="prediction"\s+value="(\d+)"', plate)
            if m:
                info["minutes"] = round(int(m.group(1)) / 60)
            m = re.search(r'key="weight"\s+value="([\d.]+)"', plate)
            if m:
                info["grams"] = round(float(m.group(1)), 1)
            objs = [o for o in re.findall(r"<object\s+([^>]*)/?>", plate) if 'skipped="true"' not in o]
            info["objects"] = len(objs) or None
            for fm in re.finditer(r"<filament\s+([^>]*)/?>", plate):
                attrs = dict(re.findall(r'(\w+)="([^"]*)"', fm.group(1)))
                color = (attrs.get("color") or "")[:7]
                if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                    continue
                idx = int(attrs.get("id", "1")) - 1
                brand = vendors[idx] if 0 <= idx < len(vendors) else ""
                if brand.lower() == "generic":
                    brand = ""
                try:
                    used_g = round(float(attrs.get("used_g") or 0), 1) or None
                except ValueError:
                    used_g = None
                info["materials"].append({"color_hex": color.upper(), "color_name": "", "brand": brand, "grams": used_g,
                                          "type": attrs.get("type") or ""})
            info["materials"] = info["materials"][:6]
            pn = f"metadata/plate_{info['index']}.png"
            if pn in lower:
                info["thumb_bytes"] = z.read(lower[pn])
            if info["minutes"] or info["grams"]:
                plates.append(info)
        if plates:
            first = plates[0]
            result.update(print_minutes=first["minutes"], grams=first["grams"], materials=first["materials"], objects=first["objects"])
            if first.get("thumb_bytes"):
                result["thumbnail_bytes"] = first["thumb_bytes"]
        result["plates"] = plates
    return result


def save_image_bytes(raw, ext):
    name = f"{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(UPLOAD_DIR, name), "wb") as f:
        f.write(raw)
    return f"/uploads/{name}"


def save_data_url(data_url):
    m = re.match(r"data:image/(jpeg|png|webp);base64,(.*)$", data_url or "", re.S)
    if not m:
        raise ApiError("Görsel formatı desteklenmiyor (JPG, PNG veya WebP olmalı)")
    raw = base64.b64decode(m.group(2))
    if len(raw) > 8 * 1024 * 1024:
        raise ApiError("Görsel çok büyük")
    return save_image_bytes(raw, "jpg" if m.group(1) == "jpeg" else m.group(1))


# ---------------------------------------------------------------- API handlers

ROUTES = []


NOLOCK = set()   # ağ beklemesi uzun süren ve kilidi kendisi yöneten uçlar (diğer istekleri bekletmesin)


def route(method, pattern, lock=True):
    rx = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", pattern) + "$")

    def deco(fn):
        ROUTES.append((method, rx, fn))
        if not lock:
            NOLOCK.add(fn)
        return fn
    return deco


@route("GET", "/api/time")
def api_time(req):
    return {"now": now()}


@route("GET", "/api/products")
def api_products(req):
    return load_products(include_archived=req.query.get("archived") == "1")


@route("POST", "/api/products")
def api_product_create(req):
    b = req.json()
    data = clean_product(b)
    t = now()
    cols = list(data.keys()) + ["stock", "created_at", "updated_at"]
    vals = list(data.values()) + [int(b.get("stock") or 0), t, t]
    cur = db().execute(
        f"INSERT INTO products({','.join(cols)}) VALUES({','.join('?' * len(cols))})", vals
    )
    pid = cur.lastrowid
    save_materials(pid, b.get("materials") or [], optional=category_flags(b.get("category"))["no_materials"])
    if b.get("parts"):
        save_parts(pid, b["parts"])
        assemble(pid, ref="parça girişi")
    if int(b.get("stock") or 0):
        db().execute(
            "INSERT INTO stock_log(product_id,delta,stock_after,reason,note,created_at) VALUES(?,?,?,?,?,?)",
            (pid, int(b["stock"]), int(b["stock"]), "manual", "Açılış stoğu", t),
        )
    return load_products(pid=pid)[0]


@route("PUT", "/api/products/{pid}")
def api_product_update(req, pid):
    pid = int(pid)
    b = req.json()
    data = clean_product(b, partial=True)
    if data:
        sets = ", ".join(f"{k}=?" for k in data)
        db().execute(f"UPDATE products SET {sets}, updated_at=? WHERE id=?", list(data.values()) + [now(), pid])
    if "materials" in b:
        cat = b.get("category") if "category" in b else (db().execute("SELECT category FROM products WHERE id=?", (pid,)).fetchone() or {"category": None})["category"]
        save_materials(pid, b["materials"], optional=category_flags(cat)["no_materials"])
    parts_set = None
    if "parts" in b and b.get("parts_total") and b["parts"]:
        b["parts"], parts_set = parts_from_totals(pid, b["parts"])
    if parts_set is not None:
        cur = db().execute("SELECT stock FROM products WHERE id=?", (pid,)).fetchone()
        if cur and parts_set != cur["stock"]:
            change_stock(pid, parts_set - cur["stock"], "adjust", note="Parça sayımı")
    elif "stock" in b:
        cur = db().execute("SELECT stock FROM products WHERE id=?", (pid,)).fetchone()
        if cur and int(b["stock"]) != cur["stock"]:
            change_stock(pid, int(b["stock"]) - cur["stock"], "adjust", note="Sayım düzeltmesi")
    if "parts" in b:
        save_parts(pid, b["parts"] or [])
        assemble(pid, ref="parça girişi")
    if b.get("apply_to_variants", True):
        sync_variants(pid, {k: v for k, v in data.items() if k in VARIANT_SHARED}, "parts" in b)
    res = load_products(include_archived=True, pid=pid)
    if not res:
        raise ApiError("Ürün bulunamadı", 404)
    return res[0]


def siblings(pid):
    g = db().execute("SELECT group_id FROM products WHERE id=?", (pid,)).fetchone()
    if not g or not g["group_id"]:
        return []
    return [r["id"] for r in db().execute("SELECT id FROM products WHERE group_id=? AND id<>? AND archived=0", (g["group_id"], pid))]


def sync_variants(pid, shared, parts_changed):
    """Ortak alanları ve parça yapısını gruptaki diğer varyantlara uygular.
    Parçalar sıraya göre eşlenir; her varyant kendi parça stoğunu ve (ayrı renkliyse) parça renklerini korur."""
    sibs = siblings(pid)
    if not sibs:
        return
    if shared:
        sets = ", ".join(f"{k}=?" for k in shared)
        for sid in sibs:
            db().execute(f"UPDATE products SET {sets}, updated_at=? WHERE id=?", list(shared.values()) + [now(), sid])
    if parts_changed:
        src = db().execute("SELECT * FROM product_parts WHERE product_id=? ORDER BY position, id", (pid,)).fetchall()
        for sid in sibs:
            mine = db().execute("SELECT * FROM product_parts WHERE product_id=? ORDER BY position, id", (sid,)).fetchall()
            for i, sp in enumerate(src):
                if i < len(mine):
                    db().execute("""UPDATE product_parts SET position=?, name=?, per_unit=?, minutes=?, grams=?, component_id=?
                                    WHERE id=?""", (i, sp["name"], sp["per_unit"], sp["minutes"], sp["grams"], sp["component_id"], mine[i]["id"]))
                    if sp["component_id"]:
                        db().execute("UPDATE product_parts SET stock=0, color_hex=NULL, color_name=NULL, brand=NULL WHERE id=?", (mine[i]["id"],))
                else:
                    db().execute("""INSERT INTO product_parts(product_id,position,name,per_unit,minutes,grams,stock,color_hex,color_name,brand,component_id)
                                    VALUES(?,?,?,?,?,?,0,?,?,?,?)""",
                                 (sid, i, sp["name"], sp["per_unit"], sp["minutes"], sp["grams"], sp["color_hex"], sp["color_name"], sp["brand"], sp["component_id"]))
            for extra in mine[len(src):]:
                db().execute("DELETE FROM product_parts WHERE id=?", (extra["id"],))
                db().execute("UPDATE job_parts SET part_id=NULL WHERE part_id=?", (extra["id"],))
            assemble(sid, ref="parça yapısı")


@route("POST", "/api/products/{pid}/variant")
def api_product_variant(req, pid):
    """Ürünün renk varyantını oluşturur: ortak alanlar ve parça yapısı kopyalanır, stok 0 başlar."""
    pid = int(pid)
    b = req.json()
    src = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    if not src:
        raise ApiError("Ürün bulunamadı", 404)
    label = (b.get("variant_label") or "").strip()
    if not label:
        raise ApiError("Varyant adını yazın, ör. Siyah")
    gid = src["group_id"] or pid
    if not src["group_id"]:
        db().execute("UPDATE products SET group_id=? WHERE id=?", (gid, pid))
        if (b.get("current_label") or "").strip():
            db().execute("UPDATE products SET variant_label=? WHERE id=?", (b["current_label"].strip(), pid))
        elif not src["variant_label"]:
            first = (db().execute("SELECT color_name FROM product_materials WHERE product_id=? ORDER BY position LIMIT 1", (pid,)).fetchone() or {"color_name": None})["color_name"]
            db().execute("UPDATE products SET variant_label=? WHERE id=?", (first or "Ana", pid))
    if db().execute("SELECT 1 FROM products WHERE group_id=? AND lower(variant_label)=lower(?) AND archived=0", (gid, label)).fetchone():
        raise ApiError(f"“{label}” varyantı zaten var")
    t = now()
    cols = VARIANT_SHARED + ["min_stock"]
    vals = [src[c] for c in cols]
    cur = db().execute(
        f"""INSERT INTO products({','.join(cols)}, thumbnail, stock, barcodes, group_id, variant_label, created_at, updated_at)
            VALUES({','.join('?' * len(cols))}, ?, 0, ?, ?, ?, ?, ?)""",
        vals + [b.get("thumbnail") or src["thumbnail"], (b.get("barcodes") or "").strip(), gid, label, t, t])
    nid = cur.lastrowid
    mats = b.get("materials")
    if mats is None:
        mats = [dict(m) for m in db().execute("SELECT color_hex, color_name, brand FROM product_materials WHERE product_id=? ORDER BY position", (pid,))]
    save_materials(nid, mats, optional=category_flags(src["category"])["no_materials"])
    for sp in db().execute("SELECT * FROM product_parts WHERE product_id=? ORDER BY position, id", (pid,)).fetchall():
        db().execute("""INSERT INTO product_parts(product_id,position,name,per_unit,minutes,grams,stock,color_hex,color_name,brand,component_id)
                        VALUES(?,?,?,?,?,?,0,?,?,?,?)""",
                     (nid, sp["position"], sp["name"], sp["per_unit"], sp["minutes"], sp["grams"], sp["color_hex"], sp["color_name"], sp["brand"], sp["component_id"]))
    return load_products(pid=nid)[0]


@route("POST", "/api/products/{pid}/ungroup")
def api_product_ungroup(req, pid):
    pid = int(pid)
    g = db().execute("SELECT group_id FROM products WHERE id=?", (pid,)).fetchone()
    db().execute("UPDATE products SET group_id=NULL WHERE id=?", (pid,))
    if g and g["group_id"]:
        left = db().execute("SELECT id FROM products WHERE group_id=? AND archived=0", (g["group_id"],)).fetchall()
        if len(left) == 1:
            db().execute("UPDATE products SET group_id=NULL WHERE id=?", (left[0]["id"],))
    return {"ok": True}


@route("DELETE", "/api/products/{pid}")
def api_product_delete(req, pid):
    pid = int(pid)
    active = db().execute("SELECT COUNT(*) c FROM print_jobs WHERE product_id=? AND status='printing'", (pid,)).fetchone()
    if active["c"]:
        raise ApiError("Bu ürünün devam eden baskısı var; önce baskıyı bitirin veya iptal edin")
    db().execute("UPDATE products SET archived=1, updated_at=? WHERE id=?", (now(), pid))
    return {"ok": True}


@route("POST", "/api/products/{pid}/restore")
def api_product_restore(req, pid):
    db().execute("UPDATE products SET archived=0, updated_at=? WHERE id=?", (now(), int(pid)))
    return {"ok": True}


@route("POST", "/api/products/{pid}/stock")
def api_product_stock(req, pid):
    b = req.json()
    delta = int(b.get("delta") or 0)
    if delta == 0:
        raise ApiError("Değişim miktarı 0 olamaz")
    reason = b.get("reason") or "manual"
    if reason not in ("manual", "sale", "adjust", "order", "scan"):
        reason = "manual"
    s = change_stock(int(pid), delta, reason, ref=b.get("ref"), note=b.get("note"))
    return {"stock": s}


@route("POST", "/api/products/{pid}/barcode")
def api_product_add_barcode(req, pid):
    """Trendyol barkodunu ürüne ekler (stok değişmez). Hazırla sayfasındaki eşleştirme bunu kullanır."""
    pid = int(pid)
    code = (req.json().get("code") or "").strip()
    if not code or code.lower() in trendyol.PLACEHOLDER_CODES:
        raise ApiError("Geçerli bir barkod yok")
    p = db().execute("SELECT barcodes FROM products WHERE id=?", (pid,)).fetchone()
    if not p:
        raise ApiError("Ürün bulunamadı", 404)
    for other in db().execute("SELECT id, name, barcodes FROM products WHERE archived=0 AND id<>?", (pid,)):
        if code.lower() in split_codes(other["barcodes"]):
            raise ApiError(f"Bu barkod zaten “{other['name']}” ürününde kayıtlı")
    if code.lower() not in split_codes(p["barcodes"]):
        new = ", ".join([c.strip() for c in (p["barcodes"] or "").split(",") if c.strip()] + [code])
        db().execute("UPDATE products SET barcodes=?, updated_at=? WHERE id=?", (new, now(), pid))
    # Bu barkodla bekleyen eşleşmemiş Trendyol satırları: paketlenmişse hemen düş, Yeni ise beklemeye al
    return {"ok": True, **trendyol.rematch_code(code)}


SPOOL_FIELDS = ["code", "brand", "material", "color_hex", "color_name", "net_weight", "remaining", "tare", "photo", "notes", "price", "opened_at", "dried_at"]
MATERIALS = ["PLA", "PLA+", "PLA Matte", "PLA Silk", "PETG", "ABS", "ASA", "TPU", "PA / Nylon", "PC", "CF katkılı", "Reçine", "Diğer"]


def next_spool_code(used=None):
    """Sıradaki makara ID'si: sayısal ID'lerin en büyüğü + 1, üç haneli (001, 002…)."""
    nums = [int(r["code"]) for r in db().execute("SELECT code FROM spools") if str(r["code"]).isdigit()]
    nums += [int(x) for x in (used or []) if str(x).isdigit()]
    return f"{(max(nums) + 1) if nums else 1:03d}"


def load_spools(sid=None, include_archived=False):
    q, args = "SELECT * FROM spools WHERE 1=1", []
    if not include_archived:
        q += " AND archived=0"
    if sid is not None:
        q += " AND id=?"
        args.append(sid)
    busy = {}
    for r in db().execute(f"""SELECT js.spool_id, j.id job_id, j.printer, j.ends_at,
                                     CASE WHEN j.component_id IS NOT NULL THEN cm.name ELSE {PNAME} END name
                              FROM job_spools js JOIN print_jobs j ON j.id=js.job_id AND j.status='printing'
                              LEFT JOIN products p ON p.id=j.product_id LEFT JOIN components cm ON cm.id=j.component_id"""):
        busy.setdefault(r["spool_id"], []).append({"job_id": r["job_id"], "printer": r["printer"], "name": r["name"]})
    last = {r["spool_id"]: r["t"] for r in db().execute("SELECT spool_id, MAX(created_at) t FROM spool_log WHERE reason='print' GROUP BY spool_id")}
    out = []
    for r in db().execute(q + " ORDER BY CASE WHEN code GLOB '[0-9]*' THEN CAST(code AS INTEGER) ELSE 1e9 END, code", args):
        d = dict(r)
        d["in_use"] = busy.get(r["id"], [])
        d["last_used"] = last.get(r["id"])
        out.append(d)
    return out


def clean_spool(b):
    out = {f: b[f] for f in SPOOL_FIELDS if f in b}
    if "code" in out:
        out["code"] = (str(out["code"] or "")).strip()
        if not out["code"]:
            raise ApiError("Makara ID boş olamaz")
    if "material" in out and out["material"] not in MATERIALS:
        out["material"] = "Diğer" if out["material"] else "PLA"
    for f in ("net_weight", "remaining", "tare", "price"):
        if f in out:
            out[f] = round(max(0.0, float(out[f])), 2 if f == "price" else 1) if out[f] not in (None, "") else (None if f in ("tare", "price") else 0)
    if out.get("color_hex") and not re.fullmatch(r"#[0-9a-fA-F]{6}|transparent", out["color_hex"]):
        raise ApiError("Renk geçersiz")
    for f in ("opened_at", "dried_at"):
        if f in out:
            out[f] = str(out[f] or "").strip()[:10] or None
            if out[f] and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", out[f]):
                raise ApiError("Tarih YYYY-AA-GG biçiminde olmalı")
    for f in ("brand", "color_name", "notes"):
        if f in out:
            out[f] = (out[f] or "").strip() or None
    return out


# ---------------------------------------------------------------- makara şekilleri
# Kullanıcının yüklediği SVG makara silüetleri. SVG yalnızca maske olarak (CSS mask-image) kullanılır; yine de
# kaydetmeden önce betik, olay öznitelikleri, dış bağlantılar ve gömülü HTML temizlenir.
SVG_NS = "http://www.w3.org/2000/svg"
SVG_DROP = {"script", "foreignobject", "iframe", "object", "embed", "audio", "video", "canvas", "style", "a", "metadata", "animate",
            "set", "animatemotion", "animatetransform", "handler", "listener"}


def _local(tag):
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def sanitize_svg(text):
    import xml.etree.ElementTree as ET
    if not isinstance(text, str) or not text.strip():
        raise ApiError("SVG dosyası boş")
    if len(text.encode("utf-8")) > 400_000:
        raise ApiError("SVG dosyası çok büyük (en fazla 400 KB)")
    if re.search(r"<!(DOCTYPE|ENTITY)", text, re.I):
        text = re.sub(r"<!DOCTYPE[^>\[]*(\[[^\]]*\])?\s*>", "", text, flags=re.I | re.S)
        if re.search(r"<!ENTITY", text, re.I):
            raise ApiError("Bu SVG desteklenmiyor (ENTITY içeriyor)")
    try:
        root = ET.fromstring(text.encode("utf-8"))
    except ET.ParseError:
        raise ApiError("SVG okunamadı; dosya bozuk olabilir")
    if _local(root.tag) != "svg":
        raise ApiError("Bu bir SVG dosyası değil")

    def clean(el):
        for ch in list(el):
            if not isinstance(ch.tag, str) or _local(ch.tag) in SVG_DROP:
                el.remove(ch)
                continue
            if _local(ch.tag) == "image":
                href = ch.get("href") or ch.get("{http://www.w3.org/1999/xlink}href") or ""
                if not href.startswith("data:image/"):
                    el.remove(ch)
                    continue
            clean(ch)
        for k in list(el.attrib):
            lk = _local(k)
            v = el.attrib[k]
            if lk.startswith("on") or lk == "style" and re.search(r"url\(\s*['\"]?(?!#)|expression|javascript", v, re.I):
                del el.attrib[k]
            elif lk == "href" and _local(el.tag) != "image" and not v.startswith("#"):
                del el.attrib[k]
            elif re.search(r"url\(\s*['\"]?(?!#)", v, re.I) or "javascript:" in v.lower():
                del el.attrib[k]
    clean(root)
    if not root.get("viewBox"):
        try:
            w = float(re.sub(r"[^0-9.]", "", root.get("width") or ""))
            h = float(re.sub(r"[^0-9.]", "", root.get("height") or ""))
            root.set("viewBox", f"0 0 {w:g} {h:g}")
        except ValueError:
            raise ApiError("SVG'de boyut bilgisi (viewBox) yok")
    for k in ("width", "height"):
        root.attrib.pop(k, None)
    ET.register_namespace("", SVG_NS)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    out = ET.tostring(root, encoding="unicode")
    if not out.startswith("<svg"):
        out = out[out.index("<svg"):] if "<svg" in out else out
    return out


def _brand_key(b):
    return re.sub(r"\s+", " ", (b or "").strip()).casefold()


def load_shapes():
    brands = {}
    for r in db().execute("SELECT brand, shape_id FROM spool_shape_brands ORDER BY brand"):
        brands.setdefault(r["shape_id"], []).append(r["brand"])
    shapes = [{"id": r["id"], "name": r["name"], "svg": r["svg"], "brands": brands.get(r["id"], [])}
              for r in db().execute("SELECT * FROM spool_shapes ORDER BY name COLLATE NOCASE, id")]
    known = {}
    for r in db().execute("""SELECT brand FROM spools WHERE COALESCE(brand,'')<>''
                             UNION ALL SELECT brand FROM product_materials WHERE COALESCE(brand,'')<>''
                             UNION ALL SELECT brand FROM product_parts WHERE COALESCE(brand,'')<>''
                             UNION ALL SELECT brand FROM spool_shape_brands"""):
        b = re.sub(r"\s+", " ", r["brand"].strip())
        known.setdefault(_brand_key(b), b)
    return {"shapes": shapes, "brands": sorted(known.values(), key=str.casefold)}


@route("GET", "/api/spool-shapes")
def api_shapes(req):
    return load_shapes()


@route("POST", "/api/spool-shapes")
def api_shape_create(req):
    b = req.json()
    svg = sanitize_svg(b.get("svg"))
    name = (b.get("name") or "").strip()[:60] or "Makara"
    db().execute("INSERT INTO spool_shapes(name, svg, created_at) VALUES(?,?,?)", (name, svg, now()))
    return load_shapes()


@route("PUT", "/api/spool-shapes/{sid}")
def api_shape_update(req, sid):
    sid = int(sid)
    if not db().execute("SELECT 1 FROM spool_shapes WHERE id=?", (sid,)).fetchone():
        raise ApiError("Makara şekli bulunamadı", 404)
    b = req.json()
    if "name" in b:
        name = (b.get("name") or "").strip()[:60]
        if not name:
            raise ApiError("Ad boş olamaz")
        db().execute("UPDATE spool_shapes SET name=? WHERE id=?", (name, sid))
    if "svg" in b:
        db().execute("UPDATE spool_shapes SET svg=? WHERE id=?", (sanitize_svg(b["svg"]), sid))
    if "brands" in b:
        if not isinstance(b["brands"], list) or len(b["brands"]) > 300:
            raise ApiError("Marka listesi geçersiz")
        db().execute("DELETE FROM spool_shape_brands WHERE shape_id=?", (sid,))
        for x in b["brands"]:
            br = re.sub(r"\s+", " ", str(x or "").strip())[:80]
            if br:
                db().execute("INSERT OR REPLACE INTO spool_shape_brands(brand_key, brand, shape_id) VALUES(?,?,?)", (_brand_key(br), br, sid))
    return load_shapes()


@route("DELETE", "/api/spool-shapes/{sid}")
def api_shape_delete(req, sid):
    db().execute("DELETE FROM spool_shape_brands WHERE shape_id=?", (int(sid),))
    db().execute("DELETE FROM spool_shapes WHERE id=?", (int(sid),))
    return load_shapes()


@route("GET", "/api/spools")
def api_spools(req):
    return {"spools": load_spools(include_archived=req.query.get("archived") == "1"), "next_code": next_spool_code(),
            "materials": MATERIALS}


@route("POST", "/api/spools")
def api_spool_create(req):
    """count kadar aynı makara ekler; ID'ler sırayla verilir. new_spool=True ise kalan = makara ağırlığı."""
    b = req.json()
    data = clean_spool(b)
    count = max(1, min(50, int(b.get("count") or 1)))
    if b.get("new_spool", True):
        data["remaining"] = data.get("net_weight") or 1000
    data.setdefault("net_weight", 1000)
    data.setdefault("remaining", data["net_weight"])
    first = data.pop("code", None)
    created, used = [], []
    t = now()
    for i in range(count):
        code = first if (i == 0 and first) else next_spool_code(used)
        if db().execute("SELECT 1 FROM spools WHERE code=?", (code,)).fetchone():
            raise ApiError(f"#{code} ID'li makara zaten var")
        used.append(code)
        cols = ["code"] + list(data.keys()) + ["created_at", "updated_at"]
        cur = db().execute(f"INSERT INTO spools({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
                           [code] + list(data.values()) + [t, t])
        db().execute("INSERT INTO spool_log(spool_id,delta,remaining_after,reason,created_at) VALUES(?,?,?,?,?)",
                     (cur.lastrowid, data["remaining"], data["remaining"], "new", t))
        created.append(cur.lastrowid)
    return [load_spools(sid)[0] for sid in created]


@route("PUT", "/api/spools/{sid}")
def api_spool_update(req, sid):
    sid = int(sid)
    b = req.json()
    data = clean_spool(b)
    cur = db().execute("SELECT * FROM spools WHERE id=?", (sid,)).fetchone()
    if not cur:
        raise ApiError("Makara bulunamadı", 404)
    if "code" in data and db().execute("SELECT 1 FROM spools WHERE code=? AND id<>?", (data["code"], sid)).fetchone():
        raise ApiError(f"#{data['code']} ID'si başka bir makarada kullanılıyor")
    rem = data.pop("remaining", None)
    if data:
        sets = ", ".join(f"{k}=?" for k in data)
        db().execute(f"UPDATE spools SET {sets}, updated_at=? WHERE id=?", list(data.values()) + [now(), sid])
    if rem is not None and round(rem, 1) != round(cur["remaining"] or 0, 1):
        spool_change(sid, rem - (cur["remaining"] or 0), "adjust", ref=b.get("ref") or "elle düzeltme")
    return load_spools(sid, include_archived=True)[0]


@route("POST", "/api/spools/{sid}/weigh")
def api_spool_weigh(req, sid):
    """Tartı ile güncelle: tartıdaki toplam ağırlık − boş makara ağırlığı = kalan filament."""
    sid = int(sid)
    b = req.json()
    s_ = db().execute("SELECT * FROM spools WHERE id=?", (sid,)).fetchone()
    if not s_:
        raise ApiError("Makara bulunamadı", 404)
    tare = float(b["tare"]) if b.get("tare") not in (None, "") else s_["tare"]
    if tare is None:
        raise ApiError("Boş makara ağırlığını girin (genelde 150–250 g)")
    scale = float(b.get("scale") or 0)
    if scale <= 0:
        raise ApiError("Tartıdaki ağırlığı girin")
    db().execute("UPDATE spools SET tare=? WHERE id=?", (tare, sid))
    rem = max(0.0, scale - tare)
    spool_change(sid, rem - (s_["remaining"] or 0), "weigh", ref=f"tartı {scale:g} g")
    return load_spools(sid)[0]


@route("GET", "/api/spools/{sid}/log")
def api_spool_log(req, sid):
    return [dict(r) for r in db().execute("SELECT * FROM spool_log WHERE spool_id=? ORDER BY id DESC LIMIT 40", (int(sid),))]


@route("DELETE", "/api/spools/{sid}")
def api_spool_delete(req, sid):
    db().execute("UPDATE spools SET archived=1, updated_at=? WHERE id=?", (now(), int(sid)))
    return {"ok": True}


@route("POST", "/api/spools/{sid}/restore")
def api_spool_restore(req, sid):
    db().execute("UPDATE spools SET archived=0, updated_at=? WHERE id=?", (now(), int(sid)))
    return {"ok": True}


COMPONENT_FIELDS = ["name", "thumbnail", "print_type", "min_stock", "print_minutes", "grams", "color_hex", "color_name",
                    "brand", "file_name", "notes", "kind"]


def load_components(cid=None, include_archived=False):
    cp = component_in_print()
    q, args = "SELECT * FROM components WHERE 1=1", []
    if not include_archived:
        q += " AND archived=0"
    if cid is not None:
        q += " AND id=?"
        args.append(cid)
    users = {}
    for r in db().execute(f"""SELECT pp.component_id, pp.per_unit, p.id, {PNAME} name, p.thumbnail, p.stock FROM product_parts pp
                              JOIN products p ON p.id=pp.product_id AND p.archived=0 WHERE pp.component_id IS NOT NULL"""):
        users.setdefault(r["component_id"], []).append({"id": r["id"], "name": r["name"], "thumbnail": r["thumbnail"],
                                                       "per_unit": r["per_unit"], "stock": r["stock"]})
    out = []
    for r in db().execute(q + " ORDER BY name COLLATE NOCASE", args):
        d = dict(r)
        d["in_print"] = cp.get(r["id"], 0)
        d["used_by"] = users.get(r["id"], [])
        out.append(d)
    return out


def clean_component(b):
    out = {f: b[f] for f in COMPONENT_FIELDS if f in b}
    if "name" in out:
        out["name"] = (out["name"] or "").strip()
        if not out["name"]:
            raise ApiError("Ortak parça adı boş olamaz")
    if "print_type" in out and out["print_type"] not in ("FDM", "SLA"):
        out["print_type"] = "FDM"
    if "kind" in out and out["kind"] not in ("pool", "misc"):
        out["kind"] = "pool"
    for f in ("min_stock", "print_minutes"):
        if f in out:
            out[f] = max(0, int(out[f] or 0))
    if "grams" in out:
        out["grams"] = float(out["grams"] or 0)
    if out.get("color_hex") and not re.fullmatch(r"#[0-9a-fA-F]{6}|transparent", out["color_hex"]):
        raise ApiError("Renk geçersiz")
    return out


@route("GET", "/api/components")
def api_components(req):
    return load_components()


@route("POST", "/api/components")
def api_component_create(req):
    b = req.json()
    data = clean_component(b)
    if not data.get("name"):
        raise ApiError("Ortak parça adı boş olamaz")
    t = now()
    cols = list(data.keys()) + ["stock", "created_at", "updated_at"]
    cur = db().execute(f"INSERT INTO components({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
                       list(data.values()) + [max(0, int(b.get("stock") or 0)), t, t])
    if int(b.get("stock") or 0):
        assemble_component(cur.lastrowid, ref="havuz girişi")
    return load_components(cur.lastrowid)[0]


@route("PUT", "/api/components/{cid}")
def api_component_update(req, cid):
    cid = int(cid)
    b = req.json()
    data = clean_component(b)
    if "stock" in b:
        data["stock"] = max(0, int(b["stock"] or 0))
    if data:
        sets = ", ".join(f"{k}=?" for k in data)
        db().execute(f"UPDATE components SET {sets}, updated_at=? WHERE id=?", list(data.values()) + [now(), cid])
    if "stock" in b:
        assemble_component(cid, ref="havuz düzeltmesi")
    res = load_components(cid)
    if not res:
        raise ApiError("Ortak parça bulunamadı", 404)
    return res[0]


@route("POST", "/api/components/{cid}/stock")
def api_component_stock(req, cid):
    cid = int(cid)
    d = int(req.json().get("delta") or 0)
    db().execute("UPDATE components SET stock=MAX(0, stock+?), updated_at=? WHERE id=?", (d, now(), cid))
    assembled = assemble_component(cid, ref="havuz girişi") if d > 0 else {}
    r = load_components(cid)
    if not r:
        raise ApiError("Ortak parça bulunamadı", 404)
    return {**r[0], "assembled_products": assembled}


@route("DELETE", "/api/components/{cid}")
def api_component_delete(req, cid):
    cid = int(cid)
    used = db().execute(f"""SELECT {PNAME} name FROM product_parts pp JOIN products p ON p.id=pp.product_id
                            WHERE pp.component_id=? AND p.archived=0""", (cid,)).fetchall()
    if used:
        raise ApiError("Bu ortak parça şu ürünlerde kullanılıyor: " + ", ".join(r["name"] for r in used[:5]))
    db().execute("UPDATE components SET archived=1, updated_at=? WHERE id=?", (now(), cid))
    return {"ok": True}


@route("POST", "/api/scan")
def api_scan(req):
    b = req.json()
    code = (b.get("code") or "").strip().lower()
    qty = max(1, int(b.get("quantity") or 1))
    if not code:
        raise ApiError("Barkod boş")
    for p in db().execute("SELECT id, name, barcodes FROM products WHERE archived=0"):
        if code in split_codes(p["barcodes"]):
            s = change_stock(p["id"], -qty, "scan", ref=code)
            return {"product_id": p["id"], "name": p["name"], "stock": s}
    raise ApiError(f"“{b.get('code')}” barkodlu ürün yok. Ürün kartına barkodu ekleyin.", 404)


@route("POST", "/api/upload-image")
def api_upload_image(req):
    return {"url": save_data_url(req.json().get("data"))}


@route("POST", "/api/parse-3mf", lock=False)
def api_parse_3mf(req):
    # veritabanına dokunmaz; büyük dosya yüklenirken diğer istekleri bekletmesin
    n = int(req.h.headers.get("Content-Length") or 0)
    if n > 200 * 1024 * 1024:
        raise ApiError("Dosya çok büyük")
    r = parse_3mf(req.body())
    out = {k: v for k, v in r.items() if k not in ("thumbnail_bytes", "plates")}
    out["thumbnail"] = save_image_bytes(r["thumbnail_bytes"], "png") if r["thumbnail_bytes"] else None
    plates = []
    for p in (r.get("plates") or [])[:12]:
        tb = p.pop("thumb_bytes", None)
        p["thumbnail"] = (out["thumbnail"] if p is r["plates"][0] and out["thumbnail"] else save_image_bytes(tb, "png")) if tb else None
        plates.append(p)
    out["plates"] = plates
    return out


@route("GET", "/api/brands")
def api_brands(req):
    """Daha önce girilen filament marka/modelleri, hangi renkle kullanıldıklarıyla birlikte."""
    rows = db().execute(
        """SELECT brand, UPPER(color_hex) color_hex, COUNT(*) c FROM (
               SELECT brand, color_hex FROM product_materials WHERE brand<>''
               UNION ALL SELECT brand, color_hex FROM product_parts WHERE brand<>'' AND color_hex IS NOT NULL)
           GROUP BY brand, UPPER(color_hex) ORDER BY c DESC"""
    ).fetchall()
    return [{"brand": r["brand"], "color_hex": r["color_hex"], "count": r["c"]} for r in rows]


@route("GET", "/api/resin-suggest")
def api_resin_suggest(req):
    """Özel sipariş "Reçine / renk" alanı için öneriler: ürünlerde kayıtlı filament/reçine (marka + renk adı),
    yalnız markalar ve daha önceki özel siparişlerde yazılanlar; en çok kullanılan önce."""
    with DB_LOCK:
        mats = db().execute(
            """SELECT brand, color_name, MAX(color_hex) hex, COUNT(*) c FROM (
                   SELECT TRIM(brand) brand, TRIM(COALESCE(color_name,'')) color_name, UPPER(color_hex) color_hex FROM product_materials WHERE TRIM(COALESCE(brand,''))<>''
                   UNION ALL SELECT TRIM(brand), TRIM(COALESCE(color_name,'')), UPPER(color_hex) FROM product_parts WHERE TRIM(COALESCE(brand,''))<>'')
               GROUP BY brand, color_name ORDER BY c DESC""").fetchall()
        past = db().execute(
            """SELECT TRIM(resin) r, COUNT(*) c, MAX(updated_at) t FROM custom_orders WHERE TRIM(COALESCE(resin,''))<>''
               GROUP BY TRIM(resin) ORDER BY t DESC LIMIT 60""").fetchall()
    out, seen = [], set()

    def add(v, kind, n, hex_=None):
        k = v.casefold()
        if v and k not in seen:
            seen.add(k)
            out.append({"v": v, "kind": kind, "n": n, "hex": hex_})
    for r in past:
        add(r["r"], "order", r["c"])
    brand_n = {}
    for r in mats:
        brand_n[r["brand"]] = brand_n.get(r["brand"], 0) + r["c"]
        if r["color_name"]:
            cn = r["color_name"]
            add(cn if cn.casefold().startswith(r["brand"].casefold()) else f"{r['brand']} {cn}", "mat", r["c"], r["hex"])
    for b, n in sorted(brand_n.items(), key=lambda x: -x[1]):
        add(b, "brand", n)
    return out[:300]


@route("GET", "/api/materials-summary")
def api_materials_summary(req):
    rows = db().execute(
        """SELECT m.color_hex, m.color_name, m.brand, COUNT(DISTINCT m.product_id) products,
                  SUM(p.stock) stock
           FROM product_materials m JOIN products p ON p.id=m.product_id AND p.archived=0
           GROUP BY m.color_hex, m.brand ORDER BY products DESC, m.brand"""
    ).fetchall()
    return [dict(r) for r in rows]


# --- print jobs

PNAME = "(p.name || COALESCE(' — ' || NULLIF(p.variant_label,''), ''))"
JOB_SELECT = f"""SELECT j.*,
       CASE WHEN j.component_id IS NOT NULL THEN cm.name
            WHEN j.order_id IS NOT NULL OR j.product_id IS NULL
            THEN COALESCE(TRIM(o.first_name || ' ' || COALESCE(o.last_name,'')) ||
                          CASE WHEN COALESCE(o.title,'')<>'' THEN ' — ' || o.title ELSE '' END, j.note, 'Özel sipariş')
            ELSE {PNAME} END AS product_name,
       COALESCE(p.thumbnail, o.image, cm.thumbnail) AS thumbnail,
       COALESCE(p.print_type, cm.print_type, j.print_type, 'SLA') AS print_type,
       CASE WHEN j.component_id IS NULL AND (j.order_id IS NOT NULL OR j.product_id IS NULL) THEN 1 ELSE 0 END AS is_order,
       CASE WHEN j.component_id IS NOT NULL AND COALESCE(cm.kind,'pool')<>'misc' THEN 1 ELSE 0 END AS is_component,
       CASE WHEN cm.kind='misc' THEN 1 ELSE 0 END AS is_misc,
       cm.color_hex AS component_color,
       CASE WHEN j.component_id IS NOT NULL THEN cm.grams WHEN j.product_id IS NOT NULL THEN p.grams ELSE o.grams END AS unit_grams
FROM print_jobs j
LEFT JOIN products p ON p.id=j.product_id
LEFT JOIN custom_orders o ON o.id=j.order_id
LEFT JOIN components cm ON cm.id=j.component_id"""


def job_rows(where, args=(), limit=None, offset=0):
    q = f"""{JOB_SELECT} WHERE {where}
            ORDER BY CASE WHEN j.status='printing' THEN j.ends_at END ASC, j.finished_at DESC, j.id DESC"""
    if limit:
        q += f" LIMIT {int(limit)}" + (f" OFFSET {int(offset)}" if offset else "")
    rows = [dict(r) for r in db().execute(q, args)]
    if rows:
        ids = [r["id"] for r in rows]
        jp = {}
        for r in db().execute(f"SELECT * FROM job_parts WHERE job_id IN ({','.join('?' * len(ids))}) ORDER BY id", ids):
            jp.setdefault(r["job_id"], []).append(
                {"part_id": r["part_id"], "name": r["part_name"], "quantity": r["quantity"], "good_quantity": r["good_quantity"]})
        js = {}
        for r in db().execute(f"""SELECT js.job_id, js.grams, js.used, s.id, s.code, s.brand, s.material, s.color_hex, s.color_name, s.photo, s.remaining
                                  FROM job_spools js JOIN spools s ON s.id=js.spool_id
                                  WHERE js.job_id IN ({','.join('?' * len(ids))}) ORDER BY js.id""", ids):
            d = dict(r)
            js.setdefault(d.pop("job_id"), []).append(d)
        for r in rows:
            r["parts"] = jp.get(r["id"], [])
            r["spools"] = js.get(r["id"], [])
    return rows


@route("GET", "/api/jobs/history")
def api_jobs_history(req):
    """Baskı geçmişi sayfa sayfa: {items, total}."""
    limit = max(1, min(500, int(req.query.get("limit") or 20)))
    offset = max(0, int(req.query.get("offset") or 0))
    pid = req.query.get("pid")
    if pid and str(pid).isdigit():   # tek ürünün son baskıları (yeni baskı penceresindeki bilgi kartı)
        total = db().execute("SELECT COUNT(*) FROM print_jobs WHERE status<>'printing' AND product_id=?", (int(pid),)).fetchone()[0]
        return {"items": job_rows("j.status<>'printing' AND j.product_id=?", (int(pid),), limit=limit, offset=offset), "total": total}
    total = db().execute("SELECT COUNT(*) FROM print_jobs WHERE status<>'printing'").fetchone()[0]
    return {"items": job_rows("j.status<>'printing'", limit=limit, offset=offset), "total": total}


@route("POST", "/api/jobs/delete")
def api_jobs_delete(req):
    """Geçmişten baskıları tamamen siler (istatistikten de düşer). Stok ve makara kalanları değişmez.
    Sürmekte olan baskılar silinmez."""
    ids = [int(x) for x in (req.json().get("ids") or []) if str(x).isdigit()][:1000]
    if not ids:
        raise ApiError("Silinecek baskı seçilmedi")
    q = ",".join("?" * len(ids))
    ids = [r[0] for r in db().execute(f"SELECT id FROM print_jobs WHERE id IN ({q}) AND status<>'printing'", ids)]
    if ids:
        q = ",".join("?" * len(ids))
        db().execute(f"DELETE FROM job_parts WHERE job_id IN ({q})", ids)
        db().execute(f"DELETE FROM job_spools WHERE job_id IN ({q})", ids)
        db().execute(f"DELETE FROM print_jobs WHERE id IN ({q})", ids)
    return {"deleted": len(ids)}


def failure_stats(days=90):
    """Son N günde biten baskılar: makine, ürün ve ürün×makine bazında fire (bozulan adet / basılan adet).
    Sık bozulan eşleşme: en az 3 baskı, en az 2'si sorunlu ve fire %25 ve üstü."""
    since = now() - int(days) * 86400
    rows = db().execute(f"""{JOB_SELECT} WHERE j.status IN ('success','partial','failed') AND j.finished_at>=?
                            AND COALESCE(cm.kind,'pool')<>'misc'""", (since,)).fetchall()

    def blank():
        return {"jobs": 0, "failed": 0, "partial": 0, "units": 0, "good": 0}

    def add(x, r):
        x["jobs"] += 1
        x["failed"] += r["status"] == "failed"
        x["partial"] += r["status"] == "partial"
        x["units"] += r["quantity"] or 0
        x["good"] += min(r["quantity"] or 0, r["good_quantity"] or 0)

    def fin(x):
        x["waste"] = round(1 - x["good"] / x["units"], 3) if x["units"] else 0
        return x

    printers, items = {}, {}
    for r in rows:
        pr = r["printer"] or ""
        add(printers.setdefault(pr, {"name": pr, **blank()}), r)
        k = f"c{r['component_id']}" if r["component_id"] else f"p{r['product_id']}" if r["product_id"] else None
        if not k:
            continue
        it = items.setdefault(k, {"key": k, "product_id": r["product_id"] if not r["component_id"] else None,
                                  "component_id": r["component_id"], "name": r["product_name"], "thumbnail": r["thumbnail"],
                                  "by": {}, **blank()})
        add(it, r)
        add(it["by"].setdefault(pr, {"printer": pr, **blank()}), r)
    pairs = []
    for it in items.values():
        fin(it)
        for pr, x in it["by"].items():
            fin(x)
            bad = x["failed"] + x["partial"]
            if x["jobs"] >= 3 and bad >= 2 and x["waste"] >= 0.25:
                ou = it["units"] - x["units"]
                og = it["good"] - x["good"]
                pairs.append({"product_id": it["product_id"], "component_id": it["component_id"], "name": it["name"],
                              "thumbnail": it["thumbnail"], "printer": pr, "jobs": x["jobs"], "bad": bad, "waste": x["waste"],
                              "other_waste": round(1 - og / ou, 3) if ou else None, "other_units": ou})
        it["by"] = sorted(it["by"].values(), key=lambda x: -x["units"])
    pairs.sort(key=lambda x: (-x["waste"], -x["jobs"]))
    worst = sorted([i for i in items.values() if i["units"] > i["good"]], key=lambda i: (-(i["units"] - i["good"]), -i["waste"]))[:12]
    return {"days": int(days), "printers": sorted((fin(x) for x in printers.values()), key=lambda x: -x["units"]),
            "items": worst, "pairs": pairs, "total": fin({k: sum(p[k] for p in printers.values()) for k in blank()})}


@route("GET", "/api/failures")
def api_failures(req):
    days = max(7, min(365, int(req.query.get("days") or 90)))
    return failure_stats(days)


@route("GET", "/api/jobs")
def api_jobs(req):
    if req.query.get("status") == "history":
        return job_rows("j.status<>'printing'", limit=int(req.query.get("limit") or 100))
    return job_rows("j.status='printing'")


def _order_label(o):
    name = f"{o['first_name'] or ''} {o['last_name'] or ''}".strip()
    return name + (f" — {o['title']}" if o["title"] else "")


@route("POST", "/api/jobs")
def api_job_create(req):
    """Baskıyı açar; seçilen makaraları (spools: [{spool_id, grams}]) baskıya bağlar."""
    res = _create_job(req)
    attach_spools(res["id"], req.json().get("spools"))
    return _job1(res["id"])


@route("POST", "/api/jobs/multi")
def api_jobs_multi(req):
    """Tek tablada birden çok ürün: her ürün kendi baskı kaydıyla açılır, ortak "batch" ile birlikte yürür.
    items: [{product_id, quantity, parts, spools}]; makine, süre ve yazıcı görevi ortaktır."""
    b = req.json()
    items = [x for x in (b.get("items") or []) if isinstance(x, dict)][:40]
    if not items:
        raise ApiError("Tabladaki ürünleri seçin")
    if len({int(x.get("product_id") or 0) for x in items}) != len(items):
        raise ApiError("Aynı ürün iki kez seçilmiş")
    ids = []
    for it in items:
        body = {k: b.get(k) for k in ("duration_minutes", "printer", "finished")}
        body.update({k: it.get(k) for k in ("product_id", "quantity", "parts")})
        j = _create_job(_FakeReq(body))
        attach_spools(j["id"], it.get("spools"))
        ids.append(j["id"])
    if len(ids) > 1:
        db().execute(f"UPDATE print_jobs SET batch=? WHERE id IN ({','.join('?' * len(ids))})", (f"b{ids[0]}", *ids))
    if b.get("bambu_event"):
        bambu.link_batch(b["bambu_event"], ids)
    return {"jobs": [_job1(i) for i in ids]}


def plate_mates(jid):
    """Aynı tabladaki açık baskılar (kendisi dahil): birlikte açılmış ya da yazıcının aynı görevine bağlı olanlar."""
    j = db().execute("SELECT * FROM print_jobs WHERE id=?", (int(jid),)).fetchone()
    if not j:
        return []
    return [r[0] for r in db().execute(
        """SELECT id FROM print_jobs WHERE status='printing' AND (id=? OR (batch IS NOT NULL AND batch=?)
           OR (bambu_task IS NOT NULL AND bambu_task=? AND printer=?)) ORDER BY id""", (j["id"], j["batch"], j["bambu_task"], j["printer"]))]


def attach_spools(jid, items):
    for it in items or []:
        sid = int(it.get("spool_id") or 0)
        if sid and db().execute("SELECT 1 FROM spools WHERE id=? AND archived=0", (sid,)).fetchone():
            db().execute("INSERT INTO job_spools(job_id,spool_id,grams) VALUES(?,?,?)",
                         (jid, sid, max(0.0, float(it.get("grams") or 0))))


def consume_spools(j, b):
    """Baskı bitince (sağlam ya da sorunlu, filament harcanmıştır) makaralardan gram düşer.
    spool_used verilmezse planlanan gram; yazıcı yarıda kaldıysa ve yüzde biliniyorsa o oranda."""
    rows = db().execute("SELECT * FROM job_spools WHERE job_id=?", (j["id"],)).fetchall()
    if not rows:
        return
    given = {int(x.get("spool_id") or 0): float(x.get("grams") or 0) for x in (b.get("spool_used") or [])}
    ratio = 1.0
    if not b.get("success") and j["bambu_percent"] is not None and j["bambu_state"] == "FAILED":
        ratio = max(0.0, min(1.0, (j["bambu_percent"] or 0) / 100))
    for r in rows:
        used = given[r["spool_id"]] if r["spool_id"] in given else round((r["grams"] or 0) * ratio, 1)
        used = max(0.0, used)
        db().execute("UPDATE job_spools SET used=? WHERE id=?", (used, r["id"]))
        if used:
            spool_change(r["spool_id"], -used, "print", ref=f"baskı #{j['id']}")
            # ilk kez kullanılan makara: açıldığı gün bugündür (kurutma takibi bundan sayar)
            db().execute("UPDATE spools SET opened_at=? WHERE id=? AND opened_at IS NULL", (time.strftime("%Y-%m-%d"), r["spool_id"]))


def spool_change(sid, delta, reason, ref=None):
    cur = db().execute("SELECT remaining FROM spools WHERE id=?", (sid,)).fetchone()
    if not cur:
        return None
    rem = round(max(0.0, (cur["remaining"] or 0) + delta), 1)
    db().execute("UPDATE spools SET remaining=?, updated_at=? WHERE id=?", (rem, now(), sid))
    db().execute("INSERT INTO spool_log(spool_id,delta,remaining_after,reason,ref,created_at) VALUES(?,?,?,?,?,?)",
                 (sid, round(delta, 1), rem, reason, ref, now()))
    return rem


def auto_assign_spools(jid):
    """Yazıcının kendiliğinden açtığı baskıya makara önerir: yalnızca rengi birebir tutan, boşta olan makaralar.
    Önce işi bitirmeye yetecek en az dolu makara (eskileri bitirmek için), yoksa en dolusu."""
    j = db().execute("SELECT * FROM print_jobs WHERE id=?", (jid,)).fetchone()
    if not j or db().execute("SELECT 1 FROM job_spools WHERE job_id=?", (jid,)).fetchone():
        return
    slots = []
    if j["component_id"]:
        c = db().execute("SELECT * FROM components WHERE id=?", (j["component_id"],)).fetchone()
        if c and c["color_hex"]:
            slots.append((c["color_hex"], (c["grams"] or 0) * j["quantity"]))
    elif j["product_id"]:
        p = db().execute("SELECT * FROM products WHERE id=?", (j["product_id"],)).fetchone()
        mats = db().execute("SELECT * FROM product_materials WHERE product_id=? ORDER BY position", (p["id"],)).fetchall()
        per_set = sum(x["per_unit"] for x in load_parts(p["id"]).get(p["id"], [])) or 1
        total = (p["grams"] or 0) * (j["quantity"] / per_set)   # parçalı üründe adet parça sayısıdır, gram set başınadır
        known = sum(m["grams"] or 0 for m in mats)
        for m in mats:
            share = (m["grams"] / known) if known and m["grams"] else (1 / max(1, len(mats)))
            slots.append((m["color_hex"], total * share))
    busy = {r["spool_id"] for r in db().execute(
        "SELECT js.spool_id FROM job_spools js JOIN print_jobs j ON j.id=js.job_id AND j.status='printing'")}
    chosen = set()
    for hexv, need in slots:
        if not hexv or hexv == "transparent":
            continue
        cands = [r for r in db().execute("SELECT * FROM spools WHERE archived=0 AND remaining>0 AND UPPER(color_hex)=UPPER(?)", (hexv,))
                 if r["id"] not in busy and r["id"] not in chosen]
        if not cands:
            continue
        enough = sorted([r for r in cands if r["remaining"] >= need], key=lambda r: r["remaining"])
        pick = enough[0] if enough else max(cands, key=lambda r: r["remaining"])
        chosen.add(pick["id"])
        db().execute("INSERT INTO job_spools(job_id,spool_id,grams) VALUES(?,?,?)", (jid, pick["id"], round(need, 1)))


def _create_job(req):
    b = req.json()
    qty = int(b.get("quantity") or 0)
    if qty < 1 and not b.get("parts"):
        raise ApiError("Adet en az 1 olmalı")
    minutes = b.get("duration_minutes")
    printer = (b.get("printer") or "").strip()
    start = now()

    if b.get("component_id"):
        cid = int(b["component_id"])
        c = db().execute("SELECT * FROM components WHERE id=? AND archived=0", (cid,)).fetchone()
        if not c:
            raise ApiError("Ortak parça bulunamadı", 404)
        if qty < 1:
            raise ApiError("Adet en az 1 olmalı")
        minutes = int(minutes) if minutes not in (None, "") else int(c["print_minutes"] or 0) * qty
        if minutes < 1 and not b.get("finished"):
            raise ApiError("Baskı süresi girin")
        cur = db().execute(
            """INSERT INTO print_jobs(component_id,print_type,quantity,printer,note,started_at,ends_at,status)
               VALUES(?,?,?,?,?,?,?,'printing')""",
            (cid, c["print_type"], qty, printer, "", start, start + minutes * 60))
        if b.get("bambu_event"):
            bambu.link_event(b["bambu_event"], cur.lastrowid, None, None, component_id=cid,
                             remember_file=b.get("remember_file", True) is not False)
        return _job1(cur.lastrowid)

    if b.get("order_id"):
        oid = int(b["order_id"])
        o = db().execute("SELECT * FROM custom_orders WHERE id=?", (oid,)).fetchone()
        if not o:
            raise ApiError("Sipariş bulunamadı", 404)
        if o["status"] in ("delivered", "cancelled"):
            raise ApiError("Teslim edilmiş veya iptal edilmiş sipariş basılamaz")
        minutes = int(minutes) if minutes not in (None, "") else int(o["print_minutes"] or 0)
        if minutes < 1 and not b.get("finished"):
            raise ApiError("Baskı süresi girin")
        alloc = [{"leaf": str(a.get("leaf"))[:16], "qty": max(0, int(a.get("qty") or 0))}
                 for a in (b.get("order_items") or [])[:1000] if isinstance(a, dict) and a.get("leaf")]
        alloc = [a for a in alloc if a["qty"] > 0]
        if alloc and b.get("quantity") not in (None, ""):
            # adet pencerede azaltıldıysa seçilen kalemleri sırayla o adede indir
            room, cut = max(1, int(b["quantity"])), []
            for a in alloc:
                if room <= 0:
                    break
                cut.append({"leaf": a["leaf"], "qty": min(a["qty"], room)})
                room -= cut[-1]["qty"]
            alloc = cut
        if alloc:
            qty = sum(a["qty"] for a in alloc)
        cur = db().execute(
            """INSERT INTO print_jobs(order_id,print_type,quantity,printer,note,started_at,ends_at,status,order_items)
               VALUES(?,?,?,?,?,?,?,'printing',?)""",
            (oid, b.get("print_type") if b.get("print_type") in ("FDM", "SLA") else (o["print_type"] or "SLA"), qty, printer,
             _order_label(o), start, start + minutes * 60, json.dumps(alloc) if alloc else None))
        db().execute("UPDATE custom_orders SET status='printing', printer=COALESCE(NULLIF(?,''),printer), "
                     "print_minutes=COALESCE(print_minutes,?), updated_at=? WHERE id=?", (printer, minutes, now(), oid))
        if b.get("bambu_event"):   # yazıcının "ne basıyorsun?" uyarısından açıldıysa baskıyı o yazıcı görevine bağla
            bambu.link_event(b["bambu_event"], cur.lastrowid, None, None, remember_file=False)
        asama.sync(oid)
        return _job1(cur.lastrowid)

    pid = int(b.get("product_id") or 0)
    p = db().execute("SELECT * FROM products WHERE id=? AND archived=0", (pid,)).fetchone()
    if not p:
        raise ApiError("Ürün seçin")
    plist = load_parts(pid).get(pid, [])
    chosen = []
    if plist:
        # Çok parçalı ürün: hangi parçadan kaç adet basıldığı; verilmezse tam set × adet
        byid = {x["id"]: x for x in plist}
        if b.get("parts"):
            for it in b["parts"]:
                q = int(it.get("quantity") or 0)
                part = byid.get(int(it.get("part_id") or 0))
                if part and q > 0:
                    chosen.append((part, q))
        else:
            chosen = [(x, x["per_unit"] * qty) for x in plist]
        if not chosen:
            raise ApiError("Bu baskıda hangi parçaları bastığınızı seçin")
        qty = sum(q for _, q in chosen)
    minutes = int(minutes) if minutes not in (None, "") else int(p["print_minutes"] or 0)
    if minutes < 1 and not b.get("finished"):   # yazıcı çoktan bitirdiyse süre gerekmez; sonuç hemen sorulur
        raise ApiError("Baskı süresi girin")
    cur = db().execute(
        "INSERT INTO print_jobs(product_id,print_type,quantity,printer,note,started_at,ends_at,status) VALUES(?,?,?,?,?,?,?, 'printing')",
        (pid, p["print_type"], qty, printer, (b.get("note") or "").strip(), start, start + minutes * 60),
    )
    for part, q in chosen:
        db().execute("INSERT INTO job_parts(job_id,part_id,part_name,quantity) VALUES(?,?,?,?)",
                     (cur.lastrowid, part["id"], part["name"], q))
    if b.get("bambu_event"):
        bambu.link_event(b["bambu_event"], cur.lastrowid, None, pid)
    return _job1(cur.lastrowid)


@route("POST", "/api/jobs/{jid}/complete")
def api_job_complete(req, jid):
    j = db().execute("SELECT * FROM print_jobs WHERE id=?", (int(jid),)).fetchone()
    res = _complete_job(req, jid)
    if j and j["status"] == "printing":
        consume_spools(j, req.json())
        res["spools"] = _job1(int(jid))["spools"]
        if j["product_id"] and not j["order_id"]:
            # aksesuar (halka, mıknatıs…): sağlam çıkan adet ya da birleşen set kadar düşer
            units = res.get("assembled") if res.get("assembled") is not None else (res.get("good_quantity") or 0)
            try:
                res["acc_used"] = paket.on_print(int(jid), j["product_id"], int(units or 0), res.get("product_name") or "")
            except Exception as e:  # noqa
                print("Aksesuar düşüm hatası:", e)
    return res


def _complete_job(req, jid):
    jid = int(jid)
    b = req.json()
    j = db().execute("SELECT * FROM print_jobs WHERE id=?", (jid,)).fetchone()
    if not j:
        raise ApiError("Baskı bulunamadı", 404)
    if j["status"] != "printing":
        raise ApiError("Bu baskı zaten sonuçlandırılmış")
    success = bool(b.get("success"))
    jparts = db().execute("SELECT * FROM job_parts WHERE job_id=?", (jid,)).fetchall()
    assembled = 0
    given = {int(x.get("part_id") or 0): max(0, min(999, int(x.get("good") or 0))) for x in (b.get("parts_good") or []) if isinstance(x, dict)}
    if j["product_id"] and given and success:
        # sonuç girilirken planda olmayan parça da basılmış olabilir (ör. yazıcıdan otomatik açılan baskı): ekle
        plist = {x["id"]: x for x in load_parts(j["product_id"]).get(j["product_id"], [])}
        have = {jp["part_id"] for jp in jparts}
        for pid_, g in given.items():
            if g > 0 and pid_ in plist and pid_ not in have:
                db().execute("INSERT INTO job_parts(job_id,part_id,part_name,quantity) VALUES(?,?,?,?)", (jid, pid_, plist[pid_]["name"], g))
        jparts = db().execute("SELECT * FROM job_parts WHERE job_id=?", (jid,)).fetchall()
    if jparts and j["product_id"]:
        good = 0
        for jp in jparts:
            g = (given.get(jp["part_id"], jp["quantity"]) if success else 0)
            g = max(0, g)
            if g > jp["quantity"]:   # planlanandan fazla çıktı: plan da o kadar sayılır
                db().execute("UPDATE job_parts SET quantity=? WHERE id=?", (g, jp["id"]))
            good += g
            db().execute("UPDATE job_parts SET good_quantity=? WHERE id=?", (g, jp["id"]))
            if g and jp["part_id"]:
                comp = db().execute("SELECT component_id FROM product_parts WHERE id=?", (jp["part_id"],)).fetchone()
                if comp and comp["component_id"]:
                    db().execute("UPDATE components SET stock=stock+?, updated_at=? WHERE id=?", (g, now(), comp["component_id"]))
                else:
                    db().execute("UPDATE product_parts SET stock=stock+? WHERE id=?", (g, jp["part_id"]))
        planned = db().execute("SELECT COALESCE(SUM(quantity),0) FROM job_parts WHERE job_id=?", (jid,)).fetchone()[0]
        status = "success" if good >= planned else ("partial" if good > 0 else "failed")
        db().execute("UPDATE print_jobs SET status=?, quantity=?, good_quantity=?, finished_at=? WHERE id=?", (status, planned, good, now(), jid))
        assembled = assemble(j["product_id"], ref=f"baskı #{jid}")
        res = _job1(jid)
        res["assembled"] = assembled
        pl = load_parts(j["product_id"]).get(j["product_id"], [])
        res["parts_missing"] = parts_summary(pl)["parts_missing"] if pl else 0
        return res
    if j["component_id"]:
        good = int(b.get("good_quantity") if b.get("good_quantity") is not None else j["quantity"]) if success else 0
        good = max(0, min(good, 999))
        if good > j["quantity"]:
            db().execute("UPDATE print_jobs SET quantity=? WHERE id=?", (good, jid))
        q = max(good, j["quantity"])
        status = "success" if success and good >= q else ("partial" if success and good > 0 else "failed")
        db().execute("UPDATE print_jobs SET status=?, good_quantity=?, finished_at=? WHERE id=?", (status, good, now(), jid))
        assembled = {}
        misc = db().execute("SELECT kind FROM components WHERE id=?", (j["component_id"],)).fetchone()
        if good and not (misc and misc["kind"] == "misc"):
            db().execute("UPDATE components SET stock=stock+?, updated_at=? WHERE id=?", (good, now(), j["component_id"]))
            assembled = assemble_component(j["component_id"], ref=f"baskı #{jid}")
        res = _job1(jid)
        res["assembled_products"] = assembled
        return res
    og = [{"leaf": str(a.get("leaf"))[:16], "qty": max(0, min(999, int(a.get("qty") or 0)))}
          for a in (b.get("order_good") or []) if isinstance(a, dict) and a.get("leaf")] if j["order_id"] and success else []
    if og:   # özel siparişte hangi kalem/parçadan kaç tane sağlam çıktığı tek tek girildi
        b = {**b, "good_quantity": sum(a["qty"] for a in og)}
    good = int(b.get("good_quantity") if b.get("good_quantity") is not None else j["quantity"]) if success else 0
    good = max(0, min(good, 999))
    if good > j["quantity"]:
        # Yazıcıdan otomatik açılan baskıda adet tahminiydi; gerçekte daha fazla çıktıysa adedi düzelt
        db().execute("UPDATE print_jobs SET quantity=? WHERE id=?", (good, jid))
        j = db().execute("SELECT * FROM print_jobs WHERE id=?", (jid,)).fetchone()
    good = min(good, j["quantity"])
    status = "success" if success and good == j["quantity"] else ("partial" if success and good > 0 else "failed")
    db().execute("UPDATE print_jobs SET status=?, good_quantity=?, finished_at=? WHERE id=?", (status, good, now(), jid))
    if j["order_id"]:
        # Özel sipariş: stok değişmez; parça parça basılabilir, hepsi basılınca Hazır'a geçer
        try:
            alloc = og or json.loads(j["order_items"] or "[]")
        except (ValueError, TypeError, IndexError, KeyError):
            alloc = []
        before = _leaf_printed(j["order_id"])
        order_items_add_printed(j["order_id"], good, alloc)
        if status != "success":
            _order_fire(j["order_id"], json.loads(j["order_items"] or "[]") if j["order_items"] else [], before)
        order_after_job(j["order_id"])
    elif good:
        change_stock(j["product_id"], good, "print", ref=f"baskı #{jid}")
    return _job1(jid)


def _job1(jid):
    rows = job_rows("j.id=?", (int(jid),))
    if not rows:
        raise ApiError("Baskı bulunamadı (silinmiş olabilir)", 404)
    return rows[0]


@route("POST", "/api/jobs/{jid}/snooze")
def api_job_snooze(req, jid):
    minutes = max(1, int(req.json().get("minutes") or 15))
    for i in plate_mates(jid):
        db().execute("UPDATE print_jobs SET ends_at=? WHERE id=? AND status='printing'", (now() + minutes * 60, i))
    return _job1(int(jid))


@route("POST", "/api/jobs/{jid}/finish-now")
def api_job_finish_now(req, jid):
    for i in plate_mates(jid):
        db().execute("UPDATE print_jobs SET ends_at=? WHERE id=? AND status='printing'", (now(), i))
    return _job1(int(jid))


@route("GET", "/api/products/{pid}/detail")
def api_product_detail(req, pid):
    """Ürün sayfası: haftalık satış/baskı (12 hafta), baskı geçmişi, stok hareketleri, Trendyol ve buybox."""
    pid = int(pid)
    rows = load_products(include_archived=True, pid=pid)
    if not rows:
        raise ApiError("Ürün bulunamadı", 404)
    p = rows[0]
    lt = time.localtime()
    today0 = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))
    monday = today0 - lt.tm_wday * 86400
    weeks = []
    for k in range(11, -1, -1):
        st = int(time.mktime(time.localtime(monday - k * 7 * 86400)[:3] + (0, 0, 0, 0, 0, -1)))
        en = int(time.mktime(time.localtime(st + 8 * 86400)[:3] + (0, 0, 0, 0, 0, -1)))
        en = st + 7 * 86400 if en - st > 7 * 86400 + 7200 else en
        weeks.append({"start": st, "end": en, "label": time.strftime("%d.%m", time.localtime(st)), "sold": 0, "printed": 0})
    w0 = weeks[0]["start"]
    ph = ",".join("?" * len(SALE_REASONS))

    def wk(t):
        for w in weeks:
            if w["start"] <= t < w["end"]:
                return w
        return None
    for r in db().execute(f"""SELECT delta - COALESCE(shortfall,0) d, reason, created_at FROM stock_log
                              WHERE product_id=? AND created_at>=? AND (reason IN ({ph}) OR reason='print')""",
                          (pid, w0, *SALE_REASONS)):
        w = wk(r["created_at"])
        if not w:
            continue
        if r["reason"] == "print":
            w["printed"] += max(0, r["d"])
        else:
            w["sold"] += -r["d"]
    for w in weeks:
        w["sold"] = max(0, w["sold"])
    t = now()
    sold = lambda days: max(0, -(db().execute(f"""SELECT COALESCE(SUM(delta - COALESCE(shortfall,0)),0) FROM stock_log
                                                  WHERE product_id=? AND reason IN ({ph}) AND created_at>=?""",
                                              (pid, *SALE_REASONS, t - days * 86400)).fetchone()[0]))
    jstat = db().execute("""SELECT COUNT(*) n, SUM(status='failed') f, SUM(status='partial') pa, COALESCE(SUM(quantity),0) q,
                                   COALESCE(SUM(good_quantity),0) g, COALESCE(AVG((finished_at-started_at)/60.0),0) mins
                            FROM print_jobs WHERE product_id=? AND status NOT IN ('printing','cancelled') AND finished_at>=?""",
                         (pid, t - 90 * 86400)).fetchone()
    log = [dict(r) for r in db().execute("SELECT * FROM stock_log WHERE product_id=? ORDER BY id DESC LIMIT 30", (pid,))]
    jobs = job_rows("j.product_id=?", (pid,), limit=20)
    idx = _ty_index()
    ty = _ty_for(p, idx) if p.get("barcodes") else None
    bb = None
    if ty:
        r = db().execute("SELECT * FROM ty_buybox WHERE barcode=?", (ty["barcode"],)).fetchone()
        bb = dict(r) if r else None
    tyl = db().execute("""SELECT COUNT(*) n, COALESCE(SUM(quantity),0) q, AVG(unit_price) avg_price FROM ty_lines
                          WHERE product_id=? AND order_date>=? AND state<>'cancelled'""", (pid, (t - 90 * 86400) * 1000)).fetchone()
    return {"product": p, "weeks": weeks,
            "stats": {"sold_7": sold(7), "sold_30": sold(30), "sold_90": sold(90),
                      "jobs_90": jstat["n"], "failed_90": jstat["f"] or 0, "partial_90": jstat["pa"] or 0,
                      "planned_90": jstat["q"], "good_90": jstat["g"], "avg_job_min": round(jstat["mins"] or 0)},
            "jobs": jobs, "log": log, "ty": ty, "buybox": bb,
            "ty_orders": {"lines": tyl["n"], "qty": tyl["q"], "avg_price": round(tyl["avg_price"], 2) if tyl["avg_price"] else None}}


@route("POST", "/api/jobs/{jid}/change")
def api_job_change(req, jid):
    """Devam eden baskının ürününü düzelt (yanlış ürün seçilmiş / yazıcı yanlış tanımış). Stoğa henüz bir şey eklenmedi."""
    jid = int(jid)
    b = req.json()
    j = db().execute("SELECT * FROM print_jobs WHERE id=?", (jid,)).fetchone()
    if not j:
        raise ApiError("Baskı bulunamadı", 404)
    if j["status"] != "printing":
        raise ApiError("Sonuçlanmış baskının ürünü değiştirilemez")
    qty = max(1, int(b.get("quantity") or j["quantity"] or 1))
    if b.get("order_id"):
        # yazıcının açtığı baskı aslında bir özel siparişin: siparişe bağla
        oid = int(b["order_id"])
        o = db().execute("SELECT * FROM custom_orders WHERE id=?", (oid,)).fetchone()
        if not o or o["status"] in ("delivered", "cancelled"):
            raise ApiError("Sipariş bulunamadı ya da kapanmış")
        db().execute("DELETE FROM job_parts WHERE job_id=?", (jid,))
        db().execute("DELETE FROM job_spools WHERE job_id=?", (jid,))
        db().execute("UPDATE print_jobs SET order_id=?, product_id=NULL, component_id=NULL, quantity=?, note=?, order_items=NULL WHERE id=?",
                     (oid, qty, _order_label(o), jid))
        old = j["order_id"]
        db().execute("UPDATE custom_orders SET status='printing', updated_at=? WHERE id=? AND status IN ('new','ready')", (now(), oid))
        asama.sync(oid)
        if old and old != oid:
            order_after_job(old)
        return _job1(jid)
    if j["order_id"]:
        old_order = j["order_id"]
        db().execute("UPDATE print_jobs SET order_id=NULL, order_items=NULL WHERE id=?", (jid,))
        order_after_job(old_order)
    db().execute("DELETE FROM job_parts WHERE job_id=?", (jid,))
    if b.get("component_id"):
        cid = int(b["component_id"])
        c = db().execute("SELECT * FROM components WHERE id=? AND archived=0", (cid,)).fetchone()
        if not c:
            raise ApiError("Seçilen kayıt bulunamadı", 404)
        db().execute("UPDATE print_jobs SET product_id=NULL, component_id=?, print_type=?, quantity=? WHERE id=?",
                     (cid, c["print_type"], qty, jid))
        pid = None
    else:
        pid = int(b.get("product_id") or 0)
        p = db().execute("SELECT * FROM products WHERE id=? AND archived=0", (pid,)).fetchone()
        if not p:
            raise ApiError("Ürün seçin")
        plist = load_parts(pid).get(pid, [])
        total = qty
        if plist:   # çok parçalı ürün: verilen parça adetleri, yoksa set sayısı × set başına düşen
            given = {int(x.get("part_id") or 0): max(0, min(999, int(x.get("quantity") or 0))) for x in (b.get("parts") or []) if isinstance(x, dict)}
            total = 0
            for x in plist:
                q = given.get(x["id"], x["per_unit"] * qty) if given else x["per_unit"] * qty
                if q <= 0:
                    continue
                total += q
                db().execute("INSERT INTO job_parts(job_id,part_id,part_name,quantity) VALUES(?,?,?,?)", (jid, x["id"], x["name"], q))
            if total <= 0:
                raise ApiError("En az bir parçanın adedini girin")
        db().execute("UPDATE print_jobs SET product_id=?, component_id=NULL, print_type=?, quantity=? WHERE id=?",
                     (pid, p["print_type"], total, jid))
        cid = None
    # makaralar yeni ürünün renklerine göre yeniden önerilir
    db().execute("DELETE FROM job_spools WHERE job_id=?", (jid,))
    auto_assign_spools(jid)
    # yazıcı dosyayı yanlış tanıdıysa: dosyayı doğru ürüne öğret
    note = j["note"] or ""
    if b.get("remember_file", True) is not False and note.startswith("Bambu: "):
        bits = note[7:].split(" · ")
        obj = next((x[7:] for x in bits if x.startswith("nesne: ")), None)
        # tablada nesne adından tanınmışsa o nesnenin adı, yoksa dosya adı öğretilir ("· onaylandı" gibi ekler hariç)
        bambu.remember(bambu._obj_key(obj) if obj else bits[0].strip(), product_id=pid, component_id=cid)
    return _job1(jid)


@route("POST", "/api/jobs/{jid}/printer")
def api_job_printer(req, jid):
    """Basılmakta olan baskıyı başka makineye taşır (yanlış makinede açıldıysa). Yazıcı bağlantısı sıfırlanır;
    yeni makinede bekleyen "ne basıyorsun?" uyarısı varsa baskı hemen ona bağlanır."""
    j = db().execute("SELECT * FROM print_jobs WHERE id=?", (int(jid),)).fetchone()
    if not j or j["status"] != "printing":
        raise ApiError("Yalnız basılmakta olan baskının makinesi değiştirilebilir")
    pr = str(req.json().get("printer") or "").strip()
    if pr and pr not in {p["name"] for p in _printer_list()}:
        raise ApiError("Makine bulunamadı")
    if pr == (j["printer"] or ""):
        return _job1(int(jid))
    mates = plate_mates(jid)
    for i in mates:
        db().execute("UPDATE print_jobs SET printer=?, bambu_task=NULL, bambu_state=NULL, bambu_percent=NULL, bambu_layer=NULL WHERE id=?",
                     (pr or None, i))
    if j["order_id"] and pr:
        db().execute("UPDATE custom_orders SET printer=? WHERE id=? AND COALESCE(printer,'')=?", (pr, j["order_id"], j["printer"] or ""))
    ev = bambu.event_for(pr) if pr else None
    if ev:
        if len(mates) > 1:
            bambu.link_batch(ev["id"], mates)
        else:
            bambu.link_event(ev["id"], int(jid), None, None, remember_file=False)
    db().commit()
    return _job1(int(jid))


@route("POST", "/api/jobs/{jid}/ignore")
def api_job_ignore(req, jid):
    ids = plate_mates(jid) if req.json().get("plate") else [int(jid)]
    for i in ids or [int(jid)]:
        _ignore_job(i)
    return {"ok": True}


def _ignore_job(jid):
    """Baskıyı yok say: hiç açılmamış gibi silinir. Stok, fire, makara ve istatistik değişmez.
    Yazıcı görevine bağlıysa o görev bir daha sorulmaz."""
    j = db().execute("SELECT * FROM print_jobs WHERE id=? AND status='printing'", (int(jid),)).fetchone()
    if not j:
        raise ApiError("Bu baskı artık beklemiyor", 404)
    if j["bambu_task"] and j["printer"]:
        bambu.ignore_task(j["printer"], j["bambu_task"])
    db().execute("DELETE FROM job_parts WHERE job_id=?", (j["id"],))
    db().execute("DELETE FROM job_spools WHERE job_id=?", (j["id"],))
    db().execute("DELETE FROM print_jobs WHERE id=?", (j["id"],))
    if j["order_id"]:
        order_after_job(j["order_id"])
    db().execute("UPDATE notifications SET resolved_at=?, resolved_by='user', cleared=1 WHERE key=? AND resolved_at IS NULL",
                 (now(), f"job:{j['id']}"))
    return {"ok": True}


@route("POST", "/api/jobs/{jid}/cancel")
def api_job_cancel(req, jid):
    for i in (plate_mates(jid) if req.json().get("plate") else [int(jid)]):
        j = db().execute("SELECT * FROM print_jobs WHERE id=? AND status='printing'", (i,)).fetchone()
        db().execute("UPDATE print_jobs SET status='cancelled', good_quantity=0, finished_at=? WHERE id=? AND status='printing'", (now(), i))
        if j and j["order_id"]:
            order_after_job(j["order_id"])
    return {"ok": True}


# --- üretim planı: ne, hangi makinede, ne zaman

PLAN_PRIO = {"ty": 0, "order": 1, "reprint": 2, "min": 2, "forecast": 3}


def _printer_list():
    try:
        return [p for p in json.loads(get_setting("printers", "[]") or "[]") if isinstance(p, dict) and p.get("name")]
    except ValueError:
        return []


def _fits(printer, print_type):
    return (printer.get("kind") == "resin") == (print_type == "SLA")


def build_plan():
    t = now()
    days = int(get_setting("plan_days", "14") or 14)
    prods = {p["id"]: p for p in load_products()}
    printers = _printer_list()
    live = {p.get("name"): p for p in (bambu.snapshot()["printers"] if bambu else [])}
    # makinelerin boşalma zamanı (sonucu girilmemiş, süresi dolmuş baskı fiziken bitmiştir)
    free, busy = {p["name"]: t for p in printers}, {}
    for j in db().execute(f"{JOB_SELECT} WHERE j.status='printing'"):
        if j["printer"] in free:
            free[j["printer"]] = max(free[j["printer"]], j["ends_at"])
            busy.setdefault(j["printer"], []).append({"id": j["id"], "name": j["product_name"], "quantity": j["quantity"],
                                                     "ends_at": j["ends_at"], "due": j["ends_at"] <= t})
    affinity = {}
    for r in db().execute("""SELECT product_id, printer, COUNT(*) n FROM print_jobs WHERE product_id IS NOT NULL AND printer<>''
                             AND started_at>=? AND status<>'cancelled' GROUP BY product_id, printer""", (t - 180 * 86400,)):
        affinity.setdefault(r["product_id"], {})[r["printer"]] = r["n"]

    items = []
    # 1) Trendyol'da Yeni siparişlerde eksik olanlar (son senkrondaki durum; ağa çıkmadan)
    ty = {}
    for r in db().execute("""SELECT product_id, quantity, deadline, state, order_number FROM ty_lines
                             WHERE ty_status='Created' AND product_id IS NOT NULL AND state NOT IN ('cancelled','restocked')"""):
        g = ty.setdefault(r["product_id"], {"qty": 0, "deducted": 0, "orders": set(), "deadline": None})
        g["qty"] += r["quantity"] or 0
        g["orders"].add(r["order_number"])
        if r["state"] == "deducted":
            g["deducted"] += r["quantity"] or 0
        dl = int(r["deadline"] / 1000) if r["deadline"] else None
        if dl and (g["deadline"] is None or dl < g["deadline"]):
            g["deadline"] = dl
    covered = {}
    for pid, g in ty.items():
        p = prods.get(pid)
        if not p:
            continue
        shelf = (p["stock"] or 0) + g["deducted"]
        need = g["qty"] - shelf - (p["in_production"] or 0)
        covered[pid] = max(0, shelf + (p["in_production"] or 0) - g["qty"])   # siparişlerden sonra kalan
        if need > 0:
            items.append({"kind": "ty", "product_id": pid, "qty": need, "deadline": g["deadline"],
                          "reason": f"{len(g['orders'])} Trendyol siparişinde {need} eksik"})
    # 2) Termini olan / bekleyen özel siparişler
    for o in db().execute("SELECT * FROM custom_orders WHERE status='new' ORDER BY due_date IS NULL, due_date, id"):
        dl = None
        dd = str(o["due_date"] or "")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", dd[:10]):
            y, m, d = (int(x) for x in dd[:10].split("-"))
            dl = int(time.mktime((y, m, d, 18, 0, 0, 0, 0, -1)))
        elif dd.isdigit():   # eski örnek veriler termini saniye olarak yazmıştı
            dl = int(dd)
        name = (f"{o['first_name'] or ''} {o['last_name'] or ''}".strip() + (f" — {o['title']}" if o["title"] else "")) or "Özel sipariş"
        items.append({"kind": "order", "order_id": o["id"], "name": name, "thumbnail": o["image"], "qty": o["quantity"] or 1,
                      "deadline": dl, "print_type": o["print_type"] or "SLA", "minutes": o["print_minutes"] or 0,
                      "grams": (o["grams"] or 0) * (o["quantity"] or 1), "reason": "Özel sipariş"})
    # 3-4) En az stok ve satış hızına göre stok hedefi (plan dışı ürünler yalnız sipariş gelince plana girer)
    for p in prods.values():
        if p.get("plan_off"):
            continue
        avail = covered.get(p["id"], (p["stock"] or 0) + (p["in_production"] or 0))
        daily = (p.get("sold_30") or 0) / 30
        sugg = math.ceil(daily * days) if (p.get("sold_30") or 0) >= 2 else 0
        target = max(p["min_stock"] or 0, sugg)
        if avail >= target or target <= 0:
            continue
        qty = target - avail
        if avail < (p["min_stock"] or 0):
            items.append({"kind": "min", "product_id": p["id"], "qty": qty, "deadline": None,
                          "reason": f"En az stoğun altında ({avail}/{p['min_stock']})"})
        else:
            left = avail / daily if daily else None
            items.append({"kind": "forecast", "product_id": p["id"], "qty": qty, "deadline": t + int((left or 0) * 86400) if left is not None else None,
                          "days_left": round(left, 1) if left is not None else None,
                          "reason": f"Satış hızına göre ~{max(0, round(left or 0))} gün yeter"})
    # 5) İadeden hasarlı dönüp "yeniden bas" denen ürünler (sonradan basılan sağlam adet ve baskıdakiler düşülür)
    for r in db().execute("SELECT product_id, SUM(qty) q, MIN(decided_at) t0 FROM ty_returns WHERE decision='reprint' AND product_id IS NOT NULL GROUP BY product_id"):
        p = prods.get(r["product_id"])
        if not p:
            continue
        made = db().execute("""SELECT COALESCE(SUM(good_quantity),0) FROM print_jobs WHERE product_id=? AND status IN ('success','partial')
                               AND finished_at>=?""", (r["product_id"], r["t0"] or 0)).fetchone()[0] or 0
        existing = sum(i["qty"] for i in items if i.get("product_id") == r["product_id"] and i["kind"] in ("ty", "min", "forecast"))
        need = (r["q"] or 0) - made - (p["in_production"] or 0) - existing
        if need > 0:
            items.append({"kind": "reprint", "product_id": r["product_id"], "qty": need, "deadline": None,
                          "reason": f"İade geldi, hasarlı: {need} adet yeniden basılacak"})
    # ürün bilgileri, süre, renkler
    for it in items:
        p = prods.get(it.get("product_id"))
        if p:
            it.update(name=p["name"], thumbnail=p["thumbnail"], print_type=p["print_type"],
                      minutes=(p["print_minutes"] or 0) * it["qty"], grams=(p["grams"] or 0) * it["qty"],
                      per_print=p.get("pieces_per_print") or 1, set_size=p.get("set_size") or 1, stock=p["stock"],
                      sold_30=p.get("sold_30") or 0, has_parts=bool(p.get("parts")))
            mats = p.get("materials") or []
            known = sum(m.get("grams") or 0 for m in mats)
            it["colors"] = [{"hex": m["color_hex"], "name": m.get("color_name"), "grams": it["grams"] * ((m["grams"] / known) if known and m.get("grams") else 1 / len(mats))}
                            for m in mats if m.get("color_hex") and m["color_hex"] != "transparent"]
        else:
            it.setdefault("colors", [])
        it["key"] = f"{it['kind']}:{it.get('product_id') or it.get('order_id')}"
    items.sort(key=lambda x: (PLAN_PRIO[x["kind"]], x["deadline"] or 9e12, -x["qty"]))
    # makinelere dağıt: uygun türde, en erken boşalan; ürün daha önce bir makinede çok basıldıysa o tercih edilir
    for it in items:
        cands = [p for p in printers if _fits(p, it.get("print_type") or "FDM")]
        if not cands:
            it["printer"] = None
            continue
        aff = affinity.get(it.get("product_id"), {})
        best = min(cands, key=lambda p: free[p["name"]] - (2700 if aff.get(p["name"]) and aff[p["name"]] == max(aff.values()) else 0))
        it["printer"] = best["name"]
        it["start"] = max(t, free[best["name"]])
        dur = (it.get("minutes") or 60) * 60
        it["end"] = it["start"] + dur
        it["no_minutes"] = not it.get("minutes")
        free[best["name"]] = it["end"]
        it["late"] = bool(it.get("deadline") and it["end"] > it["deadline"] and it["kind"] in ("ty", "order"))
    # filament: plandaki ihtiyaç ↔ makaralardaki
    have = {}
    for r in db().execute("SELECT color_hex, color_name, material, remaining FROM spools WHERE archived=0 AND remaining>0"):
        k = (r["color_hex"] or "").upper()
        h = have.setdefault(k, {"hex": r["color_hex"], "name": r["color_name"], "materials": set(), "have": 0.0, "need": 0.0, "items": 0})
        h["have"] += r["remaining"] or 0
        h["materials"].add(r["material"] or "")
    left = {k: v["have"] for k, v in have.items()}
    for it in items:
        short = []
        for c in it.get("colors", []):
            k = c["hex"].upper()
            h = have.setdefault(k, {"hex": c["hex"], "name": c.get("name"), "materials": set(), "have": 0.0, "need": 0.0, "items": 0})
            h["need"] += c["grams"]
            h["items"] += 1
            left[k] = left.get(k, 0) - c["grams"]
            if left[k] < 0:
                short.append(c.get("name") or c["hex"])
        it["filament_short"] = short
    filament = sorted([{"hex": v["hex"], "name": v["name"], "materials": sorted(x for x in v["materials"] if x), "have": round(v["have"]),
                        "need": round(v["need"]), "short": round(max(0, v["need"] - v["have"])), "items": v["items"]}
                       for v in have.values() if v["need"] > 0], key=lambda x: (-x["short"], -x["need"]))
    low = [dict(r) for r in db().execute("""SELECT id, code, brand, material, color_hex, color_name, remaining, net_weight FROM spools
                                          WHERE archived=0 AND remaining>0 AND remaining<150 ORDER BY remaining""")]
    pl = []
    for p in printers:
        st = live.get(p["name"]) or {}
        pl.append({"name": p["name"], "kind": p.get("kind"), "free_at": max(t, min([j["ends_at"] for j in busy.get(p["name"], []) if not j["due"]] or [t])),
                   "busy": busy.get(p["name"], []), "idle": not any(not j["due"] for j in busy.get(p["name"], [])),
                   "state": st.get("state"), "online": st.get("online")})
    return {"days": days, "generated_at": t, "items": items, "printers": pl, "filament": filament, "low_spools": low}


# --- Bambu'ya doğrudan baskı: tabla dosyaları ve kuyruk (kuyruk.py)

def _kq(fn, *a):
    try:
        return fn(*a)
    except ValueError as e:
        raise ApiError(str(e))


class _FakeReq:
    def __init__(self, body):
        self._b = body

    def json(self):
        return self._b


def _queue_job_failed(jid):
    """Yazıcı hata verdi / iptal edildi: baskı stok değiştirmeden "başarısız" kapanır."""
    j = db().execute("SELECT status FROM print_jobs WHERE id=?", (jid,)).fetchone()
    if j and j["status"] == "printing":
        api_job_complete(_FakeReq({"success": False}), jid)


@route("GET", "/api/products/{pid}/plates")
def api_plates(req, pid):
    return {"plates": kuyruk.plates(int(pid)), "models": kuyruk.MODELS, "max_qty": kuyruk.MAX_QTY}


@route("POST", "/api/products/{pid}/plates", lock=False)
def api_plate_upload(req, pid):
    n = int(req.h.headers.get("Content-Length") or 0)
    if n > 300 * 1024 * 1024:
        raise ApiError("Dosya çok büyük (en fazla 300 MB)")
    with DB_LOCK:
        if not db().execute("SELECT 1 FROM products WHERE id=?", (int(pid),)).fetchone():
            raise ApiError("Ürün bulunamadı", 404)
    qty = int(req.query.get("qty") or 0)
    return _kq(kuyruk.save_plate, int(pid), req.query.get("model") or "", qty, req.body(), unquote(req.query.get("name") or ""))


@route("POST", "/api/products/{pid}/plates/inspect", lock=False)
def api_plate_inspect(req, pid):
    """Tek yükleme alanı: dosyayı kaydetmeden okur; yazıcı modeli ve adet dosyadan önerilir, kullanıcı onaylar."""
    n = int(req.h.headers.get("Content-Length") or 0)
    if n > 300 * 1024 * 1024:
        raise ApiError("Dosya çok büyük (en fazla 300 MB)")
    data = req.body()
    with DB_LOCK:
        return _kq(kuyruk.inspect, int(pid), data)


@route("DELETE", "/api/plates/{plid}")
def api_plate_delete(req, plid):
    return _kq(kuyruk.delete_plate, int(plid))


@route("PUT", "/api/plates/{plid}/pause")
def api_plate_pause(req, plid):
    b = req.json()
    try:
        z, sid = float(b.get("z")), int(b.get("spool_id") or 0)
    except (TypeError, ValueError):
        raise ApiError("Duraklatma geçersiz")
    return _kq(kuyruk.set_pause_pick, int(plid), z, sid or None, bool(b.get("part")))


@route("GET", "/api/pq/printers")
def api_pq_printers(req):
    return {"printers": kuyruk.printers()}


@route("POST", "/api/pq/plan")
def api_pq_plan(req):
    b = req.json()
    return kuyruk.plan(int(b.get("product_id") or 0), b.get("qty"), [str(x) for x in (b.get("printers") or [])][:12])


@route("POST", "/api/pq/start")
def api_pq_start(req):
    b = req.json()
    maps = b.get("maps") if isinstance(b.get("maps"), dict) else None
    opts = b.get("opts") if isinstance(b.get("opts"), dict) else None
    r = _kq(kuyruk.start, int(b.get("product_id") or 0), b.get("qty"), [str(x) for x in (b.get("printers") or [])][:12], b.get("empty") is True, maps, opts,
            int(b.get("repeat") or 1) if str(b.get("repeat") or "1").isdigit() else 1)
    return r


@route("GET", "/api/pq")
def api_pq(req):
    return kuyruk.board()


@route("POST", "/api/pq/{qid}/send")
def api_pq_send(req, qid):
    r = _kq(kuyruk.send, int(qid), req.json().get("empty") is True)
    return r


@route("POST", "/api/pq/{qid}/move")
def api_pq_move(req, qid):
    return _kq(kuyruk.move, int(qid), int(req.json().get("d") or 0))


@route("DELETE", "/api/pq/{qid}")
def api_pq_cancel(req, qid):
    return _kq(kuyruk.cancel, int(qid))


def _pq_ids(req):
    ids = req.json().get("ids")
    if not isinstance(ids, list) or not ids or not all(type(i) is int for i in ids):
        raise ApiError("Tabla seçilmedi")
    return ids[:500]


@route("POST", "/api/pq/clear")
def api_pq_clear(req):
    return _kq(kuyruk.clear, _pq_ids(req))


@route("POST", "/api/pq/restore")
def api_pq_restore(req):
    return _kq(kuyruk.restore, _pq_ids(req))


@route("POST", "/api/pq/{qid}/retry")
def api_pq_retry(req, qid):
    return _kq(kuyruk.retry, int(qid))


# ---- Gün sonu özeti (WhatsApp'a kendime): bekleyen / ürünleri hazır / ürünü eksik sipariş sayısı.
# Hesap Siparişler ekranıyla aynı: raf stoğu Yeni siparişlere en eskiden başlayarak sırayla dağıtılır; Hazırlanıyor'dakiler hazır sayılır.
def eod_counts():
    d = trendyol.orders(None, None, None)
    pk = [p for p in d["packages"] if p.get("tab") in ("new", "picking")]
    prods = {p["id"]: p for p in load_products()}
    left, pleft = {}, {}
    ready = missing = printing = 0
    news = sorted([p for p in pk if p["tab"] == "new"], key=lambda p: (p.get("order_date") or 0, str(p.get("order_number"))))
    for p in news:
        need, res = {}, {}
        for l in p["lines"]:
            if l.get("status") in ("Cancelled", "UnSupplied") or not l.get("product_id"):
                continue
            pid = l["product_id"]
            need[pid] = need.get(pid, 0) + (l.get("quantity") or 0)
            if l.get("state") == "deducted":
                res[pid] = res.get(pid, 0) + min(l.get("quantity") or 0, l["quantity"] if l.get("ded") is None else l["ded"])
        miss = prn = 0
        for pid, n in need.items():
            pr = prods.get(pid)
            if not pr:
                continue
            if pid not in left:
                left[pid], pleft[pid] = max(0, pr.get("stock") or 0), max(0, pr.get("in_production") or 0)
            want = n - res.get(pid, 0)
            got = min(left[pid], max(0, want))
            gp = min(pleft[pid], max(0, want - got))
            left[pid] -= got
            pleft[pid] -= gp
            miss += max(0, want - got - gp)
            prn += gp
        if miss or prn:
            missing += 1
            if not miss:
                printing += 1
        else:
            ready += 1
    picking = sum(1 for p in pk if p["tab"] == "picking")
    return {"total": len(pk), "ready": ready + picking, "missing": missing, "printing": printing, "new": len(news), "picking": picking}


def eod_text(c=None):
    c = c or eod_counts()
    t = time.localtime()
    ay = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"][t.tm_mon - 1]
    return (f"🖨️ Astera · Gün sonu ({t.tm_mday} {ay})\n"
            f"📦 Bekleyen sipariş: *{c['total']}*\n"
            f"✅ Ürünleri hazır: *{c['ready']}*\n"
            f"⚠️ Ürünü eksik: *{c['missing']}*" + (f" ({c['printing']} tanesinin eksiği baskıda)" if c["printing"] else ""))


# ---- WhatsApp'a kendime mesaj (anahtar yalnız sunucuda)
@route("GET", "/api/wa", lock=False)
def api_wa(req):
    return wa.public()


@route("PUT", "/api/wa", lock=False)
def api_wa_save(req):
    return _kq(wa.save, req.json())


@route("POST", "/api/wa/test", lock=False)
def api_wa_test(req):
    return _kq(wa.test)


@route("POST", "/api/wa/eod", lock=False)
def api_wa_eod(req):
    return _kq(wa.send_eod, True)


# ---- baskı alarmı (yalnız panelde çalar)
@route("GET", "/api/alarms")
def api_alarms(req):
    return alarm.listing()


@route("POST", "/api/alarms")
def api_alarm_arm(req):
    return _kq(alarm.arm, req.json().get("printer"))


@route("POST", "/api/alarms/off")
def api_alarm_off(req):
    return _kq(alarm.off, req.json().get("printer"))


@route("POST", "/api/alarms/snooze")
def api_alarm_snooze(req):
    return alarm.snooze(req.json().get("printer"))


@route("GET", "/api/pq/last")
def api_pq_last(req):
    pid = req.query.get("product") or ""
    return kuyruk.last_product(int(pid) if pid.isdigit() else 0)


@route("GET", "/api/pq/again")
def api_pq_again(req):
    qid = req.query.get("id")
    return _kq(kuyruk.last_settings, req.query.get("printer") or "", int(qid) if str(qid or "").isdigit() else None)


@route("POST", "/api/pq/{qid}/dup")
def api_pq_dup(req, qid):
    return _kq(kuyruk.dup, int(qid), req.json().get("n") or 1)


@route("GET", "/api/plan")
def api_plan(req):
    return build_plan()


# --- custom orders

ORDER_FIELDS = ["first_name", "last_name", "phone", "title", "details", "quantity", "price", "paid",
                "order_date", "due_date", "print_minutes", "printer", "status", "image", "file_name", "resin", "grams", "print_type",
                "items", "item_opts", "tags", "delivery_method", "cargo_company", "tracking_no"]


# --- özel sipariş kalemleri: [{id, name, qty, grams, price, color_hex, color_name, printed, parts:[{id, name, qty, grams, color_hex, color_name, printed}]}]
# "yaprak" = basılan en küçük birim: parçası olan kalemde her parça (kalem adedi × parça adedi), olmayanda kalemin kendisi

def _inum(v, lo=0.0, hi=1e7, as_int=False):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    x = max(lo, min(hi, x))
    return int(x) if as_int else round(x, 2)


def _clean_color(v):
    v = (v or "").strip()
    return v if re.fullmatch(r"#[0-9a-fA-F]{6}", v) else None


def clean_items(items, old=None, delta=None, takes=None):
    """İstemciden gelen kalem listesini doğrular. Basılan sayılar sunucudakinden alınır; yalnız kullanıcı bir kalemin
    basılan adedini elle düzelttiyse (printed_edit) o kullanılır ve fark `delta` listesine eklenir."""
    if not isinstance(items, list):
        return []
    prev, prev_st, prev_fire = {}, {}, {}
    for k in old or []:
        prev[k.get("id")] = k.get("printed") or 0
        prev_st[k.get("id")] = k.get("stocked") or 0
        prev_fire[k.get("id")] = k.get("fire") or 0
        for p in k.get("parts") or []:
            prev[p.get("id")] = p.get("printed") or 0
            prev_fire[p.get("id")] = p.get("fire") or 0
    out = []
    for k in items[:500]:
        if not isinstance(k, dict):
            continue
        kid = re.sub(r"[^\w-]", "", str(k.get("id") or ""))[:16] or uuid.uuid4().hex[:8]
        parts = []
        for p in (k.get("parts") or [])[:200]:
            if not isinstance(p, dict):
                continue
            pid = re.sub(r"[^\w-]", "", str(p.get("id") or ""))[:16] or uuid.uuid4().hex[:8]
            pq = _inum(p.get("qty"), 1, 999, True) or 1
            parts.append({"id": pid, "name": (p.get("name") or "").strip()[:60] or "Parça", "qty": pq,
                          "grams": _inum(p.get("grams"), 0, 99999), "color_hex": _clean_color(p.get("color_hex")),
                          "color_name": (p.get("color_name") or "").strip()[:40] or None,
                          "printed": _edited(p, pid, (_inum(k.get("qty"), 1, 9999, True) or 1) * pq, prev, delta),
                          "ptype": p.get("ptype") if p.get("ptype") in ("FDM", "SLA") else None,
                          "step": _inum(p.get("step"), 0, 20, True) or 0, "fire": prev_fire.get(pid, 0)})
        need = _inum(k.get("qty"), 1, 9999, True) or 1
        prod = _inum(k.get("product_id"), 1, 10**9, True)
        printed = prev.get(kid, 0) if parts else _edited(k, kid, need, prev, delta)
        stocked = min(prev_st.get(kid, 0), printed)
        # "Stoktan karşıla": ürüne bağlı kalemin eksiği raftaki üründen tamamlanır (stok kaydedince düşer)
        take = _inum(k.get("stock_take"), 0, 9999, True) or 0
        if take and prod and not parts and takes is not None:
            r = db().execute("SELECT stock FROM products WHERE id=?", (prod,)).fetchone()
            used = sum(n for p_, n, _ in takes if p_ == prod)
            take = max(0, min(take, need - printed, ((r["stock"] or 0) if r else 0) - used))
            if take:
                printed += take
                stocked += take
                takes.append((prod, take, (k.get("name") or "").strip()[:80]))
        out.append({"id": kid, "name": (k.get("name") or "").strip()[:80] or "Kalem", "qty": need,
                    "grams": _inum(k.get("grams"), 0, 99999), "price": _inum(k.get("price"), 0, 1e7),
                    "color_hex": _clean_color(k.get("color_hex")), "color_name": (k.get("color_name") or "").strip()[:40] or None,
                    # kalemin ayrıntıları (listede görünmez, kalem açılınca): alt renk, malzeme (filament / reçine türü), not
                    "color2_hex": _clean_color(k.get("color2_hex")), "color2_name": (k.get("color2_name") or "").strip()[:40] or None,
                    "material": (k.get("material") or "").strip()[:40] or None, "note": (k.get("note") or "").strip()[:300] or None,
                    "printed": printed, "stocked": stocked or 0,
                    "parts": parts, "product_id": prod,   # ürün listesinden seçildiyse
                    "ptype": k.get("ptype") if k.get("ptype") in ("FDM", "SLA") else None,
                    # step: baskı sonrası aşama (0 = başlamadı); fire: sorunlu çıkan baskı adedi (sunucu tutar)
                    "step": _inum(k.get("step"), 0, 20, True) or 0, "fire": prev_fire.get(kid, 0)})
    return out


def _edited(t, tid, need, prev, delta):
    old = prev.get(tid, 0)
    if t.get("printed_edit") is None:
        return old
    v = _inum(t.get("printed_edit"), 0, need, True) or 0
    if delta is not None:
        delta.append(v - min(old, need))
    return v


def item_leaves(items):
    """[(yaprak_id, gereken adet, birim gram, kalem, parça)]"""
    out = []
    for k in items or []:
        if k.get("parts"):
            for p in k["parts"]:
                out.append((p["id"], k["qty"] * p["qty"], p.get("grams"), k, p))
        else:
            out.append((k["id"], k["qty"], k.get("grams"), k, None))
    return out


def _load_items(o):
    try:
        return json.loads(o["items"] or "[]") if o["items"] else []
    except (ValueError, TypeError):
        return []


def _leaf_printed(oid):
    o = db().execute("SELECT items FROM custom_orders WHERE id=?", (oid,)).fetchone()
    return {lid: ((p or k).get("printed") or 0) for lid, _, _, k, p in item_leaves(_load_items(o) if o else [])}


def _order_fire(oid, alloc, before):
    """Fire: baskıya ayrılan adetten sağlam çıkmayan kısmı kaleme "fire" olarak yazılır. Basılan sayı artmadığı için
    kalem kendiliğinden yeniden basılacaklar arasına döner."""
    try:
        want = {str(a.get("leaf")): int(a.get("qty") or 0) for a in alloc or [] if a.get("leaf")}
    except (TypeError, ValueError):
        return
    if not want:
        return
    o = db().execute("SELECT items FROM custom_orders WHERE id=?", (oid,)).fetchone()
    items = _load_items(o) if o else []
    hit = False
    for lid, need, _, k, p in item_leaves(items):
        if lid not in want:
            continue
        t = p if p is not None else k
        room = max(0, need - before.get(lid, 0))
        lost = max(0, min(want[lid], room) - ((t.get("printed") or 0) - before.get(lid, 0)))
        if lost:
            t["fire"] = (t.get("fire") or 0) + lost
            hit = True
    if hit:
        db().execute("UPDATE custom_orders SET items=? WHERE id=?", (json.dumps(items, ensure_ascii=False), oid))


def order_items_add_printed(oid, good, alloc):
    """Biten baskının sağlam adedini kalemlere işler. alloc: [{leaf, qty}] (baskı açılırken seçilenler);
    yoksa ya da eksik çıktıysa sırayla en çok eksiği olandan başlayarak dağıtılır."""
    o = db().execute("SELECT items FROM custom_orders WHERE id=?", (oid,)).fetchone()
    items = _load_items(o) if o else []
    if not items or good <= 0:
        return
    leaves = {lid: (need, k, p) for lid, need, _, k, p in item_leaves(items)}

    def bump(lid, n):
        need, k, p = leaves[lid]
        tgt = p if p is not None else k
        room = max(0, need - (tgt.get("printed") or 0))
        n = min(n, room)
        tgt["printed"] = (tgt.get("printed") or 0) + n
        return n
    left = good
    want = [(a.get("leaf"), int(a.get("qty") or 0)) for a in (alloc or []) if a.get("leaf") in leaves]
    total = sum(q for _, q in want)
    if want and total:
        for lid, q in want:
            share = q if good >= total else (q * good) // total
            left -= bump(lid, share)
    for lid in leaves:          # artanlar (adedi tahminden fazla çıktıysa ya da seçim yoksa) sırayla
        if left <= 0:
            break
        left -= bump(lid, left)
    db().execute("UPDATE custom_orders SET items=? WHERE id=?", (json.dumps(items, ensure_ascii=False), oid))


def decorate_order(d):
    """Kalemlere baskıda olan adetleri ekler (istemci ilerleme çubuğu için)."""
    items = _load_items(d)
    d["items"] = items
    try:
        d["item_opts"] = json.loads(d.get("item_opts") or "{}")
    except (ValueError, TypeError):
        d["item_opts"] = {}
    if items:
        inp = {}
        for j in db().execute("SELECT order_items, quantity FROM print_jobs WHERE order_id=? AND status='printing'", (d["id"],)):
            try:
                al = json.loads(j["order_items"] or "[]")
            except ValueError:
                al = []
            for a in al:
                inp[a.get("leaf")] = inp.get(a.get("leaf"), 0) + int(a.get("qty") or 0)
        for k in items:
            k["in_print"] = inp.get(k["id"], 0)
            for p in k.get("parts") or []:
                p["in_print"] = inp.get(p["id"], 0)
    return d
ORDER_STATUSES = ("new", "printing", "ready", "delivered", "cancelled")
ORDER_SELECT = """SELECT o.*, j.id AS active_job_id, j.started_at AS job_started_at, j.ends_at AS job_ends_at,
                         j.printer AS job_printer,
                         (SELECT COALESCE(SUM(good_quantity),0) FROM print_jobs WHERE order_id=o.id AND status IN ('success','partial'))
                           + COALESCE(o.printed_adj,0) AS printed,
                         (SELECT COALESCE(SUM(quantity),0) FROM print_jobs WHERE order_id=o.id AND status='printing') AS in_print,
                         (SELECT COUNT(*) FROM print_jobs WHERE order_id=o.id AND status='printing') AS active_jobs
                  FROM custom_orders o
                  LEFT JOIN print_jobs j ON j.id=(SELECT id FROM print_jobs WHERE order_id=o.id AND status='printing'
                                                  ORDER BY ends_at LIMIT 1)"""


def order_after_job(oid, manual=False):
    """Özel siparişin durumu baskılarına göre: baskıda olan varsa Baskıda; basılan toplam sipariş adedine
    ulaştıysa Hazır; yoksa (kısmen basıldı ya da başarısız) Yeni. Elle Hazır/Teslim yapılmışsa dokunmaz.
    manual: basılan adet elle düzeltildi; düşürüldüyse Hazır'dan Yeni'ye de döner."""
    o = db().execute("SELECT quantity, status, COALESCE(printed_adj,0) adj FROM custom_orders WHERE id=?", (oid,)).fetchone()
    if not o:
        return
    r = db().execute("""SELECT COALESCE(SUM(CASE WHEN status IN ('success','partial') THEN good_quantity END),0) done,
                               COALESCE(SUM(status='printing'),0) busy FROM print_jobs WHERE order_id=?""", (oid,)).fetchone()
    st = "printing" if r["busy"] else ("ready" if r["done"] + o["adj"] >= max(1, o["quantity"] or 1) else "new")
    ok = ("new", "printing", "ready") if manual else ("new", "printing")
    if st == o["status"] or o["status"] not in ok:
        return
    db().execute("UPDATE custom_orders SET status=?, updated_at=? WHERE id=?", (st, now(), oid))
    asama.sync(oid)


def clean_order(b):
    out = {f: b[f] for f in ORDER_FIELDS if f in b}
    if "first_name" in out and not (out["first_name"] or "").strip():
        raise ApiError("Müşteri adı boş olamaz")
    if "status" in out and out["status"] not in ORDER_STATUSES:
        raise ApiError("Geçersiz durum")
    for f in ("price", "paid"):
        if f in out:
            out[f] = float(out[f]) if out[f] not in (None, "") else None
    if "quantity" in out:
        out["quantity"] = max(1, int(out["quantity"] or 1))
    if "grams" in out:
        out["grams"] = max(0.0, float(out["grams"])) if out["grams"] not in (None, "") else None
    if "print_type" in out and out["print_type"] not in ("FDM", "SLA"):
        out["print_type"] = "SLA"
    if "print_minutes" in out:
        out["print_minutes"] = int(out["print_minutes"]) if out["print_minutes"] not in (None, "") else None
    for f in ("order_date", "due_date"):
        if f in out:
            v = (out[f] or "").strip()
            if v and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                raise ApiError("Tarih biçimi geçersiz")
            out[f] = v or None
    if out.get("order_date") and out.get("due_date") and out["due_date"] < out["order_date"]:
        raise ApiError("Termin, siparişin geldiği günden önce olamaz")
    if "tags" in out:
        out["tags"] = asama.clean_tags(out["tags"])
    if "delivery_method" in out:
        out["delivery_method"] = out["delivery_method"] if out["delivery_method"] in asama.DELIVERY else None
    for f in ("cargo_company", "tracking_no"):
        if f in out:
            out[f] = (str(out[f] or "").strip()[:60]) or None
    if "item_opts" in out:
        o = out["item_opts"] if isinstance(out["item_opts"], dict) else {}
        out["item_opts"] = json.dumps({k: bool(o.get(k)) for k in ("parts", "priced", "color", "steps", "mtotal")})
    return out


def apply_items(data, old_items=None, total_grams=None):
    """Kalemler varsa siparişin adet, gram (adet başı ortalama) ve (ayrı fiyat açıksa) fiyatını kalemlerden hesaplar."""
    if "items" not in data:
        return data
    delta, takes = [], []
    items = clean_items(data["items"], old_items, delta, takes)
    if takes:
        data["_takes"] = takes
    data["items"] = json.dumps(items, ensure_ascii=False) if items else None
    if any(delta):
        data["_pdelta"] = sum(delta)
    if items:
        lv = item_leaves(items)
        units = sum(n for _, n, _, _, _ in lv)
        data["quantity"] = max(1, units)
        opts = json.loads(data.get("item_opts") or "{}") if isinstance(data.get("item_opts"), str) else {}
        if opts.get("priced"):
            g = sum((gr or 0) * n for _, n, gr, _, _ in lv)
            data["grams"] = round(g / units, 3) if g else None
            # toplam elle yazıldıysa (mtotal) ya da kalemlere hiç fiyat girilmediyse yazılan toplam korunur
            s = round(sum((k.get("price") or 0) * k["qty"] for k in items), 2)
            if s and not (opts.get("mtotal") and data.get("price") is not None):
                data["price"] = s
        elif total_grams not in (None, ""):
            data["grams"] = round(max(0.0, float(total_grams)) / units, 3)
    return data


def order_row(oid):
    r = db().execute(ORDER_SELECT + " WHERE o.id=?", (oid,)).fetchone()
    if not r:
        raise ApiError("Sipariş bulunamadı", 404)
    return asama.decorate(decorate_order(dict(r)), asama.histories([oid]))


# ---------------------------------------------------------------- özel sipariş: şablonlar ve baskı sonrası aşamalar
CO_STEPS = ["Baskı", "Zımpara", "Astar", "Boya", "Vernik"]


def _co_json(key, default):
    try:
        v = json.loads(get_setting(key) or "null")
        return v if isinstance(v, type(default)) else default
    except (ValueError, TypeError):
        return default


@route("GET", "/api/co/meta")
def api_co_meta(req):
    return {"steps": _co_json("co_steps", CO_STEPS), "templates": _co_json("co_templates", [])}


@route("PUT", "/api/co/steps")
def api_co_steps(req):
    steps = [str(x).strip()[:24] for x in (req.json().get("steps") or []) if str(x).strip()][:10]
    if not steps:
        raise ApiError("En az bir aşama gerekli")
    set_setting("co_steps", json.dumps(steps, ensure_ascii=False))
    return {"steps": steps}


@route("POST", "/api/co/templates")
def api_co_template_save(req):
    """Siparişi şablon olarak kaydeder (aynı ad varsa üzerine yazar). Basılan / baskı bilgileri kaydedilmez."""
    b = req.json()
    name = str(b.get("name") or "").strip()[:60]
    if not name:
        raise ApiError("Şablon adı gerekli")
    items = clean_items(b.get("items") or [])
    for k in items:
        for f in ("printed", "stocked", "fire", "step"):
            k.pop(f, None)
        for p in k.get("parts") or []:
            for f in ("printed", "fire", "step"):
                p.pop(f, None)
    if not items:
        raise ApiError("Şablonda en az bir kalem olmalı")
    tl = [t for t in _co_json("co_templates", []) if t.get("name", "").lower() != name.lower()]
    t = {"id": uuid.uuid4().hex[:8], "name": name, "items": items, "print_type": b.get("print_type") if b.get("print_type") in ("FDM", "SLA") else None,
         "item_opts": b.get("item_opts") if isinstance(b.get("item_opts"), dict) else {}, "price": _inum(b.get("price"), 0, 1e7), "at": now()}
    tl.insert(0, t)
    set_setting("co_templates", json.dumps(tl[:40], ensure_ascii=False))
    return {"templates": tl[:40]}


@route("DELETE", "/api/co/templates/{tid}")
def api_co_template_del(req, tid):
    tl = [t for t in _co_json("co_templates", []) if t.get("id") != tid]
    set_setting("co_templates", json.dumps(tl, ensure_ascii=False))
    return {"templates": tl}


@route("GET", "/api/orders")
def api_orders(req):
    asama.normalize_all()
    asama.apply_rules()
    hist = asama.histories()
    return [asama.decorate(decorate_order(dict(r)), hist) for r in db().execute(
        ORDER_SELECT + " ORDER BY CASE WHEN o.due_date IS NULL OR o.due_date='' THEN 1 ELSE 0 END, o.due_date, o.id DESC")]


@route("GET", "/api/machines")
def api_machines(req):
    """Makineler: baskı saatleri, bakım ve elektrik (ölçer priz ayarlıysa)."""
    out = makine.summary()
    e = ha.summary()
    for m in out:
        m["kwh_month"] = round(e["month"].get(m["name"], 0) or 0, 3)
        m["kwh_days"] = [x for x in e["days"] if x["printer"] == m["name"]]
        m["watt"] = (e["learned"].get(m["name"]) or {}).get("watt")
        m["tariff"], m["elec_on"] = e["tariff"], e["configured"]
    return out


@route("GET", "/api/reviews")
def api_reviews(req):
    return yorum.state()


@route("POST", "/api/reviews/fetch", lock=False)
def api_reviews_fetch(req):
    r = yorum.run(force=True)
    with DB_LOCK:
        st = yorum.state()
    st["run"] = r
    return st


@route("POST", "/api/reviews/seen")
def api_reviews_seen(req):
    yorum.mark_seen()
    return {"ok": True}


@route("GET", "/api/geliver/shipments", lock=False)
def api_geliver_list(req):
    try:
        return kargo.recent(50)
    except RuntimeError as e:
        raise ApiError(str(e), 502)


@route("POST", "/api/geliver/sync", lock=False)
def api_geliver_sync(req):
    r = kargo.run(force=True)
    if r.get("error") and not r.get("matched"):
        raise ApiError(r["error"], 502)
    return r


@route("POST", "/api/orders/{oid}/ship-link")
def api_order_ship_link(req, oid):
    ship = req.json().get("ship") or {}
    if not ship.get("id"):
        raise ApiError("Gönderi seçin")
    kargo.link(int(oid), ship)
    return {"ok": True}


@route("GET", "/api/orders/{oid}/ship-log")
def api_order_ship_log(req, oid):
    return kargo.log(int(oid))


@route("GET", "/api/days")
def api_days(req):
    return gunler.upcoming()


@route("PUT", "/api/days/{did}/products")
def api_day_products(req, did):
    if not re.fullmatch(r"[\w-]{1,20}", did or ""):
        raise ApiError("Gün geçersiz")
    gunler.set_products(did, req.json().get("ids") or [])
    return gunler.upcoming()


@route("GET", "/api/morning")
def api_morning(req):
    return morning_summary()


def morning_summary():
    """Sabah özeti (Günaydın kartı ve Home Assistant): bugün çıkacaklar, gece biten baskılar, azalanlar, ödemeler, işler, özel gün."""
    t = now()
    lt = time.localtime(t)
    d0 = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))
    out = {"date": time.strftime("%Y-%m-%d", lt)}
    pk = {}
    for r in db().execute("""SELECT COALESCE(package_id, order_number) k, MIN(deadline) dl FROM ty_lines
                             WHERE ty_status IN ('Created','Awaiting','Picking','Invoiced') GROUP BY k"""):
        pk[r["k"]] = r["dl"]
    today = [k for k, dl in pk.items() if dl and dl < (d0 + 86400) * 1000]
    urgent = [k for k, dl in pk.items() if dl and dl < (t + 4 * 3600) * 1000]
    out["orders_today"], out["orders_urgent"], out["orders_open"] = len(today), len(urgent), len(pk)
    out["jobs_done"] = [dict(r) for r in db().execute(f"{JOB_SELECT} WHERE j.status='printing' AND j.ends_at<=?", (t,))]
    out["jobs_done"] = [{"id": j["id"], "name": j["product_name"], "qty": j["quantity"], "printer": j["printer"]} for j in out["jobs_done"]]
    out["low"] = [{"title": r["title"], "key": r["key"]} for r in db().execute(
        """SELECT key, title FROM notifications WHERE resolved_at IS NULL AND (key LIKE 'low:%' OR key LIKE 'spool:%' OR key LIKE 'pack:%')
           ORDER BY id DESC LIMIT 8""")]
    unpaid = db().execute("""SELECT COUNT(*) n, COALESCE(SUM(price-COALESCE(paid,0)),0) s FROM custom_orders
                             WHERE status<>'cancelled' AND price>0 AND price-COALESCE(paid,0)>0.004""").fetchone()
    out["unpaid"] = {"n": unpaid["n"], "sum": round(unpaid["s"] or 0, 2)}
    try:
        out["todos"] = [dict(r) for r in db().execute("""SELECT id, text, due FROM todos WHERE done_at IS NULL AND due IS NOT NULL AND due<>'' AND due<=?
                                                         ORDER BY due LIMIT 8""", (out["date"],))]
    except sqlite3.Error:
        out["todos"] = []
    try:
        out["reviews"] = [dict(r) for r in db().execute("SELECT rate, product_title FROM ty_reviews WHERE ours=1 AND created>=? ORDER BY created DESC",
                                                        (t - 86400,))]
    except sqlite3.Error:
        out["reviews"] = []
    try:
        nd = gunler.next_one()
        out["day"] = {"name": nd["name"], "icon": nd["icon"], "days_left": nd["days_left"]} if nd else None
    except Exception:  # noqa
        out["day"] = None
    parts = []
    if out["orders_today"]:
        parts.append(f"{out['orders_today']} sipariş bugün çıkacak" + (f" ({out['orders_urgent']} acil)" if out["orders_urgent"] else ""))
    if out["jobs_done"]:
        parts.append(f"{len(out['jobs_done'])} baskı bitti")
    if out["low"]:
        parts.append(f"{len(out['low'])} şey azaldı")
    if out["unpaid"]["n"]:
        parts.append(f"{out['unpaid']['n']} ödeme bekliyor")
    if out["todos"]:
        parts.append(f"{len(out['todos'])} iş bugün")
    out["title"] = "Günaydın"
    out["body"] = " · ".join(parts) or "Bugün acil bir şey yok"
    return out


def co_labels(oid, leaves=None, per_unit=False):
    """Özel siparişin kalem etiketleri (seçili yapraklar ya da hepsi)."""
    o = order_row(oid)
    lv = item_leaves(o.get("items") or [])
    total = len(lv)
    want = set(leaves or []) or None
    due = ""
    if o.get("due_date"):
        try:
            due = time.strftime("%d.%m", time.strptime(o["due_date"][:10], "%Y-%m-%d"))
        except ValueError:
            due = ""
    out = []
    for n, (lid, need, _, k, p) in enumerate(lv, 1):
        if want and lid not in want:
            continue
        t = p or k
        name = f"{k.get('name')} · {p.get('name')}" if p else k.get("name")
        out.append({"leaf": lid, "customer": f"{o.get('first_name') or ''} {o.get('last_name') or ''}".strip(), "name": name or "Kalem",
                    "code": f"O-{oid:04d}", "color": t.get("color_name") or k.get("color_name") or "", "color_hex": t.get("color_hex") or k.get("color_hex") or "",
                    "kind": (t.get("ptype") or k.get("ptype") or o.get("print_type") or ""), "idx": n, "total": total, "due": due,
                    "copies": need if per_unit else 1})
    return out


@route("POST", "/api/label/co", lock=False)
def api_label_co(req):
    """Özel sipariş kalem etiketleri: termal yazıcı ayarlıysa ZPL olarak gönderir; değilse etiket listesini döner
    (tarayıcı yazdırır)."""
    b = req.json()
    with DB_LOCK:
        labels = co_labels(int(b.get("order_id") or 0), b.get("leaves") or None, bool(b.get("per_unit")))
    if not labels:
        raise ApiError("Etiket için kalem yok")
    if b.get("send") and etiket.conf()["mode"] in ("share", "net"):
        dpi = 300 if int(b.get("dpi") or 203) == 300 else 203
        err = etiket.send(etiket.co_zpl(labels, dpi=dpi))
        if err:
            raise ApiError(err, 502)
        return {"printed": sum(x["copies"] for x in labels), "labels": labels}
    return {"printed": 0, "labels": labels}


@route("POST", "/api/label/shelf", lock=False)
def api_label_shelf(req):
    b = req.json()
    items = [x for x in (b.get("items") or []) if isinstance(x, dict) and x.get("url")][:200]
    if not items:
        raise ApiError("Etiket için ürün seçin")
    dpi = 300 if int(b.get("dpi") or 203) == 300 else 203
    err = etiket.send(etiket.shelf_zpl(items, dpi=dpi))
    if err:
        raise ApiError(err, 502)
    return {"printed": len(items), "labels": (len(items) + 4) // 5}


@route("GET", "/api/hb")
def api_hb(req):
    return hepsiburada.public()


@route("PUT", "/api/hb")
def api_hb_save(req):
    try:
        return hepsiburada.save(req.json())
    except hepsiburada.HBError as e:
        raise ApiError(str(e))


@route("POST", "/api/hb/test", lock=False)
def api_hb_test(req):
    try:
        return hepsiburada.test()
    except hepsiburada.HBError as e:
        raise ApiError(str(e), 502)


@route("POST", "/api/hb/sync", lock=False)
def api_hb_sync(req):
    try:
        r = hepsiburada.sync(manual=True)
    except hepsiburada.HBError as e:
        raise ApiError(str(e), 502)
    return r


@route("GET", "/api/energy")
def api_energy(req):
    return ha.summary()


@route("GET", "/api/ha")
def api_ha(req):
    return ha.public_conf()


@route("PUT", "/api/ha")
def api_ha_save(req):
    try:
        return ha.save_conf(req.json())
    except ValueError as e:
        raise ApiError(str(e))


@route("POST", "/api/ha/test", lock=False)
def api_ha_test(req):
    st = ha.check()
    if not st["ok"]:
        raise ApiError(st["error"] or "Home Assistant'a ulaşılamadı", 502)
    try:
        ha.fire_now("test", {"title": "Astera test olayı", "body": "Bağlantı çalışıyor"})
        ha.publish_sensors()
    except RuntimeError as e:
        raise ApiError(str(e), 502)
    return st


@route("GET", "/api/ha/entities", lock=False)
def api_ha_entities(req):
    try:
        return ha.entities()
    except RuntimeError as e:
        raise ApiError(str(e), 502)


@route("POST", "/api/machines/maint")
def api_maint_add(req):
    try:
        makine.add(req.json())
    except ValueError as e:
        raise ApiError(str(e))
    return api_machines(None)


@route("PUT", "/api/machines/maint/{mid}")
def api_maint_upd(req, mid):
    try:
        makine.update(int(mid), req.json())
    except ValueError as e:
        raise ApiError(str(e))
    return api_machines(None)


@route("DELETE", "/api/machines/maint/{mid}")
def api_maint_del(req, mid):
    makine.delete(int(mid))
    return api_machines(None)


@route("PUT", "/api/machines/cfg/{name}")
def api_machine_cfg(req, name):
    makine.set_cfg(unquote(name), req.json())
    return api_machines(None)


@route("GET", "/api/pack")
def api_pack(req):
    paket.apply()
    return paket.state()


def _pk(fn, *a):
    try:
        return fn(*a)
    except ValueError as e:
        raise ApiError(str(e))


@route("PUT", "/api/products/{pid}/acc")
def api_product_acc(req, pid):
    paket.set_acc(int(pid), req.json().get("items") or [])
    return {"acc": paket.acc_map().get(int(pid), []), "cost": paket.acc_unit_cost(int(pid))}


@route("GET", "/api/products/{pid}/acc-need")
def api_product_acc_need(req, pid):
    return paket.acc_need(int(pid), max(0, float(req.query.get("n") or 1)))


@route("POST", "/api/pack/items")
def api_pack_item_add(req):
    _pk(paket.save_item, req.json())
    return paket.state()


@route("PUT", "/api/pack/items/{iid}")
def api_pack_item_upd(req, iid):
    _pk(paket.save_item, req.json(), int(iid))
    return paket.state()


@route("DELETE", "/api/pack/items/{iid}")
def api_pack_item_del(req, iid):
    paket.archive(int(iid))
    return paket.state()


@route("PUT", "/api/pack/items/{iid}/pin")
def api_pack_pin(req, iid):
    paket.set_pin(int(iid), bool(req.json().get("pin")))
    return paket.state()


@route("POST", "/api/pack/items/{iid}/restore")
def api_pack_item_restore(req, iid):
    paket.restore(int(iid))
    return paket.state()


@route("POST", "/api/pack/items/{iid}/adjust")
def api_pack_adjust(req, iid):
    b = req.json()
    _pk(paket.adjust, int(iid), b.get("delta") or 0, b.get("reason") or "manual", b.get("ref"))
    return paket.state()


@route("POST", "/api/pack/count")
def api_pack_count(req):
    n = paket.count(req.json().get("values"))
    return dict(paket.state(), changed=n)


@route("POST", "/api/pack/rules")
def api_pack_rule(req):
    _pk(paket.save_rule, req.json())
    return paket.state()


@route("DELETE", "/api/pack/rules/{rid}")
def api_pack_rule_del(req, rid):
    paket.delete_rule(int(rid))
    return paket.state()


@route("GET", "/api/customers")
def api_customers(req):
    return kisiler.listing()


@route("GET", "/api/customers/find")
def api_customer_find(req):
    return kisiler.find(ty=req.query.get("ty"), co=req.query.get("co")) or {}


@route("GET", "/api/customers/{key}")
def api_customer(req, key):
    try:
        return kisiler.detail(unquote(key))
    except LookupError as e:
        raise ApiError(str(e), 404)


@route("PUT", "/api/customers/{key}")
def api_customer_meta(req, key):
    b = req.json()
    return kisiler.save_meta(unquote(key), b.get("note"), b.get("tags"))


@route("POST", "/api/customers/merge")
def api_customer_merge(req):
    b = req.json()
    return {"key": kisiler.merge(b.get("a"), b.get("b"))}


@route("POST", "/api/customers/nolink")
def api_customer_nolink(req):
    b = req.json()
    kisiler.nolink(b.get("a"), b.get("b"))
    return {"ok": True}


@route("POST", "/api/customers/unmerge")
def api_customer_unmerge(req):
    kisiler.unmerge(req.json().get("key"))
    return {"ok": True}


@route("GET", "/api/todos")
def api_todos(req):
    return isler.items()


@route("POST", "/api/todos")
def api_todo_add(req):
    try:
        return isler.create(req.json())
    except ValueError as e:
        raise ApiError(str(e))


@route("PUT", "/api/todos/{tid}")
def api_todo_upd(req, tid):
    try:
        return isler.update(int(tid), req.json())
    except ValueError as e:
        raise ApiError(str(e))
    except LookupError as e:
        raise ApiError(str(e), 404)


@route("GET", "/api/todo-meta")
def api_todo_meta(req):
    return {"cats": isler.cats(), "frame": get_setting("td_frame", "tape") or "tape"}


@route("PUT", "/api/todo-meta")
def api_todo_meta_put(req):
    f = str(req.json().get("frame") or "tape")
    if f not in isler.FRAMES:
        raise ApiError("Geçersiz çerçeve")
    set_setting("td_frame", f)
    db().commit()
    return {"frame": f}


@route("POST", "/api/todo-cats")
def api_todo_cat_save(req):
    try:
        r = isler.save_cat(req.json())
    except (ValueError, LookupError) as e:
        raise ApiError(str(e))
    db().commit()
    return r


@route("DELETE", "/api/todo-cats/{key}")
def api_todo_cat_del(req, key):
    try:
        r = isler.delete_cat(key)
    except ValueError as e:
        raise ApiError(str(e))
    db().commit()
    return r


@route("DELETE", "/api/todos/{tid}")
def api_todo_del(req, tid):
    return isler.delete(int(tid))


@route("GET", "/api/order-flow")
def api_order_flow(req):
    counts = {r["stage"]: r["n"] for r in db().execute("SELECT stage, COUNT(*) n FROM custom_orders GROUP BY stage")}
    return {"flow": asama.flow(), "stats": asama.stats(), "counts": counts}


@route("PUT", "/api/order-flow")
def api_order_flow_save(req):
    try:
        asama.save_flow(req.json())
    except ValueError as e:
        raise ApiError(str(e))
    asama.normalize_all()
    asama.apply_rules()
    return api_order_flow(req)


@route("POST", "/api/order-flow/tags")
def api_order_tag_add(req):
    b = req.json()
    try:
        return asama.add_tag(b.get("name"), b.get("color"))
    except ValueError as e:
        raise ApiError(str(e))


@route("POST", "/api/orders")
def api_order_create(req):
    b = req.json()
    if not (b.get("first_name") or "").strip():
        raise ApiError("Müşteri adı boş olamaz")
    data = apply_items(clean_order(b), None, b.get("total_grams"))
    if data.get("_pdelta"):
        data["printed_adj"] = data["_pdelta"]
    data.pop("_pdelta", None)
    takes = data.pop("_takes", None)
    data["status"] = "new" if data.get("status") in (None, "printing") else data["status"]
    m = asama.stage_map()
    stage = b.get("stage") if b.get("stage") in m else asama.target_for(asama.flow(), data["status"], None)
    data["status"] = m[stage]["kind"]
    data.setdefault("order_date", time.strftime("%Y-%m-%d"))
    t = now()
    data["stage"], data["stage_at"] = stage, t
    data["no"] = next_po()
    cols = list(data.keys()) + ["created_at", "updated_at"]
    cur = db().execute(f"INSERT INTO custom_orders({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
                       list(data.values()) + [t, t])
    asama._log(cur.lastrowid, stage, m[stage]["name"], "Sipariş eklendi", False, t)
    _order_takes(cur.lastrowid, takes)
    asama.apply_rules()
    return order_row(cur.lastrowid)


def _order_takes(oid, takes):
    """Stoktan karşılanan kalemler: ürün stoğundan düşülür (stok hareketlerinde "özel sipariş #N")."""
    for pid, n, name in takes or []:
        change_stock(pid, -n, "order", ref=f"özel sipariş #{oid}", note=f"Stoktan karşılandı: {name}" if name else "Stoktan karşılandı")


# ---------------------------------------------------------------- Astera Print Manager bağlantısı
# Print Manager (bilgisayardaki 3MF yöneticisi) ev ağından bu uçlara bağlanır; dışarıdan (Cloudflare) gelirse
# panelin diğer istekleri gibi X-Astera-Token ister. Özel siparişler iki yönlü eşleşir: Print Manager'daki bir müşteri
# klasörü siparişe dönüşür (kalemler dosya adlarından), Panel'de açılan sipariş için Print Manager klasör açar.
PM_API = 1
_PM_EXT = re.compile(r"(\.gcode)?\.(3mf|stl|obj|step|stp|ctb|chitubox|lys|lyt|goo|pwmx|pwma|pm3|pwms|cxdlp|jxs|gcode|amf|ply)$", re.I)


def _pm_name(n):
    n = re.sub(r"^.*[\\/]", "", str(n or "")).strip()
    n = _PM_EXT.sub("", n)
    return re.sub(r"(?:_\d{1,3}|\s*\(\d{1,3}\))+$", "", n).strip()[:80]


def _pm_key(n):
    return re.sub(r"[^0-9a-zçğıöşü#]+", " ", _pm_name(n).lower().replace("İ", "i").replace("I", "ı")).strip()


class _PMReq:
    def __init__(self, body):
        self._b, self.query = body, {}

    def json(self):
        return self._b


def _pm_order(o):
    """Print Manager'ın göreceği sipariş özeti."""
    items = []
    for k in o.get("items") or []:
        it = {"id": k.get("id"), "name": k.get("name"), "qty": k.get("qty"), "ptype": k.get("ptype") or o.get("print_type"),
              "printed": k.get("printed") or 0, "in_print": k.get("in_print") or 0}
        if k.get("parts"):
            it["parts"] = [{"id": p.get("id"), "name": p.get("name"), "qty": p.get("qty"), "printed": p.get("printed") or 0,
                            "in_print": p.get("in_print") or 0} for p in k["parts"]]
        items.append(it)
    return {"id": o["id"], "code": f"O-{o['id']:04d}", "first_name": o.get("first_name"), "last_name": o.get("last_name"),
            "customer": f"{o.get('first_name') or ''} {o.get('last_name') or ''}".strip(), "phone": o.get("phone"),
            "title": o.get("title"), "due_date": o.get("due_date"), "print_type": o.get("print_type"), "status": o.get("status"),
            "stage": o.get("stage_name") or o.get("stage"), "folder": o.get("pm_folder"), "updated_at": o.get("updated_at"), "items": items}


@route("GET", "/api/pm/ping")
def api_pm_ping(req):
    return {"ok": True, "app": "Astera Panel", "version": app_version(), "api": PM_API}


@route("GET", "/api/pm/orders")
def api_pm_orders(req):
    """Açık özel siparişler (since verilirse yalnız o andan sonra değişenler; kapananlar ayrıca 'closed' listesinde)."""
    since = int(req.query.get("since") or 0)
    rows = db().execute("SELECT id, status FROM custom_orders WHERE updated_at>=? ORDER BY updated_at", (since,)).fetchall()
    out, closed = [], []
    for r in rows:
        if r["status"] == "delivered":
            closed.append(r["id"])
            continue
        try:
            out.append(_pm_order(order_row(r["id"])))
        except ApiError:
            pass
    return {"orders": out, "closed": closed, "now": now()}


@route("POST", "/api/pm/orders")
def api_pm_order_upsert(req):
    """Print Manager'daki bir klasörden sipariş: klasör daha önce bir açık siparişe bağlandıysa yeni dosyalar o siparişe
    kalem olarak eklenir (var olanlar değişmez, update_qty verilirse adetleri güncellenir); yoksa yeni sipariş açılır."""
    b = req.json()
    folder = str(b.get("folder") or "").strip()[:400]
    names = []
    for it in (b.get("items") or [])[:500]:
        nm = _pm_name(it.get("name") if isinstance(it, dict) else it)
        if nm:
            names.append({"name": nm, "qty": max(1, min(9999, int((it.get("qty") if isinstance(it, dict) else 1) or 1))),
                          "ptype": (it.get("ptype") if isinstance(it, dict) and it.get("ptype") in ("FDM", "SLA") else None)})
    # aynı ad birden çok gelirse (kopyalar) adet toplanır
    merged = {}
    for x in names:
        k = _pm_key(x["name"])
        if k in merged:
            merged[k]["qty"] += x["qty"]
        else:
            merged[k] = dict(x)
    oid = int(b.get("id") or 0) or None
    if not oid and folder:
        r = db().execute("SELECT id FROM custom_orders WHERE pm_folder=? AND status<>'delivered' ORDER BY id DESC LIMIT 1", (folder,)).fetchone()
        oid = r["id"] if r else None
    if oid:
        cur = order_row(oid)
        items = cur.get("items") or []
        have = {}
        for k in items:
            have[_pm_key(k.get("name"))] = k
            for p in k.get("parts") or []:
                have.setdefault(_pm_key(p.get("name")), p)
        added, changed = 0, 0
        for k, x in merged.items():
            if k in have:
                if b.get("update_qty") and have[k].get("qty") != x["qty"]:
                    have[k]["qty"] = x["qty"]
                    changed += 1
                continue
            it = {"id": secrets.token_hex(4), "name": x["name"], "qty": x["qty"]}
            if x["ptype"] and x["ptype"] != cur.get("print_type"):
                it["ptype"] = x["ptype"]
            items.append(it)
            added += 1
        body = {"items": items}
        if folder and cur.get("pm_folder") != folder:
            db().execute("UPDATE custom_orders SET pm_folder=? WHERE id=?", (folder, oid))
        if added or changed:
            api_order_update(_PMReq(body), oid)
        return {"id": oid, "code": f"O-{oid:04d}", "created": False, "added": added, "changed": changed, "order": _pm_order(order_row(oid))}
    fn = (str(b.get("first_name") or "").strip() or (folder.replace("\\", "/").rstrip("/").split("/")[-1] if folder else ""))[:60]
    if not fn:
        raise ApiError("Müşteri adı ya da klasör gerekli")
    pt = b.get("print_type") if b.get("print_type") in ("FDM", "SLA") else ("FDM" if any(x["ptype"] == "FDM" for x in merged.values()) else "SLA")
    body = {"first_name": fn, "last_name": str(b.get("last_name") or "").strip()[:60], "phone": str(b.get("phone") or "").strip()[:30],
            "title": str(b.get("title") or "").strip()[:120], "due_date": str(b.get("due_date") or "")[:10] or None, "print_type": pt,
            "details": str(b.get("details") or "")[:2000],
            "items": [{"id": secrets.token_hex(4), "name": x["name"], "qty": x["qty"], **({"ptype": x["ptype"]} if x["ptype"] and x["ptype"] != pt else {})}
                      for x in merged.values()]}
    o = api_order_create(_PMReq(body))
    if folder:
        db().execute("UPDATE custom_orders SET pm_folder=? WHERE id=?", (folder, o["id"]))
    return {"id": o["id"], "code": f"O-{o['id']:04d}", "created": True, "added": len(merged), "changed": 0, "order": _pm_order(order_row(o["id"]))}


@route("POST", "/api/pm/orders/{oid}/folder")
def api_pm_order_folder(req, oid):
    """Print Manager bu sipariş için klasör açtı (ya da bağlantıyı kaldırdı: folder boş)."""
    oid = int(oid)
    order_row(oid)
    f = str(req.json().get("folder") or "").strip()[:400] or None
    db().execute("UPDATE custom_orders SET pm_folder=?, updated_at=? WHERE id=?", (f, now(), oid))
    return {"id": oid, "folder": f}


@route("PUT", "/api/orders/{oid}")
def api_order_update(req, oid):
    oid = int(oid)
    b = req.json()
    cur = order_row(oid)
    data = apply_items(clean_order(b), cur["items"], b.get("total_grams"))
    pdelta = data.pop("_pdelta", 0)
    _order_takes(oid, data.pop("_takes", None))
    if pdelta:
        db().execute("UPDATE custom_orders SET printed_adj=COALESCE(printed_adj,0)+? WHERE id=?", (pdelta, oid))
    m = asama.stage_map()
    stage = b.get("stage") if b.get("stage") in m and b.get("stage") != cur.get("stage") else None
    if stage:   # aşama seçildi: durum aşamanın türü olur; üretim türündeki elle aşama (boyama vs.) baskısız da olabilir
        data["status"] = m[stage]["kind"]
    new_status = data.get("status")
    if new_status == cur["status"] and not stage:
        data.pop("status", None)
        new_status = None
    if new_status == "printing" and not cur["active_job_id"] and not stage:
        # Baskıda durumuna yalnızca bir baskı başlatılarak geçilir; istemci baskı penceresini açar
        data.pop("status")
    if new_status and new_status != "printing" and cur["active_job_id"]:
        # Baskı sürerken elle Hazır/Teslim/Yeni/İptal seçildiyse baskıyı da kapat
        job_status = "success" if new_status in ("ready", "delivered") else "cancelled"
        db().execute("UPDATE print_jobs SET status=?, good_quantity=CASE WHEN ?='success' THEN quantity ELSE 0 END, "
                     "finished_at=? WHERE id=?", (job_status, job_status, now(), cur["active_job_id"]))
    if new_status == "printing" and cur["status"] == "printing":
        new_status = None
    if data:
        sets = ", ".join(f"{k}=?" for k in data)
        db().execute(f"UPDATE custom_orders SET {sets}, updated_at=? WHERE id=?", list(data.values()) + [now(), oid])
    if stage:
        asama.move(oid, stage, b.get("stage_note"))
    elif new_status:
        asama.sync(oid, b.get("stage_note"))
    elif pdelta:
        order_after_job(oid, manual=True)   # elle düzeltilen basılan adede göre Yeni ↔ Hazır
    asama.apply_rules()
    return order_row(oid)


@route("DELETE", "/api/orders/{oid}")
def api_order_delete(req, oid):
    oid = int(oid)
    db().execute("UPDATE print_jobs SET status='cancelled', finished_at=? WHERE order_id=? AND status='printing'", (now(), oid))
    db().execute("UPDATE print_jobs SET order_id=NULL WHERE order_id=?", (oid,))
    db().execute("DELETE FROM custom_orders WHERE id=?", (oid,))
    return {"ok": True}


# --- istatistik

TR_MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
SALE_REASONS = ("trendyol", "sale", "scan")


def _month_start(y, m):
    return int(time.mktime((y, m, 1, 0, 0, 0, 0, 0, -1)))


def _add_month(y, m, k):
    m0 = y * 12 + (m - 1) + k
    return m0 // 12, m0 % 12 + 1


def month_weeks(y, m):
    """Ayın haftaları: Pazartesi başlayan takvim haftaları, ay sınırında kırpılır (1. hafta = ayın ilk günü olan hafta)."""
    start, end = _month_start(y, m), _month_start(*_add_month(y, m, 1))
    weeks, t, i = [], start, 1
    while t < end:
        lt = time.localtime(t)
        days_to_monday = 7 - lt.tm_wday                       # tm_wday: Pazartesi=0
        nxt = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday + days_to_monday, 0, 0, 0, 0, 0, -1)))
        we = min(nxt, end)
        last = time.localtime(we - 1)
        weeks.append({"index": i, "label": f"{i}. hafta", "start": t, "end": we,
                      "range": f"{lt.tm_mday}–{last.tm_mday} {TR_MONTHS[m - 1][:3]}" if lt.tm_mday != last.tm_mday else f"{lt.tm_mday} {TR_MONTHS[m - 1][:3]}"})
        t, i = we, i + 1
    return weeks


def job_est_grams(raw):
    """Bir baskının tahmini malzeme gramı: dilimleyici dosyası, yoksa ürünün/parçanın/siparişin gramı × adet.
    Parçalı üründe baskı adedi parça sayısıdır, ürün gramı ise bir set içindir."""
    if raw["file_grams"]:
        return raw["file_grams"]
    q = raw["quantity"] or 0
    if raw["product_id"]:
        p = db().execute("SELECT grams FROM products WHERE id=?", (raw["product_id"],)).fetchone()
        if not p or not p["grams"]:
            return None
        per_set = sum(x["per_unit"] for x in load_parts(raw["product_id"]).get(raw["product_id"], [])) or 1
        return p["grams"] * q / per_set
    if raw["component_id"]:
        c = db().execute("SELECT grams FROM components WHERE id=?", (raw["component_id"],)).fetchone()
        return (c["grams"] or 0) * q if c and c["grams"] else None
    if raw["order_id"]:
        o = db().execute("SELECT grams FROM custom_orders WHERE id=?", (raw["order_id"],)).fetchone()
        return (o["grams"] or 0) * q if o and o["grams"] else None
    return None


@route("GET", "/api/stats/filament")
def api_stats_filament(req):
    """Ayın filament/reçine harcamasının baskı baskı dökümü: her makaradan düşülen gram ve beklenen gram
    (ürünün/parçanın/siparişin gramı × adet ya da dilimleyici dosyası). Beklenenden çok fazla düşenler işaretlenir."""
    y, m = (int(x) for x in (req.query.get("month") or time.strftime("%Y-%m")).split("-"))
    start, end = _month_start(y, m), _month_start(*_add_month(y, m, 1))
    rows = db().execute("""SELECT l.id log_id, l.spool_id, -l.delta used, l.ref, l.created_at, s.material, s.color_hex, s.color_name, s.brand, s.code
                           FROM spool_log l LEFT JOIN spools s ON s.id=l.spool_id
                           WHERE l.reason='print' AND l.created_at>=? AND l.created_at<? ORDER BY -l.delta DESC""", (start, end)).fetchall()
    jobs = {}
    out = []
    for r in rows:
        mt = re.match(r"baskı #(\d+)", r["ref"] or "")
        jid = int(mt.group(1)) if mt else None
        if jid and jid not in jobs:
            jr = job_rows("j.id=?", (jid,))
            j = jr[0] if jr else None
            exp = None
            if j:
                exp = job_est_grams(db().execute("SELECT * FROM print_jobs WHERE id=?", (jid,)).fetchone())
            jobs[jid] = {"job": j, "expected": round(exp, 1) if exp else None}
        jj = jobs.get(jid) or {}
        j = jj.get("job")
        out.append({"log_id": r["log_id"], "used": round(r["used"], 1), "at": r["created_at"], "job_id": jid,
                    "product_id": j["product_id"] if j else None, "order_id": j["order_id"] if j else None,
                    "name": j["product_name"] if j else (r["ref"] or "—"), "qty": j["quantity"] if j else None,
                    "status": j["status"] if j else None, "printer": j["printer"] if j else None, "thumbnail": j["thumbnail"] if j else None,
                    "expected": jj.get("expected"), "spool": {"id": r["spool_id"], "code": r["code"], "material": r["material"],
                    "color_hex": r["color_hex"], "color_name": r["color_name"], "brand": r["brand"]}})
    # aynı baskının birden çok makarası: beklenen gram baskı başına, bu yüzden baskı toplamıyla karşılaştır
    per_job = {}
    for x in out:
        if x["job_id"]:
            per_job[x["job_id"]] = per_job.get(x["job_id"], 0) + x["used"]
    for x in out:
        e = x["expected"]
        x["job_used"] = round(per_job.get(x["job_id"], x["used"]), 1)
        x["suspect"] = bool(e and x["job_used"] > e * 1.8 + 20) or (not e and x["used"] >= 500)
    if not out:   # makaralar hiç kullanılmamış: tutar baskıların tahmini gramından geliyor, dökümü de öyle göster
        for raw in db().execute("""SELECT * FROM print_jobs WHERE finished_at>=? AND finished_at<? AND status<>'cancelled'
                                   ORDER BY finished_at DESC""", (start, end)).fetchall():
            g = job_est_grams(raw)
            jr = job_rows("j.id=?", (raw["id"],))
            j = jr[0] if jr else {}
            out.append({"log_id": None, "used": round(g or 0, 1), "at": raw["finished_at"], "job_id": raw["id"], "name": j.get("product_name"),
                        "product_id": raw["product_id"], "order_id": raw["order_id"],
                        "qty": raw["quantity"], "status": raw["status"], "printer": raw["printer"], "thumbnail": j.get("thumbnail"),
                        "expected": None, "estimated": True, "spool": {}, "job_used": round(g or 0, 1), "suspect": False,
                        "no_grams": g is None})
        out.sort(key=lambda x: -x["used"])
        return {"items": out, "total": round(sum(x["used"] for x in out), 1), "estimated": True}
    return {"items": out, "total": round(sum(x["used"] for x in out), 1)}


@route("POST", "/api/stats/filament/{lid}/undo")
def api_stats_filament_undo(req, lid):
    """Yanlış düşülen bir makara kaydını geri al: gram makaraya iade edilir, kayıt düzeltme olarak işaretlenir."""
    r = db().execute("SELECT * FROM spool_log WHERE id=? AND reason='print'", (int(lid),)).fetchone()
    if not r:
        raise ApiError("Kayıt bulunamadı ya da zaten geri alınmış", 404)
    spool_change(r["spool_id"], -r["delta"], "undo", ref=f"geri alındı: {r['ref'] or ''}")
    db().execute("UPDATE spool_log SET reason='print_undone' WHERE id=?", (r["id"],))
    m = re.match(r"baskı #(\d+)", r["ref"] or "")
    if m:
        db().execute("UPDATE job_spools SET used=0 WHERE job_id=? AND spool_id=?", (int(m.group(1)), r["spool_id"]))
    return {"ok": True}


@route("GET", "/api/stats")
def api_stats(req):
    lt = time.localtime()
    try:
        y, m = (int(x) for x in (req.query.get("month") or f"{lt.tm_year}-{lt.tm_mon:02d}").split("-"))
        assert 1 <= m <= 12
    except Exception:
        raise ApiError("Ay biçimi YYYY-AA olmalı")
    start, end = _month_start(y, m), _month_start(*_add_month(y, m, 1))
    weeks = month_weeks(y, m)
    py, pm = _add_month(y, m, -1)
    pstart = _month_start(py, pm)
    months6 = [_add_month(y, m, k) for k in range(-5, 1)]
    s6 = _month_start(*months6[0])

    def week_of(t):
        for w in weeks:
            if w["start"] <= t < w["end"]:
                return w["index"] - 1
        return None

    prods = {r["id"]: dict(r) for r in db().execute(
        f"SELECT p.id, {PNAME} name, p.thumbnail, p.group_id, p.base_name_x, p.category FROM (SELECT *, name base_name_x FROM products) p")}
    rows = {}
    def row(pid):
        if pid not in rows:
            p = prods.get(pid) or {"name": "Silinmiş ürün", "thumbnail": None, "group_id": None, "base_name_x": "", "category": None}
            rows[pid] = {"id": pid, "name": p["name"], "base_name": p["base_name_x"], "thumbnail": p["thumbnail"], "group_id": p["group_id"],
                         "category": p["category"], "weeks": [0] * len(weeks), "total": 0, "prev_total": 0, "trend": [0] * 6,
                         "trendyol": 0, "manual": 0, "printed": 0}
        return rows[pid]

    ph = ",".join("?" * len(SALE_REASONS))
    by_week, ch = [0] * len(weeks), {"trendyol": 0, "manual": 0}
    for r in db().execute(f"SELECT product_id, delta - COALESCE(shortfall,0) delta, reason, created_at FROM stock_log WHERE reason IN ({ph}) AND created_at>=? AND created_at<?",
                          (*SALE_REASONS, s6, end)):
        if r["product_id"] is None:
            continue
        sold = -r["delta"]           # satış eksi, iptal iadesi artı: net satış
        t = r["created_at"]
        rw = row(r["product_id"])
        for k, (yy, mm) in enumerate(months6):
            if _month_start(yy, mm) <= t < _month_start(*_add_month(yy, mm, 1)):
                rw["trend"][k] += sold
        if pstart <= t < start:
            rw["prev_total"] += sold
        if start <= t < end:
            wi = week_of(t)
            rw["weeks"][wi] += sold
            rw["total"] += sold
            by_week[wi] += sold
            key = "trendyol" if r["reason"] == "trendyol" else "manual"
            rw[key] += sold
            ch[key] += sold

    printed_week, printed, failed, jobs = [0] * len(weeks), 0, 0, 0
    misc = {}
    for r in db().execute("""SELECT j.id, j.product_id, j.component_id, j.status, j.good_quantity, j.quantity, j.finished_at,
                                    c.kind, c.name cname, c.thumbnail cthumb, c.grams cgrams
                             FROM print_jobs j LEFT JOIN components c ON c.id=j.component_id
                             WHERE j.finished_at>=? AND j.finished_at<? AND j.status<>'cancelled'""", (start, end)):
        if r["kind"] == "misc":
            # Diğer amaçlı baskılar üretim sayılarına karışmaz; ayrı satırda gram ve maliyet
            mi = misc.setdefault(r["component_id"], {"id": r["component_id"], "name": r["cname"], "thumbnail": r["cthumb"],
                                                   "jobs": 0, "pieces": 0, "grams": 0.0, "cost": 0.0, "_ids": [], "_est": 0.0})
            mi["jobs"] += 1
            mi["pieces"] += r["good_quantity"] or 0
            mi["_ids"].append(r["id"])
            mi["_est"] += (r["cgrams"] or 0) * (r["quantity"] or 0)
            continue
        jobs += 1
        if r["status"] == "failed":
            failed += 1
        g = r["good_quantity"] or 0
        printed += g
        printed_week[week_of(r["finished_at"])] += g
        if r["product_id"]:
            row(r["product_id"])["printed"] += g

    fil = db().execute("""SELECT COALESCE(SUM(-l.delta),0) FROM spool_log l WHERE l.reason='print' AND l.created_at>=? AND l.created_at<?""",
                       (start, end)).fetchone()[0]
    fil_by = [dict(r) for r in db().execute("""SELECT s.material, s.color_hex, s.color_name, s.brand, ROUND(SUM(-l.delta),1) grams
                                               FROM spool_log l JOIN spools s ON s.id=l.spool_id
                                               WHERE l.reason='print' AND l.created_at>=? AND l.created_at<?
                                               GROUP BY s.material, UPPER(s.color_hex), s.brand ORDER BY grams DESC LIMIT 8""", (start, end))]
    if not fil:   # makara kaydı yoksa baskıların tahmini gramı (parçalı üründe set gramı parça sayısına bölünür)
        fil = sum(job_est_grams(r) or 0 for r in db().execute(
            "SELECT * FROM print_jobs WHERE finished_at>=? AND finished_at<? AND status<>'cancelled'", (start, end)).fetchall())
    od = db().execute("""SELECT COUNT(*) n, COALESCE(SUM(price),0) rev FROM custom_orders WHERE status='delivered'
                         AND updated_at>=? AND updated_at<?""", (start, end)).fetchone()

    if misc:
        sp = spool_prices()
        kg = float(profit_cfg().get("filament_kg") or 0)
        fallback = kg / 1000 if kg else ((sp.get("all") or {}).get("per_g") or 0)
        for mi in misc.values():
            ids = mi.pop("_ids")
            used = db().execute(f"""SELECT js.used, s.price, s.net_weight FROM job_spools js JOIN spools s ON s.id=js.spool_id
                                    WHERE js.job_id IN ({','.join('?' * len(ids))}) AND js.used>0""", ids).fetchall()
            est = mi.pop("_est")
            if used:
                mi["grams"] = round(sum(u["used"] for u in used), 1)
                mi["cost"] = round(sum(u["used"] * ((u["price"] / u["net_weight"]) if u["price"] and u["net_weight"] else fallback) for u in used), 2)
            else:
                mi["grams"] = round(est, 1)
                mi["cost"] = round(est * fallback, 2)
    misc_list = sorted(misc.values(), key=lambda x: -x["grams"])

    products = [r for r in rows.values() if r["total"] or r["prev_total"] or r["printed"] or any(r["trend"])]
    for r in products:
        r["weeks"] = [max(0, v) for v in r["weeks"]]
        r["total"] = max(0, r["total"])
    products.sort(key=lambda r: (-r["total"], -r["prev_total"], r["name"]))
    total = sum(r["total"] for r in products)
    return {
        "month": f"{y}-{m:02d}", "label": f"{TR_MONTHS[m - 1]} {y}", "prev_label": f"{TR_MONTHS[pm - 1]} {py}",
        "is_current": (y, m) == (lt.tm_year, lt.tm_mon), "weeks": weeks,
        "months6": [{"key": f"{yy}-{mm:02d}", "label": TR_MONTHS[mm - 1][:3]} for yy, mm in months6],
        "products": products,
        "misc": misc_list,
        "totals": {"sales": total, "prev_sales": max(0, sum(r["prev_total"] for r in products)),
                   "by_week": [max(0, v) for v in by_week], "printed_by_week": printed_week,
                   "trendyol": max(0, ch["trendyol"]), "manual": max(0, ch["manual"]),
                   "printed": printed, "failed": failed, "jobs": jobs, "filament_g": round(fil or 0), "filament_est": not fil_by, "filament_by": fil_by,
                   "orders_delivered": od["n"], "orders_revenue": od["rev"],
                   "trend": [sum(r["trend"][k] for r in products) for k in range(6)]},
    }


# --- log & dashboard

@route("GET", "/api/log")
def api_log(req):
    limit = min(500, int(req.query.get("limit") or 50))
    args = []
    where = "1=1"
    if req.query.get("product_id"):
        where = "l.product_id=?"
        args.append(int(req.query["product_id"]))
    return [dict(r) for r in db().execute(
        f"""SELECT l.*, {PNAME} product_name, p.thumbnail FROM stock_log l
            LEFT JOIN products p ON p.id=l.product_id WHERE {where}
            ORDER BY l.id DESC LIMIT {limit}""", args)]


def issue_hints(r):
    """Sayım farkının olası sebepleri (en olasıdan başlayarak)."""
    pid, t, hints = r["product_id"], r["created_at"], []
    dbl = db().execute("""SELECT reason, ref, created_at FROM stock_log WHERE product_id=? AND id<>? AND delta<=0
                          AND reason IN ('scan','sale','trendyol') AND reason<>? AND ABS(created_at-?)<=2*86400
                          ORDER BY ABS(created_at-?) LIMIT 1""", (pid, r["id"], r["reason"], t, t)).fetchone()
    if dbl and {dbl["reason"], r["reason"]} & {"scan", "sale"} and "trendyol" in {dbl["reason"], r["reason"]}:
        hints.append({"kind": "double", "text": "Çift düşüm olabilir: aynı günlerde bu ürün hem Trendyol siparişinden hem barkod/elle satıştan düşülmüş."})
    jobs = db().execute("""SELECT id, quantity FROM print_jobs WHERE product_id=? AND status='printing' AND ends_at<?""", (pid, now())).fetchall()
    if jobs:
        hints.append({"kind": "job", "text": f"Süresi dolmuş ama sonucu girilmemiş baskı var ({', '.join('#%d (%d adet)' % (j['id'], j['quantity']) for j in jobs[:3])}). Baskılar'dan \"Sağlam\" diye onaylayın."})
    pl = load_parts(pid).get(pid, [])
    if pl:
        have = sum(min(x["stock"], x["per_unit"]) for x in pl)
        hints.append({"kind": "parts", "text": f"Çok parçalı ürün: stok sadece tam setleri sayar. Elde sonraki set için {have}/{sum(x['per_unit'] for x in pl)} parça var; eksik parçayı basıp girin."})
    if r["reason"] == "trendyol":
        g = db().execute("SELECT group_id FROM products WHERE id=?", (pid,)).fetchone()
        if g and g["group_id"]:
            hints.append({"kind": "match", "text": "Renk varyantı olan ürün: Trendyol barkodunun doğru renge bağlı olduğunu kontrol edin."})
    last = db().execute("SELECT MAX(created_at) m FROM stock_log WHERE product_id=? AND reason='print' AND delta>0", (pid,)).fetchone()["m"]
    hints.append({"kind": "print", "text": "Basılan bir parti uygulamaya girilmemiş ya da açılış stoğu eksik girilmiş olabilir." +
                  (f" Son baskı kaydı: {time.strftime('%d.%m %H:%M', time.localtime(last))}." if last else " Bu ürün için hiç baskı kaydı yok.")})
    return hints


@route("GET", "/api/stock-issues")
def api_stock_issues(req):
    rows = db().execute(f"""SELECT l.*, {PNAME} name, p.thumbnail, p.stock FROM stock_log l JOIN products p ON p.id=l.product_id
                            WHERE l.shortfall>0 AND COALESCE(l.resolved,0)=0 AND p.archived=0 ORDER BY l.created_at DESC LIMIT 100""").fetchall()
    return [{**dict(r), "hints": issue_hints(r)} for r in rows]


@route("POST", "/api/stock-issues/{lid}/resolve")
def api_stock_issue_resolve(req, lid):
    db().execute("UPDATE stock_log SET resolved=1 WHERE id=?", (int(lid),))
    return {"ok": True}


@route("POST", "/api/stock-issues/resolve-all")
def api_stock_issue_resolve_all(req):
    db().execute("UPDATE stock_log SET resolved=1 WHERE shortfall>0")
    return {"ok": True}


def _week_agg(c, t0, t1):
    """[t0, t1) arasında pazaryerlerinden gelen siparişler: gün (Pzt=0) ve saat sayıları, kategori → ürün adetleri. İptaller sayılmaz."""
    days, hours, cats, seen = [0] * 7, [0] * 24, {}, set()
    for r in c.execute("""SELECT COALESCE(l.package_id, l.order_number) k, l.order_date od, l.quantity q, COALESCE(p.name, l.product_name) nm,
                                 l.product_id pid, p.category cat, l.ty_status st
                          FROM ty_lines l LEFT JOIN products p ON p.id=l.product_id
                          WHERE l.order_date >= ? AND l.order_date < ?""", (t0 * 1000, t1 * 1000)):
        if r["st"] in trendyol.CANCEL_STATES:
            continue
        lt = time.localtime(r["od"] / 1000)
        if r["k"] not in seen:
            seen.add(r["k"])
            days[lt.tm_wday] += 1
            hours[lt.tm_hour] += 1
        ps = cats.setdefault(r["cat"] or "", {})
        x = ps.setdefault(r["pid"] or r["nm"], [r["nm"] or "Adsız ürün", 0])
        x[1] += r["q"] or 1
    out = [{"name": k, "qty": sum(x[1] for x in v.values()), "top": sorted(v.values(), key=lambda x: -x[1])[:3]} for k, v in cats.items()]
    out.sort(key=lambda x: (x["name"] == "", -x["qty"]))
    return {"days": days, "hours": hours, "cats": out, "total": sum(days), "qty": sum(x["qty"] for x in out)}


@route("GET", "/api/week-stats")
def api_week_stats(req):
    """Haftalık istatistik (Pazartesi–Pazar). off=1: geçen hafta… mode=avg: bitmiş son 4 haftanın ortalaması."""
    try:
        off = max(0, min(104, int(req.query.get("off") or 0)))
    except ValueError:
        off = 0
    c, lt = db(), time.localtime()
    # mktime taşan günü kendi düzeltir; yaz saati değişse de hafta gece yarısında başlar
    mon = lambda k: int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday - lt.tm_wday - 7 * k, 0, 0, 0, 0, 0, -1)))
    if req.query.get("mode") == "avg":
        first = c.execute("SELECT MIN(order_date) FROM ty_lines WHERE order_date > 0").fetchone()[0]
        n = 4
        while n > 1 and (not first or first / 1000 >= mon(n - 1)):
            n -= 1   # panel yeni kurulduysa boş haftalar ortalamayı düşürmesin
        a = _week_agg(c, mon(n), mon(0))
        return {**a, "mode": "avg", "weeks": n, "start": mon(n), "end": mon(0) - 1, "days": [round(x / n, 1) for x in a["days"]]}
    cur, prev = _week_agg(c, mon(off), mon(off - 1)), _week_agg(c, mon(off + 1), mon(off))
    return {**cur, "mode": "week", "off": off, "start": mon(off), "end": mon(off - 1) - 1, "prev": prev["days"], "today": lt.tm_wday if off == 0 else None}


@route("GET", "/api/dashboard")
def api_dashboard(req):
    c = db()
    day0 = now() - 24 * 3600
    week0 = now() - 7 * 24 * 3600
    # Trendyol: bugün gelen sipariş ve son 90 günün en yoğun günü (rekor rozeti için)
    per_day = {r[0]: r[1] for r in c.execute("""SELECT date(order_date/1000,'unixepoch','localtime') d, COUNT(DISTINCT COALESCE(package_id, order_number))
                                                 FROM ty_lines WHERE order_date >= ? GROUP BY d""", ((now() - 91 * 86400) * 1000,))}
    today = time.strftime("%Y-%m-%d")
    orders_today = per_day.pop(today, 0)
    return {
        "orders_today": orders_today, "orders_best": max(per_day.values()) if per_day else 0,
        "products": c.execute("SELECT COUNT(*) FROM products WHERE archived=0").fetchone()[0],
        "stock_total": c.execute("SELECT COALESCE(SUM(stock),0) FROM products WHERE archived=0").fetchone()[0],
        "in_production": c.execute("SELECT COALESCE(SUM(quantity),0) FROM print_jobs WHERE status='printing'").fetchone()[0],
        "low_stock": c.execute("SELECT COUNT(*) FROM products WHERE archived=0 AND stock<=min_stock AND min_stock>0").fetchone()[0],
        "negative_stock": c.execute("SELECT COUNT(*) FROM products WHERE archived=0 AND stock<0").fetchone()[0],
        "open_orders": c.execute("SELECT COUNT(*) FROM custom_orders WHERE status IN ('new','printing','ready')").fetchone()[0],
        "sold_24h": -c.execute("SELECT COALESCE(SUM(delta - COALESCE(shortfall,0)),0) FROM stock_log WHERE (delta<0 OR shortfall>0) AND reason IN ('trendyol','sale','scan') AND created_at>=?", (day0,)).fetchone()[0],
        "stock_issues": c.execute("SELECT COUNT(*) FROM stock_log l JOIN products p ON p.id=l.product_id WHERE l.shortfall>0 AND COALESCE(l.resolved,0)=0 AND p.archived=0").fetchone()[0],
        "printed_7d": c.execute("SELECT COALESCE(SUM(delta),0) FROM stock_log WHERE reason='print' AND created_at>=?", (week0,)).fetchone()[0],
        "failed_7d": c.execute("SELECT COUNT(*) FROM print_jobs WHERE status='failed' AND finished_at>=?", (week0,)).fetchone()[0],
        "grams_7d": c.execute("""SELECT COALESCE(SUM(p.grams * j.quantity * 1.0 / CASE
                                    WHEN EXISTS(SELECT 1 FROM job_parts jp WHERE jp.job_id=j.id)
                                    THEN MAX(1, (SELECT SUM(per_unit) FROM product_parts pp WHERE pp.product_id=p.id))
                                    ELSE 1 END),0)
                                FROM print_jobs j JOIN products p ON p.id=j.product_id
                                WHERE j.started_at>=? AND j.status<>'cancelled'""", (week0,)).fetchone()[0],
        "ty_unmatched": c.execute("SELECT COUNT(*) FROM ty_lines WHERE state='unmatched'").fetchone()[0],
    }


# --- kısayol kutucukları: sayfanın güncel durumu (yalnız istenen anahtarlar hesaplanır)

_quick_pick = {"t": 0, "v": None}


def _quick_short():
    """Gerekenler: raftan ve süren baskılardan karşılanmayan adet. Trendyol'dan okunduğu için 2 dk saklanır."""
    if time.time() - _quick_pick["t"] > 120:
        _quick_pick["t"] = time.time()
        try:
            run = {r[0]: r[1] for r in db().execute("""SELECT product_id, SUM(quantity) FROM print_jobs j WHERE status='printing' AND product_id IS NOT NULL
                                                      AND NOT EXISTS(SELECT 1 FROM job_parts x WHERE x.job_id=j.id) GROUP BY product_id""")}
            _quick_pick["v"] = sum(max(0, (g["shortage"] or 0) - run.get(g["product_id"], 0)) for g in trendyol.pick_list()["items"])
        except Exception as e:  # noqa — Trendyol'a ulaşılamadı: sayı gösterilmez
            print("Kısayol (Gerekenler):", e)
            _quick_pick["v"] = None
    return _quick_pick["v"]


def quick_text(k):
    """(yazı, dikkat mi)"""
    def one(q, *a):
        return db().execute(q, a).fetchone()[0] or 0

    def nf(*pre):
        return sum(one("SELECT COUNT(*) FROM notifications WHERE resolved_at IS NULL AND key LIKE ?", x + "%") for x in pre)

    def say(n, some, none="", hot=False):
        return (f"{n:,} {some}".replace(",", ".") if n else none, bool(hot and n))
    lt = time.localtime()
    day0 = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))
    if k in ("bugun", ""):
        return say(one("SELECT COUNT(DISTINCT COALESCE(package_id, order_number)) FROM ty_lines WHERE order_date>=?", day0 * 1000), "sipariş bugün", "bugün sipariş yok")
    if k == "siparisler?ty":
        return say(one("SELECT COUNT(DISTINCT COALESCE(package_id, order_number)) FROM ty_lines WHERE ty_status IN ('Created','Awaiting')"), "yeni", "yeni yok", True)
    if k == "siparisler?custom":
        return say(one("SELECT COUNT(*) FROM custom_orders WHERE status IN ('new','printing','ready')"), "açık", "açık yok")
    if k == "hazirla":
        n = _quick_short()
        return ("", False) if n is None else say(n, "eksik", "eksik yok", True)
    if k == "profil":
        return say(one("SELECT COUNT(DISTINCT order_number) FROM ty_lines WHERE packed_at>=? AND state NOT IN ('cancelled','restocked')", day0), "bugün", "bugün yok")
    if k == "iadeler":
        return say(nf("claim:"), "bekliyor", "bekleyen yok", True)
    if k == "gelen":
        return say(nf("claim:", "qna:"), "bekliyor", "bekleyen yok", True)
    if k == "sorular":
        return say(nf("qna:"), "yeni", "yeni yok", True)
    if k == "yorumlar":
        return say(nf("rev:"), "yeni", "yeni yok")
    if k == "buybox":
        return say(nf("bb:"), "uyarı", "uyarı yok", True)
    if k == "ambalaj":
        return say(nf("pack:"), "azaldı", "yeterli", True)
    if k in ("baskilar", "a:toplu"):
        due = one("""SELECT COUNT(DISTINCT COALESCE(batch, 'j' || id)) FROM print_jobs WHERE status='printing' AND ends_at<=?
                     AND COALESCE(bambu_state,'') NOT IN ('RUNNING','PREPARE','PAUSE','SLICING')""", now())
        if due or k != "baskilar":
            return say(due, "sonuç bekliyor", "bekleyen yok", True)
        return say(one("SELECT COUNT(DISTINCT COALESCE(batch, 'j' || id)) FROM print_jobs WHERE status='printing'"), "baskıda", "baskı yok")
    if k == "uretim":
        return say(one("SELECT SUM(quantity) FROM print_jobs WHERE status='printing'"), "adet baskıda", "baskı yok")
    if k == "yazicilar":
        ps = [p.get("state") for p in bambu.snapshot()["printers"] if p.get("online")]
        stop = sum(s in ("PAUSE", "FAILED") for s in ps)
        return say(stop, "duraklatıldı", hot=True) if stop else say(sum(s in ("RUNNING", "PREPARE", "SLICING") for s in ps), "basıyor", "hepsi boşta")
    if k == "kuyruk":
        return say(one("SELECT COUNT(*) FROM print_queue WHERE status='waiting'"), "tabla sırada", "sıra boş")
    if k == "hazir":
        return say(one("SELECT COUNT(*) FROM product_plates"), "dosya", "dosya yok")
    if k == "plan":
        return say(one("SELECT COUNT(*) FROM products WHERE archived=0 AND stock<=min_stock AND min_stock>0"), "ürün azaldı", "stok yeterli")
    if k == "urunler":
        return say(one("SELECT COUNT(*) FROM products WHERE archived=0"), "ürün", "ürün yok")
    if k == "satis":
        return say(-one("SELECT COALESCE(SUM(delta - COALESCE(shortfall,0)),0) FROM stock_log WHERE (delta<0 OR shortfall>0) AND reason IN ('trendyol','sale','scan') AND created_at>=?", now() - 86400), "adet, 24 saat", "24 saatte yok")
    if k == "filament":
        return say(one("SELECT COUNT(*) FROM spools WHERE archived=0 AND remaining>0 AND remaining<150"), "azaldı", "yeterli")
    if k == "musteriler":
        return "", False
    return "", False


@route("GET", "/api/quick", lock=False)
def api_quick(req):
    out = {}
    for k in unquote(req.query.get("k") or "").split(",")[:6]:
        try:
            t, hot = quick_text(k)
        except Exception as e:  # noqa — bir sayı hesaplanamazsa kutucuk yine çalışır
            print("Kısayol sayısı:", k, e)
            t, hot = "", False
        out[k] = {"t": t, "hot": hot}
    return out


# --- settings & trendyol

@route("GET", "/api/categories")
def api_categories(req):
    counts = {r["category"]: r["c"] for r in db().execute(
        "SELECT category, COUNT(*) c FROM products WHERE archived=0 GROUP BY category")}
    return [{**c, "count": counts.get(c["name"], 0)} for c in get_categories()]


@route("PUT", "/api/categories")
def api_categories_save(req):
    """Liste sırası korunur. old_name verilirse yeniden adlandırılır (ürünler de güncellenir);
    listede olmayan eski kategorilerin ürünleri kategorisiz kalır."""
    items = req.json().get("categories") or []
    out, seen = [], set()
    for it in items:
        name = (it.get("name") or "").strip()
        if not name:
            raise ApiError("Kategori adı boş olamaz")
        if len(name) > 40:
            raise ApiError("Kategori adı çok uzun")
        if name.lower() in seen:
            raise ApiError(f"“{name}” iki kez yazılmış")
        seen.add(name.lower())
        old = (it.get("old_name") or "").strip()
        if old and old != name:
            db().execute("UPDATE products SET category=? WHERE category=?", (name, old))
        prev = next((c for c in get_categories() if c["name"] in (old or name, name)), {})
        com = it["commission"] if "commission" in it else prev.get("commission")   # Ayarlar ekranı göndermezse korunur
        com = _num(com, "Komisyon", 0, 99) if com not in (None, "") else None
        out.append({"name": name, "no_materials": bool(it.get("no_materials")), "no_parts": bool(it.get("no_parts")), "commission": com})
    keep = {c["name"] for c in out}
    for c in get_categories():
        if c["name"] not in keep and not any((it.get("old_name") or "") == c["name"] for it in items):
            db().execute("UPDATE products SET category=NULL WHERE category=?", (c["name"],))
    set_setting("categories", json.dumps(out, ensure_ascii=False))
    return api_categories(req)


# ---------------------------------------------------------------- kâr hesabı
# Tüm tutarlar KDV dahil girilir. Komisyon, kargo, hizmet bedeli, filament ve ambalaj faturalı olduğundan
# KDV'leri mahsup edilir: kâr = (satış − tüm giderler) ÷ (1 + KDV).
PROFIT_DEFAULTS = {
    "commission": 20.0, "vat": 20.0, "service_fee": 13.19,
    "cargo_tiers": [{"upto": 200, "fee": 46.49}, {"upto": 300, "fee": 84.49}],
    "cargo_over": 98.34, "packaging": 0.0, "fire_pct": 0.0, "filament_kg": 0.0,
    # Trendyol minimum sipariş adedi baremleri: bu fiyatın altındaki üründen müşteri en az şu kadar alır
    "min_qty": [{"upto": 25, "qty": 6}, {"upto": 35, "qty": 4}, {"upto": 50, "qty": 3}, {"upto": 75, "qty": 2}],
}


def profit_cfg():
    cfg = dict(PROFIT_DEFAULTS)
    try:
        cfg.update(json.loads(get_setting("profit", "{}") or "{}"))
    except ValueError:
        pass
    return cfg


def _num(v, name, lo=0.0, hi=1e7):
    try:
        x = float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        raise ApiError(f"{name} sayı olmalı")
    if not lo <= x <= hi:
        raise ApiError(f"{name} {lo:g} ile {hi:g} arasında olmalı")
    return round(x, 2)


def spool_prices():
    """Makara alış fiyatlarından gram fiyatı: renk+marka, renk, malzeme ve genel ortalama."""
    by = {"color_brand": {}, "color": {}, "material": {}}
    allp = []
    for r in db().execute("SELECT color_hex, brand, material, price, net_weight FROM spools WHERE price>0 AND net_weight>0"):
        g = r["price"] / r["net_weight"]
        allp.append(g)
        hx = (r["color_hex"] or "").upper()
        if hx:
            by["color"].setdefault(hx, []).append(g)
            by["color_brand"].setdefault(f"{hx}|{(r['brand'] or '').strip().lower()}", []).append(g)
        by["material"].setdefault(r["material"] or "", []).append(g)
    avg = lambda xs: round(sum(xs) / len(xs), 5)
    out = {k: {kk: {"per_g": avg(v), "n": len(v)} for kk, v in d.items()} for k, d in by.items()}
    out["all"] = {"per_g": avg(allp), "n": len(allp)} if allp else None
    return out


def _gram_price(hx, brand, material, prices, cfg):
    hx = (hx or "").upper()
    if hx:
        cb = prices["color_brand"].get(f"{hx}|{(brand or '').strip().lower()}")
        if cb:
            return cb["per_g"]
        if hx in prices["color"]:
            return prices["color"][hx]["per_g"]
    if material and material in prices["material"]:
        return prices["material"][material]["per_g"]
    if material == "Reçine":
        return None
    return cfg["filament_kg"] / 1000 if cfg.get("filament_kg") else (prices["all"]["per_g"] if prices.get("all") else None)


def approx_unit_cost(p, prices, cfg):
    """Ürünün 1 adet (set) malzeme maliyeti, kabaca (istemcideki hesabın sadeleştirilmişi). Bilinmiyorsa None."""
    grams = float(p.get("grams") or 0)
    if not grams:
        return None
    mats = p.get("materials") or []
    material = "Reçine" if p.get("print_type") == "SLA" else None
    known = sum(m.get("grams") or 0 for m in mats)
    slots = [(m.get("color_hex"), m.get("brand"), grams * ((m["grams"] / known) if known and m.get("grams") else 1 / len(mats))) for m in mats] or [(None, None, grams)]
    cost = 0.0
    for hx, br, g in slots:
        gp = _gram_price(hx, br, material, prices, cfg)
        if gp is None:
            return None
        cost += g * gp
    return cost


def weekly_summary(start, end):
    """Haftalık özet (start ≤ t < end, saniye). Trendyol kârı yaklaşıktır: komisyon, kargo baremi, hizmet bedeli,
    ambalaj, malzeme (gram × makara fiyatı) ve KDV düşülür."""
    c = db()
    span = end - start
    sold = lambda a, b: -(c.execute("""SELECT COALESCE(SUM(delta - COALESCE(shortfall,0)),0) FROM stock_log
                                       WHERE reason IN ('trendyol','sale','scan') AND delta<0 AND created_at>=? AND created_at<?""", (a, b)).fetchone()[0] or 0)
    sales, prev = sold(start, end), sold(start - span, start)
    cfg, prices = profit_cfg(), spool_prices()
    prods = {p["id"]: p for p in load_products(include_archived=True)}
    cats = {x["name"]: x for x in get_categories()}
    pk = {}
    for r in c.execute("""SELECT package_id, product_id, quantity, unit_price, pkg_total FROM ty_lines
                          WHERE order_date>=? AND order_date<? AND COALESCE(state,'')<>'cancelled'""", (start * 1000, end * 1000)):
        pk.setdefault(r["package_id"], []).append(r)
    rev = profit = 0.0
    exact = True
    onos = {}
    for pid_, lines in pk.items():
        o = c.execute("SELECT MAX(order_number) FROM ty_lines WHERE package_id=?", (pid_,)).fetchone()[0]
        if o:
            onos[pid_] = str(o)
    real = finans.cargo_by_order(list(onos.values()))
    for pid_, lines in pk.items():
        P = com = mat = extra = 0.0
        over = None
        for l in lines:
            if l["unit_price"] is None:
                exact = False
                continue
            q = l["quantity"] or 0
            P += l["unit_price"] * q
            p = prods.get(l["product_id"])
            cp = (p.get("commission_pct") if p else None)
            if cp is None and p:
                cp = p.get("ty_commission")
            if cp is None and p and (cats.get(p.get("category")) or {}).get("commission") is not None:
                cp = cats[p["category"]]["commission"]
            com += l["unit_price"] * q * (cfg["commission"] if cp is None else cp) / 100
            uc = approx_unit_cost(p, prices, cfg) if p else None
            if uc is None:
                exact = False
            mat += (uc or 0) * q
            extra += float((p or {}).get("extra_cost") or 0) * q
            if p and p.get("cargo_fee") is not None:
                over = max(over or 0, p["cargo_fee"])
        if not P:
            continue
        tot = max((l["pkg_total"] or 0) for l in lines) or P
        cargo = next((t["fee"] for t in cfg["cargo_tiers"] if tot < t["upto"]), over if over is not None else cfg["cargo_over"])
        if onos.get(pid_) in real:
            cargo = real[onos[pid_]]["amount"]
        net = P - com - cargo - cfg["service_fee"] - cfg["packaging"] - mat * (1 + cfg["fire_pct"] / 100) - extra
        rev += P
        profit += net / (1 + cfg["vat"] / 100)
    jobs = c.execute(f"""{JOB_SELECT} WHERE j.status IN ('success','partial','failed') AND j.finished_at>=? AND j.finished_at<?""",
                     (start, end)).fetchall()
    used = {r["job_id"]: r["g"] for r in c.execute(
        """SELECT js.job_id, SUM(js.used) g FROM job_spools js JOIN print_jobs j ON j.id=js.job_id
           WHERE j.finished_at>=? AND j.finished_at<? GROUP BY js.job_id""", (start, end))}
    units = good = failed = 0
    grams = 0.0
    for j in jobs:
        g = used.get(j["id"]) or j["file_grams"] or ((j["unit_grams"] or 0) * (j["quantity"] or 0))
        grams += g or 0
        if j["is_misc"]:
            continue
        units += j["quantity"] or 0
        good += min(j["quantity"] or 0, j["good_quantity"] or 0)
        failed += j["status"] != "success"
    behind = c.execute("""SELECT COUNT(*) FROM ty_buybox WHERE buybox_order>1 AND buybox_price IS NOT NULL AND our_price IS NOT NULL
                          AND buybox_price < our_price - 0.009""").fetchone()[0] if get_setting("ty_enabled", "0") == "1" else None
    cut = now() - 30 * 86400
    dead = [p for p in prods.values() if not p.get("archived") and (p.get("stock") or 0) > 0
            and (p.get("last_sale_at") or 0) < cut and (p.get("created_at") or 0) < cut]
    return {"start": start, "end": end, "sales": sales, "prev_sales": prev, "orders": len(pk), "revenue": round(rev, 2),
            "profit": round(profit, 2), "profit_exact": exact, "jobs": len(jobs), "printed": good, "units": units, "failed_jobs": failed,
            "waste": round(1 - good / units, 3) if units else 0, "grams": round(grams), "buybox_behind": behind,
            "dead": len(dead), "dead_units": sum(p["stock"] for p in dead)}


@route("GET", "/api/weekly")
def api_weekly(req):
    """Son tamamlanan haftanın özeti (Pazartesi 00:00'dan Pazartesi 00:00'a, yerel saat); her istekte yeniden hesaplanır."""
    end = notify._week_start(now())
    lt = time.localtime(end)
    start = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday - 7, 0, 0, 0, 0, 0, -1)))
    d = weekly_summary(start, end)
    return {**d, "title": f"Haftalık özet · {notify._range_text(start, end)}", "text": notify.weekly_text(d),
            "weekly_at": get_setting("weekly_at", "1 09:00") or "1 09:00"}


@route("GET", "/api/profit")
def api_profit(req):
    return {"cfg": profit_cfg(), "prices": spool_prices(), "elec_tariff": ha.conf()["tariff"]}


@route("PUT", "/api/profit")
def api_profit_save(req):
    b = req.json()
    cfg = profit_cfg()
    for k, name, hi in (("commission", "Komisyon", 99), ("vat", "KDV", 99), ("service_fee", "Hizmet bedeli", 1e5),
                        ("cargo_over", "Kargo", 1e5), ("packaging", "Ambalaj", 1e5), ("fire_pct", "Fire payı", 500),
                        ("filament_kg", "Filament fiyatı", 1e6)):
        if k in b:
            cfg[k] = _num(b[k] or 0, name, 0, hi)
    if "cargo_tiers" in b:
        tiers = []
        for t in b["cargo_tiers"] or []:
            tiers.append({"upto": _num(t.get("upto"), "Kargo sınırı", 0.01), "fee": _num(t.get("fee") or 0, "Kargo ücreti", 0, 1e5)})
        tiers.sort(key=lambda t: t["upto"])
        if len({t["upto"] for t in tiers}) != len(tiers):
            raise ApiError("Kargo sınırları birbirinden farklı olmalı")
        cfg["cargo_tiers"] = tiers[:6]
    if "min_qty" in b:
        mq = []
        for t in b["min_qty"] or []:
            if t.get("upto") in (None, "") or t.get("qty") in (None, ""):
                continue
            mq.append({"upto": _num(t.get("upto"), "Fiyat sınırı", 0.01), "qty": int(_num(t.get("qty"), "Minimum adet", 1, 99))})
        mq.sort(key=lambda t: t["upto"])
        if len({t["upto"] for t in mq}) != len(mq):
            raise ApiError("Minimum adet baremlerinin sınırları birbirinden farklı olmalı")
        cfg["min_qty"] = mq[:8]
    set_setting("profit", json.dumps({k: cfg[k] for k in PROFIT_DEFAULTS}))
    db().commit()
    return {"cfg": cfg, "prices": spool_prices(), "elec_tariff": ha.conf()["tariff"]}


@route("GET", "/api/backups")
def api_backups(req):
    return yedek.listing()


@route("POST", "/api/backups", lock=False)
def api_backup_make(req):
    b = req.json()
    kind = b.get("kind") if isinstance(b, dict) else None
    info = yedek.make("ha" if kind == "ha" else "elle")
    return {**yedek.listing(), "made": info}


# ---------- örnek veriler (kurmadan gezmek için)
@route("POST", "/api/demo/start")
def api_demo_start(req):
    try:
        r = demo.start()
        po_backfill(db())
        db().commit()
        return r
    except ValueError as e:
        raise ApiError(str(e))


@route("POST", "/api/demo/end")
def api_demo_end(req):
    r = demo.end()
    if not db().execute("SELECT 1 FROM custom_orders LIMIT 1").fetchone():   # örnek siparişlerin numaraları geri alınır
        set_setting("po_next", str(PO_START))
    return r


# ---------- Google Drive yedeği
@route("GET", "/api/gdrive", lock=False)
def api_gdrive(req):
    return gdrive.status()


@route("PUT", "/api/gdrive/client")
def api_gdrive_client(req):
    b = req.json()
    cid, sec = str(b.get("client_id") or "").strip(), str(b.get("client_secret") or "").strip()
    if cid and not cid.endswith(".apps.googleusercontent.com"):
        raise ApiError("Client ID '.apps.googleusercontent.com' ile bitmeli")
    set_setting("gdrive_client_id", cid)
    if sec or not cid:
        set_setting("gdrive_client_secret", sec)
    return {"ok": True}


@route("POST", "/api/gdrive/connect", lock=False)
def api_gdrive_connect(req):
    try:
        return gdrive.connect()
    except gdrive.DriveError as e:
        raise ApiError(str(e))


@route("POST", "/api/gdrive/disconnect", lock=False)
def api_gdrive_disconnect(req):
    return gdrive.disconnect()


@route("POST", "/api/gdrive/backup", lock=False)
def api_gdrive_backup(req):
    if not gdrive.status()["connected"]:
        raise ApiError("Google Drive bağlı değil")
    threading.Thread(target=gdrive.backup_now, daemon=True, name="gdrive-now").start()
    time.sleep(0.3)
    return gdrive.status()


@route("GET", "/api/gdrive/files", lock=False)
def api_gdrive_files(req):
    try:
        return {"files": gdrive.list_backups()}
    except gdrive.DriveError as e:
        raise ApiError(str(e))


@route("POST", "/api/gdrive/restore", lock=False)
def api_gdrive_restore(req):
    b = req.json()
    fid = str(b.get("id") or "")
    if not fid:
        raise ApiError("Yedek seçilmedi")
    name = time.strftime("atolye-drive-%Y%m%d-%H%M%S.db")
    os.makedirs(yedek.folder(), exist_ok=True)
    try:
        gdrive.download(fid, os.path.join(yedek.folder(), name))
        imgs = gdrive.restore_images() if b.get("images", True) else 0
    except gdrive.DriveError as e:
        raise ApiError(str(e))
    with DB_LOCK:
        res = restore_named(name)
    return {**res, "images": imgs}


@route("PUT", "/api/backups/settings")
def api_backup_settings(req):
    d = (req.json().get("dir") or "").strip()
    if d:
        if not os.path.isabs(d):
            raise ApiError("Tam klasör yolu yazın (ör. C:\\Users\\...\\OneDrive\\Astera yedek)")
        if not os.path.isdir(d):
            raise ApiError("Bu klasör bulunamadı; önce klasörü oluşturun")
        if os.path.abspath(d).startswith(os.path.abspath(DATA_DIR)):
            raise ApiError("Ek klasör data klasörünün dışında olmalı")
    set_setting("backup_dir", d)
    db().commit()
    return yedek.listing()


RESTORE_KEEP = ("backup_dir", "remote_pass", "wa_api_key", "wa_phone", "wa_on", "gdrive_client_id", "gdrive_client_secret", "gdrive_refresh", "gdrive_email",
                "gdrive_folder", "gdrive_up_folder", "gdrive_last")


@route("POST", "/api/backups/restore")
def api_backup_restore(req):
    return restore_named(req.json().get("name") or "")


def restore_named(name):
    """Yedeği geri yükler; bağlantı ayarları (ek klasör, uzak erişim, Google Drive) korunur."""
    keep = {k: get_setting(k) for k in RESTORE_KEEP}
    try:
        before = yedek.restore(name)
    except ValueError as e:
        raise ApiError(str(e))
    finans.migrate(db())
    musteri.migrate(db())
    migrate()
    for k, v in keep.items():
        if v is not None:
            set_setting(k, v)
    set_setting("backup_last", json.dumps(before))
    auth.init(db, DB_LOCK, get_setting, set_setting)
    db().commit()
    bambu.reload()
    return {"ok": True, "before": before["name"]}


def _po_settings():
    pre = get_setting("po_prefix")
    return {"po_prefix": "PO-" if pre is None else pre, "po_next": int(get_setting("po_next") or PO_START)}


@route("GET", "/api/settings")
def api_settings(req):
    return {**trendyol.public_settings(), **_po_settings(), "lan_ips": lan_addresses(), "bed_temps": kuyruk.bed_temps()}


@route("PUT", "/api/settings")
def api_settings_save(req):
    b = req.json()
    if isinstance(b.get("bed_temps"), dict):
        _kq(kuyruk.set_bed_temps, b["bed_temps"])
    if "po_prefix" in b:
        pre = str(b["po_prefix"] or "").strip()
        if len(pre) > 8 or not re.fullmatch(r"[\w\-#/.]*", pre):
            raise ApiError("Önek en fazla 8 karakter olmalı (harf, rakam, - # / .)")
        set_setting("po_prefix", pre)
    if "po_next" in b:
        try:
            n = int(b["po_next"])
        except (TypeError, ValueError):
            raise ApiError("Sıradaki numara bir sayı olmalı")
        if not 1 <= n <= 9_999_999:
            raise ApiError("Sıradaki numara 1 ile 9.999.999 arasında olmalı")
        set_setting("po_next", str(n))
    trendyol.save_settings(b)
    if "printers" in b:
        bambu.reload()
    return {**trendyol.public_settings(), **_po_settings(), "lan_ips": lan_addresses(), "bed_temps": kuyruk.bed_temps()}


@route("POST", "/api/trendyol/back")
def api_ty_back(req):
    """Yanlışlıkla Hazırlanıyor'a çekilen siparişleri burada Yeni'ye geri alır (pazaryerindeki durum değişmez)."""
    return trendyol.back_to_new(req.json().get("package_ids") or [])


@route("PUT", "/api/trendyol/orders/{no}/commission")
def api_ty_com_fix(req, no):
    """Siparişin gerçek komisyonunu elle düzeltme: oran (%) ya da tutar (₺). İkisi de boşsa düzeltme silinir.
    Trendyol cari hesabında ödeme hesaplanınca oradaki gerçek tutar yine önce gelir."""
    b = req.json()
    def num(k):
        v = b.get(k)
        if v in (None, ""):
            return None
        try:
            x = float(str(v).replace(",", "."))
        except ValueError:
            raise ApiError("Komisyon bir sayı olmalı")
        if x < 0 or (k == "pct" and x > 100):
            raise ApiError("Komisyon oranı 0–100 arasında olmalı")
        return round(x, 2)
    pct, amount = num("pct"), num("amount")
    if pct is None and amount is None:
        db().execute("DELETE FROM ty_com_fix WHERE order_number=?", (str(no),))
    else:
        db().execute("INSERT OR REPLACE INTO ty_com_fix(order_number, pct, amount, updated_at) VALUES(?,?,?,?)", (str(no), pct, amount, now()))
    db().commit()
    return {"ok": True, "pct": pct, "amount": amount}


@route("PUT", "/api/trendyol/notes/{no}", lock=False)
def api_ty_note(req, no):
    if not re.fullmatch(r"[\w-]{1,40}", no or ""):
        raise ApiError("Sipariş numarası geçersiz")
    return trendyol.set_note(no, (req.json() or {}).get("note"))


@route("POST", "/api/trendyol/test", lock=False)
def api_ty_test(req):
    return trendyol.test_connection()


@route("POST", "/api/trendyol/sync", lock=False)
def api_ty_sync(req):
    return trendyol.sync(manual=True)


@route("POST", "/api/trendyol/open-preview", lock=False)
def api_ty_open_preview(req):
    return trendyol.preview_open_orders()


@route("POST", "/api/trendyol/diagnose", lock=False)
def api_ty_diagnose(req):
    return trendyol.diagnose()


@route("GET", "/api/notifications/recent")
def api_notifications_recent(req):
    return notify.recent(int(req.query.get("sec") or 300))


@route("GET", "/api/push/key")
def api_push_key(req):
    return {"key": push.public_key(), "subscribers": push.count()}


@route("POST", "/api/push/subscribe")
def api_push_subscribe(req):
    b = req.json()
    try:
        push.subscribe(b.get("subscription"), b.get("ua") or "")
    except ValueError as e:
        raise ApiError(str(e))
    return {"ok": True, "subscribers": push.count()}


@route("POST", "/api/push/unsubscribe")
def api_push_unsubscribe(req):
    push.unsubscribe((req.json().get("endpoint") or ""))
    return {"ok": True}


@route("POST", "/api/push/test")
def api_push_test(req):
    t = now()
    db().execute("""INSERT INTO notifications(key,kind,level,title,body,created_at,updated_at,cleared)
                    VALUES(?, 'printer', 'info', 'Deneme bildirimi', 'Telefon bildirimleri çalışıyor.', ?, ?, 1)""", (f"test:{t}", t, t))
    db().commit()
    push.send_async()
    return {"ok": True, "subscribers": push.count()}


# ---------------------------------------------------------------- uzaktan erişim + telefon uygulaması

def _req_token(req):
    return req.h.headers.get("X-Astera-Token") or auth._cookie_token(req.h.headers)


@route("GET", "/api/auth/status")
def api_auth_status(req):
    remote = auth.is_remote(req.h.headers)
    return {"remote": remote, "authed": (not remote) or auth.check(req.h), "has_password": auth.has_password(),
            "version": app_version()}


@route("POST", "/api/auth/login", lock=False)
def api_auth_login(req):
    b = req.json()
    try:
        tok = auth.login(b.get("password") or "", b.get("name") or "", b.get("kind") or "web", auth.client_ip(req.h))
    except PermissionError as e:
        raise ApiError(str(e), 403)
    if b.get("kind") != "app":
        req.out_headers["Set-Cookie"] = auth.cookie_header(tok)
    return {"ok": True, "token": tok}


@route("POST", "/api/auth/logout")
def api_auth_logout(req):
    auth.logout(_req_token(req))
    req.out_headers["Set-Cookie"] = auth.cookie_header("", 0)
    return {"ok": True}


@route("GET", "/api/auth/settings")
def api_auth_settings(req):
    return {"has_password": auth.has_password(), "remote": auth.is_remote(req.h.headers),
            "devices": auth.devices(_req_token(req))}


@route("PUT", "/api/auth/password")
def api_auth_password(req):
    if auth.is_remote(req.h.headers):
        raise ApiError("Uzaktan erişim şifresi yalnızca ev ağından değiştirilebilir", 403)
    b = req.json()
    try:
        if b.get("clear"):
            auth.clear_password()
        else:
            auth.set_password(b.get("password"), b.get("current"))
    except ValueError as e:
        raise ApiError(str(e))
    return {"ok": True, "has_password": auth.has_password(), "devices": auth.devices()}


@route("DELETE", "/api/auth/devices/{did}")
def api_auth_revoke(req, did):
    try:
        auth.revoke(did)
    except ValueError as e:
        raise ApiError(str(e))
    return {"ok": True, "devices": auth.devices(_req_token(req))}


@route("GET", "/api/app/feed", lock=False)
def api_app_feed(req):
    """Telefon uygulamasının arka plan servisi: `after`dan yeni telefon bildirimlerini bekler (en çok `wait` sn).
    after yok/-1 → yalnızca son kimliği döner (ilk bağlanışta eski bildirimleri yağdırmasın)."""
    init = "after" not in req.query or req.query.get("after") in ("", "-1")
    after = 0 if init else int(req.query["after"])
    wait = max(0, min(int(req.query.get("wait") or 0), 50))
    prefixes = notify.PUSH_PREFIXES + ("test:",)
    where = " OR ".join("key LIKE ?" for _ in prefixes)
    args = [p + "%" for p in prefixes]
    end = time.time() + wait
    while True:
        with DB_LOCK:
            last = db().execute("SELECT COALESCE(MAX(id),0) FROM notifications").fetchone()[0]
            rows = [] if init else db().execute(
                f"""SELECT id, key, kind, level, title, body, action, created_at FROM notifications
                    WHERE id>? AND ({where}) AND created_at>=? ORDER BY id LIMIT 10""",
                [after] + args + [int(time.time()) - 3600]).fetchall()
        if rows or init or time.time() >= end:
            break
        time.sleep(2)
    items = [{**dict(r), "action": json.loads(r["action"]) if r["action"] else None} for r in rows]
    return {"last": last, "items": items}


@route("GET", "/api/notifications")
def api_notifications(req):
    notify.tick()
    d = notify.items()
    # menüdeki sipariş rozeti: pazar yeri başına "Yeni" durumundaki paket sayısı (hb: Hepsiburada bağlanınca dolacak)
    # istemci, Siparişler sayfasını en son açtığı andan sonra gelenleri sayar
    d["orders_new"] = {
        "ty": [r[0] for r in db().execute("""SELECT COALESCE(package_id, order_number) k FROM ty_lines WHERE ty_status IN ('Created','Awaiting')
                                             GROUP BY k ORDER BY MAX(order_date) DESC LIMIT 300""")],
        "hb": [],
    }
    return d


@route("POST", "/api/notifications/{nid}/dismiss")
def api_notification_dismiss(req, nid):
    notify.dismiss(int(nid))
    return {"ok": True}


@route("POST", "/api/notifications/{nid}/resolve")
def api_notification_resolve(req, nid):
    notify.resolve(int(nid))
    return {"ok": True}


@route("POST", "/api/notifications/resolve-all")
def api_notification_resolve_all(req):
    notify.resolve()
    return {"ok": True}


@route("POST", "/api/printers/elegoo-test")
def api_elegoo_test(req):
    ip = (req.json().get("ip") or "").strip()
    if not re.fullmatch(r"[0-9]{1,3}(\.[0-9]{1,3}){3}", ip):
        raise ApiError("Geçerli bir IP adresi girin (ör. 192.168.1.60)")
    return bambu.sdcp_test(ip)


@route("GET", "/api/bambu")
def api_bambu(req):
    snap = bambu.snapshot()
    printers = []
    models = {c["name"]: c.get("model") or "" for c in bambu.configs() if c.get("kind") == "bambu"}
    for p in snap["printers"]:
        p = dict(p)
        if p.get("name") in models:
            try:
                p["alert"] = hata.describe(p, models[p["name"]])   # duraklama / hata penceresi (her cihazda aynı)
            except Exception as e:  # noqa
                print("Hata açıklama:", e)
            p["model"] = models[p["name"]]
        if p.get("error_code") or p.get("state") == "FAILED":
            # Üst bardaki kırmızı ışık: kullanıcı bildirimi "gördüm" dediyse yanıp sönmeyi bırakır (hata sürdükçe kırmızı kalır)
            n = db().execute("SELECT id, resolved_at, resolved_by FROM notifications WHERE key=? ORDER BY id DESC LIMIT 1",
                             (f"perr:{p.get('name')}:{p.get('file') or ''}",)).fetchone()
            if n:
                p["err_nid"] = n["id"] if n["resolved_at"] is None else None
                p["err_ack"] = n["resolved_by"] == "user"
        printers.append(p)
    return {**snap, "printers": printers}


@route("POST", "/api/bambu/alert/dismiss")
def api_bambu_alert_dismiss(req):
    """"Gördüm": uyarı tüm cihazlarda kapanır (yazıcı aynı sebeple yeniden durursa yine açılır)."""
    aid = str(req.json().get("id") or "")[:400]
    if aid:
        hata.dismiss(aid)
    return {"ok": True}


def _bambu_cfg(name):
    c = next((x for x in bambu.configs() if x["name"] == name), None)
    if not c:
        raise ApiError("Bambu yazıcı bulunamadı")
    return c


PF_DIRS = ("/", "/cache/")


@route("GET", "/api/bambu/onprinter")
def api_bambu_onprinter(req):
    """Panel'in yazıcılara yüklediği tabla dosyaları (plaka id): yeniden yüklenmez."""
    return {"printers": kuyruk.on_printer()}


@route("GET", "/api/bambu/files", lock=False)
def api_bambu_files(req):
    """Yazıcının hafıza kartındaki baskı dosyaları (kök ve cache/)."""
    cfg = _bambu_cfg(req.query.get("printer") or "")
    try:
        f = bambu._ftps(cfg["ip"], cfg["code"])
    except Exception as e:  # noqa
        raise ApiError(f"Yazıcıya bağlanılamadı: {e}")
    items = []
    try:
        for d in PF_DIRS:
            for x in kuyruk.ftp_list(f, d):
                if x["name"].lower().endswith((".3mf", ".gcode")):
                    items.append({**x, "dir": d})
    finally:
        try:
            f.quit()
        except Exception:  # noqa
            pass
    with DB_LOCK:
        plates = {r["id"]: r for r in db().execute(
            "SELECT pp.id, pp.qty, pp.model, pp.product_id, p.name, p.thumbnail FROM product_plates pp LEFT JOIN products p ON p.id = pp.product_id")}
        names = {x["name"] for x in items}
        used = kuyruk._pf_used().get(cfg["name"], {})
        gone = [n for n in used if n not in names]
    if gone:
        kuyruk._pf_touch(cfg["name"], None, drop=gone)
    for x in items:
        m = kuyruk._PF_RX.match(x["name"])
        pl = plates.get(int(m.group(1))) if m else None
        x["ours"] = x["name"].startswith("astera_")
        x["used_at"] = used.get(x["name"])
        if pl:
            x.update({"plate_id": pl["id"], "product_id": pl["product_id"], "product": pl["name"], "thumbnail": pl["thumbnail"], "qty": pl["qty"]})
    items.sort(key=lambda x: (not x["ours"], -(x.get("used_at") or 0), x["name"]))
    return {"printer": cfg["name"], "items": items, "total": sum(x["size"] or 0 for x in items), "keep": kuyruk.KEEP_FILES}


@route("POST", "/api/bambu/files/delete", lock=False)
def api_bambu_files_delete(req):
    b = req.json()
    cfg = _bambu_cfg(b.get("printer"))
    d, names = b.get("dir") or "/", b.get("names") or ([b["name"]] if b.get("name") else [])
    if d not in PF_DIRS or not names or any("/" in str(n) or not str(n).lower().endswith((".3mf", ".gcode")) for n in names):
        raise ApiError("Geçersiz dosya")
    try:
        f = bambu._ftps(cfg["ip"], cfg["code"])
    except Exception as e:  # noqa
        raise ApiError(f"Yazıcıya bağlanılamadı: {e}")
    ok, bad = [], []
    try:
        for n in names:
            try:
                f.delete(d + n)
                ok.append(n)
            except Exception:  # noqa
                bad.append(n)
    finally:
        try:
            f.quit()
        except Exception:  # noqa
            pass
    if ok:
        kuyruk._pf_touch(cfg["name"], None, drop=ok)
    return {"deleted": ok, "failed": bad}


@route("GET", "/api/bambu/slots")
def api_bambu_slots(req):
    """AMS yuvalarında hangi makara takılı (kullanıcı girer): {yazıcı: {"0": makara_id, …}}."""
    try:
        slots = json.loads(get_setting("ams_slots", "{}") or "{}")
    except ValueError:
        slots = {}
    return {"slots": slots, "last": kuyruk.ams_last()}


@route("PUT", "/api/bambu/slots")
def api_bambu_slots_put(req):
    b = req.json()
    name, tray = str(b.get("printer") or "")[:80], b.get("tray")
    try:
        tray = int(tray)
    except (TypeError, ValueError):
        raise ApiError("Yuva geçersiz")
    if not name or not 0 <= tray <= 15:
        raise ApiError("Yuva geçersiz")
    try:
        cur = json.loads(get_setting("ams_slots", "{}") or "{}")
    except ValueError:
        cur = {}
    m = cur.setdefault(name, {})
    sid = b.get("spool_id")
    if sid in (None, "", 0):
        m.pop(str(tray), None)
    else:
        if not db().execute("SELECT 1 FROM spools WHERE id=?", (int(sid),)).fetchone():
            raise ApiError("Makara bulunamadı")
        for k in [k for k, v in m.items() if v == int(sid)]:   # bir makara aynı anda tek yuvada
            m.pop(k, None)
        m[str(tray)] = int(sid)
    set_setting("ams_slots", json.dumps(cur))
    # "en son takılı renk" de bu makaranın rengi olsun (elle seçim en günceli)
    last = kuyruk.ams_last()
    lm = last.setdefault(name, {})
    sp = db().execute("SELECT color_hex, material FROM spools WHERE id=?", (int(sid),)).fetchone() if sid not in (None, "", 0) else None
    if sp and sp["color_hex"]:
        lm[str(tray)] = {"c": sp["color_hex"][:7].upper(), "ty": sp["material"] or "PLA", "rep": bambu.tray_colors(name).get(tray), "t": now()}
    else:
        lm.pop(str(tray), None)
    set_setting("ams_last", json.dumps(last))
    return {"slots": cur, "last": last}


BAMBU_CMDS = {
    "pause": lambda v: {"print": {"command": "pause", "param": ""}},
    "resume": lambda v: {"print": {"command": "resume", "param": ""}},
    "stop": lambda v: {"print": {"command": "stop", "param": ""}},
    "light": lambda v: {"system": {"command": "ledctrl", "led_node": "chamber_light", "led_mode": "on" if v else "off",
                                   "led_on_time": 500, "led_off_time": 500, "loop_times": 0, "interval_time": 0}},
    "speed": lambda v: {"print": {"command": "print_speed", "param": str(max(1, min(4, int(v or 2))))}},
    # sıcaklık ve fanlar G-code satırıyla (Bambu Handy'deki ayarların aynısı)
    "nozzle": lambda v: _gline(f"M104 S{max(0, min(300, int(v or 0)))}"),
    "bed": lambda v: _gline(f"M140 S{max(0, min(120, int(v or 0)))}"),
    "chamber": lambda v: _gline(f"M141 S{max(0, min(65, int(v or 0)))}"),
    "fan_part": lambda v: _gline(f"M106 P1 S{round(max(0, min(100, int(v or 0))) * 2.55)}"),
    "fan_aux": lambda v: _gline(f"M106 P2 S{round(max(0, min(100, int(v or 0))) * 2.55)}"),
    "fan_chamber": lambda v: _gline(f"M106 P3 S{round(max(0, min(100, int(v or 0))) * 2.55)}"),
    "home": lambda v: _gline("G28"),
    "marker": lambda v: {"xcam": {"command": "xcam_control_set", "module_name": "buildplate_marker_detector", "control": bool(v), "enable": bool(v), "print_halt": True}},
}
IDLE_ONLY = {"home"}


def _gline(g):
    return {"print": {"command": "gcode_line", "param": g + "\n"}}


@route("POST", "/api/bambu/cmd", lock=False)
def api_bambu_cmd(req):
    """Yazıcıya tek komut: duraklat / devam / iptal / ışık / hız. Yanıtı beklenir."""
    b = req.json()
    name, cmd = str(b.get("printer") or ""), str(b.get("cmd") or "")
    if cmd not in BAMBU_CMDS:
        raise ApiError("Bilinmeyen komut")
    w = bambu._threads.get(name)
    if not w or not hasattr(w, "command"):
        raise ApiError("Yazıcının Bambu bağlantısı yok")
    if cmd == "stop" and b.get("confirm") is not True:
        raise ApiError("İptal için onay gerekli")
    if cmd in IDLE_ONLY and (bambu._status.get(name) or {}).get("state") in ("RUNNING", "PREPARE", "PAUSE"):
        raise ApiError("Baskı sürerken yapılamaz")
    r = w.command(BAMBU_CMDS[cmd](b.get("value")), timeout=12)
    if r is None:
        raise ApiError("Yazıcı yanıt vermedi")
    if str(r.get("result", "success")).lower() not in ("success", "ok"):
        raise ApiError(f"Yazıcı reddetti: {r.get('reason') or r.get('result')}")
    st = bambu._status.get(name)
    if st is not None and cmd == "light":
        st["light"] = "on" if b.get("value") else "off"
    if st is not None and cmd == "speed":
        st["speed"] = max(1, min(4, int(b.get("value") or 2)))
    return {"ok": True}


def _num(v, k=1):
    try:
        return round(float(v) * k)
    except (TypeError, ValueError):
        return None


@route("GET", "/api/bambu/detail", lock=False)
def api_bambu_detail(req):
    """Yazıcının ayrıntılı anlık durumu (detay penceresi): sıcaklıklar, fanlar, AMS, baskı, sağlık."""
    name = req.query.get("printer") or ""
    w = bambu._threads.get(name)
    if not w or not hasattr(w, "state"):
        raise ApiError("Yazıcının Bambu bağlantısı yok")
    s, st = dict(w.state), bambu._status.get(name) or {}
    fan = lambda k: None if s.get(k) in (None, "") else round(_num(s.get(k)) / 15 * 100)   # yazıcı 0–15 ölçeğinde verir
    ams = []
    for u in (st.get("ams") or [])[:4]:
        ams.append({"id": u.get("id"), "humidity": _num(u.get("humidity")), "temp": _num(u.get("temp")),
                    "trays": [{**t, "remain": _num(t.get("remain")) if _num(t.get("remain")) is not None and _num(t.get("remain")) >= 0 else None} for t in u.get("trays") or []]})
    return {
        "name": name, "state": st.get("state"), "online": st.get("online"), "percent": st.get("percent"), "remaining_min": st.get("remaining_min"),
        "layer": st.get("layer"), "total_layers": st.get("total_layers"), "file": st.get("file"), "stg": st.get("stg"), "error_code": st.get("error_code"),
        "speed": st.get("speed"), "light": st.get("light"), "temps": st.get("temps"),
        "nozzle": _num(s.get("nozzle_temper")), "nozzle_t": _num(s.get("nozzle_target_temper")), "bed": _num(s.get("bed_temper")), "bed_t": _num(s.get("bed_target_temper")),
        "chamber": _num(s.get("chamber_temper")) if _num(s.get("chamber_temper")) else None,
        "fans": {"part": fan("cooling_fan_speed"), "aux": fan("big_fan1_speed"), "chamber": fan("big_fan2_speed"), "heatbreak": fan("heatbreak_fan_speed")},
        "nozzle_diameter": s.get("nozzle_diameter"), "nozzle_type": s.get("nozzle_type"), "wifi": s.get("wifi_signal"),
        "sdcard": s.get("sdcard"), "ams": ams, "tray_now": st.get("tray_now"), "hms": st.get("hms") or [],
        "marker": s.get("xcam_marker"), "auto_skip": st.get("auto_skip"),
        "model": next((c.get("model") for c in bambu.configs() if c["name"] == name), None),
    }


@route("GET", "/api/bambu/camera", lock=False)
def api_bambu_camera(req):
    """Kamera yalnız istenince açılır (start=1), 20 sn sonra kendiliğinden kapanır. Son kare base64."""
    r = bambu.camera(req.query.get("printer") or "", start=req.query.get("start") == "1", seconds=20)
    if r.get("jpg"):
        r["jpg"] = base64.b64encode(r["jpg"]).decode()
    return r


@route("POST", "/api/bambu/resume", lock=False)
def api_bambu_resume(req):
    """Duraklatılan baskıyı yazıcıda devam ettirir (MQTT "resume")."""
    b = req.json()
    name = str(b.get("printer") or "")
    w = bambu._threads.get(name)
    if not w or not hasattr(w, "command"):
        raise ApiError("Yazıcının Bambu bağlantısı yok")
    if (bambu._status.get(name) or {}).get("state") != "PAUSE":
        raise ApiError("Yazıcı duraklatılmış değil")
    sw = None
    if b.get("swapped"):      # "taktım, devam et": takılan makara yuva kaydına işlenir (yazıcı kabul edince)
        st = next((p for p in bambu.snapshot()["printers"] if p.get("name") == name), None)
        try:
            sw = st and (hata.describe(st, next((c.get("model") or "" for c in bambu.configs() if c["name"] == name), "")) or {}).get("swap")
        except Exception as e:  # noqa
            print("Renk değişimi:", e)
    r = w.command({"print": {"command": "resume", "param": ""}}, timeout=12)
    if r is None:
        raise ApiError("Yazıcı yanıt vermedi; ekranından devam ettirin")
    if str(r.get("result", "success")).lower() not in ("success", "ok"):
        raise ApiError(f"Yazıcı devam komutunu reddetti: {r.get('reason') or r.get('result')}")
    if sw and sw.get("items"):
        rep = {u["id"] * 4 + t["id"]: t.get("color") for u in st.get("ams") or [] for t in u.get("trays") or [] if isinstance(u.get("id"), int) and isinstance(t.get("id"), int)}
        for x in sw["items"]:
            if isinstance(x["tray"], int):
                kuyruk.set_loaded(name, x["tray"], x["in"], rep)
    return {"ok": True}


@route("POST", "/api/bambu/adopt")
def api_bambu_adopt(req):
    try:
        return bambu.adopt(str(req.json().get("printer") or ""))
    except ValueError as e:
        raise ApiError(str(e))


@route("POST", "/api/bambu/events/{eid}/dismiss")
def api_bambu_dismiss(req, eid):
    bambu.dismiss_event(unquote(eid))
    return {"ok": True}


# ---------------------------------------------------------------- Trendyol ürünleri

def _ty_index():
    """barkod / stok kodu (küçük harf) → Trendyol ürünü"""
    idx = {}
    for r in db().execute("SELECT * FROM ty_products"):
        d = dict(r)
        d["images"] = json.loads(d["images"] or "[]")
        for k in (d["barcode"], d["stock_code"]):
            if k:
                idx.setdefault(k.strip().lower(), d)
    return idx


def _ty_for(prow, idx):
    for c in split_codes(prow["barcodes"]):
        if c in idx:
            return idx[c]
    return None


IMG_HOSTS = re.compile(r"^https://([a-z0-9-]+\.)*(dsmcdn\.com|trendyol\.com|trendyol-img\.com)/", re.I)


def download_image(url):
    """Trendyol görselini indirip uploads'a kaydeder (yalnızca Trendyol'un görsel sunucuları)."""
    test_base = os.environ.get("ATOLYE_TY_BASE")   # test sunucusu
    if not IMG_HOSTS.match(url or "") and not (test_base and (url or "").startswith(test_base)):
        raise ApiError("Görsel adresi Trendyol'a ait değil")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Astera"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            raw = r.read(8 * 1024 * 1024 + 1)
    except Exception as e:
        raise ApiError(f"Görsel indirilemedi: {e}")
    if len(raw) > 8 * 1024 * 1024:
        raise ApiError("Görsel çok büyük")
    ext = "png" if "png" in ctype else "webp" if "webp" in ctype else "jpg"
    return save_image_bytes(raw, ext)


def apply_ty_products():
    """Eşleşen ürünlere Trendyol fiyatını, komisyonunu, başlığını yazar; görseli olmayanlara ilk görseli indirir.
    Kilit sadece veritabanı işlerinde tutulur; indirme kilitsiz yapılır."""
    with DB_LOCK:
        idx = _ty_index()
        need_img, n = [], 0
        for p in db().execute("SELECT id, barcodes, thumbnail FROM products WHERE archived=0").fetchall():
            ty = _ty_for(p, idx)
            if not ty:
                continue
            n += 1
            db().execute("""UPDATE products SET sale_price=COALESCE(?, sale_price), ty_commission=?, ty_title=?, ty_url=?, ty_barcode=?
                            WHERE id=?""", (ty["sale_price"], ty["commission"], ty["title"], ty["url"], ty["barcode"], p["id"]))
            if not p["thumbnail"] and ty["images"]:
                need_img.append((p["id"], ty["images"][0]))
        db().commit()
    got = 0
    for pid, url in need_img:
        try:
            u = download_image(url)
        except ApiError:
            continue
        with DB_LOCK:
            db().execute("UPDATE products SET thumbnail=? WHERE id=? AND (thumbnail IS NULL OR thumbnail='')", (u, pid))
            db().commit()
        got += 1
    return {"matched": n, "images": got}


# ---------------------------------------------------------------- Buybox

def buybox_payload():
    pmap = {}
    for p in db().execute(f"SELECT id, {PNAME} name, thumbnail, barcodes, ty_barcode, category, sale_price FROM products p WHERE archived=0"):
        for c in split_codes(p["barcodes"]) + split_codes(p["ty_barcode"]):
            pmap.setdefault(c, dict(p))
    tys = {r["barcode"]: dict(r) for r in db().execute("SELECT barcode, title, images, url, commission, sale_price FROM ty_products")}
    hist = {}
    for r in db().execute("SELECT * FROM ty_buybox_log WHERE at>=? ORDER BY at DESC", (now() - 30 * 86400,)):
        h = hist.setdefault(r["barcode"], [])
        if len(h) < 8:
            h.append({"at": r["at"], "order": r["buybox_order"], "buybox": r["buybox_price"], "second": r["second_price"], "ours": r["our_price"]})
    items = []
    for r in db().execute("SELECT * FROM ty_buybox WHERE multi=1 OR buybox_order>1"):
        ty = tys.get(r["barcode"]) or {}
        p = pmap.get(r["barcode"].lower())
        imgs = json.loads(ty.get("images") or "[]")
        ours, bb, order = r["our_price"], r["buybox_price"], r["buybox_order"]
        if order == 1:
            status = "win"
        elif bb is not None and ours is not None and bb < ours - 0.009:
            status = "cheaper"      # rakip bizden ucuza buybox'ta
        else:
            status = "other"        # buybox başkasında ama fiyat farkı değil (satıcı puanı / kargo vb.)
        items.append({"barcode": r["barcode"], "title": ty.get("title"), "image": imgs[0] if imgs else None, "url": ty.get("url"),
                      "product_id": p["id"] if p else None, "name": p["name"] if p else (ty.get("title") or r["barcode"]),
                      "thumbnail": (p or {}).get("thumbnail") or (imgs[0] if imgs else None), "category": (p or {}).get("category"),
                      "commission": ty.get("commission"), "order": order, "ours": ours, "buybox": bb,
                      "second": r["second_price"], "third": r["third_price"], "status": status,
                      "diff": round(ours - bb, 2) if ours is not None and bb is not None else None,
                      "checked_at": r["checked_at"], "changed_at": r["changed_at"], "lost_since": r["lost_since"],
                      "history": hist.get(r["barcode"], [])})
    rank = {"cheaper": 0, "other": 1, "win": 2}
    items.sort(key=lambda x: (rank[x["status"]], -(x["diff"] or 0), x["name"].lower()))
    return {"items": items, "checked_at": int(get_setting("ty_buybox_sync", "0") or 0), "error": get_setting("ty_buybox_error", "") or "",
            "every_min": trendyol.BUYBOX_EVERY // 60, "enabled": get_setting("ty_enabled", "0") == "1",
            "configured": bool(get_setting("ty_seller_id", "") and get_setting("ty_api_key", ""))}


@route("GET", "/api/trendyol/buybox")
def api_buybox(req):
    return buybox_payload()


@route("POST", "/api/trendyol/buybox/check", lock=False)
def api_buybox_check(req):
    # Trendyol'a onlarca istek atabilir: kilidi tutmadan çalışır, veritabanı işleri kendi içinde kilitli
    try:
        res = trendyol.check_buybox()
    except trendyol.TrendyolError as e:
        raise ApiError(str(e))
    with DB_LOCK:
        notify.tick(force=True)
        db().commit()
        return {**buybox_payload(), "result": res}


# ---------------------------------------------------------------- termin profilleri
# Profil: ürün → gün. Uygulanınca profildeki ürünlerin Trendyol'daki bütün barkodlarına (varyantlar) o termin gönderilir.

def _tm_products():
    """Trendyol'da karşılığı olan ürünler: id → {ty barkodları, Trendyol'daki termin(ler)}."""
    ty = {r["barcode"].lower(): r for r in db().execute("SELECT barcode, delivery, title, on_sale, archived FROM ty_products WHERE barcode<>''")}
    out = {}
    for r in db().execute("SELECT id, barcodes FROM products WHERE COALESCE(archived,0)=0"):
        bcs = [ty[c]["barcode"] for c in split_codes(r["barcodes"]) if c in ty]
        if bcs:
            # arşivdeki ilanlar termin hesabına ve gönderime girmez (satışta değiller); hepsi arşivdeyse yine de gösterilir
            act = [b for b in bcs if not ty[b.lower()]["archived"]] or bcs
            ds = sorted({ty[b.lower()]["delivery"] for b in act if ty[b.lower()]["delivery"] is not None})
            out[r["id"]] = {"barcodes": act, "delivery": ds,
                            "by": [{"barcode": b, "delivery": ty[b.lower()]["delivery"], "title": ty[b.lower()]["title"],
                                    "on_sale": ty[b.lower()]["on_sale"], "archived": ty[b.lower()]["archived"]} for b in bcs]}
    return out


def _tm_row(r):
    d = dict(r)
    try:
        d["items"] = {int(k): int(v) for k, v in json.loads(r["items"] or "{}").items()}
    except (ValueError, TypeError):
        d["items"] = {}
    return d


@route("GET", "/api/termin")
def api_termin(req):
    tp = _tm_products()
    profs = [_tm_row(r) for r in db().execute("SELECT * FROM tm_profiles ORDER BY id")]
    for p in profs:
        p["items"] = {k: v for k, v in p["items"].items() if k in tp}   # silinmiş / Trendyol'da olmayan ürünler düşer
        p["changes"] = sum(1 for k, v in p["items"].items() if tp[k]["delivery"] != [v])
    return {"profiles": profs, "products": {str(k): v for k, v in tp.items()}, "active": int(get_setting("tm_active", "0") or 0),
            "write": trendyol.write_enabled(), "products_sync": int(get_setting("ty_products_sync", "0") or 0), "ext": _tm_ext()}


@route("POST", "/api/termin/profiles")
def api_termin_save(req):
    b = req.json()
    name = str(b.get("name") or "").strip()[:40]
    if not name:
        raise ApiError("Profil adı boş olamaz")
    items = {}
    for k, v in (b.get("items") or {}).items():
        try:
            d = int(v)
        except (TypeError, ValueError):
            raise ApiError("Gün sayısı tam sayı olmalı")
        if not 0 <= d <= 30:
            raise ApiError("Termin 0–30 gün arasında olmalı")
        items[str(int(k))] = d
    color = str(b.get("color") or "")[:16] or None
    if b.get("id"):
        db().execute("UPDATE tm_profiles SET name=?, color=?, items=?, updated_at=? WHERE id=?",
                     (name, color, json.dumps(items), now(), int(b["id"])))
        pid = int(b["id"])
    else:
        pid = db().execute("INSERT INTO tm_profiles(name, color, items, created_at, updated_at) VALUES(?,?,?,?,?)",
                           (name, color, json.dumps(items), now(), now())).lastrowid
    db().commit()
    return _tm_row(db().execute("SELECT * FROM tm_profiles WHERE id=?", (pid,)).fetchone())


@route("POST", "/api/termin/profiles/from-current")
def api_termin_from_current(req):
    """Trendyol'daki şu anki terminlerden profil. Varyantların terminleri farklıysa en sık olan (eşitse uzun olan) alınır."""
    b = req.json()
    tp = _tm_products()
    items = {}
    with_bc = {}
    for x in db().execute("SELECT barcode, delivery FROM ty_products WHERE delivery IS NOT NULL"):
        with_bc[x["barcode"]] = x["delivery"]
    for pid, v in tp.items():
        ds = [with_bc[bc] for bc in v["barcodes"] if with_bc.get(bc) is not None]
        if ds:
            items[str(pid)] = max(set(ds), key=lambda d: (ds.count(d), d))
    if not items:
        raise ApiError("Trendyol'da termini bilinen ürün yok; önce terminleri yenile")
    name = str(b.get("name") or "").strip()[:40] or time.strftime("Şu anki terminler %d.%m")
    pid = db().execute("INSERT INTO tm_profiles(name, color, items, created_at, updated_at) VALUES(?,?,?,?,?)",
                       (name, str(b.get("color") or "")[:16] or None, json.dumps(items), now(), now())).lastrowid
    if not int(get_setting("tm_active", "0") or 0):
        set_setting("tm_active", str(pid))   # Trendyol'daki hâli zaten bu: etkin profil o olsun
        db().execute("UPDATE tm_profiles SET applied_at=? WHERE id=?", (now(), pid))
    db().commit()
    return _tm_row(db().execute("SELECT * FROM tm_profiles WHERE id=?", (pid,)).fetchone())


TM_EXT_KEEP = 7 * 86400


def _tm_ext():
    try:
        L = json.loads(get_setting("tm_ext_changes", "[]") or "[]")
    except ValueError:
        L = []
    return [x for x in L if now() - int(x.get("t") or 0) < TM_EXT_KEEP]


def on_delivery_change(changes):
    """trendyol.sync_products: Trendyol'da panel dışında değişen terminler (kilit altında değil)."""
    with DB_LOCK:
        names = {}
        for r in db().execute("SELECT id, name, barcodes FROM products WHERE COALESCE(archived,0)=0"):
            for c in split_codes(r["barcodes"]):
                names[c] = (r["id"], r["name"])
        t = now()
        seen = {}
        for c in changes:
            pid, nm = names.get(c["barcode"].lower(), (None, c["title"]))
            k = pid or c["barcode"]
            if k in seen:
                continue
            seen[k] = {"pid": pid, "name": nm, "old": c["old"], "new": c["new"], "t": t, "n": sum(1 for d in changes if names.get(d["barcode"].lower(), (None,))[0] == pid) if pid else 1}
        L = [x for x in _tm_ext() if (x.get("pid") or x.get("name")) not in seen] + list(seen.values())
        set_setting("tm_ext_changes", json.dumps(L[-60:], ensure_ascii=False))
        v = list(seen.values())
        if len(v) == 1:
            title, body = "Trendyol'da termin değişti", f"{v[0]['name']}: {v[0]['old']} → {v[0]['new']} gün (panelden yapılmadı)"
        else:
            title = f"Trendyol'da {len(v)} ürünün termini değişti"
            body = ", ".join(f"{x['name']} {x['old']}→{x['new']}" for x in v[:4]) + (f" ve {len(v) - 4} ürün daha" if len(v) > 4 else "") + " · panelden yapılmadı"
        notify._upsert(f"tmext:{t}", "trendyol", "warn", title, body, {"t": "go", "href": "#/termin"})
        db().commit()


@route("POST", "/api/termin/ext/clear")
def api_termin_ext_clear(req):
    req.json()   # gövdeyi oku: okunmazsa aynı bağlantıdaki sonraki istek bozulur
    set_setting("tm_ext_changes", "[]")
    db().commit()
    return {"ok": True}


@route("DELETE", "/api/termin/profiles/{tid}")
def api_termin_delete(req, tid):
    db().execute("DELETE FROM tm_profiles WHERE id=?", (int(tid),))
    if int(get_setting("tm_active", "0") or 0) == int(tid):
        set_setting("tm_active", "0")
    db().commit()
    return {"ok": True}


@route("POST", "/api/termin/profiles/{tid}/apply", lock=False)
def api_termin_apply(req, tid):
    """Profildeki ürünlerin terminlerini Trendyol'a gönderir. Yalnız değişenler gönderilir (all=true ise hepsi)."""
    b = req.json()
    with DB_LOCK:
        r = db().execute("SELECT * FROM tm_profiles WHERE id=?", (int(tid),)).fetchone()
        if not r:
            raise ApiError("Profil bulunamadı", 404)
        prof, tp = _tm_row(r), _tm_products()
        names = {x["id"]: x["name"] for x in db().execute("SELECT id, name FROM products")}
        cur = {x["barcode"]: x["delivery"] for x in db().execute("SELECT barcode, delivery FROM ty_products")}
    pairs, owner = [], {}
    for pid, days in prof["items"].items():
        for bc in (tp.get(pid) or {}).get("barcodes", []):
            if b.get("all") or cur.get(bc) != days:
                pairs.append((bc, days))
                owner[bc] = pid
    if not pairs:
        with DB_LOCK:
            set_setting("tm_active", str(prof["id"]))
            db().execute("UPDATE tm_profiles SET applied_at=? WHERE id=?", (now(), prof["id"]))
            db().commit()
        return {"sent": 0, "ok": [], "failed": [], "pending": 0, "products": 0}
    try:
        res = trendyol.set_delivery_bulk(pairs)
    except trendyol.TrendyolError as e:
        raise ApiError(str(e), 502)
    with DB_LOCK:
        if res["ok"] or not res["failed"]:   # kısmen reddedilse de profil uygulanmış sayılır; reddedilenler ayrıca listelenir
            set_setting("tm_active", str(prof["id"]))
        db().execute("UPDATE tm_profiles SET applied_at=? WHERE id=?", (now(), prof["id"]))
        db().commit()
    res["failed"] = [dict(f, product=names.get(owner.get(f["barcode"]))) for f in res["failed"]]
    res["products"] = len({owner[b] for b in res["ok"]})
    return res


@route("GET", "/api/trendyol/products")
def api_ty_products(req):
    idx_rows = [dict(r) for r in db().execute("SELECT * FROM ty_products ORDER BY main_id, title")]
    matched = {}
    for p in db().execute("SELECT id, barcodes, name || COALESCE(' — ' || NULLIF(variant_label,''), '') name FROM products WHERE archived=0"):
        for c in split_codes(p["barcodes"]):
            matched.setdefault(c, {"id": p["id"], "name": p["name"]})
    items = []
    for r in idx_rows:
        r["images"] = json.loads(r["images"] or "[]")
        m = matched.get((r["barcode"] or "").lower()) or matched.get((r["stock_code"] or "").lower())
        r["product_id"], r["product_name"] = (m["id"], m["name"]) if m else (None, None)
        items.append(r)
    # aynı ana ürünün sistemde zaten olan bir rengi varsa: yeni renkler onun varyant grubuna eklenecek
    have = {}
    for r in items:
        if r["product_id"] and r["main_id"]:
            have.setdefault(r["main_id"], {"id": r["product_id"], "name": r["product_name"]})
    for r in items:
        r["join"] = have.get(r["main_id"]) if not r["product_id"] and r["main_id"] else None
    return {"items": items, "last_sync": int(get_setting("ty_products_sync", "0") or 0),
            "error": get_setting("ty_products_error", "") or ""}


@route("POST", "/api/trendyol/products/sync")
def api_ty_products_sync(req):
    return trendyol.sync_products()


@route("GET", "/api/products/{pid}/trendyol")
def api_product_ty(req, pid):
    p = db().execute("SELECT barcodes FROM products WHERE id=?", (int(pid),)).fetchone()
    if not p:
        raise ApiError("Ürün bulunamadı", 404)
    ty = _ty_for(p, _ty_index())
    return ty or {}


@route("POST", "/api/trendyol/image")
def api_ty_image(req):
    url = (req.json().get("url") or "").strip()
    known = any(url in json.loads(r["images"] or "[]") for r in db().execute("SELECT images FROM ty_products"))
    if not known:
        raise ApiError("Bu görsel Trendyol ürünlerinizde yok")
    return {"url": download_image(url)}


@route("POST", "/api/trendyol/products/import")
def api_ty_import(req):
    """Seçilen Trendyol ürünlerini yeni ürün olarak ekler. Aynı ana ürünün (productMainId) renkleri
    tek varyant grubunda toplanır. Ad Trendyol başlığıdır; gram ve filament sonra girilir."""
    b = req.json()
    codes = [str(c) for c in (b.get("barcodes") or [])][:200]
    cat = b.get("category") if b.get("category") in {c["name"] for c in get_categories()} else None
    rows = [dict(r) for r in db().execute(
        f"SELECT * FROM ty_products WHERE barcode IN ({','.join('?' * len(codes))})", codes)] if codes else []
    if not rows:
        raise ApiError("Seçili Trendyol ürünü bulunamadı")
    existing = set()
    for p in db().execute("SELECT barcodes FROM products WHERE archived=0"):
        existing.update(split_codes(p["barcodes"]))
    groups = {}
    for r in rows:
        if r["barcode"].lower() in existing:
            continue
        groups.setdefault(r["main_id"] or r["barcode"], []).append(r)
    # sistemde aynı ana ürünün (productMainId) bir rengi zaten varsa onun grubuna katıl
    code_pid = {}
    for p in db().execute("SELECT id, barcodes, group_id, variant_label FROM products WHERE archived=0"):
        for c in split_codes(p["barcodes"]):
            code_pid.setdefault(c, p)
    joins = {}
    for mid in [k for k in groups if k]:
        for sib in db().execute("SELECT barcode, stock_code, color FROM ty_products WHERE main_id=?", (mid,)):
            p = code_pid.get((sib["barcode"] or "").lower()) or code_pid.get((sib["stock_code"] or "").lower())
            if p:
                gid = p["group_id"] or p["id"]
                if not p["group_id"]:
                    db().execute("UPDATE products SET group_id=?, variant_label=COALESCE(NULLIF(variant_label,''), ?) WHERE id=?",
                                 (gid, (sib["color"] or "").strip() or "#1", p["id"]))
                joins[mid] = gid
                break
    t, created = now(), []
    for key, members in groups.items():
        gid = joins.get(key)
        multi = len(members) > 1 or gid is not None
        for r in members:
            variant = (r["color"] or "").strip() if multi else None
            cur = db().execute(
                """INSERT INTO products(name, print_type, category, set_size, barcodes, sale_price, ty_commission, ty_title, ty_url, ty_barcode,
                                        variant_label, stock, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                ((r["title"] or r["barcode"]).strip()[:120], "FDM", cat, 1, r["barcode"], r["sale_price"], r["commission"], r["title"],
                 r["url"], r["barcode"], variant or (f"#{len(created) + 1}" if multi else None), 0, t, t))
            pid = cur.lastrowid
            if multi:
                gid = gid or pid
                db().execute("UPDATE products SET group_id=? WHERE id=?", (gid, pid))
            created.append(pid)
    db().commit()
    res = apply_ty_products() if created else {}
    return {"created": len(created), "images": res.get("images", 0)}


_TYO_CACHE = {}


@route("GET", "/api/trendyol/locate")
def api_ty_locate(req):
    """Paket / sipariş numarasının tarihi: listede (seçili tarih aralığında) olmayan eski siparişi açabilmek için."""
    k = (req.query.get("key") or "").strip()[:40]
    if not k:
        raise ApiError("Numara gerekli")
    with DB_LOCK:
        r = db().execute("SELECT MIN(order_date) d FROM ty_lines WHERE package_id=? OR order_number=?", (k, k)).fetchone()
    return {"order_date": r["d"] if r else None}


@route("GET", "/api/trendyol/orders")
def api_ty_orders(req):
    q = req.query
    # Aynı aralık, veritabanında hiçbir şey değişmeden tekrar istenirse (pano + Siparişler + başka cihaz) hazır cevap döner.
    # Bitiş "şimdi + 1 gün" gibi her istekte kayan bir değer olduğu için 10 dakikaya yuvarlanır.
    rnd = lambda v: str(int(v) // 600000) if (v or "").isdigit() else (v or "")
    key = (q.get("month") or "", rnd(q.get("from")), rnd(q.get("to")), db().total_changes, int(time.time() // 600))
    hit = _TYO_CACHE.get(key[:3])
    if hit and hit[0] == key:
        return hit[1]
    d = _ty_orders_build(q)
    if len(_TYO_CACHE) > 6:
        _TYO_CACHE.clear()
    _TYO_CACHE[key[:3]] = (key, d)
    return d


def _ty_orders_build(q):
    d = trendyol.orders(q.get("month"), q.get("from"), q.get("to"))
    cg = finans.cargo_by_order([p["order_number"] for p in d["packages"]])
    for p in d["packages"]:
        c = cg.get(str(p["order_number"]))
        p["cargo_real"] = c["amount"] if c else None
        p["cargo_desi"] = c["desi"] if c else None
    # cari hesap ekstresindeki gerçek komisyon (ödeme hesaplandıysa)
    urls = {r["barcode"].lower(): r["url"] for r in db().execute("SELECT barcode, url FROM ty_products WHERE url IS NOT NULL AND barcode<>''")}
    for p in d["packages"]:
        for l in p["lines"]:
            l["ty_url"] = urls.get((l.get("barcode") or "").lower())
    cm = finans.commission_by_order([p["order_number"] for p in d["packages"]])
    fx = {r["order_number"]: r for r in db().execute("SELECT * FROM ty_com_fix")}
    for p in d["packages"]:
        p["com_real"] = cm.get(str(p["order_number"]))
        f = fx.get(str(p["order_number"]))   # elle girilen komisyon (ör. Trendyol Plus tarifesi)
        p["com_fix"] = {"pct": f["pct"], "amount": f["amount"]} if f else None
    return d


@route("GET", "/api/finance")
def api_finance(req):
    return finans.overview()


@route("GET", "/api/finance/penalties")
def api_finance_penalties(req):
    return finans.penalties(max(7, min(180, int(req.query.get("days") or 90))))


@route("GET", "/api/finance/tx")
def api_finance_tx(req):
    q = req.query
    return finans.transactions(q.get("kind"), q.get("type"), (q.get("q") or "").strip()[:60] or None,
                               max(0, int(q.get("page") or 0)), max(10, min(200, int(q.get("size") or 50))))


@route("POST", "/api/finance/sync", lock=False)
def api_finance_sync(req):
    finans.sync_async()
    time.sleep(0.3)
    with DB_LOCK:
        return finans.status()


# ---------------------------------------------------------------- iadeler ve müşteri soruları
@route("GET", "/api/claims")
def api_claims(req):
    return musteri.claims(req.query.get("tab") or "action")


@route("GET", "/api/claims/reasons", lock=False)
def api_claim_reasons(req):
    return musteri.claim_reasons()


@route("POST", "/api/claims/{cid}/approve", lock=False)
def api_claim_approve(req, cid):
    b = req.json()
    return musteri.approve(cid, b.get("item_ids") or [], bool(b.get("restock")))


@route("POST", "/api/claims/restock", lock=False)
def api_claim_restock(req):
    """Trendyol'da onaylanan iadeler: stoğa ekle ya da ekleme kararı."""
    b = req.json()
    return musteri.restock_decide(b.get("item_ids") or [], bool(b.get("add")))


@route("POST", "/api/claims/{cid}/reject", lock=False)
def api_claim_reject(req, cid):
    b = req.json()
    files = b.get("files") or []
    if not isinstance(files, list) or len(files) > 5:
        raise ApiError("En fazla 5 dosya")
    if not b.get("reason_id"):
        raise ApiError("Ret gerekçesini seçin")
    return musteri.reject(cid, b.get("item_ids") or [], b["reason_id"], b.get("description"), files)


# ---------- müşteri sorularına hazır cevaplar ({urun} ürün adıyla değiştirilir)
QNA_DEFAULT_TEMPLATES = [
    {"t": "Ölçü", "x": "Merhaba, {urun} ürünümüzün ölçüleri ürün açıklamasında ve görsellerde yer almaktadır. Farklı bir ölçü sorunuz olursa yardımcı olmaktan memnuniyet duyarız. İyi günler dileriz."},
    {"t": "Malzeme", "x": "Merhaba, {urun} 3D yazıcıda PLA malzemeden üretilmektedir. PLA bitki kaynaklı, kokusuz ve dayanıklı bir malzemedir. İyi günler dileriz."},
    {"t": "Kargo süresi", "x": "Merhaba, siparişiniz ürün sayfasında belirtilen süre içinde özenle paketlenip kargoya verilmektedir. İyi günler dileriz."},
    {"t": "Hediye paketi", "x": "Merhaba, ürünlerimizi koruyucu ve özenli bir paketle gönderiyoruz; ayrıca hediye paketi seçeneğimiz bulunmamaktadır. İyi günler dileriz."},
    {"t": "Renk", "x": "Merhaba, {urun} için mevcut renk seçenekleri ürün sayfasında listelenmektedir. Listede olmayan renkler için şu an üretim yapamıyoruz. İyi günler dileriz."},
    {"t": "Stok", "x": "Merhaba, {urun} sipariş üzerine üretilmektedir; ürün sayfası açık olduğu sürece sipariş verebilirsiniz. İyi günler dileriz."},
]


@route("GET", "/api/qna/templates")
def api_qna_templates(req):
    try:
        items = json.loads(get_setting("qna_templates") or "null")
    except ValueError:
        items = None
    return {"items": items if isinstance(items, list) else QNA_DEFAULT_TEMPLATES}


@route("PUT", "/api/qna/templates")
def api_qna_templates_put(req):
    out = []
    for it in (req.json().get("items") or [])[:40]:
        t, x = str(it.get("t") or "").strip()[:40], str(it.get("x") or "").strip()[:2000]
        if t and x:
            out.append({"t": t, "x": x})
    set_setting("qna_templates", json.dumps(out, ensure_ascii=False))
    return {"items": out}


@route("GET", "/api/questions")
def api_questions(req):
    return musteri.questions(req.query.get("tab") or "wait")


@route("POST", "/api/questions/{qid}/answer", lock=False)
def api_question_answer(req, qid):
    return musteri.answer(qid, req.json().get("text"))


@route("POST", "/api/musteri/sync", lock=False)
def api_musteri_sync(req):
    return musteri.sync_all()


@route("POST", "/api/trendyol/picking", lock=False)
def api_ty_picking(req):
    ids = req.json().get("package_ids") or []
    if not isinstance(ids, list) or not ids:
        raise ApiError("Sipariş seçin")
    if len(ids) > 100:
        raise ApiError("Tek seferde en fazla 100 sipariş")
    back = trendyol.back_ids(ids)   # Yeni'ye geri alınmışlar: pazaryerinde zaten hazırlanıyor, yalnız burada işaretlenir
    ids = [x for x in ids if str(x) not in back]
    hb_ids = [str(x) for x in ids if str(x).startswith("hb-")]
    ty_ids = [x for x in ids if not str(x).startswith("hb-")]
    res = trendyol.set_picking(ty_ids) if ty_ids else {"done": [], "errors": [], "deducted": 0}
    if hb_ids:   # Hepsiburada siparişleri kendi pazaryerine gider
        try:
            hr = hepsiburada.pack(hb_ids)
        except hepsiburada.HBError as e:
            hr = {"done": [], "errors": [{"package_id": x, "error": str(e)} for x in hb_ids], "deducted": 0}
        res = {"done": res["done"] + hr["done"], "errors": res["errors"] + hr["errors"], "deducted": res["deducted"] + hr["deducted"],
               "hb_done": hr["done"]}
    if back:
        bd = trendyol.back_done(back)
        res = dict(res, done=res["done"] + bd["done"], back_done=bd["done"], deducted=res["deducted"] + (bd.get("deducted") or 0))
        hb_back = [x for x in back if x.startswith("hb-")]
        if hb_back:
            res["hb_done"] = (res.get("hb_done") or []) + hb_back
    c = etiket.conf()
    if res["done"] and c["auto"] and (c["mode"] in ("share", "net") or os.environ.get("ATOLYE_LABEL_DIR")):
        # yalnızca etiketi Trendyol'dan alınabilen (TEX / Aras) paketler
        with DB_LOCK:
            rows = db().execute(
                f"SELECT package_id, MAX(cargo_provider) p, MAX(label_at) l FROM ty_lines WHERE package_id IN ({','.join('?' * len(res['done']))}) GROUP BY package_id",
                [str(x) for x in res["done"]]).fetchall()
        prov = {r["package_id"]: r["p"] for r in rows}
        # geri alınıp yeniden hazırlananlardan barkodu zaten basılmış olanlar tekrar basılmaz
        skip = {r["package_id"] for r in rows if r["l"] and r["package_id"] in back}
        want = [x for x in res["done"] if str(x) not in skip and not str(x).startswith("hb-") and (trendyol.label_supported(prov.get(str(x))) or not prov.get(str(x)))]
        res["labels"] = etiket.print_packages(want) if want else {"printed": [], "errors": []}
        hl = hb_print([x for x in (res.get("hb_done") or []) if x not in skip])
        res["labels"] = {"printed": res["labels"]["printed"] + hl["printed"], "errors": res["labels"]["errors"] + hl["errors"]}
    return res


@route("POST", "/api/trendyol/label", lock=False)
def api_ty_label(req):
    b = req.json()
    ids = b.get("package_ids") or []
    if not isinstance(ids, list) or not ids or len(ids) > 100:
        raise ApiError("Paket seçin (en fazla 100)")
    hb = [str(x) for x in ids if str(x).startswith("hb-")]
    r = etiket.print_packages([x for x in ids if not str(x).startswith("hb-")], refetch=bool(b.get("refetch")))
    if hb:
        h = hb_print(hb)
        r = {"printed": r["printed"] + h["printed"], "errors": r["errors"] + h["errors"]}
    return r


def hb_print(ids):
    """Hepsiburada etiketlerini (ZPL) etiket yazıcısına gönderir."""
    printed, errors = [], []
    for i, pid in enumerate(ids):
        try:
            z, on = hepsiburada.label_zpl(pid)
        except hepsiburada.HBError as e:
            errors.append({"package_id": pid, "error": str(e)})
            continue
        err = etiket.send("\n".join(z))
        if err:
            errors.append({"package_id": pid, "order_number": on, "error": err})
            if "ayarlanmamış" in err or "paylaşımına" in err or "bağlanılamadı" in err:
                errors += [{"package_id": x, "error": "yazıcı sorunu nedeniyle basılmadı"} for x in ids[i + 1:]]
                break
            continue
        trendyol.mark_label(pid)
        printed.append(pid)
    return {"printed": printed, "errors": errors}


@route("POST", "/api/hb/label-img", lock=False)
def api_hb_label_img(req):
    """Yazdır penceresiyle basmak için Hepsiburada etiket görüntüleri."""
    ids = [str(x) for x in (req.json().get("package_ids") or [])][:50]
    labels, errors = [], []
    for pid in ids:
        try:
            imgs, on = hepsiburada.label_images(pid)
            labels.append({"package_id": pid, "order_number": on, "images": imgs})
        except hepsiburada.HBError as e:
            errors.append({"package_id": pid, "error": str(e)})
    return {"labels": labels, "errors": errors}


@route("POST", "/api/hb/unpack", lock=False)
def api_hb_unpack(req):
    try:
        return hepsiburada.unpack(req.json().get("package_id"))
    except hepsiburada.HBError as e:
        raise ApiError(str(e), 502)


@route("POST", "/api/trendyol/label-data", lock=False)
def api_ty_label_data(req):
    """Tarayıcıda çizilip yazdırma penceresiyle basılan kendi etiketimiz için paket bilgileri."""
    b = req.json()
    ids = b.get("package_ids") or []
    if not isinstance(ids, list) or not ids or len(ids) > 100:
        raise ApiError("Paket seçin (en fazla 100)")
    res = trendyol.label_data(ids)
    if b.get("mark", True):
        for x in res["labels"]:
            trendyol.mark_label(x["package_id"])
    return res


@route("GET", "/api/trendyol/returns", lock=False)
def api_ty_returns(req):
    return trendyol.returns_pending()


@route("POST", "/api/trendyol/returns/decide", lock=False)
def api_ty_returns_decide(req):
    b = req.json()
    keys = [str(x) for x in (b.get("line_keys") or [])][:100]
    if not keys:
        raise ApiError("Ürün seçilmedi")
    try:
        n = trendyol.return_decide(keys, str(b.get("decision") or ""))
    except trendyol.TrendyolError as e:
        raise ApiError(str(e))
    return {**trendyol.returns_pending(), "n": n}


@route("POST", "/api/trendyol/label-mark", lock=False)
def api_ty_label_mark(req):
    ids = req.json().get("package_ids") or []
    for x in ids[:100]:
        trendyol.mark_label(x)
    return {"ok": True}


@route("GET", "/api/trendyol/price/{barcode}")
def api_ty_price_get(req, barcode):
    return {"info": trendyol.price_info(barcode), "write": trendyol.write_enabled()}


@route("POST", "/api/trendyol/price", lock=False)
def api_ty_price(req):
    b = req.json()
    if not b.get("barcode"):
        raise ApiError("Barkod gerekli")
    try:
        sale = float(str(b.get("sale_price")).replace(",", "."))
    except (TypeError, ValueError):
        raise ApiError("Satış fiyatını yazın")
    lst = b.get("list_price")
    lst = float(str(lst).replace(",", ".")) if lst not in (None, "") else None
    return trendyol.update_price(str(b["barcode"]), sale, lst)


@route("GET", "/api/trendyol/batch/{bid}", lock=False)
def api_ty_batch(req, bid):
    return trendyol.batch_status(bid)


@route("GET", "/api/trendyol/cargo-codes", lock=False)
def api_ty_cargo_codes(req):
    return {"codes": [{"code": c, "name": n} for c, n in trendyol.CARGO_CODES], "write": trendyol.write_enabled()}


@route("POST", "/api/trendyol/cargo", lock=False)
def api_ty_cargo(req):
    b = req.json()
    return trendyol.change_cargo(str(b.get("package_id") or ""), str(b.get("code") or ""))


@route("GET", "/api/trendyol/product/{barcode}", lock=False)
def api_ty_product(req, barcode):
    return trendyol.product_detail(barcode)


@route("POST", "/api/trendyol/product/{barcode}", lock=False)
def api_ty_product_update(req, barcode):
    return trendyol.update_content(barcode, req.json().get("changes") or {})


@route("GET", "/api/trendyol/gallery", lock=False)
def api_ty_gallery(req):
    return trendyol.image_gallery()


def app_version():
    try:
        with open(os.path.join(BASE_DIR, "VERSION"), encoding="utf-8") as f:
            return f.read().strip()[:20] or None
    except OSError:
        return None


@route("GET", "/api/version", lock=False)
def api_version(req):
    return {"version": app_version(), "platform": "Home Assistant" if os.environ.get("ATOLYE_HA") else ("Windows" if sys.platform.startswith("win") else "Linux")}


@route("GET", "/api/update", lock=False)
def api_update_check(req):
    return updater.check(force=req.query.get("force") == "1")


@route("POST", "/api/update/apply", lock=False)
def api_update_apply(req):
    if not updater.enabled() and not updater.ha_mode():
        raise ApiError("Home Assistant'ta güncelleme Home Assistant'tan yapılır")
    try:
        yedek.make("guncelleme")   # ne olur ne olmaz: veritabanının yedeği
    except Exception as e:  # noqa
        print("Güncelleme öncesi yedek alınamadı:", e)
    if updater.ha_mode():
        try:
            return updater.ha_apply()
        except ValueError as e:
            raise ApiError(str(e))
        except Exception as e:  # noqa
            raise ApiError(f"Home Assistant güncellemeyi başlatamadı: {e}. Ayarlar → Eklentiler → Astera'dan güncelleyebilirsiniz.", 502)
    try:
        res = updater.apply()
    except ValueError as e:
        raise ApiError(str(e))
    except Exception as e:  # noqa
        raise ApiError(f"Güncelleme indirilemedi: {e}", 502)
    updater.restart()
    return res


def _update_notice(info):
    with DB_LOCK:
        notify._upsert(f"update:{info['latest']}", "report", "info", f"Astera {info['latest']} hazır",
                       "Ayarlar → Genel → Uygulama'dan tek tuşla güncelleyebilirsiniz." + (" Home Assistant'a da hemen bildirildi." if updater.ha_mode() else ""),
                       {"t": "go", "href": "#/ayarlar"})
        db().commit()


@route("GET", "/api/label/settings")
def api_label_settings(req):
    return etiket.public_conf()


@route("PUT", "/api/label/settings")
def api_label_settings_save(req):
    try:
        c = etiket.save_conf(req.json())
    except ValueError as e:
        raise ApiError(str(e))
    db().commit()
    return c


@route("POST", "/api/label/test", lock=False)
def api_label_test(req):
    err = etiket.send(etiket.TEST_ZPL)
    if err:
        raise ApiError(err)
    return {"ok": True}


@route("GET", "/api/trendyol/pick-list", lock=False)
def api_ty_pick_list(req):
    return trendyol.pick_list()


@route("POST", "/api/trendyol/open-import", lock=False)
def api_ty_open_import(req):
    return trendyol.import_open_orders(req.json().get("line_keys") or [])


@route("GET", "/api/trendyol/lines")
def api_ty_lines(req):
    state = req.query.get("state")
    args = []
    where = "1=1"
    if state:
        where = "t.state=?"
        args.append(state)
    return [dict(r) for r in db().execute(
        f"""SELECT t.*, p.name matched_name FROM ty_lines t LEFT JOIN products p ON p.id=t.product_id
            WHERE {where} ORDER BY t.order_date DESC LIMIT 300""", args)]


@route("POST", "/api/trendyol/lines/{key}/match")
def api_ty_match(req, key):
    b = req.json()
    return trendyol.manual_match(unquote(key), int(b.get("product_id") or 0), bool(b.get("save_barcode", True)))


@route("POST", "/api/trendyol/lines/{key}/ignore")
def api_ty_ignore(req, key):
    db().execute("UPDATE ty_lines SET state='ignored', updated_at=? WHERE line_key=? AND state='unmatched'",
                 (now(), unquote(key)))
    return {"ok": True}


# ---------------------------------------------------------------- profiller

def _prof_try(fn, *a):
    """Günlük tutulamazsa asıl işlem yine başarılı sayılır."""
    try:
        with DB_LOCK:
            try:
                r = fn(*a)
                db().commit()
                return r
            except Exception:
                db().rollback()
                raise
    except Exception:  # noqa
        traceback.print_exc()
        return None


def _prof(fn, *a):
    try:
        return fn(*a)
    except LookupError as e:
        raise ApiError(str(e), 404)
    except ValueError as e:
        raise ApiError(str(e))


@route("GET", "/api/profiles")
def api_profiles(req):
    return profil.listing()


@route("POST", "/api/profiles")
def api_profile_add(req):
    return {"id": _prof(profil.save, req.json()), **profil.listing()}


@route("GET", "/api/profiles/stats")
def api_profile_stats(req):
    return profil.stats(req.query.get("period"))


@route("GET", "/api/profiles/log")
def api_profile_log(req):
    return _prof(profil.log, req.query)


@route("PUT", "/api/profiles/log/{lid}")
def api_profile_log_assign(req, lid):
    _prof(profil.assign, lid, req.json().get("profile_id"))
    return {"ok": True}


@route("GET", "/api/profiles/{pid}/prefs")
def api_profile_prefs(req, pid):
    return _prof(profil.prefs, pid, req.query.get("dev"))


@route("PUT", "/api/profiles/{pid}/prefs")
def api_profile_prefs_save(req, pid):
    return _prof(profil.prefs_patch, pid, req.query.get("dev"), req.json())


@route("POST", "/api/profiles/{pid}/finish")
def api_profile_finish(req, pid):
    """Paketleme bitti: kişinin bugünkü sayısı + hâlâ Yeni'de duran sipariş sayısı; günlüğe de yazılır."""
    me = next((p for p in profil.listing()["profiles"] if str(p["id"]) == str(pid)), None)
    if not me:
        raise ApiError("Profil bulunamadı", 404)
    left = sum(1 for p in trendyol.orders(None, None, None)["packages"] if p.get("tab") == "new")
    profil.add(me["id"], "paydos", title=f"{me['today']} sipariş hazırlandı, {left} kaldı", qty=me["today"])
    return {"name": me["name"], "today": me["today"], "left": left}


@route("PUT", "/api/profiles/{pid}")
def api_profile_save(req, pid):
    _prof(profil.save, req.json(), pid)
    return profil.listing()


@route("DELETE", "/api/profiles/{pid}")
def api_profile_del(req, pid):
    _prof(profil.delete, pid)
    return profil.listing()


# ---------------------------------------------------------------- HTTP server

class Req:
    def __init__(self, handler, query):
        self.h = handler
        self.query = query
        self._body = None
        self.out_headers = {}

    def body(self):
        if self._body is None:
            n = int(self.h.headers.get("Content-Length") or 0)
            self._body = self.h.rfile.read(n) if n else b""
        return self._body

    def json(self):
        raw = self.body()
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            raise ApiError("Geçersiz istek gövdesi")


GZ_TYPES = {"application/json", "application/javascript", "text/html", "text/css", "text/plain", "text/javascript",
            "image/svg+xml", "application/manifest+json", "text/csv", "application/xml", "text/xml"}
_STATIC_CACHE = {}   # dosya → (mtime, boyut, sürüm, ham, sıkıştırılmış): her açılışta diskten okuyup yeniden sıkıştırmasın


def _asset_ver():
    """app.js + app.css değişince değişen kısa sürüm; index.html'deki adreslere ?v= olarak eklenir."""
    parts = []
    for n in ("app.js", "app.css", "duzen.js"):
        try:
            st = os.stat(os.path.join(STATIC_DIR, n))
            parts.append(f"{st.st_mtime_ns}:{st.st_size}")
        except OSError:
            parts.append("-")
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:10]


def _static_bytes(fp, st, is_index, want_gz):
    if "/uploads/" in fp:   # görseller zaten sıkıştırılmış, bellekte tutulmaz
        with open(fp, "rb") as f:
            return f.read(), None
    ver = _asset_ver() if is_index else ""
    hit = _STATIC_CACHE.get(fp)
    if not hit or hit[:3] != (st.st_mtime_ns, st.st_size, ver):
        with open(fp, "rb") as f:
            raw = f.read()
        if is_index:
            raw = raw.replace(b'/static/app.js"', f'/static/app.js?v={ver}"'.encode()).replace(b'/static/app.css"', f'/static/app.css?v={ver}"'.encode()).replace(b'/static/duzen.js"', f'/static/duzen.js?v={ver}"'.encode())
        hit = (st.st_mtime_ns, st.st_size, ver, raw, None)
        if len(_STATIC_CACHE) > 400:
            _STATIC_CACHE.clear()
        _STATIC_CACHE[fp] = hit
    if not want_gz or len(hit[3]) < 1400:
        return hit[3], None
    if hit[4] is None:
        hit = hit[:4] + (gzip.compress(hit[3], 6),)
        _STATIC_CACHE[fp] = hit
    return hit[3], hit[4]


class Handler(BaseHTTPRequestHandler):
    server_version = "Astera/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass  # sessiz

    def _gz_ok(self, ctype):
        return "gzip" in (self.headers.get("Accept-Encoding") or "") and ctype.split(";")[0] in GZ_TYPES

    def _send(self, status, body, ctype="application/json; charset=utf-8", extra=None, gz=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        extra = dict(extra or {})
        # metin cevapları sıkıştırılır (sipariş listesi gibi büyük JSON'lar ~10 kat küçülür); hazır sıkıştırılmış gelebilir
        if gz is None and len(body) > 1400 and self._gz_ok(ctype) and "Content-Disposition" not in extra:
            gz = gzip.compress(body, 5)
        if gz is not None:
            body = gz
            extra["Content-Encoding"] = "gzip"
            extra["Vary"] = "Accept-Encoding"
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            for k, v in extra.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except (ConnectionError, TimeoutError):
            # Tarayıcı/telefon cevabı beklemeden bağlantıyı kapattı (sayfa yenilendi, ekran kilitlendi): sessizce geç
            self.close_connection = True

    def _api(self, method):
        u = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(u.query).items()}
        for m, rx, fn in ROUTES:
            if m != method:
                continue
            mt = rx.match(u.path)
            if mt:
                req = Req(self, query)
                hooked, pre = fn.__name__ in profil.HOOKED, None
                try:
                    if hooked:   # kim yaptı günlüğü: işlemden önceki hâl
                        pre = _prof_try(profil.before, fn.__name__, req, mt.groupdict())
                    if fn in NOLOCK:
                        res = fn(req, **mt.groupdict())
                    else:
                        with DB_LOCK:
                            try:
                                res = fn(req, **mt.groupdict())
                                db().commit()
                            except Exception:
                                db().rollback()
                                raise
                    if hooked:
                        _prof_try(profil.hook, fn.__name__, req, mt.groupdict(), res, pre)
                    self._send(200, res, extra=req.out_headers or None)
                except (ConnectionError, TimeoutError):
                    self.close_connection = True
                except ApiError as e:
                    self._send(e.status, {"error": str(e)})
                except (ValueError, TypeError) as e:
                    self._send(400, {"error": f"Geçersiz değer: {e}"})
                except trendyol.TrendyolError as e:
                    self._send(502, {"error": str(e)})
                except Exception as e:
                    traceback.print_exc()
                    self._send(500, {"error": f"Sunucu hatası: {e}"})
                try:   # okunmamış gövde kalmasın: aynı bağlantıdaki sonraki isteği bozar
                    req.body()
                except Exception:  # noqa
                    self.close_connection = True
                return
        self._send(404, {"error": "Bulunamadı"})

    def _static(self):
        u = urlparse(self.path)
        path = unquote(u.path)
        if path == "/api/diag":
            data = diag.dumps(diag_report(parse_qs(u.query).get("client", [""])[0])).encode("utf-8")
            name = time.strftime("astera-hata-raporu-%Y%m%d-%H%M.json")
            return self._send(200, data, "application/json; charset=utf-8", {"Content-Disposition": f'attachment; filename="{name}"'})
        if path == "/api/backup":
            with DB_LOCK:
                db().commit()
                tmp = os.path.join(DATA_DIR, "_backup.db")
                bk = sqlite3.connect(tmp)
                db().backup(bk)
                bk.close()
            with open(tmp, "rb") as f:
                data = f.read()
            os.remove(tmp)
            name = time.strftime("atolye-yedek-%Y%m%d-%H%M.db")
            return self._send(200, data, "application/octet-stream",
                              {"Content-Disposition": f'attachment; filename="{name}"'})
        if path == "/api/backups/file":
            fp = yedek.path_of(parse_qs(u.query).get("name", [""])[0])
            if not fp:
                return self._send(404, {"error": "Yedek bulunamadı"})
            with open(fp, "rb") as f:
                data = f.read()
            return self._send(200, data, "application/octet-stream",
                              {"Content-Disposition": f'attachment; filename="{os.path.basename(fp)}"'})
        if path == "/m":
            return self._send(302, b"", "text/plain", {"Location": "/m/"})
        if path in ("/", "/index.html"):
            fp = os.path.join(STATIC_DIR, "index.html")
        elif path in ("/m/", "/m/index.html"):
            fp = os.path.join(STATIC_DIR, "m", "index.html")
        elif path in ("/m/sw.js", "/m/manifest.webmanifest"):
            fp = os.path.join(STATIC_DIR, "m", path.rsplit("/", 1)[1])
        elif path.startswith("/uploads/"):
            fp = os.path.join(UPLOAD_DIR, os.path.basename(path))
        elif path.startswith("/static/"):
            fp = os.path.normpath(os.path.join(STATIC_DIR, path[len("/static/"):]))
            if not fp.startswith(STATIC_DIR):
                return self._send(403, "yasak", "text/plain")
        elif path == "/manifest.webmanifest":
            fp = os.path.join(STATIC_DIR, "manifest.webmanifest")
        else:
            fp = os.path.join(STATIC_DIR, "index.html")
        if not os.path.isfile(fp):
            return self._send(404, "bulunamadı", "text/plain; charset=utf-8")
        ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
        if fp.endswith(".webmanifest"):
            ctype = "application/manifest+json"
        if fp.endswith(".js"):
            ctype = "application/javascript"
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        st = os.stat(fp)
        is_index = fp == os.path.join(STATIC_DIR, "index.html")
        # sürümlü adres (?v=…, index.html'e yazılır) hiç değişmez: tarayıcı bir daha sormaz. Gerisi ETag ile "değişmedi" (304) alır.
        forever = "/uploads/" in fp or ("v=" in u.query and fp.startswith(STATIC_DIR))
        cache = "public, max-age=31536000, immutable" if forever else "no-cache"
        if auth.is_remote(self.headers):   # Cloudflare herkese açık önbelleğe almasın (şifreyi atlatırdı)
            cache = cache.replace("public", "private") if forever else "private, no-cache"
        tag = f'"{st.st_mtime_ns:x}-{st.st_size:x}' + (f'-{_asset_ver()}"' if is_index else '"')
        if (self.headers.get("If-None-Match") or "") == tag:
            try:
                self.send_response(304)
                self.send_header("ETag", tag)
                self.send_header("Cache-Control", cache)
                self.send_header("Content-Length", "0")
                self.end_headers()
            except (ConnectionError, TimeoutError):
                self.close_connection = True
            return
        data, gz = _static_bytes(fp, st, is_index, self._gz_ok(ctype))
        self._send(200, data, ctype, {"Cache-Control": cache, "ETag": tag, "Vary": "Accept-Encoding"}, gz=gz)

    AUTH_OPEN = ("/giris", "/api/auth/login", "/api/auth/status")

    def _gate(self):
        """Dışarıdan (Cloudflare) gelen ve oturumu olmayan istekleri durdurur. True: devam edilebilir."""
        if auth.check(self):
            return True
        path = urlparse(self.path).path
        if path in self.AUTH_OPEN:
            return True
        if path.startswith("/api/"):
            self._send(401, {"error": "Giriş gerekli", "login": True})
        else:
            from urllib.parse import quote
            self._send(302, b"", "text/plain", {"Location": "/giris?next=" + quote(self.path, safe=""), "Cache-Control": "no-store"})
        return False

    def do_GET(self):
        if not self._gate():
            return
        if urlparse(self.path).path == "/giris":
            return self._send(200, auth.LOGIN_HTML, "text/html; charset=utf-8", {"Cache-Control": "no-store"})
        if self.path.split("?")[0] == "/api/events":
            return canli.stream(self)
        if self.path.startswith("/api/") and self.path.split("?")[0] not in ("/api/backup", "/api/backups/file", "/api/diag"):
            return self._api("GET")
        self._static()

    do_HEAD = do_GET

    def do_POST(self):
        if self._gate():
            self._api("POST")

    def do_PUT(self):
        if self._gate():
            self._api("PUT")

    def do_DELETE(self):
        if self._gate():
            self._api("DELETE")


def lan_addresses():
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.add(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except Exception:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127."))


class QuietServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return   # istemci bağlantıyı kopardı: konsolu doldurma
        super().handle_error(request, client_address)


# ---------------------------------------------------------------- hata raporu
@route("POST", "/api/diag/client", lock=False)
def api_diag_client(req):
    b = req.json()
    for it in (b.get("errors") if isinstance(b.get("errors"), list) else [b])[:20]:
        diag.client_error(it)
    return {"ok": True}


def diag_report(client_json=""):
    def counts():
        with DB_LOCK:
            out = {}
            for t in ("products", "print_jobs", "custom_orders", "spools", "ty_lines", "fin_tx", "fin_cargo", "fin_payouts", "notifications"):
                try:
                    out[t] = db().execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                except sqlite3.Error:
                    pass
            return out

    def ty():
        with DB_LOCK:
            st = {f"{r[0]}/{r[1]}": r[2] for r in db().execute("SELECT ty_status, state, COUNT(*) FROM ty_lines GROUP BY ty_status, state")}
            s = trendyol.public_settings()
        with DB_LOCK:
            disc = {}
            for r in db().execute("SELECT discounts FROM ty_lines WHERE discounts IS NOT NULL ORDER BY order_date DESC LIMIT 2000"):
                try:
                    for d in json.loads(r[0]):
                        disc[d.get("n")] = disc.get(d.get("n"), 0) + 1
                except ValueError:
                    pass
            com = [dict(r) for r in db().execute("""SELECT t.commission, p.ty_commission, COUNT(*) n FROM ty_lines t LEFT JOIN products p ON p.id=t.product_id
                                                   WHERE t.commission IS NOT NULL GROUP BY t.commission, p.ty_commission ORDER BY n DESC LIMIT 30""")]
        return {"indirim_etiketleri": disc, "paket_alanlari": dict(trendyol.PKG_SHAPE), "soru_alanlari": dict(musteri.Q_SHAPE), "komisyon_dagilimi": com, "satir_durumlari": st, "son_esitleme": s.get("ty_last_sync"), "son_hata": s.get("ty_last_error"),
                "son_sonuc": s.get("ty_last_result"), "acik": s.get("ty_enabled"), "dusme_asamasi": s.get("ty_deduct_at")}

    def fin():
        with DB_LOCK:
            o = finans.overview()
            day = lambda x: time.strftime("%Y-%m-%d %a", time.localtime(x)) if x else None
            # ödenmiş ödemelerin kayıtları hangi vadelerden oluşuyor (ödeme kuralını görmek için)
            o["odeme_vadeleri"] = [{"odeme": day(r["payout_date"]), "tutar": r["amount"], "kayit": r["n"], "en_erken_vade": day(r["a"]), "en_gec_vade": day(r["b"]),
                                    "vade_gunleri": r["g"]}
                                   for r in db().execute("""SELECT p.payout_date, p.amount, COUNT(t.key) n, MIN(t.payment_date) a, MAX(t.payment_date) b,
                                                            GROUP_CONCAT(DISTINCT date(t.payment_date,'unixepoch','localtime')) g
                                                     FROM fin_payouts p LEFT JOIN fin_tx t ON t.payment_order_id = p.id
                                                     GROUP BY p.id ORDER BY p.payout_date DESC LIMIT 8""")]
            # ödenmemiş kayıtların vadeye göre dağılımı
            o["odenmemis_vadeler"] = [dict(r) for r in db().execute("""SELECT date(payment_date,'unixepoch','localtime') vade, kind, COUNT(*) n,
                                                  ROUND(SUM(CASE WHEN kind='settlement' AND seller_revenue IS NOT NULL THEN seller_revenue
                                                                 ELSE COALESCE(credit,0)-COALESCE(debt,0) END), 2) net
                                                  FROM fin_tx WHERE payment_order_id IS NULL AND (payment_date IS NULL OR payment_date > ?)
                                                  GROUP BY vade, kind ORDER BY vade""", (now() - 40 * 86400,))]
            o["turler"] = [dict(r) for r in db().execute("""SELECT kind, tx_type, tx_label, COUNT(*) n, SUM(payment_order_id IS NULL) odenmemis
                                                    FROM fin_tx GROUP BY kind, tx_type, tx_label ORDER BY n DESC LIMIT 60""")]
            try:
                pen = finans.penalties(90)
                o["cezalar"] = {"faturalar": pen["invoices"][:30], "gec_siparisler": pen["late"][:40], "toplam_30": pen["total_30"]}
            except Exception as e:  # noqa
                o["cezalar"] = {"hata": str(e)}
        o.pop("invoices", None)
        o.pop("types", None)
        (o.get("cargo") or {}).pop("rows", None)
        for u in o.get("upcoming") or []:
            u["list"] = u.get("list", [])[:40]
        return o

    def jobs():
        with DB_LOCK:
            return [dict(r) for r in db().execute("""SELECT id, product_id, order_id, print_type, quantity, printer, status, started_at, ends_at,
                                                      bambu_state, bambu_percent FROM print_jobs ORDER BY id DESC LIMIT 30""")]

    def settings():
        s = trendyol.public_settings()
        s.pop("app_logo", None)
        return s

    parts = {"surum": app_version, "ayarlar": settings, "tablo_sayilari": counts, "trendyol": ty,
             "makineler": bambu.snapshot, "son_baskilar": jobs, "finans": fin, "finans_esitleme": finans.status,
             "hepsiburada": _diag_hb}
    out = diag.report(parts)
    try:
        c = json.loads(client_json) if client_json else None
        if isinstance(c, dict):
            out["tarayici"] = diag.scrub(c)
    except ValueError:
        pass
    return out


def _diag_hb():
    """Hepsiburada: son eşitleme / paketleme sonucu ve yanıtlardaki alan adları (değer yok) — HB'nin veri biçimi bizden farklıysa görülsün."""
    with DB_LOCK:
        st = [dict(r) for r in db().execute("""SELECT ty_status, state, COUNT(*) n, SUM(hb_pkg IS NOT NULL) paketli, SUM(line_key LIKE 'hb:%') kimlikli
                                               FROM ty_lines WHERE channel='hb' GROUP BY ty_status, state""")]
        return {"acik": get_setting("hb_enabled"), "yazma": get_setting("hb_write"), "son_esitleme": get_setting("hb_last_sync"),
                "son_hata": get_setting("hb_last_error"), "son_sonuc": get_setting("hb_last_result"), "satir_durumlari": st,
                "alanlar": dict(hepsiburada.SHAPE), "son_paketleme": dict(hepsiburada.LAST_PACK)}


# ---- Sistem sağlığı: bağlantılar, yazıcılar, disk ve yedekler tek bakışta
def _ago(sec):
    sec = max(0, int(sec))
    if sec < 90:
        return "az önce"
    if sec < 3600:
        return f"{sec // 60} dk önce"
    if sec < 86400 * 2:
        return f"{sec // 3600} sa önce"
    return f"{sec // 86400} gün önce"


def health_report():
    t = int(time.time())
    items = []

    def add(key, title, level, text, href=None, hint=None):
        items.append({"key": key, "title": title, "level": level, "text": text, "href": href, "hint": hint})

    def market(key, title, pre, href):
        if get_setting(pre + "enabled", "0") != "1":
            return add(key, title, "off", "Kapalı", href)
        err = (get_setting(pre + "last_error", "") or "").strip()
        last = int(get_setting(pre + "last_sync", "0") or 0)
        every = int(get_setting(pre + "interval_min", "5") or 5) * 60
        if err:
            return add(key, title, "bad", f"Son eşitleme hata verdi: {err[:140]}", href,
                       "Siparişler güncel olmayabilir. Bugünkü siparişlere pazaryerinin satıcı panelinden de bak.")
        if not last:
            return add(key, title, "warn", "Henüz eşitlenmedi", href)
        age = t - last
        if age > max(3600, every * 6):
            return add(key, title, "bad", f"Son eşitleme {_ago(age)}; durmuş görünüyor", href,
                       "Siparişler güncel olmayabilir. Bugünkü siparişlere pazaryerinin satıcı panelinden de bak.")
        if age > max(900, every * 3):
            return add(key, title, "warn", f"Son eşitleme {_ago(age)}", href)
        add(key, title, "ok", f"Son eşitleme {_ago(age)}", href)

    market("trendyol", "Trendyol", "ty_", "#/ayarlar")
    market("hb", "Hepsiburada", "hb_", "#/ayarlar")
    # yazıcılar
    try:
        pr = bambu.snapshot()["printers"] if bambu else []
    except Exception:  # noqa
        pr = []
    if not pr:
        add("printers", "Yazıcılar", "off", "Bağlı yazıcı yok", "#/ayarlar")
    else:
        off = [p.get("name") for p in pr if p.get("online") is False]
        bad = [p.get("name") for p in pr if p.get("online") and p.get("state") == "FAILED"]
        if off and len(off) == len(pr):
            add("printers", "Yazıcılar", "bad", "Hiçbirine ulaşılamıyor: " + ", ".join(off), "#/baskilar",
                "Yazıcıların açık ve aynı ağda olduğunu kontrol et.")
        elif off or bad:
            add("printers", "Yazıcılar", "warn", f"{len(pr) - len(off)}/{len(pr)} çevrimiçi"
                + (" · bağlantı yok: " + ", ".join(off) if off else "") + (" · hata bildirdi: " + ", ".join(bad) if bad else ""), "#/baskilar")
        else:
            add("printers", "Yazıcılar", "ok", f"{len(pr)}/{len(pr)} çevrimiçi", "#/baskilar")
    # disk
    try:
        free = shutil.disk_usage(DATA_DIR).free
        gb = free / 1024 ** 3
        lvl = "bad" if gb < 0.5 else "warn" if gb < 2 else "ok"
        add("disk", "Disk", lvl, f"{gb:.1f} GB boş", None, "Yer azalınca yedek ve görseller yazılamaz; gereksiz dosyaları sil." if lvl != "ok" else None)
    except Exception:  # noqa
        pass
    # yerel yedek
    try:
        files = yedek.listing()["files"]
        if not files:
            add("backup", "Yedek", "bad", "Hiç yedek yok", "#/ayarlar", "Ayarlar → Veri ve Yedek → Şimdi yedekle.")
        else:
            age = t - files[0]["at"]
            add("backup", "Yedek", "warn" if age > 36 * 3600 else "ok", f"Son yedek {_ago(age)} · {len(files)} dosya", "#/ayarlar",
                "Otomatik yedek günde bir çalışır; bilgisayar kapalıysa atlanabilir." if age > 36 * 3600 else None)
    except Exception:  # noqa
        pass
    # Google Drive
    try:
        g = gdrive.status()
        if not g["configured"]:
            add("drive", "Google Drive yedeği", "off", "Kapalı: yedekler yalnızca bu bilgisayarda", "#/ayarlar",
                "Ayarlar → Veri ve Yedek → Google Drive bölümünden bağlanabilirsin.")
        elif not g["connected"]:
            add("drive", "Google Drive yedeği", "warn", "Bağlı değil", "#/ayarlar", "Ayarlar → Veri ve Yedek → Drive'a bağlan.")
        elif g.get("error"):
            add("drive", "Google Drive yedeği", "bad", f"Son yükleme hata verdi: {str(g['error'])[:140]}", "#/ayarlar",
                "Bağlantıyı yenilemen gerekebilir (Ayarlar → Veri ve Yedek).")
        else:
            last = g.get("last") or {}
            at = int(last.get("at") or 0)
            if not at:
                add("drive", "Google Drive yedeği", "warn", f"Bağlı ({g.get('email') or 'hesap'}) ama henüz yükleme yok", "#/ayarlar")
            else:
                age = t - at
                add("drive", "Google Drive yedeği", "warn" if age > 36 * 3600 else "ok", f"Son yükleme {_ago(age)}" + (f" · {g.get('email')}" if g.get("email") else ""), "#/ayarlar",
                    "Drive'a günde bir yüklenir; 36 saatten uzun süredir yüklenmedi." if age > 36 * 3600 else None)
    except Exception:  # noqa
        pass
    rank = {"bad": 3, "warn": 2, "ok": 1, "off": 0}
    worst = max((i["level"] for i in items), key=lambda x: rank[x], default="ok")
    stale = any(i["key"] in ("trendyol", "hb") and i["level"] in ("warn", "bad") for i in items)
    return {"level": "ok" if worst == "off" else worst, "items": items, "stale": stale, "at": t}


@route("GET", "/api/health", lock=False)
def api_health(req):
    return health_report()



def _quiet_console():
    """Windows'ta konsol penceresine tıklayınca "Hızlı Düzenleme" seçimi programı dondurur; bu modu kapat."""
    if os.name != "nt":
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-10)
        mode = ctypes.c_uint()
        if k.GetConsoleMode(h, ctypes.byref(mode)):
            k.SetConsoleMode(h, (mode.value & ~0x0040) | 0x0080)   # QUICK_EDIT kapalı, EXTENDED_FLAGS açık
    except Exception:
        pass


def main():
    diag.install()
    ap = argparse.ArgumentParser()
    port = int(os.environ.get("ATOLYE_PORT", 8080))
    try:   # Home Assistant eklentisi: seçenekler /data/options.json'da
        with open("/data/options.json", encoding="utf-8") as f:
            port = int(json.load(f).get("port") or port)
    except (OSError, ValueError, TypeError):
        pass
    ap.add_argument("--port", type=int, default=port)
    ap.add_argument("--host", default="0.0.0.0")
    args = ap.parse_args()
    init_db()
    trendyol.init(db, DB_LOCK, get_setting, set_setting, change_stock, split_codes, now)
    trendyol.on_products = apply_ty_products
    trendyol.on_delivery_change = on_delivery_change
    trendyol.start_poller()
    bambu.init(db, DB_LOCK, get_setting, set_setting, now)
    bambu.after_create = auto_assign_spools
    bambu.order_started = asama.sync
    bambu.start()
    with DB_LOCK:
        kuyruk.init(db, DB_LOCK, get_setting, set_setting, now, DATA_DIR, UPLOAD_DIR)
    kuyruk.after_create = auto_assign_spools
    renk.init(db, get_setting)
    hata.swap_of = lambda st, model: renk.swap(st, model, next((bool(c.get("ams", True)) for c in bambu.configs() if c["name"] == st.get("name")), True))
    kuyruk.on_failed = _queue_job_failed
    threading.Thread(target=lambda: (kuyruk.pauses_backfill(), kuyruk.bed_backfill()), name="pauses", daemon=True).start()

    # gün sonu özeti: panel açık olmasa da dakikada bir bakılır, saati gelince WhatsApp'a gider
    def _eod_loop():
        while True:
            time.sleep(60)
            try:
                with DB_LOCK:
                    wa.eod_tick()
            except Exception as e:  # noqa
                print("Gün sonu özeti:", e)
    threading.Thread(target=_eod_loop, name="wa-eod", daemon=True).start()
    with DB_LOCK:
        notify.init(db, DB_LOCK, get_setting, set_setting, bambu)
        alarm.init(get_setting, set_setting, bambu)
        wa.init(get_setting, set_setting, DB_LOCK, db)
        notify.wa_fn = wa.enqueue
        wa.eod_fn = lambda: eod_text()
        wa.eod_counts_fn = eod_counts
        alarm.on_ring = lambda name, a: wa.enqueue([(f"alarm:{name}", f"⏰ {name} baskıyı {'durdurdu / hata verdi' if 'FAIL' in (a.get('end_state') or '') else 'bitirdi'}",
                                                     (a.get('file') or '') + " · alarm panelde çalıyor")])
        push.init(db, DB_LOCK, get_setting, set_setting)
        auth.init(db, DB_LOCK, get_setting, set_setting)
        db().commit()
    notify.on_new = push.send_async
    ha.init(db, DB_LOCK, get_setting, set_setting, bambu)
    ha.summary_fn = morning_summary
    notify.on_event = ha.from_notification
    ha.start()
    yorum.init(db, DB_LOCK, get_setting, set_setting)
    yorum.code_map = trendyol._code_map
    yorum.start()
    kargo.init(db, DB_LOCK, get_setting, set_setting)
    kargo.start()
    hepsiburada.init(db, DB_LOCK, get_setting, set_setting)
    hepsiburada.start()
    notify.plan_fn = build_plan
    notify.weekly_fn = weekly_summary
    notify.start()
    yedek.init(db, DB_LOCK, get_setting, set_setting, DATA_DIR)
    gdrive.init(db, DB_LOCK, get_setting, set_setting, DATA_DIR)
    with DB_LOCK:
        demo.init(db, DB_LOCK, get_setting, set_setting, UPLOAD_DIR)
        db().commit()
    etiket.init(db, DB_LOCK, get_setting, set_setting, DATA_DIR)
    with DB_LOCK:
        finans.init(db, DB_LOCK, get_setting, set_setting)
        musteri.init(db, DB_LOCK, get_setting, set_setting, change_stock, trendyol._code_map)
        db().commit()
    finans.start()
    musteri.start()
    yedek.start()
    updater.init(BASE_DIR, DATA_DIR, app_version)
    updater.start_checker(_update_notice)
    _quiet_console()
    for attempt in range(40):   # güncellemeden sonra yeniden başlarken eski süreç portu bırakana kadar bekle
        try:
            srv = QuietServer((args.host, args.port), Handler)
            break
        except OSError:
            if not os.environ.get("ATOLYE_RESTART") or attempt == 39:
                raise
            time.sleep(0.5)
    srv.daemon_threads = True
    print("\n  Astera çalışıyor")
    print(f"  Bu bilgisayardan:  http://localhost:{args.port}")
    for ip in lan_addresses():
        print(f"  Telefondan / ağdan: http://{ip}:{args.port}")
    print("\n  Kapatmak için bu pencereyi kapatın veya Ctrl+C.\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
