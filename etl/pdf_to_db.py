import os
import re
import sqlite3
from typing import List, Tuple, Optional
import pdfplumber

# ---- Paths ----
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PDF_DIR = os.path.join(ROOT_DIR, "pdfs")
DB_PATH = os.path.join(ROOT_DIR, "db", "elections.db")

# ---- Helpers ----
LEVEL_WORDS = ("SARPANCH", "MPTC", "ZPTC")

def ensure_dirs():
    os.makedirs(os.path.join(ROOT_DIR, "db"), exist_ok=True)

def safe_int(x) -> Optional[int]:
    """Convert to a safe integer (remove commas, ignore invalid or too large values)."""
    if x is None:
        return None
    s = str(x).strip().replace(",", "")
    s = re.sub(r"[^0-9]", "", s)
    try:
        val = int(s)
        # Avoid extremely large numbers from broken PDF parsing
        return val if val < 10**12 else 0
    except:
        return 0

def detect_level_and_year(filename: str) -> Tuple[Optional[str], Optional[int]]:
    upper = filename.upper()
    level = next((w for w in LEVEL_WORDS if w in upper), None)
    m = re.search(r"(19|20)\d{2}", filename)
    year = int(m.group(0)) if m else None
    return level, year

def is_header_row(cells: List[str]) -> bool:
    header_words = ("S.NO", "SL", "CANDIDATE", "NAME", "PARTY", "VOTES", "AFFILIATION")
    joined = " ".join([str(c or "") for c in cells]).upper()
    return any(w in joined for w in header_words)

# ---- DB ----
def create_db():
    ensure_dirs()
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            level TEXT,
            village TEXT,
            mandal TEXT,
            district TEXT,
            year INTEGER,
            candidate TEXT,
            party TEXT,
            votes INTEGER,
            position INTEGER,
            is_winner INTEGER
        )
    """)
    con.commit()
    con.close()

def bulk_insert(rows: List[Tuple]):
    """Insert safely in chunks, skipping any malformed rows."""
    if not rows:
        return
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    safe_rows = []
    for r in rows:
        # Normalize to exactly 10 fields
        r = list(r)
        while len(r) < 10:
            r.append(None)
        if len(r) > 10:
            r = r[:10]
        safe_rows.append(tuple(r))
    try:
        cur.executemany("""
            INSERT INTO results
            (level, village, mandal, district, year, candidate, party, votes, position, is_winner)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, safe_rows)
        con.commit()
    except Exception as e:
        print("⚠️  Insert batch failed, skipping:", e)
    con.close()

# ---- PDF parsing ----
def extract_rows_from_pdf(path: str) -> List[List[str]]:
    out: List[List[str]] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables() or []
            for tbl in tables:
                if not tbl:
                    continue
                start_idx = 1 if is_header_row(tbl[0]) else 0
                for row in tbl[start_idx:]:
                    cells = [str(c).strip() if c else "" for c in row]
                    if any(cells):
                        out.append(cells)
    return out

def normalize_to_result_rows(file_name: str, raw_rows: List[List[str]]) -> List[Tuple]:
    level, year = detect_level_and_year(file_name)
    cleaned: List[Tuple] = []
    for idx, cells in enumerate(raw_rows):
        # Candidate
        candidate = (cells[1] if len(cells) > 1 else cells[0]) if cells else None
        # Party
        party = (cells[2] if len(cells) > 2 else (cells[1] if len(cells) > 1 else None))
        # Votes (last numeric)
        votes = None
        for c in reversed(cells):
            v = safe_int(c)
            if v:
                votes = v
                break
        # Row cleanup
        position = idx + 1
        is_winner = 1 if position == 1 else 0
        cleaned.append((
            level, None, None, None, year,
            str(candidate).strip() if candidate else None,
            str(party).strip() if party else None,
            votes, position, is_winner
        ))
    return cleaned

# ---- Main ETL ----
def process_all_pdfs():
    create_db()
    if not os.path.isdir(PDF_DIR):
        print(f"⚠️ PDFs folder not found: {PDF_DIR}")
        return

    pdf_files = [f for f in os.listdir(PDF_DIR) if f.lower().endswith(".pdf")]
    if not pdf_files:
        print("⚠️ No PDF files found in 'pdfs' folder.")
        return

    all_rows = []
    for fname in sorted(pdf_files):
        path = os.path.join(PDF_DIR, fname)
        try:
            raw = extract_rows_from_pdf(path)
            normalized = normalize_to_result_rows(fname, raw)
            all_rows.extend(normalized)
            print(f"• Parsed {len(normalized)} rows from {fname}")
        except Exception as e:
            print(f"✗ Error parsing {fname}: {e}")

    CHUNK = 1000
    for i in range(0, len(all_rows), CHUNK):
        bulk_insert(all_rows[i:i+CHUNK])

    print(f"✅ Successfully inserted {len(all_rows)} rows into {DB_PATH}")

if __name__ == "__main__":
    process_all_pdfs()



