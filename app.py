import streamlit as st
import anthropic
import base64
import json
import re
import unicodedata
import tempfile
import os
import html
import cv2
import pandas as pd
import plotly.graph_objects as go
import requests
from urllib.parse import urlparse

# ── Configuración ──────────────────────────────────────────────────────────────
NUESTRAS_MARCAS = {
    "advance", "ultima", "natures variety", "nature's variety",
    "natural trainer", "brekkies", "affinity"
}

COLORES_TECH = {"Dry": "#E8472C", "Wet": "#2196F3", "Snacks": "#FF9800", "Otros": "#BDBDBD"}
COLORES_PET  = {"Perro": "#5C6BC0", "Gato": "#26A69A", "Otros": "#BDBDBD"}
COLORES_SEG  = {
    "Maxi-Medium": "#E8472C", "Mini": "#FF9800",
    "Esterilizado": "#2196F3", "No Esterilizado": "#26A69A", "N/A": "#BDBDBD",
}

# ── Constantes globales ────────────────────────────────────────────────────────
MODEL                = "claude-opus-4-5"
ALLOWED_MEDIA_TYPES  = frozenset({"image/jpeg", "image/png", "image/webp", "image/gif"})
ALLOWED_OLLAMA_HOSTS = frozenset({"localhost", "127.0.0.1"})
MAX_FRAMES           = 20
PRECIO_INPUT         = 15.0 / 1_000_000   # $ por token input  (claude-opus-4-5)
PRECIO_OUTPUT        = 75.0 / 1_000_000   # $ por token output (claude-opus-4-5)
FX_USD_EUR           = 0.92               # USD → EUR aproximado

# ── Provider config ────────────────────────────────────────────────────────────
PROVIDERS = ["Claude (Anthropic)", "HuggingFace Inference API", "Ollama (local)"]

HF_MODELS = [
    "Qwen/Qwen2.5-VL-7B-Instruct",
    "meta-llama/Llama-3.2-11B-Vision-Instruct",
    "microsoft/Phi-4-multimodal-instruct",
]

OLLAMA_MODELS = [
    "qwen2.5vl:7b",
    "llama3.2-vision:11b",
    "llava:13b",
    "moondream",
]

def normalizar(texto: str) -> str:
    return unicodedata.normalize("NFD", texto.lower()).encode("ascii", "ignore").decode("ascii")

def es_nuestra(marca: str) -> bool:
    return normalizar(marca) in {normalizar(m) for m in NUESTRAS_MARCAS}

# ── Prompt ─────────────────────────────────────────────────────────────────────
PROMPT = """Analiza esta imagen de baldas de una tienda de alimentación para mascotas.

IMPORTANTE: Sé lo más granular posible. Cada fila representa una combinación única de Marca + Pet + Tecnología + Segmento + Formato. No agrupes productos distintos en una sola fila.

Para cada grupo de productos visibles identifica:

1. MARCA (ej: Advance, Purina, Royal Canin…). Si no se distingue → "Otros".
2. PET: "Perro", "Gato" o "Otros".
3. TECNOLOGÍA — clasifica por el CONTENIDO, no por la forma del envase:
   - "Dry"    → SOLO bolsas o sacos que contengan pienso seco / croquetas
   - "Wet"    → cualquier envase con comida húmeda: latas metálicas, tarrinas, sobres/pouches, brick, tetra pak, cajas de cartón con comida húmeda, tarros de cristal
   - "Snacks" → premios, sticks, palitos, huesos masticables, golosinas, helados para mascotas
   ATENCIÓN: una caja de cartón NO es automáticamente Dry. Fíjate en las imágenes y texto del envase para determinar si es húmedo o snack.
4. SEGMENTO:
   - Perro → "Maxi-Medium" o "Mini"
   - Gato  → "Esterilizado" o "No Esterilizado"
   - Snacks / Otros → "N/A"
5. FORMATO: peso o tamaño (ej: "3 kg", "1.5 kg", "400 g"). Si no se ve → null.
6. FACINGS: unidades visibles de frente (incluye parcialmente tapadas).
7. ANCHO_RELATIVO: anchura proporcional que ocupa este grupo respecto al total de la balda (número entre 0 y 100). Estima visualmente. El conjunto de todos los valores debe sumar aproximadamente 100.
8. PRECIO: precio en la etiqueta de balda (decimal, ej: 24.99). Si no se ve → null.
9. PROMOCION: texto promocional visible (ej: "2x1", "2ª unidad 50%", "-20%"). Si no hay → null.

Devuelve ÚNICAMENTE un JSON válido, sin texto adicional:
{
  "productos": [
    {"marca": "Advance", "pet": "Perro", "tecnologia": "Dry", "segmento": "Maxi-Medium", "formato": "3 kg", "facings": 8, "ancho_relativo": 35.0, "precio": 24.99, "promocion": null},
    {"marca": "Ultima",  "pet": "Gato",  "tecnologia": "Dry", "segmento": "Esterilizado", "formato": "1.5 kg", "facings": 4, "ancho_relativo": 20.0, "precio": 12.50, "promocion": "2x1"}
  ],
  "notas": ""
}"""

# ── JSON parsing helper ────────────────────────────────────────────────────────
def _parse_response(raw: str) -> dict:
    if "```" in raw:
        m = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
        if m:
            raw = m.group(1).strip()
    st.session_state["debug_raw"] = raw
    return json.loads(raw)

# ── Backend: Claude ────────────────────────────────────────────────────────────
def _analizar_claude(image_bytes: bytes, media_type: str) -> dict:
    api_key = st.secrets.get("ANTHROPIC_API_KEY", "") or st.session_state.get("_api_key", "")
    if not api_key:
        st.error("❌ Introduce tu API Key de Anthropic en la barra lateral izquierda.")
        st.stop()

    client  = anthropic.Anthropic(api_key=api_key)
    img_b64 = base64.standard_b64encode(image_bytes).decode("utf-8")

    msg = client.messages.create(
        model=MODEL,
        max_tokens=4000,
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": img_b64}},
            {"type": "text",  "text": PROMPT},
        ]}],
    )

    result = _parse_response(msg.content[0].text.strip())
    result["_usage"]    = {"input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens}
    result["_provider"] = "claude"
    return result

# ── Backend: HuggingFace Inference API ────────────────────────────────────────
def _analizar_hf(image_bytes: bytes, media_type: str) -> dict:
    from huggingface_hub import InferenceClient

    hf_token = st.session_state.get("_hf_token", "")
    hf_model = st.session_state.get("_hf_model", HF_MODELS[0])
    if not hf_token:
        st.error("❌ Introduce tu HuggingFace token en la barra lateral.")
        st.stop()

    client   = InferenceClient(token=hf_token)
    img_b64  = base64.standard_b64encode(image_bytes).decode("utf-8")
    data_url = f"data:{media_type};base64,{img_b64}"

    response = client.chat_completion(
        model=hf_model,
        messages=[{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": data_url}},
            {"type": "text",      "text": PROMPT},
        ]}],
        max_tokens=4000,
    )

    result = _parse_response(response.choices[0].message.content.strip())
    result["_provider"] = "hf"
    return result

# ── Backend: Ollama (local) ────────────────────────────────────────────────────
def _analizar_ollama(image_bytes: bytes, media_type: str) -> dict:
    ollama_url   = st.session_state.get("_ollama_url", "http://localhost:11434")
    ollama_model = st.session_state.get("_ollama_model", OLLAMA_MODELS[0])

    parsed_host = urlparse(ollama_url).hostname or ""
    if parsed_host not in ALLOWED_OLLAMA_HOSTS:
        st.error(f"❌ URL de Ollama no permitida. Solo se aceptan conexiones a localhost / 127.0.0.1.")
        st.stop()

    img_b64 = base64.standard_b64encode(image_bytes).decode("utf-8")

    try:
        response = requests.post(
            f"{ollama_url}/api/chat",
            json={
                "model":    ollama_model,
                "messages": [{"role": "user", "content": PROMPT, "images": [img_b64]}],
                "stream":   False,
                "format":   "json",
                "options":  {"num_predict": 4000},
            },
            timeout=180,
        )
        response.raise_for_status()
    except requests.exceptions.ConnectionError:
        st.error(f"❌ No se puede conectar a Ollama en {ollama_url}. ¿Está en ejecución?")
        st.stop()
    except requests.exceptions.Timeout:
        st.error("❌ Ollama tardó demasiado. Prueba con un modelo más pequeño.")
        st.stop()

    result = _parse_response(response.json()["message"]["content"].strip())
    result["_provider"] = "ollama"
    return result

# ── Dispatcher ─────────────────────────────────────────────────────────────────
def analizar_imagen(image_bytes: bytes, media_type: str = "image/jpeg") -> dict:
    if media_type not in ALLOWED_MEDIA_TYPES:
        st.error(f"❌ Tipo de archivo no soportado: {media_type}. Usa JPG, PNG o WEBP.")
        st.stop()

    provider = st.session_state.get("_provider", PROVIDERS[0])
    if provider == "Claude (Anthropic)":
        return _analizar_claude(image_bytes, media_type)
    elif provider == "HuggingFace Inference API":
        return _analizar_hf(image_bytes, media_type)
    else:
        return _analizar_ollama(image_bytes, media_type)

# ── Extracción de frames (capped at MAX_FRAMES) ────────────────────────────────
def extraer_frames(video_path: str, intervalo_s: int) -> list[bytes]:
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    step = int(fps * intervalo_s)
    frames: list[bytes] = []
    idx = 0
    while idx < total_frames and len(frames) < MAX_FRAMES:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if not ret:
            break
        _, buf = cv2.imencode(".jpg", frame)
        frames.append(buf.tobytes())
        idx += step
    cap.release()
    return frames

# ── Coste tokens ──────────────────────────────────────────────────────────────
def mostrar_tokens(input_tokens: int, output_tokens: int, n_frames: int = 1, provider: str = "claude") -> None:
    label = f"{n_frames} frame{'s' if n_frames > 1 else ''}" if n_frames > 1 else "análisis"
    if provider != "claude":
        provider_label = html.escape({"hf": "HuggingFace", "ollama": "Ollama"}.get(provider, provider))
        st.markdown(f"""
        <div style="background:#f0fff4;border:1px solid #b7ebc8;border-radius:10px;
                    padding:12px 18px;margin-top:12px;font-size:0.85rem;color:#444;">
            ✅ <b>Análisis completado</b> ({html.escape(label)}) &nbsp;|&nbsp;
            💶 Coste: <b>Gratis</b> · Proveedor: <b>{provider_label}</b>
        </div>""", unsafe_allow_html=True)
        return

    coste     = input_tokens * PRECIO_INPUT + output_tokens * PRECIO_OUTPUT
    coste_eur = coste * FX_USD_EUR
    st.markdown(f"""
    <div style="background:#f0f7ff;border:1px solid #cce0ff;border-radius:10px;
                padding:12px 18px;margin-top:12px;font-size:0.85rem;color:#444;">
        🔢 <b>Tokens consumidos</b> ({html.escape(label)}) &nbsp;|&nbsp;
        ⬆️ Input: <b>{input_tokens:,}</b> &nbsp;·&nbsp;
        ⬇️ Output: <b>{output_tokens:,}</b> &nbsp;·&nbsp;
        💶 Coste: <b>~{coste_eur:.3f} €</b>
    </div>""", unsafe_allow_html=True)

# ── Helpers de gráficos ────────────────────────────────────────────────────────
def bar_chart(x, y, colores, customdata, ylabel: str = "Share (%)", hover_extra: str = "", height: int = 320):
    fig = go.Figure(go.Bar(
        x=x, y=y, marker_color=colores,
        text=[f"{v:.1f}%" for v in y], textposition="outside",
        hovertemplate=f"<b>%{{x}}</b><br>{hover_extra}Share: %{{y:.1f}}%<extra></extra>",
        customdata=customdata,
    ))
    fig.update_layout(
        plot_bgcolor="white", showlegend=False,
        yaxis=dict(gridcolor="#f0f0f0", range=[0, max(y) * 1.25], title=ylabel),
        margin=dict(t=10, b=10), height=height,
    )
    return fig

def stacked_chart(pivot, colores_dict: dict, ylabel: str = "Facings", height: int = 280):
    fig = go.Figure()
    for col in pivot.columns:
        fig.add_trace(go.Bar(name=col, x=pivot.index, y=pivot[col],
                             marker_color=colores_dict.get(col, "#BDBDBD")))
    fig.update_layout(barmode="stack", plot_bgcolor="white",
                      yaxis=dict(gridcolor="#f0f0f0", title=ylabel),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02),
                      margin=dict(t=30, b=10), height=height)
    return fig

# ── Mostrar resultados ─────────────────────────────────────────────────────────
def mostrar_resultados(df: pd.DataFrame, notas: str, origen: str = "") -> None:
    df["es_nuestra"] = df["marca"].apply(es_nuestra)

    total_facings = df["facings"].sum()
    df["sos_facings"] = (df["facings"] / total_facings * 100).round(1) if total_facings > 0 else 0

    total_ancho = df["ancho_relativo"].sum()
    df["sos_ancho"] = (df["ancho_relativo"] / total_ancho * 100).round(1) if total_ancho > 0 else 0

    df_marca = df.groupby(["marca", "es_nuestra"], as_index=False).agg(
        facings=("facings", "sum"),
        ancho=("ancho_relativo", "sum"),
    )
    df_marca["sos_facings"] = (df_marca["facings"] / total_facings * 100).round(1)
    df_marca["sos_ancho"]   = (df_marca["ancho"]   / total_ancho   * 100).round(1)
    df_marca = df_marca.sort_values("ancho", ascending=False).reset_index(drop=True)

    sos_nuestras_ancho   = df_marca[df_marca["es_nuestra"]]["sos_ancho"].sum()
    sos_nuestras_facings = df_marca[df_marca["es_nuestra"]]["sos_facings"].sum()
    n_marcas  = df_marca["marca"].nunique()
    n_promos  = df["promocion"].notna().sum()
    precios_v = df["precio"].dropna()
    precio_medio = precios_v.mean() if not precios_v.empty else None

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.markdown(f'<div class="metric-card"><div class="metric-value">{sos_nuestras_ancho:.1f}%</div><div class="metric-label">SoS por ancho</div></div>', unsafe_allow_html=True)
    k2.markdown(f'<div class="metric-card"><div class="metric-value">{sos_nuestras_facings:.1f}%</div><div class="metric-label">SoS por facings</div></div>', unsafe_allow_html=True)
    k3.markdown(f'<div class="metric-card"><div class="metric-value">{n_marcas}</div><div class="metric-label">Marcas</div></div>', unsafe_allow_html=True)
    k4.markdown(f'<div class="metric-card"><div class="metric-value">{n_promos}</div><div class="metric-label">En promoción</div></div>', unsafe_allow_html=True)
    precio_str = f"{precio_medio:.2f}€" if precio_medio is not None else "—"
    k5.markdown(f'<div class="metric-card"><div class="metric-value">{precio_str}</div><div class="metric-label">Precio medio</div></div>', unsafe_allow_html=True)

    if notas:
        st.info(f"📝 {notas}")
    if origen:
        st.caption(origen)

    st.divider()

    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
        "Por marca", "Por tecnología", "Por pet", "Por segmento",
        "Precios", "Promociones", "Detalle"
    ])

    colores_marca = ["#E8472C" if v else "#BDBDBD" for v in df_marca["es_nuestra"]]

    with tab1:
        modo_sos = st.radio("Calcular SoS por:", ["Ancho (recomendado)", "Facings"], horizontal=True, key="sos_modo")
        col_sos = "sos_ancho" if "Ancho" in modo_sos else "sos_facings"
        st.plotly_chart(bar_chart(
            df_marca["marca"], df_marca[col_sos], colores_marca,
            df_marca["facings"], height=340,
        ), use_container_width=True)

    with tab2:
        df_tech = df.groupby("tecnologia", as_index=False).agg(facings=("facings","sum"), ancho=("ancho_relativo","sum"))
        df_tech["sos"] = (df_tech["ancho"] / total_ancho * 100).round(1)
        df_tech = df_tech.sort_values("ancho", ascending=False)
        st.plotly_chart(bar_chart(df_tech["tecnologia"], df_tech["sos"],
                                  [COLORES_TECH.get(t, "#BDBDBD") for t in df_tech["tecnologia"]],
                                  df_tech["facings"]), use_container_width=True)
        st.markdown("**Desglose marca × tecnología**")
        pivot = df.pivot_table(index="marca", columns="tecnologia", values="ancho_relativo", aggfunc="sum", fill_value=0)
        st.plotly_chart(stacked_chart(pivot.loc[pivot.sum(axis=1).sort_values(ascending=False).index],
                                      COLORES_TECH, ylabel="Ancho relativo"), use_container_width=True)

    with tab3:
        df_pet = df.groupby("pet", as_index=False).agg(facings=("facings","sum"), ancho=("ancho_relativo","sum"))
        df_pet["sos"] = (df_pet["ancho"] / total_ancho * 100).round(1)
        df_pet = df_pet.sort_values("ancho", ascending=False)
        st.plotly_chart(bar_chart(df_pet["pet"], df_pet["sos"],
                                  [COLORES_PET.get(p, "#BDBDBD") for p in df_pet["pet"]],
                                  df_pet["facings"]), use_container_width=True)
        st.markdown("**Desglose marca × pet**")
        pivot_pet = df.pivot_table(index="marca", columns="pet", values="ancho_relativo", aggfunc="sum", fill_value=0)
        st.plotly_chart(stacked_chart(pivot_pet.loc[pivot_pet.sum(axis=1).sort_values(ascending=False).index],
                                      COLORES_PET, ylabel="Ancho relativo"), use_container_width=True)

    with tab4:
        df_seg = df[df["segmento"] != "N/A"].groupby("segmento", as_index=False).agg(
            facings=("facings","sum"), ancho=("ancho_relativo","sum"))
        df_seg["sos"] = (df_seg["ancho"] / total_ancho * 100).round(1)
        df_seg = df_seg.sort_values("ancho", ascending=False)
        if not df_seg.empty:
            st.plotly_chart(bar_chart(df_seg["segmento"], df_seg["sos"],
                                      [COLORES_SEG.get(s, "#BDBDBD") for s in df_seg["segmento"]],
                                      df_seg["facings"]), use_container_width=True)
            st.markdown("**Desglose marca × segmento**")
            df_nosna = df[df["segmento"] != "N/A"]
            pivot_seg = df_nosna.pivot_table(index="marca", columns="segmento", values="ancho_relativo", aggfunc="sum", fill_value=0)
            st.plotly_chart(stacked_chart(pivot_seg.loc[pivot_seg.sum(axis=1).sort_values(ascending=False).index],
                                          COLORES_SEG, ylabel="Ancho relativo"), use_container_width=True)
        else:
            st.info("No se detectaron segmentos.")

    with tab5:
        df_precio = df[df["precio"].notna()].copy()
        if df_precio.empty:
            st.info("No se detectaron precios en esta imagen.")
        else:
            df_pm = df_precio.groupby(["marca","es_nuestra"], as_index=False)["precio"].mean().round(2)
            df_pm = df_pm.sort_values("precio")
            colores_pm = ["#E8472C" if v else "#BDBDBD" for v in df_pm["es_nuestra"]]
            fig_p = go.Figure(go.Bar(
                x=df_pm["marca"], y=df_pm["precio"],
                marker_color=colores_pm,
                text=[f"{v:.2f}€" for v in df_pm["precio"]],
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>Precio medio: %{y:.2f}€<extra></extra>",
            ))
            fig_p.update_layout(
                title="Precio medio por marca (€/unidad)",
                plot_bgcolor="white", showlegend=False,
                yaxis=dict(gridcolor="#f0f0f0", range=[0, df_pm["precio"].max() * 1.25], title="€"),
                margin=dict(t=40, b=10), height=340,
            )
            st.plotly_chart(fig_p, use_container_width=True)
            st.markdown("**Precios por producto**")
            df_ptab = df_precio[["marca","pet","tecnologia","formato","precio","promocion"]].copy()
            df_ptab.columns = ["Marca","Pet","Tecnología","Formato","Precio (€)","Promoción"]
            st.dataframe(df_ptab.sort_values("Precio (€)"), hide_index=True, use_container_width=True)

    with tab6:
        df_promo = df[df["promocion"].notna()].copy()
        if df_promo.empty:
            st.success("✅ No se detectaron productos en promoción.")
        else:
            st.warning(f"⚠️ {len(df_promo)} producto(s) en promoción detectados")
            df_ptab = df_promo[["marca","pet","tecnologia","segmento","formato","precio","promocion"]].copy()
            df_ptab.columns = ["Marca","Pet","Tecnología","Segmento","Formato","Precio (€)","Promoción"]
            st.dataframe(df_ptab, hide_index=True, use_container_width=True)
            ancho_promo    = df_promo["ancho_relativo"].sum()
            ancho_no_promo = total_ancho - ancho_promo
            fig_pie = go.Figure(go.Pie(
                labels=["En promoción", "Sin promoción"],
                values=[ancho_promo, ancho_no_promo],
                marker_colors=["#FF9800", "#BDBDBD"],
                hole=0.4,
            ))
            fig_pie.update_layout(title="SoS en promoción vs sin promoción", height=300, margin=dict(t=40,b=10))
            st.plotly_chart(fig_pie, use_container_width=True)

    with tab7:
        df_show = df[["marca","pet","tecnologia","segmento","formato","facings","sos_ancho","sos_facings","precio","promocion"]].copy()
        df_show.columns = ["Marca","Pet","Tecnología","Segmento","Formato","Facings","SoS Ancho (%)","SoS Facings (%)","Precio (€)","Promoción"]
        st.dataframe(df_show.sort_values("SoS Ancho (%)", ascending=False), hide_index=True, use_container_width=True)
        csv = df_show.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Descargar CSV", data=csv, file_name="share_of_shelf.csv",
                           mime="text/csv", use_container_width=True)

# ── Layout principal ───────────────────────────────────────────────────────────
st.set_page_config(page_title="Share of Shelf Analyzer", page_icon="🛒", layout="wide")

st.markdown("""
<style>
    .metric-card { background:#f8f9fa; border-radius:12px; padding:16px;
                   text-align:center; border:1px solid #e9ecef; }
    .metric-value { font-size:1.8rem; font-weight:700; color:#E8472C; }
    .metric-label { font-size:0.8rem; color:#6c757d; margin-top:4px; }
</style>""", unsafe_allow_html=True)

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/3514/3514447.png", width=60)
    st.title("Share of Shelf")
    st.divider()

    provider = st.selectbox("🤖 Proveedor de IA", PROVIDERS, key="_provider")

    if provider == "Claude (Anthropic)":
        if not st.secrets.get("ANTHROPIC_API_KEY", ""):
            st.markdown("### 🔑 API Key de Anthropic")
            user_key = st.text_input(
                "Pega tu API Key aquí",
                type="password",
                placeholder="sk-ant-api03-...",
                help="Obtén tu key gratuita en console.anthropic.com",
                label_visibility="collapsed",
            )
            if user_key:
                st.session_state["_api_key"] = user_key
                st.success("✅ Key guardada para esta sesión")
            else:
                st.warning("Introduce tu API Key para analizar imágenes")
            st.markdown("[Obtener API Key →](https://console.anthropic.com)", unsafe_allow_html=False)

    elif provider == "HuggingFace Inference API":
        st.markdown("### 🔑 HuggingFace Token")
        hf_token = st.text_input(
            "Token",
            type="password",
            placeholder="hf_...",
            help="Genera un token en huggingface.co/settings/tokens (rol: Read)",
            label_visibility="collapsed",
            key="_hf_token",
        )
        if hf_token:
            st.success("✅ Token guardado")
        else:
            st.warning("Introduce tu token de HuggingFace")

        hf_model = st.selectbox("Modelo", HF_MODELS, key="_hf_model")
        st.caption("⚠️ Tier gratuito: ~200 peticiones/día. Algunos modelos requieren HF Pro.")

    else:  # Ollama
        st.markdown("### Ollama (local)")
        st.text_input("URL del servidor", value="http://localhost:11434", key="_ollama_url")
        st.selectbox("Modelo", OLLAMA_MODELS, key="_ollama_model")
        st.caption("Instala Ollama en ollama.com y ejecuta: `ollama pull qwen2.5vl:7b`")
        st.info("Requiere GPU con ≥6GB VRAM para velocidad aceptable.")

    st.divider()
    provider_label = provider.split(" (")[0]
    st.caption(f"Powered by {provider_label} · Affinity Petcare")

st.title("🛒 Share of Shelf Analyzer")
st.divider()

modo = st.radio("Modo de análisis", ["📷 Foto", "🎬 Vídeo"], horizontal=True)
st.divider()

# ════════════════════════════════════════════════════════════════
# MODO FOTO
# ════════════════════════════════════════════════════════════════
if modo == "📷 Foto":
    col_upload, col_results = st.columns([1, 1], gap="large")

    with col_upload:
        st.subheader("📷 Imagen")
        uploaded = st.file_uploader("Selecciona una foto", type=["jpg","jpeg","png","webp"],
                                    label_visibility="collapsed")
        if uploaded:
            st.image(uploaded, use_container_width=True)
            analizar = st.button("🔍 Analizar", type="primary", use_container_width=True)
        else:
            st.info("👆 Sube una foto para comenzar")
            analizar = False

    with col_results:
        st.subheader("📊 Resultados")
        if uploaded and analizar:
            with st.spinner("Analizando con IA…"):
                try:
                    data = analizar_imagen(uploaded.getvalue(), uploaded.type)
                    df   = pd.DataFrame(data["productos"])
                    for col in ["formato","precio","promocion","ancho_relativo"]:
                        if col not in df.columns:
                            df[col] = None
                    df["ancho_relativo"] = pd.to_numeric(df["ancho_relativo"], errors="coerce").fillna(1)
                    df["precio"]         = pd.to_numeric(df["precio"],         errors="coerce")
                    mostrar_resultados(df, data.get("notas", ""))
                    u = data.get("_usage", {})
                    mostrar_tokens(u.get("input_tokens", 0), u.get("output_tokens", 0),
                                   provider=data.get("_provider", "claude"))

                    with st.expander("🔍 Ver respuesta bruta de la IA (debug)"):
                        st.code(st.session_state.get("debug_raw", ""), language="json")

                except json.JSONDecodeError as e:
                    st.error("❌ Error al interpretar la respuesta de la IA.")
                    st.code(str(e))
                    with st.expander("🔍 Respuesta bruta"):
                        st.code(st.session_state.get("debug_raw", ""))
                except Exception as e:
                    st.error(f"❌ Error inesperado: {e}")
        elif not uploaded:
            st.markdown('<div style="text-align:center;padding:60px 20px;color:#adb5bd"><div style="font-size:3rem">📈</div><div>Los resultados aparecerán aquí</div></div>', unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════════
# MODO VÍDEO
# ════════════════════════════════════════════════════════════════
else:
    col_upload, col_results = st.columns([1, 1], gap="large")

    with col_upload:
        st.subheader("🎬 Vídeo")
        video_file = st.file_uploader("Selecciona un vídeo", type=["mp4","mov","avi","mkv"],
                                      label_visibility="collapsed")
        if video_file:
            st.video(video_file)
            intervalo = st.slider("Analizar un frame cada… (segundos)", 1, 10, 3)

            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
                tmp.write(video_file.getvalue())
                tmp_path = tmp.name

            cap = cv2.VideoCapture(tmp_path)
            fps_vid    = cap.get(cv2.CAP_PROP_FPS) or 25
            n_frames   = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            duracion_s = n_frames / fps_vid
            cap.release()

            n_analizar = min(MAX_FRAMES, max(1, int(duracion_s / intervalo)))
            coste_est  = n_analizar * 0.20 * FX_USD_EUR
            st.info(
                f"⏱ Duración: **{duracion_s:.0f}s** · "
                f"Se analizarán **{n_analizar} frames** (máx. {MAX_FRAMES}) · "
                f"Coste estimado: **~{coste_est:.2f} €** · "
                f"Tiempo estimado: ~{n_analizar * 8}s"
            )
            analizar_video = st.button("🎬 Analizar vídeo", type="primary", use_container_width=True)
        else:
            st.info("👆 Sube un vídeo para comenzar")
            analizar_video = False
            tmp_path = None

    with col_results:
        st.subheader("📊 Resultados")

        if video_file and analizar_video and tmp_path:
            failed_frames: list[int] = []
            try:
                frames = extraer_frames(tmp_path, intervalo)
                todos_productos: list[dict] = []
                notas_todas:     list[str]  = []

                progress = st.progress(0, text="Analizando frames…")
                total_input_tokens  = 0
                total_output_tokens = 0
                last_provider       = "claude"

                for i, frame_bytes in enumerate(frames):
                    progress.progress((i + 1) / len(frames), text=f"Frame {i+1} de {len(frames)}…")
                    try:
                        data = analizar_imagen(frame_bytes, "image/jpeg")
                        todos_productos.extend(data["productos"])
                        if data.get("notas"):
                            notas_todas.append(data["notas"])
                        u = data.get("_usage", {})
                        total_input_tokens  += u.get("input_tokens",  0)
                        total_output_tokens += u.get("output_tokens", 0)
                        last_provider        = data.get("_provider", "claude")
                    except Exception as frame_err:
                        failed_frames.append(i + 1)
                        st.warning(f"⚠️ Frame {i+1} no procesado: {frame_err}")

                progress.empty()

                if not todos_productos:
                    st.error("No se pudieron analizar los frames.")
                else:
                    if failed_frames:
                        st.warning(f"⚠️ {len(failed_frames)} frame(s) fallidos: {failed_frames}")
                    df_total = pd.DataFrame(todos_productos)
                    for col in ["formato","precio","promocion","ancho_relativo"]:
                        if col not in df_total.columns:
                            df_total[col] = None
                    df_total["ancho_relativo"] = pd.to_numeric(df_total["ancho_relativo"], errors="coerce").fillna(1)
                    df_total["precio"]         = pd.to_numeric(df_total["precio"],         errors="coerce")

                    df_agg = df_total.groupby(
                        ["marca","pet","tecnologia","segmento","formato"],
                        as_index=False, dropna=False
                    ).agg(
                        facings=("facings","sum"),
                        ancho_relativo=("ancho_relativo","sum"),
                        precio=("precio","mean"),
                        promocion=("promocion","first"),
                    )
                    notas = " · ".join(set(notas_todas)) if notas_todas else ""
                    st.success(f"✅ {len(frames)} frames analizados")
                    mostrar_resultados(df_agg, notas,
                                       origen=f"Resultado acumulado de {len(frames)} frames (intervalo: {intervalo}s)")
                    mostrar_tokens(total_input_tokens, total_output_tokens,
                                   n_frames=len(frames), provider=last_provider)

                    with st.expander("🔍 Ver respuesta bruta del último frame (debug)"):
                        st.code(st.session_state.get("debug_raw", ""), language="json")

            except Exception as e:
                st.error(f"❌ Error inesperado: {e}")
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    os.unlink(tmp_path)

        elif not video_file:
            st.markdown('<div style="text-align:center;padding:60px 20px;color:#adb5bd"><div style="font-size:3rem">🎬</div><div>Los resultados aparecerán aquí</div></div>', unsafe_allow_html=True)
