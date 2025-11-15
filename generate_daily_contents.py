import re
from pathlib import Path

from PyPDF2 import PdfReader

# === Paramètres à adapter si besoin ===
PDF_NAME = "La Bonne part 2024.pdf"   # Nom du fichier PDF source
OUTPUT_JS = "dailyContents.generated.js"

YEAR_SOURCE = 2024   # année du livre
YEAR_TARGET = 2026   # année de l'application


# -----------------------------
# Utilitaires
# -----------------------------
def normalize_spaces(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def month_to_number(month_text: str) -> str:
    """Convertit le mois en numéro (01-12) en gérant les espaces bizarres."""
    m = normalize_spaces(month_text).lower()
    m = (
        m.replace("é", "e")
        .replace("û", "u")
        .replace("ù", "u")
        .replace("ï", "i")
        .replace("î", "i")
        .replace("ô", "o")
    )
    # enlève tous les espaces ("j anvier" -> "janvier")
    m = m.replace(" ", "")

    if "janvi" in m:
        return "01"
    if "fevri" in m or "fevr" in m:
        return "02"
    if "mars" in m:
        return "03"
    if "avril" in m or "avr" in m:
        return "04"
    if m == "mai":
        return "05"
    if m == "juin":
        return "06"
    if "juillet" in m:
        return "07"
    if "aout" in m or "août" in m:
        return "08"
    if "septem" in m or m == "sept":
        return "09"
    if "octob" in m or m == "oct":
        return "10"
    if "novem" in m or m == "nov":
        return "11"
    if "decem" in m or m == "dec":
        return "12"

    raise ValueError(f"Mois non reconnu: {month_text!r} (normalisé: {m!r})")


def js_escape_double_quotes(s: str) -> str:
    s = s.replace("\\", "\\\\")
    s = s.replace('"', '\\"')
    s = s.replace("\r", "")
    return s


def js_escape_backticks(s: str) -> str:
    s = s.replace("`", "\\`")
    s = s.replace("\r", "")
    return s


def format_date_key(year: int, month_str: str, day_str: str) -> str:
    return f"{year}-{month_str}-{day_str}"


# -----------------------------
# Lecture du PDF
# -----------------------------
pdf_path = Path(PDF_NAME)
if not pdf_path.exists():
    raise SystemExit(f"PDF introuvable: {pdf_path.resolve()}")

reader = PdfReader(str(pdf_path))

full_text = ""
for page in reader.pages:
    # Concatène toutes les pages
    full_text += page.extract_text() + "\n"

# -----------------------------
# Extraction des entrées quotidiennes
# -----------------------------
# On repère les en-têtes du style :
#   Lundi 1er janvier 2024
#   Mardi 02 janvier 2024
# etc.

pattern = re.compile(
    r"(Lundi|Mardi|Mercredi|Jeudi|Vendredi|Samedi|Dimanche)\s+"
    r"(\d{1,2}(?:er)?)\s+"
    r"([A-Za-zéûîôâàùêëïç\s]+?)\s+"
    + str(YEAR_SOURCE)
)

matches = list(pattern.finditer(full_text))
print(f"En-têtes de jours trouvés dans le PDF : {len(matches)}")

entries = []

for i, m in enumerate(matches):
    start = m.start()
    end = matches[i + 1].start() if i + 1 < len(matches) else len(full_text)
    chunk = full_text[start:end]

    # Split en lignes, nettoyage
    lines = [l.strip() for l in chunk.split("\n") if l.strip()]

    if len(lines) < 2:
        continue

    # Ex : "Lundi 1er janvier 2024"
    weekday = m.group(1)
    day_raw = m.group(2)   # "1er" ou "02" etc.
    month_raw = m.group(3) # "j anvier", "janvier"...

    # Jour
    day_num = int(re.search(r"\d{1,2}", day_raw).group(0))
    day_str = f"{day_num:02d}"

    # Mois
    month_str = month_to_number(month_raw)

    # Gestion du 29 février d'une année bissextile (2024) vers 2026 (non bissextile)
    if month_str == "02" and day_str == "29":
        # Option simple : on mappe sur le 28 février 2026
        print("⚠️ 29 février détecté : mappé sur 28/02/2026")
        day_str = "28"

    date_key = format_date_key(YEAR_TARGET, month_str, day_str)

    # Titre = en général la 2e ligne : verset / titre du jour
    title = lines[1]
    # Corps = toutes les lignes suivantes
    body = "\n".join(lines[2:])

    entries.append(
        {
            "date_key": date_key,
            "weekday": weekday,
            "title": title,
            "body": body,
        }
    )

print(f"Entrées quotidiennes extraites : {len(entries)}")

# -----------------------------
# Génération du JS
# -----------------------------
lines_js = []
lines_js.append("const dailyContents = {")
for e in entries:
    key = e["date_key"]
    title_js = js_escape_double_quotes(e["title"])
    body_js = js_escape_backticks(e["body"])

    lines_js.append(f'  "{key}": {{')
    lines_js.append(f'    title: "{title_js}",')
    lines_js.append("    body: `")
    lines_js.append(body_js)
    lines_js.append("    `")
    lines_js.append("  },")

lines_js.append("};")
lines_js.append("")
# si tu veux, tu peux commenter la ligne suivante et coller directement dans app.js
lines_js.append("// export default dailyContents;")

output = "\n".join(lines_js)

out_path = Path(OUTPUT_JS)
out_path.write_text(output, encoding="utf-8")
print(f"✅ Fichier JS généré : {out_path.resolve()}")
