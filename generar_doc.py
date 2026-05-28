"""
Genera el documento funcional de Share of Shelf Analyzer.
"""

from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor, Cm, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import datetime

# ── Colores corporativos ──────────────────────────────────────────────────────
AZUL       = RGBColor(0x1F, 0x49, 0x7D)   # Azul oscuro
AZUL_CLARO = RGBColor(0xBD, 0xD7, 0xEE)   # Cabecera tabla
ROJO       = RGBColor(0xC0, 0x00, 0x00)   # Marcas propias
GRIS       = RGBColor(0x40, 0x40, 0x40)   # Texto general
GRIS_CLARO = RGBColor(0xF2, 0xF2, 0xF2)   # Fila par tabla

HOY = datetime.date.today().strftime("%d de %B de %Y").replace(
    "January","enero").replace("February","febrero").replace("March","marzo"
    ).replace("April","abril").replace("May","mayo").replace("June","junio"
    ).replace("July","julio").replace("August","agosto").replace("September","septiembre"
    ).replace("October","octubre").replace("November","noviembre").replace("December","diciembre")


# ── Helpers ───────────────────────────────────────────────────────────────────

def set_cell_bg(cell, hex_color: str):
    """Aplica color de fondo a una celda."""
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)

def set_cell_border(cell, **kwargs):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for edge in ("top","left","bottom","right"):
        border = OxmlElement(f"w:{edge}")
        border.set(qn("w:val"),   kwargs.get("val",   "single"))
        border.set(qn("w:sz"),    kwargs.get("sz",    "4"))
        border.set(qn("w:space"), "0")
        border.set(qn("w:color"), kwargs.get("color", "CCCCCC"))
        tcBorders.append(border)
    tcPr.append(tcBorders)

def add_hrule(doc, color="1F497D", sz=12):
    """Línea horizontal decorativa."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after  = Pt(2)
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"),   "single")
    bottom.set(qn("w:sz"),    str(sz))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    pBdr.append(bottom)
    pPr.append(pBdr)
    return p

def h1(doc, texto):
    p = doc.add_heading(texto, level=1)
    run = p.runs[0]
    run.font.color.rgb = AZUL
    run.font.size = Pt(16)
    run.font.bold = True
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after  = Pt(6)
    add_hrule(doc)
    return p

def h2(doc, texto):
    p = doc.add_heading(texto, level=2)
    run = p.runs[0]
    run.font.color.rgb = AZUL
    run.font.size = Pt(13)
    run.font.bold = True
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after  = Pt(4)
    return p

def h3(doc, texto):
    p = doc.add_heading(texto, level=3)
    run = p.runs[0]
    run.font.color.rgb = GRIS
    run.font.size = Pt(11)
    run.font.bold = True
    run.font.italic = False
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after  = Pt(2)
    return p

def body(doc, texto, bold_parts=None):
    """Párrafo de cuerpo. bold_parts = lista de strings a poner en negrita."""
    if bold_parts is None:
        p = doc.add_paragraph(texto)
        p.paragraph_format.space_after = Pt(6)
        for run in p.runs:
            run.font.color.rgb = GRIS
            run.font.size = Pt(11)
        return p
    # Versión con negrita parcial
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    remaining = texto
    for bp in bold_parts:
        idx = remaining.find(bp)
        if idx == -1:
            continue
        before = remaining[:idx]
        if before:
            r = p.add_run(before)
            r.font.color.rgb = GRIS
            r.font.size = Pt(11)
        r = p.add_run(bp)
        r.bold = True
        r.font.color.rgb = GRIS
        r.font.size = Pt(11)
        remaining = remaining[idx+len(bp):]
    if remaining:
        r = p.add_run(remaining)
        r.font.color.rgb = GRIS
        r.font.size = Pt(11)
    return p

def bullet(doc, texto, level=0, bold_parts=None):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent  = Cm(0.5 + level * 0.8)
    p.paragraph_format.space_after  = Pt(3)
    if bold_parts is None:
        r = p.add_run(texto)
        r.font.color.rgb = GRIS
        r.font.size = Pt(11)
    else:
        remaining = texto
        for bp in bold_parts:
            idx = remaining.find(bp)
            if idx == -1:
                continue
            if remaining[:idx]:
                r = p.add_run(remaining[:idx])
                r.font.color.rgb = GRIS
                r.font.size = Pt(11)
            r = p.add_run(bp)
            r.bold = True
            r.font.color.rgb = GRIS
            r.font.size = Pt(11)
            remaining = remaining[idx+len(bp):]
        if remaining:
            r = p.add_run(remaining)
            r.font.color.rgb = GRIS
            r.font.size = Pt(11)
    return p

def info_box(doc, titulo, contenido_lines):
    """Caja de información con fondo azul claro."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.rows[0].cells[0]
    set_cell_bg(cell, "EBF3FB")
    set_cell_border(cell, val="single", sz="4", color="1F497D")
    cell.width = Inches(6.5)
    if titulo:
        p = cell.add_paragraph()
        r = p.add_run(titulo)
        r.bold = True
        r.font.color.rgb = AZUL
        r.font.size = Pt(11)
    for line in contenido_lines:
        p = cell.add_paragraph(line)
        p.paragraph_format.space_after = Pt(2)
        for run in p.runs:
            run.font.size = Pt(10)
            run.font.color.rgb = GRIS
    doc.add_paragraph()  # espacio

def make_table(doc, headers, rows, col_widths_cm=None):
    """Tabla con cabecera azul."""
    n_cols = len(headers)
    tbl = doc.add_table(rows=1 + len(rows), cols=n_cols)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    # Cabecera
    hdr_row = tbl.rows[0]
    for i, h in enumerate(headers):
        cell = hdr_row.cells[i]
        set_cell_bg(cell, "1F497D")
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.bold = True
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        r.font.size = Pt(10)
        if col_widths_cm:
            cell.width = Cm(col_widths_cm[i])

    # Filas
    for ri, row_data in enumerate(rows):
        row_obj = tbl.rows[ri + 1]
        bg = "F2F2F2" if ri % 2 == 0 else "FFFFFF"
        for ci, val in enumerate(row_data):
            cell = row_obj.cells[ci]
            set_cell_bg(cell, bg)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(val))
            r.font.size = Pt(10)
            r.font.color.rgb = GRIS
            if col_widths_cm:
                cell.width = Cm(col_widths_cm[ci])
    doc.add_paragraph()
    return tbl


# ── Documento ─────────────────────────────────────────────────────────────────

doc = Document()

# Márgenes
for section in doc.sections:
    section.top_margin    = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin   = Cm(2.8)
    section.right_margin  = Cm(2.8)

# Estilo base del documento
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(11)

# ══════════════════════════════════════════════════════════════════════════════
# PORTADA
# ══════════════════════════════════════════════════════════════════════════════

doc.add_paragraph()
doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("🛒  Share of Shelf Analyzer")
r.font.size  = Pt(28)
r.font.bold  = True
r.font.color.rgb = AZUL

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Documento Funcional")
r.font.size = Pt(16)
r.font.color.rgb = GRIS

add_hrule(doc)

doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Herramienta de análisis visual de baldas de tienda\nmediante Inteligencia Artificial")
r.font.size = Pt(13)
r.font.color.rgb = GRIS
r.font.italic = True

doc.add_paragraph()
doc.add_paragraph()

info_box(doc, None, [
    f"Versión:        1.0",
    f"Fecha:          {HOY}",
    "Área:           Category Management / Trade Marketing",
    "Empresa:        Affinity Petcare / GB Foods",
    "Aplicación:     share-of-shelf-rzsfzappcus3pn2kazsadpg.streamlit.app",
])

doc.add_page_break()

# ══════════════════════════════════════════════════════════════════════════════
# 1. INTRODUCCIÓN Y OBJETIVO
# ══════════════════════════════════════════════════════════════════════════════

h1(doc, "1.  Introducción y Objetivo")

body(doc,
    "Share of Shelf Analyzer es una aplicación web interna que permite calcular y visualizar "
    "automáticamente el share of shelf (cuota de espacio en balda) de cada marca en puntos de venta, "
    "a partir de fotografías o vídeos tomados en tienda.",
    bold_parts=["Share of Shelf Analyzer", "share of shelf"]
)

body(doc,
    "El análisis lo realiza Claude, el modelo de Inteligencia Artificial de Anthropic, que procesa "
    "las imágenes con capacidad de visión avanzada e identifica cada referencia visible: marca, "
    "tecnología de producto, especie animal, segmento, precio, promoción y formato/peso.",
    bold_parts=["Claude"]
)

h2(doc, "Objetivos principales")

bullet(doc, "Medir el share of shelf propio vs. competencia de forma rápida y objetiva.", bold_parts=["share of shelf"])
bullet(doc, "Eliminar el conteo manual y subjetivo de facings en tienda.")
bullet(doc, "Obtener datos comparables entre visitas, tiendas y períodos.")
bullet(doc, "Detectar presencia de promociones y precios en lineal.")
bullet(doc, "Agilizar la toma de decisiones en Category Management y Trade Marketing.")

# ══════════════════════════════════════════════════════════════════════════════
# 2. ARQUITECTURA TECNOLÓGICA
# ══════════════════════════════════════════════════════════════════════════════

h1(doc, "2.  Arquitectura Tecnológica")

make_table(doc,
    ["Componente", "Tecnología", "Función"],
    [
        ["Frontend / UI",       "Streamlit (Python)",               "Interfaz web accesible desde navegador"],
        ["Motor de IA",         "Claude claude-opus-4-5 Vision (Anthropic)", "Análisis y extracción de datos de imagen"],
        ["Visualización",       "Plotly",                           "Gráficas interactivas de resultados"],
        ["Procesamiento vídeo", "OpenCV",                           "Extracción de frames del vídeo"],
        ["Datos",               "pandas",                           "Agregación y tratamiento de resultados"],
        ["Despliegue",          "Streamlit Community Cloud",        "Hosting web público con acceso restringido"],
        ["Código fuente",       "GitHub (amanrique-maker)",         "Control de versiones y CI/CD automático"],
    ],
    col_widths_cm=[4.0, 5.0, 7.0]
)

body(doc,
    "El flujo de datos es el siguiente: el usuario sube una imagen o vídeo → la aplicación "
    "codifica el contenido en base64 y lo envía a la API de Anthropic → Claude devuelve un JSON "
    "estructurado con todos los productos detectados → la app procesa el JSON y genera las "
    "visualizaciones.", bold_parts=["base64", "JSON"]
)

# ══════════════════════════════════════════════════════════════════════════════
# 3. ACCESO A LA APLICACIÓN
# ══════════════════════════════════════════════════════════════════════════════

h1(doc, "3.  Acceso a la Aplicación")

h2(doc, "URL pública")
body(doc, "https://share-of-shelf-rzsfzappcus3pn2kazsadpg.streamlit.app")

h2(doc, "Control de acceso")
body(doc,
    "La aplicación está restringida a usuarios autorizados (emails individuales). "
    "Solo pueden acceder las personas que hayan sido añadidas por el administrador en la "
    "configuración de Streamlit Cloud (Settings → Sharing → Only specific people).",
    bold_parts=["Settings → Sharing → Only specific people"]
)

h2(doc, "Ejecución local (opcional)")
body(doc,
    "Para equipos con acceso al repositorio, la app también puede ejecutarse localmente "
    "haciendo doble clic en el acceso directo del escritorio (Share of Shelf.lnk) "
    "o ejecutando launch.bat desde la carpeta del proyecto.",
    bold_parts=["Share of Shelf.lnk", "launch.bat"]
)

# ══════════════════════════════════════════════════════════════════════════════
# 4. DIMENSIONES DE ANÁLISIS
# ══════════════════════════════════════════════════════════════════════════════

h1(doc, "4.  Dimensiones de Análisis")

body(doc,
    "Para cada referencia visible en balda, la IA extrae automáticamente las siguientes dimensiones:"
)

make_table(doc,
    ["Dimensión", "Valores posibles", "Descripción"],
    [
        ["Marca",       "Detectada automáticamente",
                        "Nombre de la marca del producto. Las marcas propias se destacan en rojo en los gráficos."],
        ["Tecnología",  "Dry · Wet · Snacks",
                        "Dry = pienso seco (bolsas/sacos). Wet = comida húmeda (latas, sobres, tarrinas). Snacks = premios y complementos."],
        ["Pet",         "Perro · Gato · Otros",
                        "Especie animal a la que está dirigido el producto."],
        ["Segmento",    "Maxi-Medium · Mini (perro)\nEsterilizado · No Esterilizado (gato)",
                        "Subsegmento dentro de la categoría pet."],
        ["Precio",      "Importe en € (por unidad)",
                        "Precio visible en la etiqueta. La IA calcula precio por unidad si hay multipack."],
        ["Promoción",   "2x1 · 2ª ud. 50% · Descuento %\n· Sin promoción",
                        "Detecta carteles o etiquetas promocionales visibles en el lineal."],
        ["Formato",     "Peso o volumen (ej. 3 Kg, 400 g)",
                        "Formato o gramaje del producto identificado en el packaging."],
        ["Ancho relativo", "Valor proporcional 0–100",
                        "Espacio proporcional que ocupa cada referencia en el lineal (suma ~100 por frame)."],
    ],
    col_widths_cm=[3.5, 4.5, 8.2]
)

h2(doc, "Marcas propias (resaltadas en rojo)")
p = doc.add_paragraph()
marcas = ["Advance", "Ultima", "Nature's Variety", "Natural Trainer", "Brekkies", "Affinity"]
for i, m in enumerate(marcas):
    r = p.add_run(m)
    r.bold = True
    r.font.color.rgb = ROJO
    r.font.size = Pt(11)
    if i < len(marcas) - 1:
        r2 = p.add_run("  ·  ")
        r2.font.color.rgb = GRIS
        r2.font.size = Pt(11)

# ══════════════════════════════════════════════════════════════════════════════
# 5. MODOS DE ANÁLISIS
# ══════════════════════════════════════════════════════════════════════════════

h1(doc, "5.  Modos de Análisis")

h2(doc, "📷  Modo Foto")

body(doc,
    "Permite analizar una imagen estática de la balda. Es el modo más rápido y adecuado "
    "cuando se dispone de una fotografía de calidad de toda la sección."
)

h3(doc, "Pasos")
bullet(doc, "Seleccionar el modo Foto en el selector de la barra lateral.", bold_parts=["Foto"])
bullet(doc, "Subir la imagen (formatos aceptados: JPG, PNG, WEBP).")
bullet(doc, "Pulsar el botón Analizar.")
bullet(doc, "En segundos aparecen los resultados en 7 pestañas.", bold_parts=["Analizar"])

h3(doc, "Consideraciones")
bullet(doc, "La imagen debe ser nítida y con buena iluminación.")
bullet(doc, "Se recomienda que la balda ocupe la mayor parte del encuadre.")
bullet(doc, "Imágenes muy pequeñas o borrosas pueden reducir la precisión del análisis.")

doc.add_paragraph()
h2(doc, "🎬  Modo Vídeo")

body(doc,
    "Permite analizar un vídeo grabado mientras se recorre el pasillo de la tienda. "
    "La app extrae automáticamente fotogramas a intervalos regulares y analiza cada uno "
    "de forma independiente. El resultado final es el promedio ponderado de todos los frames."
)

h3(doc, "Pasos")
bullet(doc, "Seleccionar el modo Vídeo en el selector de la barra lateral.", bold_parts=["Vídeo"])
bullet(doc, "Subir el vídeo (formatos aceptados: MP4, MOV, AVI).")
bullet(doc, "Ajustar cada cuántos segundos se extrae un frame (por defecto, cada 2 s).")
bullet(doc, "Pulsar el botón Analizar vídeo.", bold_parts=["Analizar vídeo"])
bullet(doc, "La app muestra el progreso frame a frame y al finalizar presenta los resultados agregados.")

h3(doc, "Ventajas vs. foto")
bullet(doc, "Captura toda la extensión de un pasillo largo en una sola operación.")
bullet(doc, "Reduce la posibilidad de perder secciones del lineal.")
bullet(doc, "El promedio de frames suaviza errores puntuales de detección.")

# ══════════════════════════════════════════════════════════════════════════════
# 6. RESULTADOS Y VISUALIZACIONES
# ══════════════════════════════════════════════════════════════════════════════

h1(doc, "6.  Resultados y Visualizaciones")

body(doc,
    "Los resultados se presentan en 7 pestañas interactivas más un panel de métricas resumen:"
)

make_table(doc,
    ["Pestaña", "Contenido"],
    [
        ["Por marca",       "Gráfico de barras horizontales con el share of shelf (ancho y facings) por marca. "
                            "Las marcas propias aparecen en rojo."],
        ["Por tecnología",  "Share of shelf desagregado por Dry, Wet y Snacks."],
        ["Por pet",         "Distribución del espacio entre productos de Perro, Gato y Otros."],
        ["Por segmento",    "Share of shelf por subsegmento: Maxi-Medium / Mini (perro) y Esterilizado / "
                            "No Esterilizado (gato)."],
        ["Precios",         "Distribución de precios por marca y gráfico de precio medio. Permite comparar "
                            "el posicionamiento de precio propio vs. competencia."],
        ["Promociones",     "Resumen de productos en promoción: tipo de oferta detectada y marcas afectadas."],
        ["Detalle",         "Tabla completa con todos los productos detectados y sus atributos. "
                            "Exportable a CSV con un clic."],
    ],
    col_widths_cm=[4.0, 12.2]
)

h2(doc, "Panel de métricas KPI")

body(doc, "En la parte superior de los resultados se muestran 5 KPIs de un vistazo:")

make_table(doc,
    ["KPI", "Descripción"],
    [
        ["SoS Ancho (propio)",    "Porcentaje del espacio de balda ocupado por las marcas propias, basado en el ancho relativo."],
        ["SoS Facings (propio)",  "Porcentaje de facings (unidades frontales) de marcas propias sobre el total."],
        ["Marcas detectadas",     "Número de marcas distintas identificadas en el lineal."],
        ["Productos en promo",    "Número de referencias que muestran algún tipo de promoción visible."],
        ["Precio medio (propio)", "Precio medio por unidad de las marcas propias detectadas."],
    ],
    col_widths_cm=[5.0, 11.2]
)

# ══════════════════════════════════════════════════════════════════════════════
# 7. MÉTRICAS CALCULADAS
# ══════════════════════════════════════════════════════════════════════════════

h1(doc, "7.  Métricas Calculadas")

h2(doc, "Share of Shelf por Ancho (sos_ancho)")
body(doc,
    "Claude estima el ancho relativo de cada referencia en la balda en una escala de 0 a 100 "
    "(donde 100 representa el total del lineal visible). El share of shelf por ancho se calcula "
    "como el porcentaje del ancho relativo acumulado de cada marca sobre el total.",
    bold_parts=["ancho relativo"]
)
body(doc,
    "Esta métrica es más representativa que el conteo de facings porque tiene en cuenta que "
    "un producto grande (p.ej. saco de 20 kg) ocupa proporcionalmente más espacio que un "
    "producto pequeño (p.ej. sobre húmedo de 100 g)."
)

h2(doc, "Share of Shelf por Facings (sos_facings)")
body(doc,
    "Métrica clásica: número de facings (unidades frontales visibles) de cada marca dividido "
    "entre el total de facings detectados. Claude cuenta directamente los facings de cada "
    "referencia."
)

h2(doc, "Coste de uso (tokens)")
body(doc,
    "Tras cada análisis, la aplicación muestra de forma transparente el número de tokens "
    "consumidos (entrada y salida) y el coste estimado en euros. Esto permite controlar el "
    "gasto en API de forma sencilla.",
    bold_parts=["tokens", "coste estimado en euros"]
)

info_box(doc, "Referencia de coste aproximado", [
    "Una foto de balda estándar consume entre 8.000 y 15.000 tokens de entrada.",
    "Coste por análisis de foto: ~0,15 – 0,25 €.",
    "Coste por análisis de vídeo (10 frames): ~1,50 – 2,50 €.",
    "Los precios son orientativos y dependen de la complejidad de la imagen.",
])

# ══════════════════════════════════════════════════════════════════════════════
# 8. FLUJO DE USO RECOMENDADO
# ══════════════════════════════════════════════════════════════════════════════

h1(doc, "8.  Flujo de Uso Recomendado")

body(doc, "Para obtener los mejores resultados se recomienda el siguiente flujo de trabajo:")

make_table(doc,
    ["Paso", "Acción", "Recomendación"],
    [
        ["1", "Capturar el lineal",
              "Foto: encuadre completo, buena iluminación, sin reflejos. Vídeo: recorrer el pasillo despacio y con la cámara estable."],
        ["2", "Acceder a la app",
              "Abrir https://share-of-shelf-rzsfzappcus3pn2kazsadpg.streamlit.app desde cualquier navegador."],
        ["3", "Seleccionar modo",
              "Foto si se dispone de una imagen estática. Vídeo si se grabó un recorrido de pasillo."],
        ["4", "Subir el archivo",
              "Arrastrar y soltar o usar el botón de carga. Tamaño máximo recomendado: 20 MB."],
        ["5", "Analizar",
              "Pulsar el botón de análisis y esperar. La app muestra progreso en tiempo real."],
        ["6", "Revisar resultados",
              "Navegar por las 7 pestañas. Verificar que los productos detectados son coherentes."],
        ["7", "Exportar",
              "Descargar el CSV desde la pestaña Detalle para análisis adicionales en Excel."],
    ],
    col_widths_cm=[1.0, 3.5, 11.7]
)

# ══════════════════════════════════════════════════════════════════════════════
# 9. LIMITACIONES Y CONSIDERACIONES
# ══════════════════════════════════════════════════════════════════════════════

h1(doc, "9.  Limitaciones y Consideraciones")

h2(doc, "Precisión del análisis")
bullet(doc, "La precisión depende de la calidad de la imagen (nitidez, iluminación, ángulo).")
bullet(doc, "Productos con packaging muy similar entre marcas pueden confundirse.")
bullet(doc, "El ancho relativo es una estimación proporcional, no una medición exacta en cm.")
bullet(doc, "Productos tapados parcialmente por otros o por el ángulo pueden no detectarse.")

h2(doc, "Precios y promociones")
bullet(doc, "Solo se detectan precios y promociones visibles en la imagen (etiquetas de balda, carteles).")
bullet(doc, "Si la etiqueta de precio no es legible, el campo puede quedar vacío.")

h2(doc, "Coste de uso")
bullet(doc, "Cada análisis consume tokens de la API de Anthropic, con un coste asociado.")
bullet(doc, "Se recomienda usar el modo foto cuando sea suficiente, para minimizar costes.")
bullet(doc, "Los vídeos largos con intervalos cortos entre frames generan muchos análisis.")

h2(doc, "Privacidad y seguridad")
bullet(doc, "Las imágenes se envían a la API de Anthropic para su procesamiento (datos en tránsito cifrados).")
bullet(doc, "No se almacenan imágenes en la aplicación ni en servidores propios.")
bullet(doc, "La API key de Anthropic está almacenada en Streamlit Secrets, no en el código fuente.")

# ══════════════════════════════════════════════════════════════════════════════
# 10. GLOSARIO
# ══════════════════════════════════════════════════════════════════════════════

h1(doc, "10.  Glosario")

make_table(doc,
    ["Término", "Definición"],
    [
        ["Share of Shelf (SoS)", "Porcentaje del espacio de balda ocupado por una marca respecto al total del lineal."],
        ["Facing",               "Unidad de producto visible de frente en la balda (una lata, un saco, etc.)."],
        ["Ancho relativo",       "Estimación proporcional del espacio horizontal que ocupa un producto en la balda (escala 0–100)."],
        ["Lineal",               "El espacio físico de exposición de productos en una estantería de tienda."],
        ["Frame",                "Fotograma extraído de un vídeo para su análisis independiente."],
        ["Token",                "Unidad de medida de procesamiento de los modelos de IA. Equivale aproximadamente a 3/4 de una palabra en inglés."],
        ["Dry",                  "Categoría de producto: pienso seco (bolsas, sacos de croquetas)."],
        ["Wet",                  "Categoría de producto: comida húmeda (latas, sobres, tarrinas, brick)."],
        ["Snacks",               "Categoría de producto: premios, sticks, palitos y complementos para mascotas."],
        ["KPI",                  "Key Performance Indicator — métrica clave de rendimiento."],
        ["CSV",                  "Formato de archivo de texto con datos separados por comas, importable en Excel."],
    ],
    col_widths_cm=[4.5, 11.7]
)

# ══════════════════════════════════════════════════════════════════════════════
# PIE DE PÁGINA
# ══════════════════════════════════════════════════════════════════════════════

from docx.oxml.ns import nsmap
from docx.oxml import OxmlElement as OE

section = doc.sections[0]
footer = section.footer
fp = footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
r1 = fp.add_run("Share of Shelf Analyzer — Documento Funcional v1.0 — Affinity Petcare / GB Foods")
r1.font.size = Pt(8)
r1.font.color.rgb = RGBColor(0x80, 0x80, 0x80)

# ── Guardar ────────────────────────────────────────────────────────────────
output_path = Path(__file__).parent / "Share_of_Shelf_Analyzer_Documento_Funcional.docx"
doc.save(output_path)
print(f"Documento guardado en: {output_path}")
