# CLAUDE.md — Share of Shelf Analyzer

> Guía completa para que otro Claude retome, entienda y extienda este proyecto.

---

## ¿Qué es esto?

Una aplicación web Streamlit que analiza **fotos y vídeos de lineales de tienda** con
Claude Vision (claude-opus-4-5) para calcular el **Share of Shelf** por marca, tecnología,
especie animal y segmento. También detecta precios, promociones y formatos.

**Usuario:** Alfonso Manrique · Affinity Petcare / GB Foods · Categoría: Category Management / Trade Marketing

---

## Rutas de ficheros

```
C:\Users\amanrique\Downloads\share_of_shelf\
├── app.py                    ← App principal (TODO el código está aquí)
├── requirements.txt          ← Dependencias locales (opencv-python)
├── launch.bat                ← Abre la app y el navegador automáticamente
├── README.md                 ← Instrucciones para el usuario final
├── CLAUDE.md                 ← Este fichero
├── generar_doc.py            ← Script que genera el documento Word funcional
├── Share_of_Shelf_Analyzer_Documento_Funcional.docx  ← Documento funcional generado
└── .streamlit/
    └── secrets.toml          ← API key de Anthropic (NO subir a GitHub)
```

---

## Stack tecnológico

| Componente | Tecnología | Notas |
|---|---|---|
| UI / Frontend | Streamlit | Layout `wide`, sidebar con API key |
| Motor IA | Claude claude-opus-4-5 Vision (Anthropic) | Análisis de imagen vía base64 |
| Gráficos | Plotly (go.Bar, go.Pie) | Interactivos |
| Datos | pandas | groupby con `dropna=False` (crítico) |
| Vídeo | opencv-python | `opencv-python-headless` en cloud Linux |
| Imagen | Pillow | Manipulación de imágenes |

---

## Cómo ejecutar localmente

```bash
# 1. Instalar dependencias (solo la primera vez)
pip install streamlit anthropic plotly pandas opencv-python pillow

# 2. Configurar API key (si no se usa el input de la sidebar)
# Crear .streamlit/secrets.toml con:
# ANTHROPIC_API_KEY = "sk-ant-api03-..."

# 3. Lanzar
streamlit run app.py
# O hacer doble clic en launch.bat
```

---

## API Key — lógica de prioridad

La app busca la API key en este orden:

1. `st.secrets.get("ANTHROPIC_API_KEY")` → fichero `.streamlit/secrets.toml` (modo configurado)
2. `st.session_state["_api_key"]` → introducida por el usuario en el sidebar de la UI

Si no se encuentra ninguna, la app muestra un error y detiene la ejecución (`st.stop()`).

**Versión cloud (Streamlit Cloud):** La key está en Streamlit Cloud Secrets (no en el repo).
**Versión local compartida:** Cada usuario introduce su propia key en el sidebar.

---

## Estructura del código (app.py)

### Constantes y configuración

```python
NUESTRAS_MARCAS = {"advance", "ultima", "natures variety", "natural trainer", "brekkies", "affinity"}
COLORES_TECH    = {"Dry": "#E8472C", "Wet": "#2196F3", "Snacks": "#FF9800", "Otros": "#BDBDBD"}
COLORES_PET     = {"Perro": "#5C6BC0", "Gato": "#26A69A", "Otros": "#BDBDBD"}
COLORES_SEG     = {"Maxi-Medium": "#E8472C", "Mini": "#FF9800",
                   "Esterilizado": "#2196F3", "No Esterilizado": "#26A69A", "N/A": "#BDBDBD"}

PRECIO_INPUT  = 15.0 / 1_000_000   # $ por token input  (claude-opus-4-5)
PRECIO_OUTPUT = 75.0 / 1_000_000   # $ por token output (claude-opus-4-5)
```

### Función principal: `analizar_imagen(image_bytes, media_type)`

- Codifica la imagen en base64
- Llama a `client.messages.create()` con el PROMPT
- Extrae JSON de la respuesta (Claude a veces envuelve el JSON en bloques ```json```)
- Devuelve el dict parseado + `_usage: {input_tokens, output_tokens}`
- Guarda la respuesta cruda en `st.session_state["debug_raw"]` para depuración

### El PROMPT (crítico — modificar con cuidado)

El prompt está en la constante `PROMPT`. Puntos importantes:

- **"IMPORTANTE: Sé lo más granular posible"** — evita que Claude agrupe productos distintos
- **Tecnología por contenido, no por envase** — una caja de cartón puede ser Wet si contiene comida húmeda
- **ancho_relativo suma ~100** — es proporcional, no exacto. Si se pone "exactamente 100", Claude agrupa menos productos
- **max_tokens=4000** — necesario para lineales con muchos productos; con 1500 se corta el JSON

### Parsing del JSON

```python
raw = msg.content[0].text.strip()
if "```" in raw:
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if m:
        raw = m.group(1).strip()
result = json.loads(raw)
```

Claude ocasionalmente envuelve el JSON en bloques markdown. El regex lo extrae.

### Normalización de marcas (acentos)

```python
def normalizar(texto: str) -> str:
    return unicodedata.normalize("NFD", texto.lower()).encode("ascii", "ignore").decode("ascii")

def es_nuestra(marca: str) -> bool:
    return normalizar(marca) in {normalizar(m) for m in NUESTRAS_MARCAS}
```

Necesario porque Claude puede devolver "Última" con acento y `str.lower()` no lo normaliza.

### Bug crítico resuelto: `dropna=False` en groupby de vídeo

```python
df_agg = df_total.groupby(
    ["marca", "pet", "tecnologia", "segmento", "formato"],
    as_index=False,
    dropna=False  # ← CRÍTICO: sin esto, filas con formato=null se pierden silenciosamente
).agg(...)
```

El default de pandas es `dropna=True`, lo que descarta todas las filas donde cualquier
columna del groupby sea `NaN`. Como `formato` y `segmento` pueden ser `null`, se perdían
todos los productos Wet (que en muchos casos no tienen segmento).

### Extraer frames de vídeo

```python
def extraer_frames(video_path: str, intervalo_s: int) -> list[bytes]:
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    ...
```

En cloud usar `opencv-python-headless` en requirements.txt.
En local usar `opencv-python`.

### Mostrar tokens y coste

```python
def mostrar_tokens(input_tokens: int, output_tokens: int, n_frames: int = 1):
    coste = input_tokens * PRECIO_INPUT + output_tokens * PRECIO_OUTPUT
    coste_eur = coste * 0.92  # USD → EUR
    # Renderiza un div azul con el resumen
```

---

## Dimensiones analizadas

| Dimensión | Valores |
|---|---|
| `marca` | Detectada automáticamente. Nuestras (rojo): Advance, Ultima, Nature's Variety, Natural Trainer, Brekkies, Affinity |
| `tecnologia` | Dry / Wet / Snacks |
| `pet` | Perro / Gato / Otros |
| `segmento` | Perro: Maxi-Medium / Mini · Gato: Esterilizado / No Esterilizado · Resto: N/A |
| `formato` | Peso/volumen del envase (ej. "3 kg", "400 g"). Puede ser null |
| `facings` | Número de unidades visibles de frente |
| `ancho_relativo` | Anchura proporcional en balda (0–100, suma ~100 por frame) |
| `precio` | Precio visible en etiqueta (€/unidad). Puede ser null |
| `promocion` | Texto promocional visible. Puede ser null |

---

## Métricas calculadas en la app

- **`sos_ancho`** = `ancho_relativo` del grupo / suma total de `ancho_relativo` × 100
- **`sos_facings`** = `facings` del grupo / suma total de `facings` × 100
- **SoS propio** = suma de `sos_ancho` / `sos_facings` de las marcas que cumplen `es_nuestra()`

---

## Resultados: 7 pestañas + 5 KPIs

**KPIs (parte superior):**
1. SoS Ancho (marcas propias, %)
2. SoS Facings (marcas propias, %)
3. Número de marcas detectadas
4. Productos en promoción
5. Precio medio (marcas propias)

**Pestañas:**
1. **Por marca** — bar chart con radio "Ancho / Facings"
2. **Por tecnología** — bar chart + stacked por marca
3. **Por pet** — bar chart + stacked por marca
4. **Por segmento** — bar chart + stacked por marca
5. **Precios** — bar chart precio medio por marca + tabla
6. **Promociones** — tabla + pie chart promo vs no promo
7. **Detalle** — tabla completa + botón descarga CSV

---

## Despliegue en Streamlit Cloud

- **URL:** https://share-of-shelf-rzsfzappcus3pn2kazsadpg.streamlit.app
- **Repo GitHub:** https://github.com/amanrique-maker/share-of-shelf (público)
- **Token GitHub:** generar desde github.com/settings/tokens y guardar en gestor de contraseñas — nunca en este fichero
- **Secrets en cloud:** Settings → Secrets → `ANTHROPIC_API_KEY = "sk-ant-api03-..."`
- **requirements.txt para cloud:** usar `opencv-python-headless` (no `opencv-python`)

⚠️ El `.streamlit/secrets.toml` local NO se sube a GitHub (está en .gitignore implícito).

---

## Cómo subir cambios a GitHub (y auto-redeploy en Streamlit Cloud)

```python
import requests, base64, json, os

GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]  # exportar antes: set GITHUB_TOKEN=ghp_...
REPO         = "amanrique-maker/share-of-shelf"
API_BASE     = "https://api.github.com"

def push_file(path_local, path_repo, mensaje):
    with open(path_local, "rb") as f:
        content_b64 = base64.b64encode(f.read()).decode()

    r = requests.get(f"{API_BASE}/repos/{REPO}/contents/{path_repo}",
                     headers={"Authorization": f"token {GITHUB_TOKEN}"})
    sha = r.json().get("sha") if r.status_code == 200 else None

    payload = {"message": mensaje, "content": content_b64}
    if sha:
        payload["sha"] = sha

    r = requests.put(f"{API_BASE}/repos/{REPO}/contents/{path_repo}",
                     headers={"Authorization": f"token {GITHUB_TOKEN}",
                               "Content-Type": "application/json"},
                     data=json.dumps(payload))
    return r.status_code  # 200 = actualizado, 201 = creado
```

Streamlit Cloud hace redeploy automático al detectar cambios en el repo.

---

## API Key de Anthropic

La API key se almacena en `.streamlit/secrets.toml` (local) o en Streamlit Cloud Secrets (cloud).
**Nunca se guarda en este fichero ni en el repositorio.**
Cada usuario usa su propia key introducida en la sidebar si no hay secrets configurados.

---

## Cosas pendientes / ideas de mejora

- [ ] Comparativa entre dos fotos (lineal antes/después)
- [ ] Histórico de análisis guardado en CSV local
- [ ] Mapa de calor del lineal (posición + SoS)
- [ ] Exportación a PowerPoint automática con los gráficos
- [ ] Soporte multi-idioma para marcas internacionales
- [ ] Restricción de acceso cloud por dominio @affinity-petcare.com (requiere plan Teams ~$250/mes)

---

## Errores frecuentes y sus soluciones

| Error | Causa | Solución |
|---|---|---|
| `Could not resolve authentication` | API key vacía o inválida | Verificar `.streamlit/secrets.toml` o input de sidebar |
| `Expecting value: line 1 column 1` | Claude devuelve JSON en bloque ```json``` | Ya solucionado con regex en `analizar_imagen()` |
| `Ultima` no se detecta como nuestra | Acento en "Última" | Ya solucionado con `normalizar()` vía unicodedata |
| Wet/Snacks no aparecen en vídeo | pandas dropna=True descarta nulls | Ya solucionado con `dropna=False` en groupby |
| `import cv2` falla en cloud | opencv-python tiene deps de GUI | Usar `opencv-python-headless` en requirements.txt de cloud |
| Solo 3 productos detectados | Claude agrupa si ancho_relativo suma "exactamente 100" | Usar "aproximadamente 100" en el PROMPT + `max_tokens=4000` |
