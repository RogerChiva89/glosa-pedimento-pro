
import re
import io
import tempfile
from datetime import datetime

import pandas as pd
import streamlit as st
from pypdf import PdfReader

try:
    import pdfplumber
except Exception:
    pdfplumber = None

try:
    import pytesseract
    from pdf2image import convert_from_bytes
except Exception:
    pytesseract = None
    convert_from_bytes = None


st.set_page_config(
    page_title="Glosa Pro de Pedimento",
    page_icon="📦",
    layout="wide"
)

# =========================
# ESTILO
# =========================
st.markdown("""
<style>
.block-container {padding-top: 1.4rem;}
.metric-card {
    background: #f7f7f9;
    border: 1px solid #e5e7eb;
    padding: 16px;
    border-radius: 14px;
}
.ok {color: #0a7f28; font-weight: 700;}
.warn {color: #b7791f; font-weight: 700;}
.bad {color: #b00020; font-weight: 700;}
.small-note {font-size: 0.85rem; color:#666;}
</style>
""", unsafe_allow_html=True)

st.title("📦 Glosa Pro de Pedimento")
st.caption("Comparación automática del PEDIMENTO contra factura, packing list, BL/DO, carta traducción y documentos soporte.")

# =========================
# UTILIDADES
# =========================
def normalize(text):
    if text is None:
        return ""
    text = str(text).upper()
    text = text.replace("；", ";").replace("，", ",")
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def clean_number(value):
    if value is None:
        return None
    s = str(value)
    s = s.replace(",", "").replace("$", "").replace("US", "").replace("USD", "")
    s = re.sub(r"[^\d.]", "", s)
    try:
        return float(s)
    except Exception:
        return None

def fmt(v):
    if v is None or v == "":
        return ""
    if isinstance(v, float):
        return f"{v:,.2f}"
    return str(v)

def date_to_ddmmyyyy(text):
    if not text:
        return ""
    t = normalize(text)

    m = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", t)
    if m:
        return f"{int(m.group(1)):02d}/{int(m.group(2)):02d}/{m.group(3)}"

    months = {
        "JAN": "01", "JANUARY": "01",
        "FEB": "02", "FEBRUARY": "02",
        "MAR": "03", "MARCH": "03",
        "APR": "04", "APRIL": "04",
        "MAY": "05",
        "JUN": "06", "JUNE": "06",
        "JUL": "07", "JULY": "07",
        "AUG": "08", "AUGUST": "08",
        "SEP": "09", "SEPTEMBER": "09",
        "OCT": "10", "OCTOBER": "10",
        "NOV": "11", "NOVEMBER": "11",
        "DEC": "12", "DECEMBER": "12",
    }
    m = re.search(r"(JANUARY|JAN|FEBRUARY|FEB|MARCH|MAR|APRIL|APR|MAY|JUNE|JUN|JULY|JUL|AUGUST|AUG|SEPTEMBER|SEP|OCTOBER|OCT|NOVEMBER|NOV|DECEMBER|DEC)\.?\s*(\d{1,2})(?:ST|ND|RD|TH)?[,]?\s*(\d{4})", t)
    if m:
        return f"{int(m.group(2)):02d}/{months[m.group(1)]}/{m.group(3)}"

    return ""

def extract_pdf_text_pypdf(uploaded_file):
    uploaded_file.seek(0)
    reader = PdfReader(uploaded_file)
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        try:
            pages.append(f"\n--- PAGE {i} ---\n" + (page.extract_text() or ""))
        except Exception:
            pages.append(f"\n--- PAGE {i} ---\n")
    return "\n".join(pages)

def extract_pdf_text_pdfplumber(uploaded_file):
    if pdfplumber is None:
        return ""
    uploaded_file.seek(0)
    pages = []
    with pdfplumber.open(uploaded_file) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            try:
                pages.append(f"\n--- PAGE {i} ---\n" + (page.extract_text(x_tolerance=1, y_tolerance=3) or ""))
            except Exception:
                pages.append(f"\n--- PAGE {i} ---\n")
    return "\n".join(pages)

def extract_pdf_text_ocr(uploaded_file, lang="eng+spa"):
    if pytesseract is None or convert_from_bytes is None:
        return ""
    uploaded_file.seek(0)
    pdf_bytes = uploaded_file.read()
    images = convert_from_bytes(pdf_bytes, dpi=220)
    pages = []
    for i, img in enumerate(images, start=1):
        try:
            pages.append(f"\n--- PAGE {i} OCR ---\n" + pytesseract.image_to_string(img, lang=lang))
        except Exception as e:
            pages.append(f"\n--- PAGE {i} OCR ERROR: {e} ---\n")
    return "\n".join(pages)

def read_pdf(uploaded_file, use_ocr=False):
    text1 = extract_pdf_text_pypdf(uploaded_file)
    text2 = extract_pdf_text_pdfplumber(uploaded_file)
    chosen = text2 if len(text2) > len(text1) else text1

    if use_ocr and len(chosen.strip()) < 400:
        ocr_text = extract_pdf_text_ocr(uploaded_file)
        if len(ocr_text.strip()) > len(chosen.strip()):
            chosen = ocr_text

    return chosen

# =========================
# EXTRACTORES
# =========================
def extract_common_fields(text):
    t = normalize(text)
    data = {}

    invs = sorted(set(re.findall(r"\b[A-Z]{1,5}\d{4,}[A-Z0-9\-]*\b", t)))
    hf = [x for x in invs if x.startswith("HF")]
    data["Factura"] = hf[0] if hf else (invs[0] if invs else "")

    data["Fecha factura"] = date_to_ddmmyyyy(t)

    inc = re.search(r"\b(FOB|CIF|CFR|EXW|FCA|DAP|DDP|DDU|CPT|CIP)\b", t)
    data["Incoterm"] = inc.group(1) if inc else ""

    mon = re.search(r"\b(USD|EUR|MXN|CNY|RMB|JPY)\b", t)
    data["Moneda"] = "USD" if "US$" in t else (mon.group(1) if mon else "")

    bl = re.search(r"\b(ZIM[A-Z0-9]{8,}|ONEY[A-Z0-9]+|MAEU[A-Z0-9]+|HLCU[A-Z0-9]+|MEDU[A-Z0-9]+|CMDU[A-Z0-9]+)\b", t)
    data["BL"] = bl.group(1) if bl else ""

    data["Contenedores"] = ", ".join(sorted(set(re.findall(r"\b[A-Z]{4}\d{7}\b", t))))
    data["Sellos"] = ", ".join(sorted(set(re.findall(r"\b[A-Z]?\d{8,12}\b", t))))

    series = sorted(set(re.findall(r"\b(?:25|26)\d{6}\b", t)))
    data["Series"] = ", ".join(series)
    data["Cantidad series"] = len(series)

    vals = []
    for pat in [
        r"TOTAL(?:\(FOB [^)]+\))?[:\sA-Z（）()合计]*US\$?\s*([0-9,]+\.\d{2})",
        r"TOTAL[:\s]*\$?\s*([0-9,]+\.\d{2})",
        r"VAL\.?\s*MON\.?\s*FACT.*?([0-9,]+\.\d{2})",
        r"VALOR\s+DOLARES[:\s]*([0-9,]+\.\d{2})",
    ]:
        for m in re.findall(pat, t):
            n = clean_number(m)
            if n:
                vals.append(n)
    data["Valor factura"] = max(vals) if vals else None

    wt = None
    for pat in [
        r"TOTAL[:\sA-Z（）()]*([0-9,]+\.\d{2,3}|[0-9,]+)\s*KGS?",
        r"PESO\s*BRUTO[:\s]*([0-9,]+\.\d{2,3}|[0-9,]+)",
        r"TOTAL\s*:\s*2X40HC\s*([0-9,]+\.\d{2,3}|[0-9,]+)",
    ]:
        m = re.search(pat, t)
        if m:
            wt = clean_number(m.group(1))
            break
    data["Peso bruto kg"] = wt

    return data

def extract_pedimento(text):
    t = normalize(text)
    data = extract_common_fields(text)

    m = re.search(r"NUM\.?\s*PEDIMENTO[:\s]*([0-9]{2}\s+[0-9]{2}\s+[0-9]{4}\s+[0-9]{7}|[0-9 ]{15,25})", t)
    data["Pedimento"] = m.group(1).strip() if m else ""

    m = re.search(r"\bCVE\.?\s*PEDIM[:\s]*([A-Z0-9]{2})\b", t)
    if not m:
        m = re.search(r"\b(A1|IN|AF|RT|V1)\b", t)
    data["Clave pedimento"] = m.group(1) if m else ""

    m = re.search(r"\bRFC[:\s]*([A-Z&Ñ]{3,4}\d{6}[A-Z0-9]{3})\b", t)
    data["RFC importador"] = m.group(1) if m else ""

    m = re.search(r"NOMBRE,\s*DENOMINACION\s*O\s*RAZON\s*SOCIAL[:\s]*(.*?)\s+(?:VAL\.|DOMICILIO|CURP)", t)
    data["Importador"] = m.group(1).strip() if m else ""

    m = re.search(r"DATOS DEL PROVEEDOR.*?NOMBRE,\s*DENOMINACION\s*O\s*RAZON\s*SOCIAL\s*(.*?)\s+VINCULACION", t)
    data["Proveedor"] = m.group(1).strip() if m else ""

    m = re.search(r"FRACCION.*?(\d{8})", t)
    data["Fraccion"] = m.group(1) if m else ""

    m = re.search(r"FLETE\s*MAR[IÍ]TIMO[:\s]*([0-9,]+\.\d{2}|[0-9,]+)\s*USD", t)
    data["Flete USD"] = clean_number(m.group(1)) if m else None

    m = re.search(r"SEGUROS[:\s]*([0-9,]+\.\d{2}|[0-9,]+)\s*USD", t)
    data["Seguro USD"] = clean_number(m.group(1)) if m else None

    m = re.search(r"UMC\s+CANTIDAD\s+UMC.*?\b6\s+([0-9]+\.\d+)", t)
    data["Cantidad UMC"] = clean_number(m.group(1)) if m else data.get("Cantidad series")

    return data

def extract_merchandise_lines(text):
    t = normalize(text)
    rows = []

    patterns = [
        r"(ELECTRIC FORKLIFT\s+FBL\d+).*?SERIAL NO\.?\s*([0-9;,\s]+).*?(\d+)\s+US\$?([0-9,]+\.\d{2})\s+US\$?([0-9,]+\.\d{2})",
        r"(MONTACARGAS ELECTRICO\s+[0-9.]+\s*TON).*?(\d+)\s+PIEZA\s+([0-9,]+\.\d{2})\s+([0-9,]+\.\d{2})",
    ]

    for pat in patterns:
        for m in re.finditer(pat, t):
            if len(m.groups()) == 5:
                desc, serials, qty, unit, total = m.groups()
                rows.append({
                    "Descripción / Modelo": desc.strip(),
                    "Series detectadas": serials.strip(),
                    "Cantidad": clean_number(qty),
                    "Precio unitario USD": clean_number(unit),
                    "Total USD": clean_number(total),
                })
            elif len(m.groups()) == 4:
                desc, qty, unit, total = m.groups()
                rows.append({
                    "Descripción / Modelo": desc.strip(),
                    "Series detectadas": "",
                    "Cantidad": clean_number(qty),
                    "Precio unitario USD": clean_number(unit),
                    "Total USD": clean_number(total),
                })

    return rows

def compare_values(field, ped_value, doc_values, tolerance=0.02):
    present = [(name, val) for name, val in doc_values.items() if val not in ["", None]]
    if not present:
        return "⚠️ No localizado", ""

    diffs = []
    matches = []

    for name, val in present:
        if isinstance(ped_value, (int, float)) and isinstance(val, (int, float)):
            ok = abs(float(ped_value or 0) - float(val or 0)) <= tolerance
        else:
            ok = normalize(ped_value) == normalize(val)
        if ok:
            matches.append(f"{name}: {fmt(val)}")
        else:
            diffs.append(f"{name}: {fmt(val)}")

    if diffs and not matches:
        return "❌ Diferencia", "; ".join(diffs)
    if diffs and matches:
        return "⚠️ Parcial", "Coincide: " + "; ".join(matches) + " | Diferente: " + "; ".join(diffs)
    return "✔️ Coincide", "; ".join(matches)

def score_status(statuses):
    bad = sum(1 for s in statuses if "❌" in s)
    warn = sum(1 for s in statuses if "⚠️" in s)
    ok = sum(1 for s in statuses if "✔️" in s)
    total = max(len(statuses), 1)
    score = round((ok / total) * 100, 1)
    if bad:
        sem = "🔴 Revisar diferencias críticas"
    elif warn:
        sem = "🟡 Revisar campos no localizados/parciales"
    else:
        sem = "🟢 Glosa limpia"
    return score, sem

# =========================
# SIDEBAR
# =========================
with st.sidebar:
    st.header("Configuración")
    use_ocr = st.checkbox("Usar OCR si el PDF parece escaneado", value=False)
    st.caption("Para OCR en Streamlit Cloud necesitas packages.txt con poppler y tesseract.")
    show_text = st.checkbox("Mostrar texto extraído", value=False)
    tolerance = st.number_input("Tolerancia para importes", min_value=0.0, max_value=10.0, value=0.02, step=0.01)

# =========================
# CARGA
# =========================
ped_file = st.file_uploader("1) Carga el PEDIMENTO PDF", type=["pdf"])
support_files = st.file_uploader(
    "2) Carga documentos soporte PDF: factura, packing, BL/DO, carta traducción, etc.",
    type=["pdf"],
    accept_multiple_files=True
)

if not ped_file:
    st.info("Carga primero el PEDIMENTO.")
    st.stop()

if not support_files:
    st.info("Ahora carga los documentos soporte.")
    st.stop()

# =========================
# PROCESAMIENTO
# =========================
with st.spinner("Procesando PDFs y generando glosa..."):
    ped_text = read_pdf(ped_file, use_ocr=use_ocr)
    ped_data = extract_pedimento(ped_text)

    docs_data = {}
    raw_texts = {"PEDIMENTO": ped_text}
    merch_rows = []

    for f in support_files:
        txt = read_pdf(f, use_ocr=use_ocr)
        raw_texts[f.name] = txt
        docs_data[f.name] = extract_common_fields(txt)
        for row in extract_merchandise_lines(txt):
            row["Documento"] = f.name
            merch_rows.append(row)

# =========================
# DASHBOARD
# =========================
fields = [
    "Factura", "Fecha factura", "Valor factura", "Incoterm", "Moneda",
    "Peso bruto kg", "BL", "Contenedores", "Series", "Cantidad series"
]

rows = []
for field in fields:
    doc_vals = {name: data.get(field) for name, data in docs_data.items()}
    status, detail = compare_values(field, ped_data.get(field), doc_vals, tolerance=tolerance)
    rows.append({
        "Campo": field,
        "Pedimento": fmt(ped_data.get(field)),
        "Estatus": status,
        "Soportes / Diferencias": detail
    })

result_df = pd.DataFrame(rows)
score, sem = score_status(result_df["Estatus"].tolist())

c1, c2, c3, c4 = st.columns(4)
c1.metric("Resultado", sem)
c2.metric("Coincidencia", f"{score}%")
c3.metric("Contenedores pedimento", len([x for x in ped_data.get("Contenedores", "").split(",") if x.strip()]))
c4.metric("Series pedimento", int(ped_data.get("Cantidad series") or 0))

st.divider()

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "✅ Glosa",
    "📄 Pedimento",
    "📎 Soportes",
    "🚜 Mercancía",
    "🧾 Texto extraído"
])

with tab1:
    st.subheader("Resultado de glosa")
    st.dataframe(result_df, use_container_width=True)

    bad_warn = result_df[result_df["Estatus"].str.contains("❌|⚠️", regex=True)]
    if bad_warn.empty:
        st.success("No se detectaron diferencias relevantes.")
    else:
        st.warning("Hay campos con diferencia o no localizados. Revisa la tabla antes de validar el pedimento.")

with tab2:
    st.subheader("Datos detectados del pedimento")
    st.dataframe(pd.DataFrame([ped_data]), use_container_width=True)

with tab3:
    st.subheader("Datos detectados en documentos soporte")
    st.dataframe(pd.DataFrame.from_dict(docs_data, orient="index"), use_container_width=True)

with tab4:
    st.subheader("Detalle de mercancía detectado")
    if merch_rows:
        merch_df = pd.DataFrame(merch_rows)
        st.dataframe(merch_df, use_container_width=True)
        total_qty = pd.to_numeric(merch_df["Cantidad"], errors="coerce").sum()
        total_val = pd.to_numeric(merch_df["Total USD"], errors="coerce").sum()
        st.caption(f"Cantidad detectada: {total_qty:,.2f} | Valor detectado: {total_val:,.2f} USD")
    else:
        st.info("No se logró estructurar detalle de mercancía. La glosa general sí puede funcionar con campos principales.")

with tab5:
    if show_text:
        selected = st.selectbox("Selecciona documento", list(raw_texts.keys()))
        st.text_area("Texto extraído", raw_texts[selected], height=500)
    else:
        st.info("Activa 'Mostrar texto extraído' en la barra lateral.")

# =========================
# EXCEL
# =========================
output = io.BytesIO()
with pd.ExcelWriter(output, engine="openpyxl") as writer:
    result_df.to_excel(writer, index=False, sheet_name="Glosa")
    pd.DataFrame([ped_data]).to_excel(writer, index=False, sheet_name="Pedimento")
    pd.DataFrame.from_dict(docs_data, orient="index").to_excel(writer, sheet_name="Soportes")
    if merch_rows:
        pd.DataFrame(merch_rows).to_excel(writer, index=False, sheet_name="Mercancia")
    pd.DataFrame({
        "Documento": list(raw_texts.keys()),
        "Texto extraido": list(raw_texts.values())
    }).to_excel(writer, index=False, sheet_name="Texto extraido")

st.download_button(
    "⬇️ Descargar reporte Excel de glosa",
    data=output.getvalue(),
    file_name=f"reporte_glosa_pro_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
