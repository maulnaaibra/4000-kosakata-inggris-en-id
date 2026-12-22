# 4000 Kosakata Inggris — Indonesia (A1–B1)

Deck Anki **4.000 kartu** untuk belajar kosakata Inggris–Indonesia, lengkap dengan foto, contoh kalimat, audio, definisi, dan penjelasan yang mudah dipahami anak SD.

## Download & Install

1. Download deck: [**4000-kosakata-inggris-en-id.apkg**](https://github.com/maulnaaibra/4000-kosakata-inggris-en-id/releases/latest/download/4000-kosakata-inggris-en-id.apkg) (~394 MB).
2. Buka file `.apkg` dengan Anki (klik dua kali, atau **File → Import**).
3. Import semua media dan subdeck. Tidak perlu addon tambahan.

> Deck ada di GitHub Releases karena ukuran file `.apkg` melebihi batas 100 MB GitHub.

## Isi Deck

- **Tepat 4.000 note / 4.000 kartu**, dibagi rata:
  - Part 1 — 1.000 kartu
  - Part 2 — 1.000 kartu
  - Part 3 — 1.000 kartu
  - Part 4 — 1.000 kartu
- **Level A1–B1** (konsisten, bukan B2).
- **3.871 kata inti** + **129 kata tambahan** berfrekuensi tinggi (time, night, money, house, play, dll).
- **Foto:** 3.974 kartu memakai foto Nadeshiko, 26 kartu memakai gambar buku; semua kartu punya gambar, **0 media hilang**.
- **Kalimat contoh:** kalimat Nadeshiko 4–12 kata dengan kata target di-bold.
- **Definisi:** gaya Bleach / "Arti & Contoh" — 2–3 arti, contoh kalimat Inggris, dan terjemahannya.
- **Penjelasan & Penggunaan:** penjelasan bahasa Indonesia sederhana untuk anak SD di bagian paling bawah definisi.
- **Perubahan kata:**
  - kata kerja: V1, V2, V3, V-ing, V-s;
  - kata benda: bentuk tunggal dan jamak.
- **Audio:** kata (edge-tts) lalu kalimat contoh; audio hanya diputar di back, front tetap diam.
- **Front:** hanya kata + gambar, tanpa autoplay audio.
- **Back:** kata → kalimat contoh → arti & contoh → penjelasan & penggunaan.
- Model/template/CSS memakai model `Senren`; field `notes` tidak berisi audio `[sound:]`.

## Statistik

Data verifikasi ada di [`data/stats.json`](data/stats.json).

| Item | Jumlah |
|---|---:|
| Total note | 4.000 |
| Total kartu | 4.000 |
| Part 1–4 | 1.000 masing-masing |
| Foto Nadeshiko | 3.974 |
| Hanya gambar buku | 26 |
| Kata tambahan | 129 |
| Media hilang | 0 |

## Struktur Repo

```text
.
├── README.md
├── LICENSE
├── data/
│   ├── stats.json                  # ringkasan hasil verifikasi deck
│   ├── source_notes.json           # snapshot 3.871 note lama sebelum dirombak
│   ├── added_ids.json              # pemetaan note lama -> note hasil rombakan
│   ├── senses_4000.json            # definisi "Arti & Contoh" 3.871 kata
│   ├── explanations_4000.json      # penjelasan anak SD + verb/noun forms
│   ├── nade4000_map.json           # cache hasil mining Nadeshiko deck lama
│   ├── new_words_curated.json      # kandidat 325 kata tambahan
│   ├── new_words_nade.json         # hasil mining Nadeshiko 129 kata baru
│   └── new_words_meta.json         # metadata LLM 129 kata baru
└── scripts/
    ├── mine_4000_nadeshiko.py      # mining foto + kalimat Nadeshiko deck lama
    ├── generate_4000_senses.py     # generate definisi "Arti & Contoh"
    ├── update_4000_senses.py       # pasang definisi ke Anki
    ├── generate_explanations_4000.py # generate penjelasan anak SD + verb/noun forms
    ├── apply_explanations_4000.py  # pasang penjelasan di bawah definisi
    ├── fix_audio_order.py          # bersihkan hint + audio di field notes
    ├── mine_new_nadeshiko.py       # mining Nadeshiko 129 kata tambahan
    ├── generate_new_meta.py        # generate metadata 129 kata tambahan
    ├── build_new_notes.py          # buat audio edge-tts + addNotes 129 note
    ├── verify_final_4000.py        # verifikasi total, part, field, media
    └── export_deck.py              # export deck ke .apkg
```

## Menjalankan Pipeline (untuk maintainer)

Script membutuhkan **AnkiConnect** (`http://127.0.0.1:8765`) dan Python 3.12+ dengan paket:

```bash
pip install pillow playwright edge-tts
playwright install chromium
```

Konfigurasi lewat environment variable:

| Variable | Default | Keterangan |
|---|---|---|
| `ANKI_URL` | `http://127.0.0.1:8765` | Endpoint AnkiConnect |
| `ANKI_DECK` | `4000 Kosakata Inggris — Indonesia (A1–B1)` | Nama deck di Anki |
| `ANKI_MEDIA` | `%APPDATA%\Anki2\User 1\collection.media` | Folder media Anki |
| `LLM_API_URL` | `http://127.0.0.1:20128/v1/chat/completions` | Endpoint LLM kompatibel OpenAI |
| `LLM_API_KEY` | kosong | API key LLM (jangan di-commit) |
| `LLM_MODEL` | `deepseek-v4.1-flash` | Model LLM |

Urutan pipeline:

1. `mine_4000_nadeshiko.py` — mining foto & kalimat Nadeshiko untuk 3.871 kata lama.
2. `generate_4000_senses.py` → `update_4000_senses.py` — buat & pasang definisi "Arti & Contoh".
3. `generate_explanations_4000.py` → `apply_explanations_4000.py` — buat & pasang penjelasan anak SD.
4. `fix_audio_order.py` — kosongkan `hint`, hapus `[sound:]` dari `notes`.
5. `mine_new_nadeshiko.py` → `generate_new_meta.py` → `build_new_notes.py` — tambah 129 kata baru.
6. `verify_final_4000.py` — cek 4.000 note, 1.000 per part, media, field wajib.
7. `export_deck.py` — export `.apkg` siap di-upload ke GitHub Releases.

## Catatan

- Kode di repo ini berlisensi MIT (lihat [`LICENSE`](LICENSE)).
- Gambar dan audio Nadeshiko berasal dari Nadeshiko; hak cipta media tetap milik pemilik masing-masing. Repo ini untuk keperluan belajar pribadi.
- 26 kata yang tidak mendapat hasil Nadeshiko tetap memakai gambar buku: Driveway, Fahrenheit, arthritis, biodegradable, birch, carnation, chemist, concentric, cosmopolitan, erroneous, gazette, homogeneous, impersonal, incidence, inclusive, justly, lentil, meteorology, monolingual, mountain lion, outback, parish, pecan, pine nuts, temperate, zoology.
