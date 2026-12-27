import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import numpy as np
from scipy.stats import poisson, norm
import requests
import urllib.parse
import io
import os
import re
from datetime import datetime, timedelta, date

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(
    page_title="Pro Bet Analyzer 20.5 | Full Telemetry, H2H Home/Away, No-Bet & SRI 15%",
    page_icon="🏆",
    layout="wide",
    initial_sidebar_state="expanded"
)

HEADERS_HTTP = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

# ==============================================================================
# PERSISTENCIA PERMANENTE DE BITÁCORA (GOOGLE SHEETS + DISCO LOCAL + CSV BACKUP)
# ==============================================================================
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
    try:
        if "gcp_service_account" in st.secrets and "sheet_url" in st.secrets:
            import gspread
            gc = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
            sh = gc.open_by_url(st.secrets["sheet_url"])
            ws = sh.sheet1
            records = ws.get_all_records()
            if records:
                df_gs = pd.DataFrame(records)
                for c in COLS_BITACORA:
                    if c not in df_gs.columns:
                        df_gs[c] = np.nan
                return df_gs[COLS_BITACORA], "☁️ Google Sheets Conectado"
            return pd.DataFrame(columns=COLS_BITACORA), "☁️ Google Sheets Conectado (Vacío)"
    except Exception:
        pass

    if os.path.exists(ARCHIVO_LOCAL_BITACORA):
        try:
            df_loc = pd.read_csv(ARCHIVO_LOCAL_BITACORA)
            for c in COLS_BITACORA:
                if c not in df_loc.columns:
                    df_loc[c] = np.nan
            return df_loc[COLS_BITACORA], "💾 Almacenamiento Persistente + CSV"
        except Exception:
            pass

    return pd.DataFrame(columns=COLS_BITACORA), "💾 Almacenamiento Persistente + CSV"

def guardar_bitacora_persistente(df_guardar):
    try:
        df_guardar.to_csv(ARCHIVO_LOCAL_BITACORA, index=False)
    except Exception:
        pass
    try:
        if "gcp_service_account" in st.secrets and "sheet_url" in st.secrets:
            import gspread
            gc = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
            sh = gc.open_by_url(st.secrets["sheet_url"])
            ws = sh.sheet1
            ws.clear()
            df_clean = df_guardar.fillna("")
            ws.update([df_clean.columns.values.tolist()] + df_clean.values.tolist())
    except Exception:
        pass

if "bitacora_apuestas" not in st.session_state:
    df_init_b, modo_pers_b = cargar_bitacora_persistente()
    st.session_state["bitacora_apuestas"] = df_init_b
    st.session_state["modo_persistencia"] = modo_pers_b

# --- ESTILOS CSS EJECUTIVOS Y ALTO CONTRASTE ---
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800;900&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', system-ui, -apple-system, sans-serif;
    font-variant-numeric: tabular-nums;
}
.stApp { background-color: #09090b; color: #f4f4f5; }
label, .stSelectbox label, .stNumberInput label, .stTextInput label, .stSlider label, .stRadio label, .stDateInput label, .stFileUploader label {
    color: #f4f4f5 !important; font-weight: 700 !important;
}
div[data-baseweb="select"] > div, input[type="text"], input[type="number"], div[data-testid="stDateInput"] input {
    background-color: #ffffff !important; color: #111827 !important; font-weight: 700 !important;
}
div[data-baseweb="select"] span, div[data-baseweb="select"] div { color: #111827 !important; }
section[data-testid="stSidebar"] { background-color: #121216; border-right: 1px solid rgba(255, 255, 255, 0.12); }
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p { color: #f4f4f5 !important; }
code { background-color: #27272a !important; color: #ff9e44 !important; padding: 2px 6px !important; border-radius: 5px !important; font-weight: 700 !important; }
div[data-testid="stAlert"] p, div[data-testid="stAlert"] span, div[data-testid="stAlert"] strong { color: #111827 !important; font-weight: 600 !important; }

.main-banner {
    background: linear-gradient(135deg, #121216 0%, #1f1f24 55%, #ea580c 100%);
    padding: 18px 24px; border-radius: 16px; color: #ffffff; margin-bottom: 18px;
    box-shadow: 0 10px 24px rgba(0,0,0,0.45); border: 1px solid rgba(255, 107, 0, 0.35); border-left: 8px solid #ff6b00;
}
.main-banner h1 { color: #ffffff !important; margin: 0; font-size: 1.75rem; font-weight: 900; letter-spacing: -0.5px; }
.main-banner p { color: #e4e4e7 !important; margin: 5px 0 0 0; font-size: 0.88rem; }

div[data-testid="stMetric"] {
    background: #18181b; border: 1px solid rgba(255, 255, 255, 0.12); border-top: 4px solid #ff6b00;
    padding: 14px 16px; border-radius: 14px; box-shadow: 0 6px 16px rgba(0,0,0,0.35);
}
div[data-testid="stMetric"] label { color: #a1a1aa !important; font-weight: 700 !important; font-size: 0.76rem !important; text-transform: uppercase; }
div[data-testid="stMetric"] div[data-testid="stMetricValue"] { color: #ffffff !important; font-weight: 800 !important; font-size: 1.35rem !important; }

.hero-matchup {
    background: linear-gradient(180deg, #18181b 0%, #111114 100%);
    border: 1px solid rgba(255, 255, 255, 0.14); border-radius: 18px; padding: 20px 22px; margin-bottom: 18px;
}
.hero-grid { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.hero-team { flex: 1; display: flex; flex-direction: column; align-items: center; text-align: center; min-width: 0; }
.hero-logo { width: 82px; height: 82px; object-fit: contain; margin-bottom: 8px; }
.hero-photo { width: 88px; height: 88px; border-radius: 50%; object-fit: cover; border: 3px solid #ffffff; margin-bottom: 8px; }
.hero-team-name { font-size: 1.22rem; font-weight: 800; color: #ffffff; line-height: 1.2; }
.hero-badge-loc { background: rgba(255, 107, 0, 0.22); color: #ff9e44; border: 1px solid rgba(255, 107, 0, 0.45); padding: 2px 10px; border-radius: 999px; font-size: 0.72rem; font-weight: 700; margin-top: 5px; }
.hero-badge-vis { background: rgba(56, 189, 248, 0.20); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.40); padding: 2px 10px; border-radius: 999px; font-size: 0.72rem; font-weight: 700; margin-top: 5px; }
.hero-center { flex: 1.25; text-align: center; padding: 0 8px; }
.hero-league-pill { background: rgba(255, 255, 255, 0.10); color: #f4f4f5; padding: 4px 12px; border-radius: 999px; font-size: 0.74rem; font-weight: 700; display: inline-block; margin-bottom: 8px; }
.hero-score { font-size: 2.25rem; font-weight: 900; color: #ffffff; letter-spacing: -1px; margin: 2px 0; white-space: nowrap; }
.hero-sub { color: #d4d4d8; font-size: 0.82rem; font-weight: 600; }
.prob-bar-wrap { margin-top: 14px; background: #27272a; border-radius: 999px; height: 12px; overflow: hidden; display: flex; }
.prob-labels { display: flex; justify-content: space-between; font-size: 0.76rem; font-weight: 700; margin-top: 6px; color: #e4e4e7; gap: 4px; }

.top3-card {
    background: #141418; border: 1px solid rgba(255, 107, 0, 0.35); border-left: 5px solid #22c55e;
    border-radius: 14px; padding: 14px 16px; margin-bottom: 10px;
}
.top3-title { color: #4ade80; font-weight: 800; font-size: 0.98rem; margin-bottom: 4px; }
.top3-meta { color: #ff9e44; font-weight: 700; font-size: 0.84rem; margin-bottom: 6px; }
.top3-arg { color: #e4e4e7; font-size: 0.86rem; line-height: 1.4; }
.nobet-card {
    background: #1b1414; border: 1px solid rgba(239, 68, 68, 0.45); border-left: 5px solid #ef4444;
    border-radius: 14px; padding: 14px 16px; margin-bottom: 12px; color: #fecaca; font-weight: 600;
}
</style>
<div class="main-banner">
<h1>🏆 PRO BET ANALYZER 20.5 <span style="color:#ff8c00;">| FULL TELEMETRY, H2H LOCAL/VISITA & NO-BET</span></h1>
<p>Córners (FT/1T/Equipo) • Tiros & Arco • Tarjetas • Escudos • Rachas & H2H Local/Visita • SRI 15% EV • Bitácora</p>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# MOTOR MATEMÁTICO: SRI 15%, DE-VIG, RACHAS, H2H LOCAL/VISITA Y NO-BET
# ==============================================================================
def calcular_cuota_neta_sri(cuota_bruta, aplicar_sri=True):
    c_b = max(float(cuota_bruta), 1.01)
    if not aplicar_sri:
        return round(c_b, 3)
    return round(1.0 + 0.85 * (c_b - 1.0), 3)

def calcular_probabilidades_limpias_devig(cuotas_grupo):
    validas = [max(float(c), 1.01) for c in cuotas_grupo]
    inv_probs = [1.0 / c for c in validas]
    overround = sum(inv_probs)
    vig_pct = max((overround - 1.0) * 100.0, 0.0)
    probs_limpias = [p / overround for p in inv_probs]
    return probs_limpias, round(vig_pct, 2)

def estimar_xg_implicito_mercado(p1_limpia, p2_limpia, media_tot_liga=2.70):
    p1_c = float(np.clip(p1_limpia, 0.04, 0.92))
    p2_c = float(np.clip(p2_limpia, 0.04, 0.92))
    diff_fuerza = np.log(p1_c / p2_c) * 0.45
    share_l = 1.0 / (1.0 + np.exp(-diff_fuerza))
    return float(np.clip(media_tot_liga * share_l, 0.35, 3.10)), float(np.clip(media_tot_liga * (1.0 - share_l), 0.35, 3.10))

def calcular_pesos_recencia_exponencial(df_partidos, col_fecha="Date", tasa_decay=0.025):
    n = len(df_partidos)
    if n == 0:
        return np.array([])
    if col_fecha not in df_partidos.columns:
        w = np.linspace(0.7, 1.3, n)
        return w / np.sum(w)
    try:
        fechas = pd.to_datetime(df_partidos[col_fecha], errors="coerce")
        if fechas.isna().all():
            w = np.linspace(0.7, 1.3, n)
            return w / np.sum(w)
        dias_diff = (fechas.max() - fechas).dt.days.fillna(14).clip(lower=0).values
        pesos = np.exp(-tasa_decay * dias_diff)
        return pesos / np.sum(pesos) if np.sum(pesos) > 0 else np.ones(n) / n
    except Exception:
        return np.ones(n) / n

def calcular_racha_historica_condicion(df_hist, equipo, condicion="HOME"):
    if df_hist.empty or "HomeTeam" not in df_hist.columns or "AwayTeam" not in df_hist.columns:
        return {"racha_txt": "Sin historial", "mult_ataque": 1.0, "invicto_n": 0, "victorias_n": 0, "empates_n": 0}
    if condicion == "HOME":
        sub = df_hist[df_hist["HomeTeam"] == equipo].sort_values("Date").tail(10)
        gf_s = (sub["FTHG"] - sub["FTAG"]).tolist()
    else:
        sub = df_hist[df_hist["AwayTeam"] == equipo].sort_values("Date").tail(10)
        gf_s = (sub["FTAG"] - sub["FTHG"]).tolist()
    if not gf_s:
        return {"racha_txt": "Sin historial", "mult_ataque": 1.0, "invicto_n": 0, "victorias_n": 0, "empates_n": 0}

    invicto = 0
    for d in reversed(gf_s):
        if d >= 0:
            invicto += 1
        else:
            break

    victorias_rec = sum(1 for d in gf_s[-5:] if d > 0)
    empates_rec = sum(1 for d in gf_s[-5:] if d == 0)
    derrotas_rec = sum(1 for d in gf_s[-5:] if d < 0)

    delta = 0.0
    if invicto >= 5:
        delta += 0.06
    elif invicto >= 3:
        delta += 0.03
    if victorias_rec >= 4:
        delta += 0.02
    if derrotas_rec >= 4:
        delta -= 0.06
    elif derrotas_rec >= 3:
        delta -= 0.03

    mult = float(np.clip(1.0 + delta, 0.92, 1.09))
    cond_lbl = "Casa" if condicion == "HOME" else "Visita"
    return {
        "racha_txt": f"{invicto} PJ invicto {cond_lbl} ({victorias_rec}G-{empates_rec}E-{derrotas_rec}P ult.5)",
        "mult_ataque": mult,
        "invicto_n": invicto,
        "victorias_n": victorias_rec,
        "empates_n": empates_rec
    }

def evaluar_h2h_local_visita(df_hist, eq_loc, eq_vis):
    """
    Evalúa enfrentamientos directos previos entre eq_loc (como local) y eq_vis (como visita).
    Devuelve DataFrame, resumen textual y multiplicadores acotados (máx ~10%).
    """
    if df_hist.empty or "HomeTeam" not in df_hist.columns or "AwayTeam" not in df_hist.columns:
        return pd.DataFrame(), "Sin H2H en la misma condición", 1.0, 1.0
    h2h_cond = df_hist[(df_hist["HomeTeam"] == eq_loc) & (df_hist["AwayTeam"] == eq_vis)].sort_values("Date").tail(5).copy()
    if h2h_cond.empty:
        return pd.DataFrame(), "Sin H2H previo en esta localía/visita", 1.0, 1.0

    gf_l = float(h2h_cond["FTHG"].mean())
    gf_v = float(h2h_cond["FTAG"].mean())
    pts_l = sum(3 if r["FTHG"] > r["FTAG"] else (1 if r["FTHG"] == r["FTAG"] else 0) for _, r in h2h_cond.iterrows())
    pts_v = sum(3 if r["FTAG"] > r["FTHG"] else (1 if r["FTAG"] == r["FTHG"] else 0) for _, r in h2h_cond.iterrows())
    max_pts = len(h2h_cond) * 3.0
    diff_norm = (pts_l - pts_v) / max(max_pts, 1.0)
    mult_l = float(np.clip(1.0 + diff_norm * 0.10, 0.92, 1.09))
    mult_v = float(np.clip(1.0 - diff_norm * 0.10, 0.92, 1.09))
    resumen = f"H2H ({len(h2h_cond)} PJ misma cond.): {eq_loc} {gf_l:.1f}g vs {eq_v} {gf_v:.1f}g"
    return h2h_cond, resumen, mult_l, mult_v

def calcular_kelly_stake(prob_real, cuota_efectiva, banca_actual, fraccion_kelly, min_prob_pct, min_edge_pct):
    edge = (prob_real * cuota_efectiva) - 1.0
    if (prob_real * 100.0) < min_prob_pct or (edge * 100.0) < min_edge_pct or cuota_efectiva <= 1.01:
        return 0.0, 0.0
    b = cuota_efectiva - 1.0
    q = 1.0 - prob_real
    kelly_puro = max(((b * prob_real) - q) / b, 0.0)
    stake_pct = min(kelly_puro * fraccion_kelly * 100.0, 15.0)
    return round(stake_pct, 2), round(banca_actual * (stake_pct / 100.0), 2)

def aplicar_dixon_coles(mat, lam_loc, lam_vis, rho=-0.11):
    m = mat.copy()
    m[0, 0] *= max(1.0 - (lam_loc * lam_vis * rho), 0.1)
    m[1, 0] *= max(1.0 + (lam_vis * rho), 0.1)
    m[0, 1] *= max(1.0 + (lam_loc * rho), 0.1)
    m[1, 1] *= max(1.0 - rho, 0.1)
    s = np.sum(m)
    return m / s if s > 0 else m

def generar_escudo_svg_data_uri(nombre, color_hex="#ff6b00"):
    letras = "".join([w[0] for w in nombre.split()[:2]]).upper() if nombre else "EQ"
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="90" height="90" viewBox="0 0 90 90"><path d="M45 6 L78 20 V46 C78 66 63 80 45 86 C27 80 12 66 12 46 V20 Z" fill="#18181b" stroke="{color_hex}" stroke-width="4"/><text x="45" y="53" font-family="Arial, sans-serif" font-size="26" font-weight="bold" fill="#ffffff" text-anchor="middle">{letras}</text></svg>'
    return "data:image/svg+xml;utf8," + urllib.parse.quote(svg)

def generar_avatar_tenista_svg(nombre, color_hex="#38bdf8"):
    letras = "".join([w[0] for w in nombre.split()[:2]]).upper() if nombre else "TN"
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96"><circle cx="48" cy="48" r="44" fill="#18181b" stroke="{color_hex}" stroke-width="4"/><text x="48" y="57" font-family="Arial, sans-serif" font-size="28" font-weight="bold" fill="#ffffff" text-anchor="middle">{letras}</text></svg>'
    return "data:image/svg+xml;utf8," + urllib.parse.quote(svg)

def buscar_logo_equipo(nombre_club, mapa_logos, color_fallback="#ff6b00"):
    fallback = generar_escudo_svg_data_uri(nombre_club, color_fallback)
    if not mapa_logos:
        return fallback, fallback
    n_low = nombre_club.lower().strip()
    if n_low in mapa_logos:
        return mapa_logos[n_low], fallback
    palabras = [w for w in re.sub(r'[^a-zA-Z\s]', '', n_low).split() if len(w) > 3 and w not in ["club", "real", "sport", "united", "city", "deportivo"]]
    for k_map, url_logo in mapa_logos.items():
        if any(p in k_map for p in palabras):
            return url_logo, fallback
    return fallback, fallback

def renderizar_hero_card_deporte(eq_l, eq_v, logo_l, fb_l, logo_v, fb_v, liga_txt, marcador_txt, sub_txt, p_l, p_x, p_v, sub_loc="🏠 LOCAL", sub_vis="✈️ VISITA", es_foto=False):
    cls_img = "hero-photo" if es_foto else "hero-logo"
    if p_x is not None and p_x > 0.005:
        bar_html = f'<div class="prob-bar-wrap"><div style="width:{p_l*100:.1f}%; background:#ff6b00;"></div><div style="width:{p_x*100:.1f}%; background:#71717a;"></div><div style="width:{p_v*100:.1f}%; background:#38bdf8;"></div></div><div class="prob-labels"><span style="color:#ff9e44;">1: {p_l*100:.1f}%</span><span style="color:#d4d4d8;">X: {p_x*100:.1f}%</span><span style="color:#7dd3fc;">2: {p_v*100:.1f}%</span></div>'
    else:
        bar_html = f'<div class="prob-bar-wrap"><div style="width:{p_l*100:.1f}%; background:#ff6b00;"></div><div style="width:{p_v*100:.1f}%; background:#38bdf8;"></div></div><div class="prob-labels"><span style="color:#ff9e44;">{eq_l}: {p_l*100:.1f}%</span><span style="color:#7dd3fc;">{eq_v}: {p_v*100:.1f}%</span></div>'
    st.markdown(
        f'<div class="hero-matchup"><div class="hero-grid">'
        f'<div class="hero-team"><img src="{logo_l}" onerror="this.onerror=null;this.src=\'{fb_l}\';" class="{cls_img}"/><div class="hero-team-name">{eq_l}</div><span class="hero-badge-loc">{sub_loc}</span></div>'
        f'<div class="hero-center"><div class="hero-league-pill">{liga_txt}</div><div class="hero-score">{marcador_txt}</div><div class="hero-sub">{sub_txt}</div>{bar_html}</div>'
        f'<div class="hero-team"><img src="{logo_v}" onerror="this.onerror=null;this.src=\'{fb_v}\';" class="{cls_img}"/><div class="hero-team-name">{eq_v}</div><span class="hero-badge-vis">{sub_vis}</span></div>'
        f'</div></div>',
        unsafe_allow_html=True
    )

def resaltar_valor(fila):
    veredicto = str(fila.get("Veredicto", ""))
    if "✅" in veredicto:
        return ['background-color: #d1fae5; color: #065f46; font-weight: 800;'] * len(fila)
    if "⚠️" in veredicto:
        return ['background-color: #fef3c7; color: #92400e; font-weight: 700;'] * len(fila)
    return ['color: #18181b; font-weight: 500;'] * len(fila)

def construir_tabla_mercados_kelly(lista_mercados, col_nombre, banca_act, frac_kelly, min_prob, min_edge, aplicar_sri=True):
    filas = []
    for item in lista_mercados:
        m, p, c, arg = item if len(item) == 4 else (item[0], item[1], item[2], "Cruce estadístico + mercado")
        c_neta = calcular_cuota_neta_sri(c, aplicar_sri)
        prob_min = (1.0 / max(c_neta, 1.01)) * 100.0
        edge_pct = (p * c_neta - 1.0) * 100.0
        stake_pct, monto_usd = calcular_kelly_stake(p, c_neta, banca_act, frac_kelly, min_prob, min_edge)
        veredicto = "✅ APOSTAR (+EV)" if stake_pct > 0 else ("⚠️ Edge OK / Prob < Umbral" if edge_pct > 3.0 else "❌ Pasar")
        filas.append({
            col_nombre: m,
            "Prob. Real": round(p * 100.0, 1),
            "Prob. Mín. SRI": f"{prob_min:.1f}%",
            "Cuota Betano": f"{c:.2f}",
            "Cuota Neta (-15%)" if aplicar_sri else "Cuota Efectiva": f"{c_neta:.2f}",
            "Edge Neto (%)": f"{edge_pct:+.2f}%",
            "Kelly (%)": f"{stake_pct:.2f}%",
            "Apostar ($)": f"${monto_usd:.2f}",
            "Veredicto": veredicto,
            "Argumento": arg,
            "➕ Bitácora": False
        })
    return pd.DataFrame(filas)

def renderizar_top3_jugadas(candidatos, banca_act, frac_kelly, min_prob, min_edge, aplicar_sri):
    validas = []
    for mercado, prob, cuota, argumento in candidatos:
        c_neta = calcular_cuota_neta_sri(cuota, aplicar_sri)
        edge_pct = (prob * c_neta - 1.0) * 100.0
        stake_pct, monto_usd = calcular_kelly_stake(prob, c_neta, banca_act, frac_kelly, min_prob, min_edge)
        if stake_pct > 0 and monto_usd > 0:
            score = edge_pct + (prob * 100.0 - min_prob) * 0.35
            validas.append((score, mercado, prob * 100.0, cuota, c_neta, edge_pct, stake_pct, monto_usd, argumento))

    validas.sort(key=lambda x: x[0], reverse=True)
    top_validas = validas[:3]

    if not top_validas:
        st.markdown(
            f'<div class="nobet-card">'
            f'🛑 <b>NO-BET / SIN RECOMENDACIÓN:</b> Ningún mercado supera simultáneamente '
            f'Prob. ≥ {min_prob:.1f}%, Edge Neto ≥ {min_edge:.1f}% y Kelly positivo tras '
            f'{"el 15% SRI" if aplicar_sri else "cuota bruta"}. No se recomienda apostar en este cruce.'
            f'</div>',
            unsafe_allow_html=True
        )
        return

    st.markdown(f"### 🥇 Top 3 Jugadas Recomendadas ({len(top_validas)} con valor real)")
    for idx, (_, merc, p_pct, c_b, c_n, edge_p, stk_pct, stk_usd, arg) in enumerate(top_validas, 1):
        st.markdown(
            f'<div class="top3-card">'
            f'<div class="top3-title">#{idx} • {merc}</div>'
            f'<div class="top3-meta">Prob: {p_pct:.1f}% | Cuota: {c_b:.2f} (Neta SRI: {c_n:.2f}) | Edge Neto: {edge_p:+.2f}% | Kelly: {stk_pct:.2f}% (${stk_usd:.2f})</div>'
            f'<div class="top3-arg">{arg}</div>'
            f'</div>',
            unsafe_allow_html=True
        )

def renderizar_tabla_con_check_bitacora(df_mercados, col_nombre, editor_key):
    cols_bloqueadas = [c for c in df_mercados.columns if c != "➕ Bitácora"]
    config_cols = {
        "Prob. Real": st.column_config.ProgressColumn("Prob. Real (%)", format="%.1f%%", min_value=0, max_value=100),
        "➕ Bitácora": st.column_config.CheckboxColumn("➕ Bitácora", default=False)
    }
    df_editado = st.data_editor(
        df_mercados.style.apply(resaltar_valor, axis=1),
        column_config=config_cols,
        disabled=cols_bloqueadas,
        use_container_width=True,
        hide_index=True,
        key=editor_key
    )
    seleccionados = []
    filas_chk = df_editado[df_editado["➕ Bitácora"] == True]
    for _, r in filas_chk.iterrows():
        seleccionados.append({
            "mercado": str(r[col_nombre]),
            "cuota": float(str(r["Cuota Betano"]).replace("$", "").strip()),
            "stake_sug": float(str(r["Apostar ($)"]).replace("$", "").strip()),
            "prob": r.get("Prob. Real", 0.0),
            "veredicto": str(r.get("Veredicto", ""))
        })
    return seleccionados

def renderizar_validador_envio_bitacora(selecciones_lista, deporte_etiqueta, partido_nombre, banca_actual, key_suffix, aplicar_sri=True):
    if not selecciones_lista:
        st.caption("☑️ *Marca **`➕ Bitácora`** en cualquier fila para enviarla a tu historial.*")
        return
    n_sel = len(selecciones_lista)
    if n_sel > 3:
        st.error(f"⚠️ Máximo 3 selecciones por ticket (marcaste {n_sel}).")
        return
    tipo_tk = "Simple (1 Partido)" if n_sel == 1 else f"Combinada ({n_sel} Partidos)"
    cuota_comb = round(np.prod([max(float(s["cuota"]), 1.01) for s in selecciones_lista]), 2)
    cuota_neta_tk = calcular_cuota_neta_sri(cuota_comb, aplicar_sri)
    stake_default = max([float(s["stake_sug"]) for s in selecciones_lista] + [round(max(banca_actual * 0.05, 1.0), 2)])

    vc1, vc2, vc3, vc4 = st.columns([1.0, 1.0, 1.1, 1.2])
    fecha_auto = vc1.date_input("📅 Fecha Ticket", value=date.today(), key=f"val_f_{key_suffix}")
    stake_confirm = vc2.number_input("💵 Stake ($)", min_value=0.10, max_value=100000.0, value=float(stake_default), step=0.50, key=f"val_stk_{key_suffix}")
    estado_init = vc3.selectbox("Estado Inicial", ["⏳ Pendiente", "✅ Ganada", "❌ Perdida"], key=f"val_est_{key_suffix}")
    vc4.metric("🎟️ Cuota Bruta / Neta SRI", f"{cuota_comb:.2f} / {cuota_neta_tk:.2f}", f"Neto pot.: ${stake_confirm * cuota_neta_tk:.2f}")

    if st.button(f"✅ Confirmar y Añadir a Bitácora ({tipo_tk})", type="primary", key=f"btn_confirm_bit_{key_suffix}"):
        df_b = st.session_state["bitacora_apuestas"].copy()
        nuevo_id = int(pd.to_numeric(df_b["ID"], errors="coerce").max()) + 1 if (not df_b.empty and "ID" in df_b.columns and not pd.to_numeric(df_b["ID"], errors="coerce").dropna().empty) else 1
        ret_v = round(stake_confirm * cuota_neta_tk, 2) if "✅" in estado_init else 0.0
        net_v = round(ret_v - stake_confirm, 2) if "✅" in estado_init else (round(-stake_confirm, 2) if "❌" in estado_init else 0.0)

        nueva = pd.DataFrame([{
            "ID": nuevo_id, "Fecha": fecha_auto.strftime("%Y-%m-%d"), "Tipo Ticket": tipo_tk,
            "Deporte Principal": deporte_etiqueta,
            "Partido 1": partido_nombre, "Mercado 1": selecciones_lista[0]["mercado"], "Cuota 1": selecciones_lista[0]["cuota"],
            "Partido 2": partido_nombre if n_sel >= 2 else "-", "Mercado 2": selecciones_lista[1]["mercado"] if n_sel >= 2 else "-", "Cuota 2": selecciones_lista[1]["cuota"] if n_sel >= 2 else np.nan,
            "Partido 3": partido_nombre if n_sel == 3 else "-", "Mercado 3": selecciones_lista[2]["mercado"] if n_sel == 3 else "-", "Cuota 3": selecciones_lista[2]["cuota"] if n_sel == 3 else np.nan,
            "Cuota Total": cuota_comb, "Cuota Cierre": cuota_comb, "CLV (%)": 0.0,
            "Stake ($)": round(stake_confirm, 2), "Estado": estado_init, "Monto Cash Out ($)": 0.0,
            "Retorno ($)": ret_v, "Beneficio Neto ($)": net_v
        }])
        df_upd = pd.concat([df_b, nueva], ignore_index=True)
        st.session_state["bitacora_apuestas"] = df_upd
        guardar_bitacora_persistente(df_upd)
        st.session_state["toast_bitacora"] = f"🎉 Ticket #{nuevo_id} guardado en Bitácora."
        st.rerun()

# ==============================================================================
# CARGA DE DATOS (FÚTBOL, NHL, TENIS, NBA, NFL, MLB)
# ==============================================================================
def obtener_codigo_temporada_dinamico():
    hoy = datetime.utcnow()
    anio_ini = hoy.year if hoy.month >= 7 else hoy.year - 1
    return f"{str(anio_ini)[-2:]}{str(anio_ini + 1)[-2:]}"

@st.cache_data(ttl=1800)
def cargar_datos_futbol(url_csv):
    try:
        r = requests.get(url_csv, headers=HEADERS_HTTP, timeout=10)
        df = pd.read_csv(io.StringIO(r.text))
        if 'Home' in df.columns:
            df = df.rename(columns={'Home': 'HomeTeam', 'Away': 'AwayTeam', 'HG': 'FTHG', 'AG': 'FTAG'})
        df = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTHG', 'FTAG'])
        return df, sorted(list(set(df['HomeTeam'].unique()).union(set(df['AwayTeam'].unique()))))
    except Exception:
        return pd.DataFrame(), []

@st.cache_data(ttl=1800)
def obtener_catalogo_nhl():
    mapa, logos, stats = {}, {}, {}
    try:
        r = requests.get("https://api-web.nhle.com/v1/standings/now", headers=HEADERS_HTTP, timeout=8).json()
        for t in r.get("standings", []):
            nombre = t.get("teamName", {}).get("default", "")
            abbr = t.get("teamAbbrev", {}).get("default", "")
            if nombre and abbr:
                mapa[nombre] = abbr
                if t.get("teamLogo"):
                    logos[nombre.lower()] = t.get("teamLogo")
                pj = max(int(t.get("gamesPlayed", 1)), 1)
                stats[nombre] = {
                    "pj": pj, "pts": int(t.get("points", 0)),
                    "home_gf_pg": round(float(t.get("homeGoalsFor", pj * 3.1)) / max(int(t.get("homeGamesPlayed", 1)), 1), 2),
                    "home_ga_pg": round(float(t.get("homeGoalsAgainst", pj * 2.9)) / max(int(t.get("homeGamesPlayed", 1)), 1), 2),
                    "road_gf_pg": round(float(t.get("roadGoalsFor", pj * 2.9)) / max(int(t.get("roadGamesPlayed", 1)), 1), 2),
                    "road_ga_pg": round(float(t.get("roadGoalsAgainst", pj * 3.1)) / max(int(t.get("roadGamesPlayed", 1)), 1), 2),
                }
    except Exception:
        pass
    return mapa, logos, stats

@st.cache_data(ttl=900)
def extraer_ultimos5_nhl_condicion(abbrev, condicion="HOME"):
    filas = []
    try:
        r = requests.get(f"https://api-web.nhle.com/v1/club-schedule-season/{abbrev}/now", headers=HEADERS_HTTP, timeout=8).json()
        juegos = [g for g in r.get("games", []) if g.get("gameState") in ["OFF", "FINAL"]]
        filtrados = [g for g in juegos if (g.get("homeTeam", {}).get("abbrev") == abbrev) == (condicion == "HOME")][-5:]
        for g in filtrados:
            h_tm, a_tm = g.get("homeTeam", {}), g.get("awayTeam", {})
            es_l = (h_tm.get("abbrev") == abbrev)
            gf = int(h_tm.get("score", 0)) if es_l else int(a_tm.get("score", 0))
            gc = int(a_tm.get("score", 0)) if es_l else int(h_tm.get("score", 0))
            filas.append({
                "Fecha": g.get("gameDate", "")[:10],
                "Condición": "🏠 Local" if es_l else "✈️ Visita",
                "Rival": a_tm.get("abbrev") if es_l else h_tm.get("abbrev"),
                "GF": gf, "GC": gc,
                "Resultado": "✅ V" if gf > gc else "❌ D"
            })
    except Exception:
        pass
    return pd.DataFrame(filas)

@st.cache_data(ttl=3600)
def obtener_catalogo_espn(sport, league):
    mapa_ids, mapa_logos = {}, {}
    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/teams?limit=150", headers=HEADERS_HTTP, timeout=8).json()
        for sp in r.get("sports", []):
            for lg in sp.get("leagues", []):
                for tw in lg.get("teams", []):
                    tm = tw.get("team", {})
                    nom = tm.get("displayName", "")
                    tid = str(tm.get("id", ""))
                    logos = tm.get("logos", [])
                    logo_url = logos[0].get("href", "") if logos else tm.get("logo", "")
                    if nom and tid:
                        mapa_ids[nom] = tid
                        if logo_url:
                            mapa_logos[nom.lower()] = logo_url
    except Exception:
        pass
    return mapa_ids, mapa_logos

@st.cache_data(ttl=900)
def extraer_ultimos5_espn_condicion(sport, league, team_id, nombre_equipo, condicion="HOME"):
    filas = []
    if not team_id:
        return pd.DataFrame()
    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/teams/{team_id}/schedule", headers=HEADERS_HTTP, timeout=8).json()
        for ev in r.get("events", []):
            comp = ev.get("competitions", [{}])[0]
            if comp.get("status", {}).get("type", {}).get("completed", False) is True:
                comps = comp.get("competitors", [])
                if len(comps) == 2:
                    yo = next((c for c in comps if str(c.get("team", {}).get("id", "")) == str(team_id) or c.get("team", {}).get("displayName") == nombre_equipo), None)
                    riv = next((c for c in comps if c is not yo), None)
                    if yo and riv:
                        es_l = (yo.get("homeAway", "") == "home")
                        if condicion == "HOME" and not es_l:
                            continue
                        if condicion == "AWAY" and es_l:
                            continue
                        sc_y = yo.get("score", 0)
                        sc_r = riv.get("score", 0)
                        py = float(sc_y.get("value", sc_y.get("displayValue", 0))) if isinstance(sc_y, dict) else float(sc_y or 0)
                        pr = float(sc_r.get("value", sc_r.get("displayValue", 0))) if isinstance(sc_r, dict) else float(sc_r or 0)
                        filas.append({
                            "Fecha": ev.get("date", "")[:10],
                            "Condición": "🏠 Local" if es_l else "✈️ Visita",
                            "Rival": riv.get("team", {}).get("displayName", "Rival"),
                            "PF": int(py), "PC": int(pr),
                            "Resultado": "✅ V" if py > pr else ("🤝 E" if py == pr else "❌ D")
                        })
    except Exception:
        pass
    df_out = pd.DataFrame(filas)
    return df_out.sort_values("Fecha").tail(5) if not df_out.empty else df_out

@st.cache_data(ttl=1800)
def obtener_rankings_tenis_espn(circuito):
    pref = "atp" if "ATP" in circuito else "wta"
    cat = {}
    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/tennis/{pref}/rankings", headers=HEADERS_HTTP, timeout=8).json()
        for rg in r.get("rankings", []):
            for item in rg.get("ranks", []):
                ath = item.get("athlete", {})
                nom = ath.get("displayName", "").strip()
                aid = str(ath.get("id", ""))
                rk = int(item.get("current", 100))
                foto = ath.get("headshot", {}).get("href", "") if isinstance(ath.get("headshot"), dict) else ""
                if nom:
                    cat[nom] = {"id": aid, "rank": rk, "foto": foto}
    except Exception:
        pass
    return cat

# ==============================================================================
# SIDEBAR: BANCA, SRI 15%, RACHAS / H2H Y 6 DEPORTES
# ==============================================================================
st.sidebar.markdown("### 💰 Gestión de Banca (SRI 15% + Kelly)")
banca_usuario = st.sidebar.number_input("Banca Actual ($ USD)", 1.0, 1000000.0, 26.76, 1.0)
aplicar_impuesto_sri = st.sidebar.checkbox("🇪🇨 Impuesto SRI Ecuador (15% s/ ganancia)", value=True)
col_k1, col_k2 = st.sidebar.columns(2)
kelly_opcion = col_k1.selectbox("Fracción Kelly", ["25% (Prudente)", "50% (Medio)", "15% (Conservador)"], index=0)
fraccion_kelly_val = 0.25 if "25%" in kelly_opcion else (0.50 if "50%" in kelly_opcion else 0.15)
min_prob_filtro = col_k2.number_input("Min Prob (%)", 50.0, 90.0, 62.0, 1.0)
min_edge_filtro = st.sidebar.slider("Edge Neto Mínimo (%)", 5.0, 25.0, 8.0, 1.0)
peso_rachas_pct = st.sidebar.slider("📈 Peso Rachas / H2H Local-Visita (%)", 0, 20, 10, 1)
mult_racha_factor = peso_rachas_pct / 10.0

st.sidebar.markdown("---")
deporte_activo = st.sidebar.selectbox(
    "🎯 Disciplina:",
    ["⚽ Fútbol", "🏒 Hockey (NHL)", "🎾 Tenis (ATP / WTA)", "🏀 Basketball (NBA)", "🏈 Fútbol Americano (NFL)", "⚾ Béisbol (MLB)"]
)

if "toast_bitacora" in st.session_state and st.session_state["toast_bitacora"]:
    st.success(st.session_state.pop("toast_bitacora"))

with st.expander(f"📒 BITÁCORA PERSISTENTE ({len(st.session_state['bitacora_apuestas'])} tickets)", expanded=False):
    df_b_view = st.session_state["bitacora_apuestas"]
    if not df_b_view.empty:
        st.dataframe(df_b_view, use_container_width=True, hide_index=True)
        st.download_button("📥 Descargar CSV", data=df_b_view.to_csv(index=False).encode("utf-8"), file_name="bitacora_pro_bet_analyzer.csv", mime="text/csv")

# ==============================================================================
# 1. FÚTBOL (CON CÓRNERS FT/1T/EQUIPO, TIROS, ARCO, TARJETAS, ESCUDOS Y H2H)
# ==============================================================================
if deporte_activo.startswith("⚽"):
    cod_temp = obtener_codigo_temporada_dinamico()
    LIGAS = {
        "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League": f"https://www.football-data.co.uk/mmz4281/{cod_temp}/E0.csv",
        "🇪🇸 LaLiga": f"https://www.football-data.co.uk/mmz4281/{cod_temp}/SP1.csv",
        "🇮🇹 Serie A": f"https://www.football-data.co.uk/mmz4281/{cod_temp}/I1.csv",
        "🇩🇪 Bundesliga": f"https://www.football-data.co.uk/mmz4281/{cod_temp}/D1.csv",
        "🇩🇪 2. Bundesliga": f"https://www.football-data.co.uk/mmz4281/{cod_temp}/D2.csv",
        "🇫🇷 Ligue 1": f"https://www.football-data.co.uk/mmz4281/{cod_temp}/F1.csv",
        "🏴󠁧󠁢󠁳󠁣󠁴󠁿 Premiership": f"https://www.football-data.co.uk/mmz4281/{cod_temp}/SC0.csv",
    }
    liga_sel = st.sidebar.selectbox("Competición:", list(LIGAS.keys()))
    df_csv, equipos = cargar_datos_futbol(LIGAS[liga_sel])
    if df_csv.empty:
        st.error("No se pudieron cargar datos de fútbol.")
        st.stop()

    eq_l = st.sidebar.selectbox("🏠 Local", equipos, index=0)
    eq_v = st.sidebar.selectbox("✈️ Visita", equipos, index=1 if len(equipos) > 1 else 0)

    c1, cx, c2 = st.sidebar.columns(3)
    cuota_1 = c1.number_input("1 (Local)", 1.01, 50.0, 2.05, 0.05)
    cuota_x = cx.number_input("X", 1.01, 50.0, 3.45, 0.05)
    cuota_2 = c2.number_input("2 (Visita)", 1.01, 50.0, 3.30, 0.05)
    co25, cu25 = st.sidebar.columns(2)
    cuota_o25 = co25.number_input("Over 2.5 Goles", 1.01, 20.0, 1.85, 0.05)
    cuota_u25 = cu25.number_input("Under 2.5 Goles", 1.01, 20.0, 1.95, 0.05)

    with st.sidebar.expander("📏 Cuotas Córners, Tiros, Arco y Tarjetas"):
        linea_cor = st.number_input("Línea Córners FT", 4.5, 20.5, 8.5, 1.0)
        cuota_cor = st.number_input("Cuota Over Córners FT", 1.01, 15.0, 1.85, 0.05)
        linea_cor_1t = st.number_input("Línea Córners 1T", 2.5, 8.5, 4.5, 1.0)
        cuota_cor_1t = st.number_input("Cuota Over Córners 1T", 1.01, 15.0, 1.90, 0.05)
        linea_cor_l = st.number_input(f"Córners {eq_l[:10]}", 2.5, 12.5, 5.5, 1.0)
        cuota_cor_l = st.number_input("Cuota Córners Loc", 1.01, 15.0, 1.85, 0.05)
        linea_cor_v = st.number_input(f"Córners {eq_v[:10]}", 1.5, 10.5, 4.5, 1.0)
        cuota_cor_v = st.number_input("Cuota Córners Vis", 1.01, 15.0, 1.90, 0.05)
        linea_tiros = st.number_input("Línea Tiros Totales", 10.5, 40.5, 24.5, 1.0)
        cuota_tiros = st.number_input("Cuota Over Tiros", 1.01, 15.0, 1.85, 0.05)
        linea_arco = st.number_input("Línea Tiros al Arco", 3.5, 20.5, 8.5, 1.0)
        cuota_arco = st.number_input("Cuota Over Arco", 1.01, 15.0, 1.85, 0.05)
        linea_tarj = st.number_input("Línea Tarjetas", 1.5, 9.5, 4.5, 1.0)
        cuota_tarj = st.number_input("Cuota Over Tarjetas", 1.01, 15.0, 1.85, 0.05)

    p_l = df_csv[df_csv["HomeTeam"] == eq_l].sort_values("Date").tail(5).copy()
    p_v = df_csv[df_csv["AwayTeam"] == eq_v].sort_values("Date").tail(5).copy()

    racha_l = calcular_racha_historica_condicion(df_csv, eq_l, "HOME")
    racha_v = calcular_racha_historica_condicion(df_csv, eq_v, "AWAY")
    df_h2h, res_h2h, mult_h2h_l, mult_h2h_v = evaluar_h2h_local_visita(df_csv, eq_l, eq_v)

    mult_r_l = 1.0 + ((racha_l["mult_ataque"] - 1.0) + (mult_h2h_l - 1.0) * 0.5) * mult_racha_factor
    mult_r_v = 1.0 + ((racha_v["mult_ataque"] - 1.0) + (mult_h2h_v - 1.0) * 0.5) * mult_racha_factor

    media_h = max(float(df_csv["FTHG"].mean()), 0.8)
    media_a = max(float(df_csv["FTAG"].mean()), 0.8)
    p_limp, _ = calcular_probabilidades_limpias_devig([cuota_1, cuota_x, cuota_2])
    xg_mkt_l, xg_mkt_v = estimar_xg_implicito_mercado(p_limp[0], p_limp[2], media_h + media_a)

    w_l = calcular_pesos_recencia_exponencial(p_l, "Date")
    w_v = calcular_pesos_recencia_exponencial(p_v, "Date")
    gf_l = float(np.average(p_l["FTHG"], weights=w_l)) if not p_l.empty else media_h
    gc_l = float(np.average(p_l["FTAG"], weights=w_l)) if not p_l.empty else media_a
    gf_v = float(np.average(p_v["FTAG"], weights=w_v)) if not p_v.empty else media_a
    gc_v = float(np.average(p_v["FTHG"], weights=w_v)) if not p_v.empty else media_h

    lam_loc = float(np.clip((0.65 * (0.55 * gf_l + 0.45 * gc_v) + 0.35 * xg_mkt_l) * mult_r_l, 0.35, 3.30))
    lam_vis = float(np.clip((0.65 * (0.55 * gf_v + 0.45 * gc_l) + 0.35 * xg_mkt_v) * mult_r_v, 0.30, 3.20))

    mat_raw = np.array([[poisson.pmf(i, lam_loc) * poisson.pmf(j, lam_vis) for j in range(9)] for i in range(9)])
    mat = aplicar_dixon_coles(mat_raw, lam_loc, lam_vis)

    prob_1, prob_x, prob_2 = float(np.sum(np.tril(mat, -1))), float(np.sum(np.diag(mat))), float(np.sum(np.triu(mat, 1)))
    prob_u25 = float(mat[0,0]+mat[1,0]+mat[0,1]+mat[2,0]+mat[0,2]+mat[1,1])
    prob_o25 = 1.0 - prob_u25

    tiene_t = ('HS' in df_csv.columns and 'AS' in df_csv.columns and not p_l.empty and not p_v.empty)
    sh_l = float(0.55 * p_l['HS'].mean() + 0.45 * p_v['HS'].mean()) if tiene_t else 12.5
    sh_v = float(0.55 * p_v['AS'].mean() + 0.45 * p_l['AS'].mean()) if tiene_t else 11.0
    sot_l = float(0.55 * p_l['HST'].mean() + 0.45 * p_v['HST'].mean()) if (tiene_t and 'HST' in df_csv.columns) else 4.3
    sot_v = float(0.55 * p_v['AST'].mean() + 0.45 * p_l['AST'].mean()) if (tiene_t and 'AST' in df_csv.columns) else 3.8
    cor_l = float(0.55 * p_l['HC'].mean() + 0.45 * p_v['HC'].mean()) if (tiene_t and 'HC' in df_csv.columns) else 5.2
    cor_v = float(0.55 * p_v['AC'].mean() + 0.45 * p_l['AC'].mean()) if (tiene_t and 'AC' in df_csv.columns) else 4.5
    lam_cor_1t = (cor_l + cor_v) * 0.48
    tarj_esp = float((p_l['HY'].mean() + p_v['AY'].mean())) if (tiene_t and 'HY' in df_csv.columns) else 4.2

    p_ov_cor = float(1.0 - norm.cdf(linea_cor, loc=cor_l + cor_v, scale=3.65))
    p_ov_cor_1t = float(1.0 - norm.cdf(linea_cor_1t, loc=lam_cor_1t, scale=2.45))
    p_ov_cor_l = float(1.0 - norm.cdf(linea_cor_l, loc=cor_l, scale=2.35))
    p_ov_cor_v = float(1.0 - norm.cdf(linea_cor_v, loc=cor_v, scale=2.15))
    p_ov_tiros = float(1.0 - norm.cdf(linea_tiros, loc=sh_l + sh_v, scale=5.2))
    p_ov_arco = float(1.0 - norm.cdf(linea_arco, loc=sot_l + sot_v, scale=3.1))
    p_ov_tarj = float(1.0 - sum(poisson.pmf(k, max(tarj_esp, 0.5)) for k in range(int(linea_tarj) + 1)))

    fb_l, fb_v = generar_escudo_svg_data_uri(eq_l, "#ff6b00"), generar_escudo_svg_data_uri(eq_v, "#38bdf8")
    renderizar_hero_card_deporte(eq_l, eq_v, fb_l, fb_l, fb_v, fb_v, liga_sel, f"{lam_loc:.2f} — {lam_vis:.2f}", f"{res_h2h} | {racha_l['racha_txt']}", prob_1, prob_x, prob_2)

    st.markdown("### 📋 Últimos 5 Partidos (Localía/Visita) y H2H Directo")
    col_t1, col_t2 = st.columns(2)
    with col_t1:
        st.markdown(f"**🏠 {eq_l} (Últimos 5 en CASA)**")
        if not p_l.empty:
            st.dataframe(p_l[["Date", "AwayTeam", "FTHG", "FTAG", "HC", "AC", "HS", "HST"]].rename(columns={"Date": "Fecha", "AwayTeam": "Rival", "FTHG": "GF", "FTAG": "GC"}), use_container_width=True, hide_index=True)
    with col_t2:
        st.markdown(f"**✈️ {eq_v} (Últimos 5 de VISITA)**")
        if not p_v.empty:
            st.dataframe(p_v[["Date", "HomeTeam", "FTAG", "FTHG", "AC", "HC", "AS", "AST"]].rename(columns={"Date": "Fecha", "HomeTeam": "Rival", "FTAG": "GF", "FTHG": "GC"}), use_container_width=True, hide_index=True)
    if not df_h2h.empty:
        st.markdown(f"**⚔️ Enfrentamientos Previos ({eq_l} Local vs. {eq_v} Visita)**")
        st.dataframe(df_h2h[["Date", "FTHG", "FTAG", "HC", "AC"]].rename(columns={"Date": "Fecha", "FTHG": "Goles Loc", "FTAG": "Goles Vis"}), use_container_width=True, hide_index=True)

    candidatos = [
        (f"1X2: Gana {eq_l}", prob_1, cuota_1, f"{racha_l['racha_txt']} y {res_h2h}."),
        (f"1X2: Gana {eq_v}", prob_2, cuota_2, f"{racha_v['racha_txt']} y {res_h2h}."),
        ("Goles: Over 2.5", prob_o25, cuota_o25, f"Proyección {lam_loc+lam_vis:.2f} goles con Dixon-Coles."),
        ("Goles: Under 2.5", prob_u25, cuota_u25, f"Control defensivo ({lam_loc+lam_vis:.2f} goles)."),
        (f"Córners 1T: Over {linea_cor_1t}", p_ov_cor_1t, cuota_cor_1t, f"Ritmo 1T esperado {lam_cor_1t:.1f} córners."),
        (f"Córners FT: Over {linea_cor}", p_ov_cor, cuota_cor, f"Cruce generados/concedidos: {cor_l+cor_v:.1f} córners."),
        (f"Córners {eq_l}: Over {linea_cor_l}", p_ov_cor_l, cuota_cor_l, f"Proyección local {cor_l:.1f} córners."),
        (f"Córners {eq_v}: Over {linea_cor_v}", p_ov_cor_v, cuota_cor_v, f"Proyección visita {cor_v:.1f} córners."),
        (f"Tiros Totales: Over {linea_tiros}", p_ov_tiros, cuota_tiros, f"Volumen cruzado {sh_l+sh_v:.1f} tiros."),
        (f"Tiros al Arco: Over {linea_arco}", p_ov_arco, cuota_arco, f"Remates a puerta esperados {sot_l+sot_v:.1f}."),
        (f"Tarjetas: Over {linea_tarj}", p_ov_tarj, cuota_tarj, f"Media disciplinaria {tarj_esp:.1f} tarjetas.")
    ]
    renderizar_top3_jugadas(candidatos, banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    df_merc = construir_tabla_mercados_kelly(candidatos, "Mercado", banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    sel = renderizar_tabla_con_check_bitacora(df_merc, "Mercado", f"ed_fut_{eq_l}_{eq_v}")
    renderizar_validador_envio_bitacora(sel, "⚽ Fútbol", f"{eq_l} vs {eq_v}", banca_usuario, f"fut_{eq_l}_{eq_v}", aplicar_impuesto_sri)

# ==============================================================================
# 2. HOCKEY (NHL)
# ==============================================================================
elif deporte_activo.startswith("🏒"):
    mapa_nhl, logos_nhl, stats_nhl = obtener_catalogo_nhl()
    if not mapa_nhl:
        st.error("No se pudo conectar con la API de la NHL.")
        st.stop()
    eqs_nhl = sorted(list(mapa_nhl.keys()))
    nh_l = st.sidebar.selectbox("🏠 Local NHL", eqs_nhl, index=0)
    nh_v = st.sidebar.selectbox("✈️ Visita NHL", eqs_nhl, index=1 if len(eqs_nhl) > 1 else 0)
    c_ml_l = st.sidebar.number_input("ML Local (inc. OT)", 1.01, 15.0, 1.85, 0.05)
    c_ml_v = st.sidebar.number_input("ML Visita (inc. OT)", 1.01, 15.0, 1.98, 0.05)
    c_ov_nhl = st.sidebar.number_input("Over 6.0 Goles", 1.01, 15.0, 1.88, 0.05)
    c_un_nhl = st.sidebar.number_input("Under 6.0 Goles", 1.01, 15.0, 1.92, 0.05)

    df_nh_l = extraer_ultimos5_nhl_condicion(mapa_nhl[nh_l], "HOME")
    df_nh_v = extraer_ultimos5_nhl_condicion(mapa_nhl[nh_v], "AWAY")
    st_l = stats_nhl.get(nh_l, {"home_gf_pg": 3.1, "home_ga_pg": 2.9})
    st_v = stats_nhl.get(nh_v, {"road_gf_pg": 2.9, "road_ga_pg": 3.1})

    r_l_cnt = sum(1 for _, r in df_nh_l.iterrows() if r["GF"] > r["GC"]) if not df_nh_l.empty else 2
    r_v_cnt = sum(1 for _, r in df_nh_v.iterrows() if r["GF"] > r["GC"]) if not df_nh_v.empty else 2
    lam_nh_l = float(np.clip(((st_l["home_gf_pg"] + st_v["road_ga_pg"]) / 2.0) * (1.0 + (r_l_cnt - 2.5) * 0.025 * mult_racha_factor), 1.2, 5.2))
    lam_nh_v = float(np.clip(((st_v["road_gf_pg"] + st_l["home_ga_pg"]) / 2.0) * (1.0 + (r_v_cnt - 2.5) * 0.025 * mult_racha_factor), 1.2, 5.2))
    mat_nh = np.array([[poisson.pmf(i, lam_nh_l) * poisson.pmf(j, lam_nh_v) for j in range(12)] for i in range(12)])
    p_reg_l, p_emp = float(np.sum(np.tril(mat_nh, -1))), float(np.sum(np.diag(mat_nh)))
    p_ml_l = float(np.clip(p_reg_l + p_emp * (lam_nh_l / max(lam_nh_l + lam_nh_v, 0.1)), 0.05, 0.95))
    p_ml_v = 1.0 - p_ml_l
    p_ov_nhl = float(1.0 - sum(poisson.pmf(k, lam_nh_l + lam_nh_v + p_emp) for k in range(7)))

    logo_l, fb_l = buscar_logo_equipo(nh_l, logos_nhl, "#ff6b00")
    logo_v, fb_v = buscar_logo_equipo(nh_v, logos_nhl, "#38bdf8")
    renderizar_hero_card_deporte(nh_l, nh_v, logo_l, fb_l, logo_v, fb_v, "🏒 NHL", f"{lam_nh_l:.2f} — {lam_nh_v:.2f}", f"Racha ult.5 H/A: {nh_l} {r_l_cnt}/5 | {nh_v} {r_v_cnt}/5", p_ml_l, None, p_ml_v)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**🏠 {nh_l} (Últimos 5 en CASA)**")
        if not df_nh_l.empty:
            st.dataframe(df_nh_l, use_container_width=True, hide_index=True)
    with c2:
        st.markdown(f"**✈️ {nh_v} (Últimos 5 de VISITA)**")
        if not df_nh_v.empty:
            st.dataframe(df_nh_v, use_container_width=True, hide_index=True)

    cand_nhl = [
        (f"Moneyline: {nh_l}", p_ml_l, c_ml_l, f"Racha local {r_l_cnt}/5 y cruce {lam_nh_l:.2f} goles."),
        (f"Moneyline: {nh_v}", p_ml_v, c_ml_v, f"Racha visita {r_v_cnt}/5 y cruce {lam_nh_v:.2f} goles."),
        ("Total: Over 6.0 Goles", p_ov_nhl, c_ov_nhl, f"Ritmo combinado {lam_nh_l+lam_nh_v:.2f} + OT."),
        ("Total: Under 6.0 Goles", 1.0 - p_ov_nhl, c_un_nhl, f"Cruce defensivo {lam_nh_l+lam_nh_v:.2f} goles.")
    ]
    renderizar_top3_jugadas(cand_nhl, banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    df_nh_m = construir_tabla_mercados_kelly(cand_nhl, "Mercado NHL", banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    sel_nh = renderizar_tabla_con_check_bitacora(df_nh_m, "Mercado NHL", f"ed_nhl_{nh_l}_{nh_v}")
    renderizar_validador_envio_bitacora(sel_nh, "🏒 Hockey (NHL)", f"{nh_l} vs {nh_v}", banca_usuario, f"nhl_{nh_l}_{nh_v}", aplicar_impuesto_sri)

# ==============================================================================
# 3. TENIS (ATP / WTA)
# ==============================================================================
elif deporte_activo.startswith("🎾"):
    circuito = st.sidebar.radio("Circuito:", ["ATP (Masculino)", "WTA (Femenino)"])
    cat_ten = obtener_rankings_tenis_espn(circuito)
    if not cat_ten:
        st.error("No se pudo conectar al ranking de ESPN Tenis.")
        st.stop()
    jugs = sorted(list(cat_ten.keys()), key=lambda x: cat_ten[x]["rank"])
    ja = st.sidebar.selectbox("Tenista A", jugs, index=0)
    jb = st.sidebar.selectbox("Tenista B", jugs, index=1 if len(jugs) > 1 else 0)
    rk_a, rk_b = cat_ten[ja]["rank"], cat_ten[jb]["rank"]
    sup_mult = st.sidebar.selectbox("Superficie", ["Hard (1.00x)", "Clay (0.96x)", "Grass (1.04x)"])
    s_fac = 0.96 if "Clay" in sup_mult else (1.04 if "Grass" in sup_mult else 1.00)
    p_a = float(np.clip(0.50 + (np.log10(max(rk_b, 1)) - np.log10(max(rk_a, 1))) * (0.22 * mult_racha_factor + 0.12) * s_fac, 0.12, 0.88))
    p_b = 1.0 - p_a
    c_ta = st.sidebar.number_input(f"Cuota {ja}", 1.01, 20.0, 1.75, 0.05)
    c_tb = st.sidebar.number_input(f"Cuota {jb}", 1.01, 20.0, 2.10, 0.05)
    linea_j = st.sidebar.number_input("Línea Juegos", 17.5, 42.5, 22.5, 0.5)
    c_ov_j = st.sidebar.number_input("Cuota Over Juegos", 1.01, 15.0, 1.87, 0.05)
    c_un_j = st.sidebar.number_input("Cuota Under Juegos", 1.01, 15.0, 1.90, 0.05)

    fb_a, fb_b = generar_avatar_tenista_svg(ja, "#ff6b00"), generar_avatar_tenista_svg(jb, "#38bdf8")
    renderizar_hero_card_deporte(ja, jb, cat_ten[ja]["foto"] or fb_a, fb_a, cat_ten[jb]["foto"] or fb_b, fb_b, circuito, f"{p_a*100:.1f}% — {p_b*100:.1f}%", f"Rank #{rk_a} vs #{rk_b} • {sup_mult}", p_a, None, p_b, f"#{rk_a}", f"#{rk_b}", es_foto=True)

    p_ov_j = float(1.0 - norm.cdf(linea_j, loc=22.4, scale=3.6))
    cand_ten = [
        (f"Moneyline: {ja}", p_a, c_ta, f"Ranking #{rk_a} vs #{rk_b} en {sup_mult}."),
        (f"Moneyline: {jb}", p_b, c_tb, f"Ranking #{rk_b} vs #{rk_a} en {sup_mult}."),
        (f"Juegos: Over {linea_j}", p_ov_j, c_ov_j, "Proyección de partido disputado."),
        (f"Juegos: Under {linea_j}", 1.0 - p_ov_j, c_un_j, "Control de saque sin sets largos.")
    ]
    renderizar_top3_jugadas(cand_ten, banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    df_ten = construir_tabla_mercados_kelly(cand_ten, "Mercado Tenis", banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    sel_t = renderizar_tabla_con_check_bitacora(df_ten, "Mercado Tenis", f"ed_ten_{ja}_{jb}")
    renderizar_validador_envio_bitacora(sel_t, "🎾 Tenis (ATP / WTA)", f"{ja} vs {jb}", banca_usuario, f"ten_{ja}_{jb}", aplicar_impuesto_sri)

# ==============================================================================
# 4. NBA / 5. NFL / 6. MLB
# ==============================================================================
else:
    if deporte_activo.startswith("🏀"):
        sp_k, lg_k, dep_lbl, def_pts, sigma_d = "basketball", "nba", "🏀 Basketball (NBA)", 113.0, 13.8
    elif deporte_activo.startswith("🏈"):
        sp_k, lg_k, dep_lbl, def_pts, sigma_d = "football", "nfl", "🏈 Fútbol Americano (NFL)", 22.5, 13.8
    else:
        sp_k, lg_k, dep_lbl, def_pts, sigma_d = "baseball", "mlb", "⚾ Béisbol (MLB)", 4.5, 3.8

    mapa_ids, mapa_logos = obtener_catalogo_espn(sp_k, lg_k)
    if not mapa_ids:
        st.error(f"No se pudo conectar con ESPN para {dep_lbl}.")
        st.stop()
    eqs_u = sorted(list(mapa_ids.keys()))
    u_l = st.sidebar.selectbox("🏠 Local", eqs_u, index=0)
    u_v = st.sidebar.selectbox("✈️ Visita", eqs_u, index=1 if len(eqs_u) > 1 else 0)

    df_ul = extraer_ultimos5_espn_condicion(sp_k, lg_k, mapa_ids[u_l], u_l, "HOME")
    df_uv = extraer_ultimos5_espn_condicion(sp_k, lg_k, mapa_ids[u_v], u_v, "AWAY")

    pf_l = float(df_ul["PF"].mean()) if not df_ul.empty else def_pts
    pc_l = float(df_ul["PC"].mean()) if not df_ul.empty else def_pts
    pf_v = float(df_uv["PF"].mean()) if not df_uv.empty else def_pts
    pc_v = float(df_uv["PC"].mean()) if not df_uv.empty else def_pts

    r_l_u = sum(1 for _, r in df_ul.iterrows() if r["PF"] > r["PC"]) if not df_ul.empty else 2
    r_v_u = sum(1 for _, r in df_uv.iterrows() if r["PF"] > r["PC"]) if not df_uv.empty else 2
    proy_l = ((pf_l + pc_v) / 2.0) * (1.0 + (r_l_u - 2.5) * 0.025 * mult_racha_factor)
    proy_v = ((pf_v + pc_l) / 2.0) * (1.0 + (r_v_u - 2.5) * 0.025 * mult_racha_factor)
    tot_u = proy_l + proy_v
    p_ml_l = float(1.0 - norm.cdf(0.0, loc=proy_l - proy_v, scale=sigma_d))
    p_ml_v = 1.0 - p_ml_l

    c_ml_l = st.sidebar.number_input("ML Local", 1.01, 25.0, 1.85, 0.05)
    c_ml_v = st.sidebar.number_input("ML Visita", 1.01, 25.0, 1.98, 0.05)
    linea_u = st.sidebar.number_input("Línea Total", 1.5, 280.5, round(tot_u * 2) / 2, 0.5)
    c_ov_u = st.sidebar.number_input("Over Total", 1.01, 15.0, 1.90, 0.05)
    c_un_u = st.sidebar.number_input("Under Total", 1.01, 15.0, 1.90, 0.05)

    logo_l, fb_l = buscar_logo_equipo(u_l, mapa_logos, "#ff6b00")
    logo_v, fb_v = buscar_logo_equipo(u_v, mapa_logos, "#38bdf8")
    renderizar_hero_card_deporte(u_l, u_v, logo_l, fb_l, logo_v, fb_v, dep_lbl, f"{proy_l:.1f} — {proy_v:.1f}", f"Total Esp.: {tot_u:.1f} • Rachas ult.5 H/A: {r_l_u}/5 vs {r_v_u}/5", p_ml_l, None, p_ml_v)

    col_u1, col_u2 = st.columns(2)
    with col_u1:
        st.markdown(f"**🏠 {u_l} (Últimos 5 en CASA)**")
        if not df_ul.empty:
            st.dataframe(df_ul, use_container_width=True, hide_index=True)
    with col_u2:
        st.markdown(f"**✈️ {u_v} (Últimos 5 de VISITA)**")
        if not df_uv.empty:
            st.dataframe(df_uv, use_container_width=True, hide_index=True)

    p_ov_u = float(1.0 - norm.cdf(linea_u, loc=tot_u, scale=sigma_d * 1.12))
    cand_u = [
        (f"Moneyline: {u_l}", p_ml_l, c_ml_l, f"Cruce {pf_l:.1f} PF vs {pc_v:.1f} PC y racha {r_l_u}/5 en casa."),
        (f"Moneyline: {u_v}", p_ml_v, c_ml_v, f"Cruce {pf_v:.1f} PF vs {pc_l:.1f} PC y racha {r_v_u}/5 de visita."),
        (f"Total: Over {linea_u}", p_ov_u, c_ov_u, f"Proyección combinada de {tot_u:.1f}."),
        (f"Total: Under {linea_u}", 1.0 - p_ov_u, c_un_u, f"Proyección combinada de {tot_u:.1f}.")
    ]
    renderizar_top3_jugadas(cand_u, banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    df_u_m = construir_tabla_mercados_kelly(cand_u, "Mercado", banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    sel_u = renderizar_tabla_con_check_bitacora(df_u_m, "Mercado", f"ed_{sp_k}_{u_l}_{u_v}")
    renderizar_validador_envio_bitacora(sel_u, dep_lbl, f"{u_l} vs {u_v}", banca_usuario, f"{sp_k}_{u_l}_{u_v}", aplicar_impuesto_sri)
