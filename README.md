# Glosa Pro de Pedimento

App web en Streamlit para hacer glosa automática de PEDIMENTO contra documentos soporte.

## Funciones

- Carga de PEDIMENTO PDF.
- Carga múltiple de soportes PDF.
- Comparación automática contra:
  - Factura
  - Fecha de factura
  - Valor factura
  - Incoterm
  - Moneda
  - Peso bruto
  - BL
  - Contenedores
  - Series
  - Cantidad de series
- Semáforo de glosa.
- Reporte descargable en Excel.
- Extracción con pypdf + pdfplumber.
- OCR opcional para PDFs escaneados.

## Archivos incluidos

- `app.py`
- `requirements.txt`
- `packages.txt`
- `.streamlit/config.toml`

## Cómo subir a Streamlit Cloud

1. Crea un repositorio en GitHub.
2. Sube todos estos archivos.
3. Entra a https://share.streamlit.io
4. Click en New app.
5. Selecciona tu repositorio.
6. Main file path: `app.py`
7. Click en Deploy.

## Nota sobre OCR

El OCR en Streamlit Cloud necesita `packages.txt`.
Ya se incluye este archivo con:

- poppler-utils
- tesseract-ocr
- tesseract-ocr-eng
- tesseract-ocr-spa

Si el OCR falla, deja desactivada la casilla de OCR y usa PDFs con texto seleccionable.
