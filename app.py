import streamlit as st
import pandas as pd
import numpy as np
from scipy.stats import poisson, norm
import requests
import urllib.parse
import io
import os
import re
from datetime import datetime, date

st.set_page_config(
    page_title="Pro Bet Analyzer 21.1 | Entrada Rápida en 1 Línea",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

HEADERS_HTTP = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

COLS_BITACORA = [
    "ID", "Fecha", "Tipo Ticket", "Deporte Principal",
    "Partido 1", "Mercado 1", "Cuota 1",
    "Partido 2", "Mercado 2", "Cuota 2",
    "Partido 3", "Mercado 3", "Cuota 3",
    "Cuota Total", "Cuota Cierre", "CLV (%)",
    "Stake ($)", "Estado", "Monto Cash Out ($)", "Retorno ($)", "Beneficio Neto ($)"
]
ARCHIVO_LOCAL_BITACORA = "bitacora_persistente.csv"

def cargar_bitacora_persistente():
    if os.path.exists(ARCHIVO_LOCAL_BITACORA):
        try:
            df_loc = pd.read_csv(ARCHIVO_LOCAL_BITACORA)
            for c in COLS_BITACORA:
                if c not in df_loc.columns:
                    df_loc[c] = np.nan
            return df_loc[COLS_BITACORA]
        except Exception:
            pass
    return pd.DataFrame(columns=COLS_BITACORA)

def guardar_bitacora_persistente(df_guardar):
    try:
        df_guardar.to_csv(ARCHIVO_LOCAL_BITACORA, index=False)
    except Exception:
        pass

if "bitacora_apuestas" not in st.session_state:
    st.session_state["bitacora_apuestas"] = cargar_bitacora_persistente()

def calcular_cuota_neta_sri(cuota_bruta, aplicar_sri=True):
    if cuota_bruta is None or cuota_bruta <= 1.01:
        return None
    return round(float(cuota_bruta), 3) if not aplicar_sri else round(1.0 + 0.85 * (float(cuota_bruta) - 1.0), 3)

def calcular_kelly_stake(prob_real, cuota_efectiva, banca_actual, fraccion_kelly, min_prob_pct, min_edge_pct):
    if cuota_efectiva is None or cuota_efectiva <= 1.01:
        return 0.0, 0.0
    edge = (prob_real * cuota_efectiva) - 1.0
    if (prob_real * 100.0) < min_prob_pct or (edge * 100.0) < min_edge_pct:
        return 0.0, 0.0
    b = cuota_efectiva - 1.0
    kelly_puro = max(((b * prob_real) - (1.0 - prob_real)) / b, 0.0)
    stake_pct = min(kelly_puro * fraccion_kelly * 100.0, 15.0)
    return round(stake_pct, 2), round(banca_actual * (stake_pct / 100.0), 2)

def parsear_linea_rapida_betano(texto):
    """Extrae solo cuotas explicitas sin estimar faltantes.
    Ejemplo: 1X2 2.05/3.45/3.30 | O25 1.85 | U25 1.95 | BTTS 1.80/1.95 | COR 1.85 | SOT 1.85 | TARJ 1.85
    """
    out = {
        "c1": None, "cx": None, "c2": None,
        "o25": None, "u25": None,
        "btts_si": None, "btts_no": None,
        "cor": None, "sot": None, "tarj": None
    }
    if not texto:
        return out
    t = texto.replace(",", ".")
    m = re.search(r"1X2\s+(\d+\.\d+)\s*/\s*(\d+\.\d+)\s*/\s*(\d+\.\d+)", t, re.I)
    if m:
        out["c1"], out["cx"], out["c2"] = float(m.group(1)), float(m.group(2)), float(m.group(3))
    m = re.search(r"\bO25\s+(\d+\.\d+)", t, re.I)
    if m:
        out["o25"] = float(m.group(1))
    m = re.search(r"\bU25\s+(\d+\.\d+)", t, re.I)
    if m:
        out["u25"] = float(m.group(1))
    m = re.search(r"\bBTTS\s+(\d+\.\d+)\s*/\s*(\d+\.\d+)", t, re.I)
    if m:
        out["btts_si"], out["btts_no"] = float(m.group(1)), float(m.group(2))
    m = re.search(r"\bCOR\s+(\d+\.\d+)", t, re.I)
    if m:
        out["cor"] = float(m.group(1))
    m = re.search(r"\bSOT\s+(\d+\.\d+)", t, re.I)
    if m:
        out["sot"] = float(m.group(1))
    m = re.search(r"\bTARJ\s+(\d+\.\d+)", t, re.I)
    if m:
        out["tarj"] = float(m.group(1))
    return out

def obtener_codigo_temporada():
    hoy = datetime.utcnow()
    anio_ini = hoy.year if hoy.month >= 7 else hoy.year - 1
    return f"{str(anio_ini)[-2:]}{str(anio_ini + 1)[-2:]}"

@st.cache_data(ttl=1800)
def cargar_futbol(url_csv):
    try:
        r = requests.get(url_csv, headers=HEADERS_HTTP, timeout=10)
        df = pd.read_csv(io.StringIO(r.text))
        if "Home" in df.columns:
            df = df.rename(columns={"Home": "HomeTeam", "Away": "AwayTeam", "HG": "FTHG", "AG": "FTAG"})
        df = df.dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"])
        return df, sorted(list(set(df["HomeTeam"].unique()).union(set(df["AwayTeam"].unique()))))
    except Exception:
        return pd.DataFrame(), []

def parsear_fechas(serie):
    dt = pd.to_datetime(serie, format="%d/%m/%Y", errors="coerce")
    mask = dt.isna()
    if mask.any():
        try:
            dt.loc[mask] = pd.to_datetime(serie[mask], format="mixed", dayfirst=True, errors="coerce")
        except Exception:
            dt.loc[mask] = pd.to_datetime(serie[mask], errors="coerce")
    return dt

def ultimos5_ordenados(df, col_equipo, equipo, es_local=True):
    sub = df[df[col_equipo] == equipo].copy()
    if sub.empty:
        return sub
    sub["_dt"] = parsear_fechas(sub["Date"])
    sub = sub.sort_values("_dt", ascending=True, na_position="first").tail(5).copy()
    sub["Fecha_Fmt"] = sub["_dt"].dt.strftime("%d/%m/%Y").fillna(sub["Date"].astype(str))
    return sub.sort_values("_dt", ascending=False, na_position="last").drop(columns=["_dt"]).reset_index(drop=True)

# --- SIDEBAR ---
st.sidebar.markdown("### ⚙️ Parámetros")
banca = st.sidebar.number_input("Banca ($ USD)", 1.0, 1000000.0, 26.76, 1.0)
sri_on = st.sidebar.checkbox("🇪🇨 Impuesto SRI 15%", value=True)
kelly_txt = st.sidebar.selectbox("Kelly", ["25%", "50%", "15%"], index=0)
frac_k = 0.25 if kelly_txt == "25%" else (0.50 if kelly_txt == "50%" else 0.15)
min_prob = st.sidebar.number_input("Min Prob (%)", 50.0, 90.0, 62.0, 1.0)
min_edge = st.sidebar.slider("Edge Neto Mín (%)", 5.0, 25.0, 8.0, 1.0)

cod = obtener_codigo_temporada()
LIGAS = {
    "Premier League": f"https://www.football-data.co.uk/mmz4281/{cod}/E0.csv",
    "LaLiga": f"https://www.football-data.co.uk/mmz4281/{cod}/SP1.csv",
    "Serie A": f"https://www.football-data.co.uk/mmz4281/{cod}/I1.csv",
    "Bundesliga": f"https://www.football-data.co.uk/mmz4281/{cod}/D1.csv",
    "2. Bundesliga": f"https://www.football-data.co.uk/mmz4281/{cod}/D2.csv",
    "Ligue 1": f"https://www.football-data.co.uk/mmz4281/{cod}/F1.csv",
}
liga = st.sidebar.selectbox("Liga", list(LIGAS.keys()))
df_csv, equipos = cargar_futbol(LIGAS[liga])
if df_csv.empty:
    st.error("Sin datos de liga.")
    st.stop()

eq_l = st.sidebar.selectbox("Local", equipos, index=0)
eq_v = st.sidebar.selectbox("Visita", equipos, index=1 if len(equipos) > 1 else 0)

# --- ENTRADA RÁPIDA EN 1 LÍNEA ---
st.markdown("### ⚡ Entrada Rápida de Cuotas Exactas (Sin Estimar Faltantes)")
linea_rapida = st.text_input(
    "Pega solo las cuotas visibles en 1 línea:",
    value="1X2 2.05/3.45/3.30 | O25 1.85 | U25 1.95 | BTTS 1.80/1.95 | COR 1.85 | SOT 1.85 | TARJ 1.85"
)
cuotas_exactas = parsear_linea_rapida_betano(linea_rapida)

p_l = ultimos5_ordenados(df_csv, "HomeTeam", eq_l, True)
p_v = ultimos5_ordenados(df_csv, "AwayTeam", eq_v, False)

def prom_safe(df_s, col):
    if df_s.empty or col not in df_s.columns or df_s[col].dropna().empty:
        return None
    return float(df_s[col].dropna().mean())

gf_l, gc_l = prom_safe(p_l, "FTHG"), prom_safe(p_l, "FTAG")
gf_v, gc_v = prom_safe(p_v, "FTAG"), prom_safe(p_v, "FTHG")
cor_l, cor_v = prom_safe(p_l, "HC"), prom_safe(p_v, "AC")
sh_l, sh_v = prom_safe(p_l, "HS"), prom_safe(p_v, "AS")
sot_l, sot_v = prom_safe(p_l, "HST"), prom_safe(p_v, "AST")
tar_l, tar_v = prom_safe(p_l, "HY"), prom_safe(p_v, "AY")

media_h = max(float(df_csv["FTHG"].mean()), 0.8)
media_a = max(float(df_csv["FTAG"].mean()), 0.8)
lam_l = float(np.clip(0.55 * (gf_l or media_h) + 0.45 * (gc_v or media_h), 0.35, 3.30))
lam_v = float(np.clip(0.55 * (gf_v or media_a) + 0.45 * (gc_l or media_a), 0.30, 3.20))

mat = np.array([[poisson.pmf(i, lam_l) * poisson.pmf(j, lam_v) for j in range(9)] for i in range(9)])
prob_1 = float(np.sum(np.tril(mat, -1)))
prob_x = float(np.sum(np.diag(mat)))
prob_2 = float(np.sum(np.triu(mat, 1)))
prob_u25 = float(mat[0,0]+mat[1,0]+mat[0,1]+mat[2,0]+mat[0,2]+mat[1,1])
prob_o25 = 1.0 - prob_u25
prob_btts_no = float(np.sum(mat[0, :]) + np.sum(mat[:, 0]) - mat[0, 0])
prob_btts_si = 1.0 - prob_btts_no

cor_tot = (cor_l or 0.0) + (cor_v or 0.0)
tiros_tot = (sh_l or 0.0) + (sh_v or 0.0)
arco_tot = (sot_l or 0.0) + (sot_v or 0.0)
tar_tot = (tar_l or 0.0) + (tar_v or 0.0)

candidatos = [
    (f"1X2: Gana {eq_l}", prob_1, cuotas_exactas["c1"]),
    ("1X2: Empate", prob_x, cuotas_exactas["cx"]),
    (f"1X2: Gana {eq_v}", prob_2, cuotas_exactas["c2"]),
    ("Goles: Over 2.5", prob_o25, cuotas_exactas["o25"]),
    ("Goles: Under 2.5", prob_u25, cuotas_exactas["u25"]),
    ("BTTS: SÍ", prob_btts_si, cuotas_exactas["btts_si"]),
    ("BTTS: NO", prob_btts_no, cuotas_exactas["btts_no"]),
    ("Córners FT: Over 8.5", float(1.0 - norm.cdf(8.5, loc=cor_tot, scale=3.65)) if cor_tot > 0 else 0.0, cuotas_exactas["cor"]),
    ("Tiros al Arco: Over 8.5", float(1.0 - norm.cdf(8.5, loc=arco_tot, scale=3.1)) if arco_tot > 0 else 0.0, cuotas_exactas["sot"]),
    ("Tarjetas: Over 4.5", float(1.0 - sum(poisson.pmf(k, max(tar_tot, 0.5)) for k in range(5))) if tar_tot > 0 else 0.0, cuotas_exactas["tarj"]),
]

# --- TOP 3 ESTRICTO (SOLO CON CUOTA EXACTA Y +EV) ---
validas = []
for merc, p, c in candidatos:
    c_neta = calcular_cuota_neta_sri(c, sri_on)
    if c_neta is None:
        continue
    edge_pct = (p * c_neta - 1.0) * 100.0
    stk_pct, stk_usd = calcular_kelly_stake(p, c_neta, banca, frac_k, min_prob, min_edge)
    if stk_pct > 0 and stk_usd > 0:
        validas.append((edge_pct, merc, p * 100.0, c, c_neta, stk_pct, stk_usd))

validas.sort(reverse=True)
st.markdown("### 🥇 Recomendaciones (Solo Cuotas Exactas +EV)")
if not validas:
    st.warning("🛑 SIN RECOMENDACIÓN, NO APOSTAR — Ningún mercado con cuota exacta cumple el umbral.")
else:
    for i, (edge_p, merc, p_pct, c_b, c_n, stk_pct, stk_usd) in enumerate(validas[:3], 1):
        st.success(f"#{i} • {merc} | Prob: {p_pct:.1f}% | Cuota: {c_b:.2f} (Neta SRI: {c_n:.2f}) | Edge: {edge_p:+.2f}% | Kelly: {stk_pct:.2f}% (${stk_usd:.2f})")

# --- TABLA DE MERCADOS ---
filas = []
for merc, p, c in candidatos:
    if c is None:
        filas.append({"Mercado": merc, "Prob. Real (%)": round(p * 100.0, 1), "Cuota": "N/D", "Cuota Neta": "N/D", "Edge Neto (%)": "N/D", "Apostar ($)": "$0.00", "Estado": "⏸️ Sin cuota exacta"})
    else:
        c_n = calcular_cuota_neta_sri(c, sri_on)
        edge_p = (p * c_n - 1.0) * 100.0
        _, stk_usd = calcular_kelly_stake(p, c_n, banca, frac_k, min_prob, min_edge)
        est = "✅ APOSTAR (+EV)" if stk_usd > 0 else "❌ Pasar"
        filas.append({"Mercado": merc, "Prob. Real (%)": round(p * 100.0, 1), "Cuota": f"{c:.2f}", "Cuota Neta": f"{c_n:.2f}", "Edge Neto (%)": f"{edge_p:+.2f}%", "Apostar ($)": f"${stk_usd:.2f}", "Estado": est})

st.dataframe(pd.DataFrame(filas), use_container_width=True, hide_index=True)

# --- ÚLTIMOS 5 ORDENADOS ---
col1, col2 = st.columns(2)
with col1:
    st.markdown(f"**🏠 Últimos 5 de {eq_l} (Local)**")
    if not p_l.empty:
        cols_l = [c for c in ["Fecha_Fmt", "AwayTeam", "FTHG", "FTAG", "HC", "AC", "HS", "HST", "HY"] if c in p_l.columns]
        st.dataframe(p_l[cols_l], use_container_width=True, hide_index=True)
with col2:
    st.markdown(f"**✈️ Últimos 5 de {eq_v} (Visita)**")
    if not p_v.empty:
        cols_v = [c for c in ["Fecha_Fmt", "HomeTeam", "FTAG", "FTHG", "AC", "HC", "AS", "AST", "AY"] if c in p_v.columns]
        st.dataframe(p_v[cols_v], use_container_width=True, hide_index=True)
