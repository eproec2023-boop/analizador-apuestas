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

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(
    page_title="Pro Bet Analyzer 21.0 | SoS Rival + Bayes + Bitácora SRI 15%",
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

# --- ESTILOS CSS ---
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800;900&display=swap');
html, body, [class*="css"] { font-family: 'Inter', system-ui, sans-serif; font-variant-numeric: tabular-nums; }
.stApp { background-color: #09090b; color: #f4f4f5; }
label, .stSelectbox label, .stNumberInput label, .stTextInput label, .stSlider label, .stRadio label, .stDateInput label {
    color: #f4f4f5 !important; font-weight: 700 !important;
}
div[data-baseweb="select"] > div, input[type="text"], input[type="number"], div[data-testid="stDateInput"] input {
    background-color: #ffffff !important; color: #111827 !important; font-weight: 700 !important;
}
div[data-baseweb="select"] span, div[data-baseweb="select"] div { color: #111827 !important; }
section[data-testid="stSidebar"] { background-color: #121216; border-right: 1px solid rgba(255,255,255,0.12); }
.main-banner {
    background: linear-gradient(135deg, #121216 0%, #1f1f24 55%, #ea580c 100%);
    padding: 18px 24px; border-radius: 16px; color: #ffffff; margin-bottom: 16px;
    border: 1px solid rgba(255,107,0,0.35); border-left: 8px solid #ff6b00;
}
.main-banner h1 { color: #ffffff !important; margin: 0; font-size: 1.70rem; font-weight: 900; }
.main-banner p { color: #e4e4e7 !important; margin: 4px 0 0 0; font-size: 0.86rem; }
div[data-testid="stMetric"] {
    background: #18181b; border: 1px solid rgba(255,255,255,0.12); border-top: 4px solid #ff6b00;
    padding: 12px 14px; border-radius: 12px;
}
.hero-matchup {
    background: linear-gradient(180deg, #18181b 0%, #111114 100%);
    border: 1px solid rgba(255,255,255,0.14); border-radius: 18px; padding: 18px 20px; margin-bottom: 14px;
}
.hero-grid { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.hero-team { flex: 1; display: flex; flex-direction: column; align-items: center; text-align: center; }
.hero-logo { width: 84px; height: 84px; object-fit: contain; margin-bottom: 8px; }
.hero-photo { width: 88px; height: 88px; border-radius: 50%; object-fit: cover; border: 3px solid #ffffff; margin-bottom: 8px; }
.hero-team-name { font-size: 1.20rem; font-weight: 800; color: #ffffff; }
.hero-center { flex: 1.25; text-align: center; }
.hero-score { font-size: 2.15rem; font-weight: 900; color: #ffffff; }
.hero-sub { color: #d4d4d8; font-size: 0.82rem; font-weight: 600; }
.top3-card {
    background: #141418; border: 1px solid rgba(255,107,0,0.35); border-left: 5px solid #22c55e;
    border-radius: 12px; padding: 12px 16px; margin-bottom: 8px;
}
.top3-title { color: #4ade80; font-weight: 800; font-size: 0.96rem; }
.top3-meta { color: #ff9e44; font-weight: 700; font-size: 0.82rem; margin: 3px 0; }
.top3-arg { color: #e4e4e7; font-size: 0.85rem; }
.nobet-card {
    background: #1b1414; border: 1px solid rgba(239,68,68,0.55); border-left: 6px solid #ef4444;
    border-radius: 12px; padding: 14px 16px; margin-bottom: 12px; color: #fecaca; font-weight: 700;
}
</style>
<div class="main-banner">
<h1>🏆 PRO BET ANALYZER 21.0 <span style="color:#ff8c00;">| FUERZA DEL RIVAL (SoS) + BAYES</span></h1>
<p>Nivel del Rival Ponderado • Anclaje Bayesiano • Últimos 5 Reales • Bitácora Editable • SRI 15% EV</p>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# UTILIDADES DE FECHAS, SOS RIVAL, BAYES Y LOGOS
# ==============================================================================
def parsear_fechas_seguro(serie_fechas):
    dt = pd.to_datetime(serie_fechas, format="%d/%m/%Y", errors="coerce")
    mask_na = dt.isna()
    if mask_na.any():
        try:
            dt_alt = pd.to_datetime(serie_fechas[mask_na], format="mixed", dayfirst=True, errors="coerce")
            dt.loc[mask_na] = dt_alt
        except Exception:
            dt.loc[mask_na] = pd.to_datetime(serie_fechas[mask_na], errors="coerce")
    return dt

def ordenar_y_ultimos_n(df_partidos, col_fecha="Date", n=5, descendente=True):
    if df_partidos.empty or col_fecha not in df_partidos.columns:
        return df_partidos.tail(n).copy()
    df_tmp = df_partidos.copy()
    df_tmp["_dt_orden"] = parsear_fechas_seguro(df_tmp[col_fecha])
    df_tmp = df_tmp.sort_values("_dt_orden", ascending=True, na_position="first")
    ult = df_tmp.tail(n).copy()
    ult["Fecha_Fmt"] = ult["_dt_orden"].dt.strftime("%d/%m/%Y").fillna(ult[col_fecha].astype(str))
    if descendente:
        ult = ult.sort_values("_dt_orden", ascending=False, na_position="last")
    return ult.drop(columns=["_dt_orden"]).reset_index(drop=True)

def calcular_cuota_neta_sri(cuota_bruta, aplicar_sri=True):
    c_b = max(float(cuota_bruta), 1.01)
    return round(c_b, 3) if not aplicar_sri else round(1.0 + 0.85 * (c_b - 1.0), 3)

def calcular_probabilidades_limpias_devig(cuotas_grupo):
    validas = [max(float(c), 1.01) for c in cuotas_grupo]
    inv = [1.0 / c for c in validas]
    ov = sum(inv)
    return [p / ov for p in inv], round(max((ov - 1.0) * 100.0, 0.0), 2)

def estimar_xg_implicito_mercado(p1_limpia, p2_limpia, media_tot_liga=2.70):
    p1_c = float(np.clip(p1_limpia, 0.04, 0.92))
    p2_c = float(np.clip(p2_limpia, 0.04, 0.92))
    share_l = 1.0 / (1.0 + np.exp(-np.log(p1_c / p2_c) * 0.45))
    return float(np.clip(media_tot_liga * share_l, 0.35, 3.10)), float(np.clip(media_tot_liga * (1.0 - share_l), 0.35, 3.10))

def ajustar_por_fuerza_rival_futbol(df_liga, df_muestra, condicion="HOME", media_h=1.48, media_a=1.22):
    """Ajusta goles a favor y en contra de una muestra según la fuerza defensiva/ofensiva real de los rivales."""
    if df_muestra.empty or df_liga.empty:
        return None, None
    def_rival_liga = df_liga.groupby("AwayTeam")["FTHG"].mean().to_dict() if condicion == "HOME" else df_liga.groupby("HomeTeam")["FTAG"].mean().to_dict()
    ata_rival_liga = df_liga.groupby("AwayTeam")["FTAG"].mean().to_dict() if condicion == "HOME" else df_liga.groupby("HomeTeam")["FTHG"].mean().to_dict()

    gf_adj, gc_adj = [], []
    for _, r in df_muestra.iterrows():
        riv = r["AwayTeam"] if condicion == "HOME" else r["HomeTeam"]
        gf_p = float(r["FTHG"] if condicion == "HOME" else r["FTAG"])
        gc_p = float(r["FTAG"] if condicion == "HOME" else r["FTHG"])
        ref_def = max(float(def_rival_liga.get(riv, media_h)), 0.5)
        ref_ata = max(float(ata_rival_liga.get(riv, media_a)), 0.5)
        mult_def = float(np.clip(media_h / ref_def, 0.80, 1.25))
        mult_ata = float(np.clip(media_a / ref_ata, 0.80, 1.25))
        gf_adj.append(gf_p * mult_def)
        gc_adj.append(gc_p * mult_ata)
    return float(np.mean(gf_adj)), float(np.mean(gc_adj))

def calcular_kelly_stake(prob_real, cuota_efectiva, banca_actual, fraccion_kelly, min_prob_pct, min_edge_pct):
    edge = (prob_real * cuota_efectiva) - 1.0
    if (prob_real * 100.0) < min_prob_pct or (edge * 100.0) < min_edge_pct or cuota_efectiva <= 1.01:
        return 0.0, 0.0
    b = cuota_efectiva - 1.0
    kelly_puro = max(((b * prob_real) - (1.0 - prob_real)) / b, 0.0)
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

def normalizar_nombre_club(n):
    n = n.lower().strip()
    n = re.sub(r'\b(fc|cf|sc|afc|ac|as|ssc|rc|cd|ud|sd|bv|sv|vfb|rb|1\.\s*fc|club|deportivo|real)\b', ' ', n)
    return re.sub(r'\s+', ' ', n).strip()

def buscar_logo_equipo(nombre_club, mapa_logos, color_fallback="#ff6b00"):
    fallback = generar_escudo_svg_data_uri(nombre_club, color_fallback)
    if not mapa_logos:
        return fallback, fallback
    n_low = nombre_club.lower().strip()
    if n_low in mapa_logos:
        return mapa_logos[n_low], fallback
    n_norm = normalizar_nombre_club(nombre_club)
    for k_map, url_logo in mapa_logos.items():
        k_norm = normalizar_nombre_club(k_map)
        if n_norm and k_norm and (n_norm == k_norm or n_norm in k_norm or k_norm in n_norm):
            return url_logo, fallback
    return fallback, fallback

def renderizar_hero_card(eq_l, eq_v, logo_l, fb_l, logo_v, fb_v, liga_txt, score_txt, sub_txt, es_foto=False):
    cls_img = "hero-photo" if es_foto else "hero-logo"
    st.markdown(
        f'<div class="hero-matchup"><div class="hero-grid">'
        f'<div class="hero-team"><img src="{logo_l}" onerror="this.onerror=null;this.src=\'{fb_l}\';" class="{cls_img}"/><div class="hero-team-name">{eq_l}</div></div>'
        f'<div class="hero-center"><div class="hero-sub">{liga_txt}</div><div class="hero-score">{score_txt}</div><div class="hero-sub">{sub_txt}</div></div>'
        f'<div class="hero-team"><img src="{logo_v}" onerror="this.onerror=null;this.src=\'{fb_v}\';" class="{cls_img}"/><div class="hero-team-name">{eq_v}</div></div>'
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

def construir_tabla_mercados(lista_mercados, col_nombre, banca_act, frac_kelly, min_prob, min_edge, aplicar_sri=True):
    filas = []
    for merc, p, c, _ in lista_mercados:
        c_neta = calcular_cuota_neta_sri(c, aplicar_sri)
        prob_min = (1.0 / max(c_neta, 1.01)) * 100.0
        edge_pct = (p * c_neta - 1.0) * 100.0
        stake_pct, monto_usd = calcular_kelly_stake(p, c_neta, banca_act, frac_kelly, min_prob, min_edge)
        veredicto = "✅ APOSTAR (+EV)" if stake_pct > 0 else ("⚠️ Edge OK / Prob < Umbral" if edge_pct > 3.0 else "❌ Pasar")
        filas.append({
            col_nombre: merc,
            "Prob. Real": round(p * 100.0, 1),
            "Prob. Mín. SRI": f"{prob_min:.1f}%",
            "Cuota Betano": f"{c:.2f}",
            "Cuota Neta (-15%)" if aplicar_sri else "Cuota Efectiva": f"{c_neta:.2f}",
            "Edge Neto (%)": f"{edge_pct:+.2f}%",
            "Kelly (%)": f"{stake_pct:.2f}%",
            "Apostar ($)": f"${monto_usd:.2f}",
            "Veredicto": veredicto,
            "➕ Bitácora": False
        })
    return pd.DataFrame(filas)

def renderizar_top3_condicionado(candidatos, banca_act, frac_kelly, min_prob, min_edge, aplicar_sri):
    validas = []
    for merc, p, c, arg in candidatos:
        c_neta = calcular_cuota_neta_sri(c, aplicar_sri)
        edge_pct = (p * c_neta - 1.0) * 100.0
        stake_pct, monto_usd = calcular_kelly_stake(p, c_neta, banca_act, frac_kelly, min_prob, min_edge)
        if stake_pct > 0 and monto_usd > 0:
            validas.append((edge_pct + (p * 100.0 - min_prob) * 0.35, merc, p * 100.0, c, c_neta, edge_pct, stake_pct, monto_usd, arg))
    validas.sort(key=lambda x: x[0], reverse=True)
    top3 = validas[:3]
    if not top3:
        st.markdown(
            f'<div class="nobet-card">🛑 SIN RECOMENDACIÓN, NO APOSTAR — Ningún mercado supera Prob. ≥ {min_prob:.1f}% y Edge Neto ≥ {min_edge:.1f}% tras {"15% SRI" if aplicar_sri else "cuota bruta"}.</div>',
            unsafe_allow_html=True
        )
        return
    st.markdown(f"### 🥇 Top 3 Recomendaciones ({len(top3)} válidas)")
    for i, (_, merc, p_pct, c_b, c_n, edge_p, stk_pct, stk_usd, arg) in enumerate(top3, 1):
        st.markdown(
            f'<div class="top3-card"><div class="top3-title">#{i} • {merc}</div>'
            f'<div class="top3-meta">Prob: {p_pct:.1f}% | Cuota: {c_b:.2f} (Neta SRI: {c_n:.2f}) | Edge Neto: {edge_p:+.2f}% | Kelly: {stk_pct:.2f}% (${stk_usd:.2f})</div>'
            f'<div class="top3-arg">{arg}</div></div>',
            unsafe_allow_html=True
        )

def renderizar_tabla_bitacora_check(df_merc, col_nombre, key_ed):
    cols_lock = [c for c in df_merc.columns if c != "➕ Bitácora"]
    df_ed = st.data_editor(
        df_merc.style.apply(resaltar_valor, axis=1),
        column_config={
            "Prob. Real": st.column_config.ProgressColumn("Prob. Real (%)", format="%.1f%%", min_value=0, max_value=100),
            "➕ Bitácora": st.column_config.CheckboxColumn("➕ Bitácora", default=False)
        },
        disabled=cols_lock, use_container_width=True, hide_index=True, key=key_ed
    )
    return [
        {
            "mercado": str(r[col_nombre]),
            "cuota": float(str(r["Cuota Betano"]).replace("$", "").strip()),
            "stake_sug": float(str(r["Apostar ($)"]).replace("$", "").strip()),
            "prob": r.get("Prob. Real", 0.0),
            "veredicto": str(r.get("Veredicto", ""))
        }
        for _, r in df_ed[df_ed["➕ Bitácora"] == True].iterrows()
    ]

def renderizar_validador_bitacora(sel, deporte_etiqueta, partido_nombre, banca_actual, key_suf, aplicar_sri=True):
    if not sel:
        st.caption("☑️ *Marca **`➕ Bitácora`** en cualquier fila para enviarla a tu historial.*")
        return
    n_sel = len(sel)
    if n_sel > 3:
        st.error(f"⚠️ Máximo 3 selecciones por ticket (marcaste {n_sel}).")
        return
    tipo_tk = "Simple (1 Partido)" if n_sel == 1 else f"Combinada ({n_sel} Partidos)"
    cuota_comb = round(np.prod([max(float(s["cuota"]), 1.01) for s in sel]), 2)
    cuota_neta = calcular_cuota_neta_sri(cuota_comb, aplicar_sri)
    stake_def = max([float(s["stake_sug"]) for s in sel] + [round(max(banca_actual * 0.05, 1.0), 2)])

    vc1, vc2, vc3, vc4 = st.columns([1.0, 1.0, 1.1, 1.2])
    fecha_auto = vc1.date_input("📅 Fecha Ticket", value=date.today(), key=f"vf_{key_suf}")
    stake_conf = vc2.number_input("💵 Stake ($)", 0.10, 100000.0, float(stake_def), 0.50, key=f"vs_{key_suf}")
    estado_init = vc3.selectbox("Estado Inicial", ["⏳ Pendiente", "✅ Ganada", "❌ Perdida"], key=f"ve_{key_suf}")
    vc4.metric("🎟️ Cuota Bruta / Neta SRI", f"{cuota_comb:.2f} / {cuota_neta:.2f}", f"Neto pot.: ${stake_conf * cuota_neta:.2f}")

    if st.button(f"✅ Confirmar y Añadir a Bitácora ({tipo_tk})", type="primary", key=f"vb_{key_suf}"):
        df_b = st.session_state["bitacora_apuestas"].copy()
        ids_num = pd.to_numeric(df_b["ID"], errors="coerce").dropna() if (not df_b.empty and "ID" in df_b.columns) else pd.Series(dtype=float)
        nuevo_id = int(ids_num.max()) + 1 if not ids_num.empty else 1
        ret_v = round(stake_conf * cuota_neta, 2) if "✅" in estado_init else 0.0
        net_v = round(ret_v - stake_conf, 2) if "✅" in estado_init else (round(-stake_conf, 2) if "❌" in estado_init else 0.0)
        nueva = pd.DataFrame([{
            "ID": nuevo_id, "Fecha": fecha_auto.strftime("%Y-%m-%d"), "Tipo Ticket": tipo_tk,
            "Deporte Principal": deporte_etiqueta,
            "Partido 1": partido_nombre, "Mercado 1": sel[0]["mercado"], "Cuota 1": sel[0]["cuota"],
            "Partido 2": partido_nombre if n_sel >= 2 else "-", "Mercado 2": sel[1]["mercado"] if n_sel >= 2 else "-", "Cuota 2": sel[1]["cuota"] if n_sel >= 2 else np.nan,
            "Partido 3": partido_nombre if n_sel == 3 else "-", "Mercado 3": sel[2]["mercado"] if n_sel == 3 else "-", "Cuota 3": sel[2]["cuota"] if n_sel == 3 else np.nan,
            "Cuota Total": cuota_comb, "Cuota Cierre": cuota_comb, "CLV (%)": 0.0,
            "Stake ($)": round(stake_conf, 2), "Estado": estado_init, "Monto Cash Out ($)": 0.0,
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

@st.cache_data(ttl=3600)
def obtener_logos_futbol_multiliga():
    logos = {}
    for lg in ["eng.1", "eng.2", "esp.1", "ita.1", "ger.1", "fra.1", "ned.1", "por.1", "sco.1", "uefa.champions", "uefa.europa"]:
        _, m_l = obtener_catalogo_espn("soccer", lg)
        logos.update(m_l)
    return logos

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
def extraer_ultimos_nhl_condicion(abbrev, condicion="HOME", n=5):
    filas = []
    try:
        r = requests.get(f"https://api-web.nhle.com/v1/club-schedule-season/{abbrev}/now", headers=HEADERS_HTTP, timeout=8).json()
        juegos = [g for g in r.get("games", []) if g.get("gameState") in ["OFF", "FINAL"]]
        filtrados = [g for g in juegos if (g.get("homeTeam", {}).get("abbrev") == abbrev) == (condicion == "HOME")]
        for g in filtrados:
            h_tm, a_tm = g.get("homeTeam", {}), g.get("awayTeam", {})
            es_l = (h_tm.get("abbrev") == abbrev)
            gf = int(h_tm.get("score", 0)) if es_l else int(a_tm.get("score", 0))
            gc = int(a_tm.get("score", 0)) if es_l else int(h_tm.get("score", 0))
            filas.append({"Fecha": g.get("gameDate", "")[:10], "Rival": a_tm.get("abbrev") if es_l else h_tm.get("abbrev"), "Goles a Favor": gf, "Goles en Contra": gc, "Resultado": "✅ Victoria" if gf > gc else "❌ Derrota"})
    except Exception:
        pass
    return ordenar_y_ultimos_n(pd.DataFrame(filas), "Fecha", n=n, descendente=True)

@st.cache_data(ttl=900)
def extraer_ultimos_espn_condicion(sport, league, team_id, nombre_equipo, n=5, condicion="HOME"):
    filas = []
    if not team_id:
        return pd.DataFrame()
    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/teams/{team_id}/schedule", headers=HEADERS_HTTP, timeout=8).json()
        for ev in r.get("events", []):
            comp = ev.get("competitions", [{}])[0]
            if comp.get("status", {}).get("type", {}).get("completed", False):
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
                        py = float(yo.get("score", {}).get("value", 0)) if isinstance(yo.get("score"), dict) else float(yo.get("score") or 0)
                        pr = float(riv.get("score", {}).get("value", 0)) if isinstance(riv.get("score"), dict) else float(riv.get("score") or 0)
                        filas.append({"Fecha": ev.get("date", "")[:10], "Rival": riv.get("team", {}).get("displayName", "Rival"), "Puntos/Carreras a Favor": int(py), "Puntos/Carreras en Contra": int(pr), "Resultado": "✅ Victoria" if py > pr else ("🤝 Empate" if py == pr else "❌ Derrota")})
    except Exception:
        pass
    return ordenar_y_ultimos_n(pd.DataFrame(filas), "Fecha", n=n, descendente=True)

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
                if nom:
                    cat[nom] = {"id": str(ath.get("id", "")), "rank": int(item.get("current", 100)), "foto": ath.get("headshot", {}).get("href", "") if isinstance(ath.get("headshot"), dict) else ""}
    except Exception:
        pass
    return cat

# ==============================================================================
# SIDEBAR: BANCA, SRI 15%, SOS/BAYES Y 6 DEPORTES
# ==============================================================================
st.sidebar.markdown("### 💰 Gestión de Banca (SRI 15% + Kelly)")
banca_usuario = st.sidebar.number_input("Banca Actual ($ USD)", 1.0, 1000000.0, 26.76, 1.0)
aplicar_impuesto_sri = st.sidebar.checkbox("🇪🇨 Impuesto SRI Ecuador (15% s/ ganancia)", value=True)
col_k1, col_k2 = st.sidebar.columns(2)
kelly_opcion = col_k1.selectbox("Fracción Kelly", ["25% (Prudente)", "50% (Medio)", "15% (Conservador)"], index=0)
fraccion_kelly_val = 0.25 if "25%" in kelly_opcion else (0.50 if "50%" in kelly_opcion else 0.15)
min_prob_filtro = col_k2.number_input("Min Prob (%)", 50.0, 90.0, 62.0, 1.0)
min_edge_filtro = st.sidebar.slider("Edge Neto Mínimo (%)", 5.0, 25.0, 8.0, 1.0)
usar_sos_bayes = st.sidebar.checkbox("⚖️ Nivel del Rival (SoS) + Bayes", value=True)
peso_forma_pct = st.sidebar.slider("📈 Peso Forma Condición Casa/Visita (%)", 0, 20, 0, 1)

st.sidebar.markdown("---")
deporte_activo = st.sidebar.selectbox(
    "🎯 Disciplina:",
    ["⚽ Fútbol", "🏒 Hockey (NHL)", "🎾 Tenis (ATP / WTA)", "🏀 Basketball (NBA)", "🏈 Fútbol Americano (NFL)", "⚾ Béisbol (MLB)"]
)

if "toast_bitacora" in st.session_state and st.session_state["toast_bitacora"]:
    st.success(st.session_state.pop("toast_bitacora"))

# ==============================================================================
# BITÁCORA EDITABLE Y LIQUIDABLE
# ==============================================================================
df_bit_actual = st.session_state["bitacora_apuestas"].copy()
with st.expander(f"📒 BITÁCORA EDITABLE ({len(df_bit_actual)} tickets | {st.session_state.get('modo_persistencia', '💾 Persistente')})", expanded=(len(df_bit_actual) > 0)):
    if not df_bit_actual.empty:
        st.caption("✏️ Modifica **Estado** o **Monto Cash Out ($)** directamente y pulsa **Guardar Cambios en Bitácora**.")
        df_bit_edit = st.data_editor(
            df_bit_actual,
            column_config={
                "Estado": st.column_config.SelectboxColumn("Estado", options=["⏳ Pendiente", "✅ Ganada", "❌ Perdida", "💰 Cash Out"], required=True),
                "Monto Cash Out ($)": st.column_config.NumberColumn("Monto Cash Out ($)", min_value=0.0, step=0.50)
            },
            disabled=[c for c in COLS_BITACORA if c not in ["Estado", "Monto Cash Out ($)", "Cuota Cierre"]],
            use_container_width=True, hide_index=True, key="editor_bitacora_principal"
        )
        if st.button("💾 Guardar Cambios en Bitácora", type="primary", key="btn_save_bit_edit"):
            for idx, row in df_bit_edit.iterrows():
                stk = float(row.get("Stake ($)") or 0.0)
                cuo = float(row.get("Cuota Total") or 1.0)
                cuo_neta = calcular_cuota_neta_sri(cuo, aplicar_impuesto_sri)
                est = str(row.get("Estado") or "⏳ Pendiente")
                co = float(row.get("Monto Cash Out ($)") or 0.0)
                if "✅" in est:
                    ret = round(stk * cuo_neta, 2)
                    net = round(ret - stk, 2)
                elif "💰" in est:
                    ret = round(co, 2)
                    net = round(ret - stk, 2)
                elif "❌" in est:
                    ret = 0.0
                    net = round(-stk, 2)
                else:
                    ret = 0.0
                    net = 0.0
                df_bit_edit.at[idx, "Retorno ($)"] = ret
                df_bit_edit.at[idx, "Beneficio Neto ($)"] = net
                cierre = float(row.get("Cuota Cierre") or cuo)
                df_bit_edit.at[idx, "CLV (%)"] = round(((cuo / max(cierre, 1.01)) - 1.0) * 100.0, 2)

            st.session_state["bitacora_apuestas"] = df_bit_edit
            guardar_bitacora_persistente(df_bit_edit)
            st.session_state["toast_bitacora"] = "✅ Bitácora actualizada y guardada."
            st.rerun()

        cerradas = df_bit_edit[df_bit_edit["Estado"].isin(["✅ Ganada", "❌ Perdida", "💰 Cash Out"])]
        neto_tot = float(cerradas["Beneficio Neto ($)"].sum()) if not cerradas.empty else 0.0
        vol_tot = float(cerradas["Stake ($)"].sum()) if not cerradas.empty else 0.0
        roi_pct = (neto_tot / vol_tot * 100.0) if vol_tot > 0 else 0.0
        m1, m2, m3 = st.columns(3)
        m1.metric("💵 Beneficio Neto Cerrado", f"${neto_tot:+.2f}")
        m2.metric("📈 ROI / Yield", f"{roi_pct:+.2f}%")
        m3.metric("🏦 Banca Estimada", f"${banca_usuario + neto_tot:.2f}")
        st.download_button("📥 Descargar CSV", data=df_bit_edit.to_csv(index=False).encode("utf-8"), file_name="bitacora_pro_bet_analyzer.csv", mime="text/csv")

# ==============================================================================
# 1. FÚTBOL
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
    cb_si, cb_no = st.sidebar.columns(2)
    cuota_btts_si = cb_si.number_input("BTTS SÍ", 1.01, 20.0, 1.80, 0.05)
    cuota_btts_no = cb_no.number_input("BTTS NO", 1.01, 20.0, 1.95, 0.05)

    with st.sidebar.expander("📏 Córners (FT/1T/Equipo), Tiros, Arco y Tarjetas"):
        linea_cor = st.number_input("Línea Córners FT", 4.5, 20.5, 8.5, 1.0)
        cuota_cor = st.number_input("Cuota Over Córners FT", 1.01, 15.0, 1.85, 0.05)
        linea_cor_1t = st.number_input("Línea Córners 1T", 2.5, 8.5, 4.5, 1.0)
        cuota_cor_1t = st.number_input("Cuota Over Córners 1T", 1.01, 15.0, 1.90, 0.05)
        linea_cor_l = st.number_input(f"Córners {eq_l[:10]}", 2.5, 12.5, 5.5, 1.0)
        cuota_cor_l = st.number_input("Cuota Córners Local", 1.01, 15.0, 1.85, 0.05)
        linea_cor_v = st.number_input(f"Córners {eq_v[:10]}", 1.5, 10.5, 4.5, 1.0)
        cuota_cor_v = st.number_input("Cuota Córners Visita", 1.01, 15.0, 1.90, 0.05)
        linea_tiros = st.number_input("Línea Tiros Totales", 10.5, 40.5, 24.5, 1.0)
        cuota_tiros = st.number_input("Cuota Over Tiros", 1.01, 15.0, 1.85, 0.05)
        linea_arco = st.number_input("Línea Tiros al Arco", 3.5, 20.5, 8.5, 1.0)
        cuota_arco = st.number_input("Cuota Over Arco", 1.01, 15.0, 1.85, 0.05)
        linea_tarj = st.number_input("Línea Tarjetas", 1.5, 9.5, 4.5, 1.0)
        cuota_tarj = st.number_input("Cuota Over Tarjetas", 1.01, 15.0, 1.85, 0.05)

    p_l = ordenar_y_ultimos_n(df_csv[df_csv["HomeTeam"] == eq_l], "Date", n=5, descendente=True)
    p_v = ordenar_y_ultimos_n(df_csv[df_csv["AwayTeam"] == eq_v], "Date", n=5, descendente=True)
    h2h_df = ordenar_y_ultimos_n(df_csv[(df_csv["HomeTeam"] == eq_l) & (df_csv["AwayTeam"] == eq_v)], "Date", n=5, descendente=True)

    def prom_col(df_s, col):
        if df_s.empty or col not in df_s.columns or df_s[col].dropna().empty:
            return None
        return float(df_s[col].dropna().mean())

    gf_l_r, gc_l_r = prom_col(p_l, "FTHG"), prom_col(p_l, "FTAG")
    gf_v_r, gc_v_r = prom_col(p_v, "FTAG"), prom_col(p_v, "FTHG")
    sh_l_r, sh_v_r = prom_col(p_l, "HS"), prom_col(p_v, "AS")
    sot_l_r, sot_v_r = prom_col(p_l, "HST"), prom_col(p_v, "AST")
    cor_l_r, cor_v_r = prom_col(p_l, "HC"), prom_col(p_v, "AC")
    cor_l_c, cor_v_c = prom_col(p_l, "AC"), prom_col(p_v, "HC")
    tar_l_r, tar_v_r = prom_col(p_l, "HY"), prom_col(p_v, "AY")

    media_h, media_a = max(float(df_csv["FTHG"].mean()), 0.8), max(float(df_csv["FTAG"].mean()), 0.8)
    p_limp, _ = calcular_probabilidades_limpias_devig([cuota_1, cuota_x, cuota_2])
    xg_mkt_l, xg_mkt_v = estimar_xg_implicito_mercado(p_limp[0], p_limp[2], media_h + media_a)

    if usar_sos_bayes:
        gf_l_sos, gc_l_sos = ajustar_por_fuerza_rival_futbol(df_csv, p_l, "HOME", media_h, media_a)
        gf_v_sos, gc_v_sos = ajustar_por_fuerza_rival_futbol(df_csv, p_v, "AWAY", media_a, media_h)
        gf_l_ef = gf_l_sos if gf_l_sos is not None else (gf_l_r or media_h)
        gc_l_ef = gc_l_sos if gc_l_sos is not None else (gc_l_r or media_a)
        gf_v_ef = gf_v_sos if gf_v_sos is not None else (gf_v_r or media_a)
        gc_v_ef = gc_v_sos if gc_v_sos is not None else (gc_v_r or media_h)
    else:
        gf_l_ef, gc_l_ef = gf_l_r or media_h, gc_l_r or media_a
        gf_v_ef, gc_v_ef = gf_v_r or media_a, gc_v_r or media_h

    mult_l = 1.0 + (peso_forma_pct / 100.0) * ((gf_l_ef - gc_l_ef) * 0.12)
    mult_v = 1.0 + (peso_forma_pct / 100.0) * ((gf_v_ef - gc_v_ef) * 0.12)

    peso_b = 0.65 if usar_sos_bayes else 1.0
    lam_loc = float(np.clip((peso_b * (0.55 * gf_l_ef + 0.45 * gc_v_ef) + (1.0 - peso_b) * xg_mkt_l) * mult_l, 0.35, 3.30))
    lam_vis = float(np.clip((peso_b * (0.55 * gf_v_ef + 0.45 * gc_l_ef) + (1.0 - peso_b) * xg_mkt_v) * mult_v, 0.30, 3.20))

    mat = aplicar_dixon_coles(np.array([[poisson.pmf(i, lam_loc) * poisson.pmf(j, lam_vis) for j in range(9)] for i in range(9)]), lam_loc, lam_vis)
    prob_1, prob_x, prob_2 = float(np.sum(np.tril(mat, -1))), float(np.sum(np.diag(mat))), float(np.sum(np.triu(mat, 1)))
    prob_u25 = float(mat[0,0]+mat[1,0]+mat[0,1]+mat[2,0]+mat[0,2]+mat[1,1])
    prob_o25 = 1.0 - prob_u25
    prob_btts_no = float(np.sum(mat[0, :]) + np.sum(mat[:, 0]) - mat[0, 0])
    prob_btts_si = 1.0 - prob_btts_no

    logos_fut = obtener_logos_futbol_multiliga()
    logo_l, fb_l = buscar_logo_equipo(eq_l, logos_fut, "#ff6b00")
    logo_v, fb_v = buscar_logo_equipo(eq_v, logos_fut, "#38bdf8")

    fmt = lambda v: f"{v:.2f}" if v is not None else "N/D"
    r1, r2, r3, r4, r5 = st.columns(5)
    r1.metric("⚽ Goles A/R (L | V)", f"{fmt(gf_l_r)}/{fmt(gc_l_r)} | {fmt(gf_v_r)}/{fmt(gc_v_r)}")
    r2.metric("⛳ Córners F/R (L | V)", f"{fmt(cor_l_r)}/{fmt(cor_l_c)} | {fmt(cor_v_r)}/{fmt(cor_v_c)}")
    r3.metric("🎯 Tiros Tot. (L | V)", f"{fmt(sh_l_r)} | {fmt(sh_v_r)}")
    r4.metric("🥅 Tiros Arco (L | V)", f"{fmt(sot_l_r)} | {fmt(sot_v_r)}")
    r5.metric("🟨 Amarillas (L | V)", f"{fmt(tar_l_r)} | {fmt(tar_v_r)}")

    renderizar_hero_card(eq_l, eq_v, logo_l, fb_l, logo_v, fb_v, liga_sel, f"{lam_loc:.2f} — {lam_vis:.2f}", f"SoS/Bayes: {'ON' if usar_sos_bayes else 'OFF'} | H2H: {len(h2h_df)} PJ | Forma: {peso_forma_pct}%")

    cor_tot_r = (cor_l_r or 0.0) + (cor_v_r or 0.0)
    cor_1t_r = cor_tot_r * 0.48
    tiros_tot_r = (sh_l_r or 0.0) + (sh_v_r or 0.0)
    arco_tot_r = (sot_l_r or 0.0) + (sot_v_r or 0.0)
    tarj_tot_r = (tar_l_r or 0.0) + (tar_v_r or 0.0)

    p_ov_cor = float(1.0 - norm.cdf(linea_cor, loc=cor_tot_r, scale=3.65)) if cor_tot_r > 0 else 0.0
    p_ov_cor_1t = float(1.0 - norm.cdf(linea_cor_1t, loc=cor_1t_r, scale=2.45)) if cor_1t_r > 0 else 0.0
    p_ov_cor_l = float(1.0 - norm.cdf(linea_cor_l, loc=cor_l_r or 0.0, scale=2.35)) if (cor_l_r or 0.0) > 0 else 0.0
    p_ov_cor_v = float(1.0 - norm.cdf(linea_cor_v, loc=cor_v_r or 0.0, scale=2.15)) if (cor_v_r or 0.0) > 0 else 0.0
    p_ov_tiros = float(1.0 - norm.cdf(linea_tiros, loc=tiros_tot_r, scale=5.2)) if tiros_tot_r > 0 else 0.0
    p_ov_arco = float(1.0 - norm.cdf(linea_arco, loc=arco_tot_r, scale=3.1)) if arco_tot_r > 0 else 0.0
    p_ov_tarj = float(1.0 - sum(poisson.pmf(k, max(tarj_tot_r, 0.5)) for k in range(int(linea_tarj) + 1))) if tarj_tot_r > 0 else 0.0

    candidatos = [
        (f"1X2: Gana {eq_l}", prob_1, cuota_1, f"SoS/Bayes {lam_loc:.2f} vs {lam_vis:.2f}."),
        (f"1X2: Gana {eq_v}", prob_2, cuota_2, f"SoS/Bayes {lam_vis:.2f} vs {lam_loc:.2f}."),
        ("Goles: Over 2.5", prob_o25, cuota_o25, f"Proyección {lam_loc+lam_vis:.2f} goles."),
        ("Goles: Under 2.5", prob_u25, cuota_u25, f"Control defensivo ({lam_loc+lam_vis:.2f})."),
        ("BTTS: SÍ", prob_btts_si, cuota_btts_si, "Cruce anotador/recibido."),
        ("BTTS: NO", prob_btts_no, cuota_btts_no, "Portería a cero probable."),
        (f"Córners 1T: Over {linea_cor_1t}", p_ov_cor_1t, cuota_cor_1t, f"Referencia real 1T: {cor_1t_r:.1f}."),
        (f"Córners FT: Over {linea_cor}", p_ov_cor, cuota_cor, f"Córners reales: {cor_tot_r:.1f}."),
        (f"Córners {eq_l}: Over {linea_cor_l}", p_ov_cor_l, cuota_cor_l, f"Córners reales local: {fmt(cor_l_r)}."),
        (f"Córners {eq_v}: Over {linea_cor_v}", p_ov_cor_v, cuota_cor_v, f"Córners reales visita: {fmt(cor_v_r)}."),
        (f"Tiros Totales: Over {linea_tiros}", p_ov_tiros, cuota_tiros, f"Tiros reales: {tiros_tot_r:.1f}."),
        (f"Tiros al Arco: Over {linea_arco}", p_ov_arco, cuota_arco, f"Arco real: {arco_tot_r:.1f}."),
        (f"Tarjetas: Over {linea_tarj}", p_ov_tarj, cuota_tarj, f"Amarillas reales: {tarj_tot_r:.1f}.")
    ]
    renderizar_top3_condicionado(candidatos, banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)

    col_t1, col_t2 = st.columns(2)
    ren_cols = {"Fecha_Fmt": "Fecha", "HomeTeam": "Local", "AwayTeam": "Visita", "FTHG": "Goles Local", "FTAG": "Goles Visita", "HS": "Tiros Local", "AS": "Tiros Visita", "HST": "Arco Local", "AST": "Arco Visita", "HC": "Córners Local", "AC": "Córners Visita", "HY": "Amarillas Local", "AY": "Amarillas Visita"}
    with col_t1:
        st.markdown(f"**🏠 Últimos 5 de {eq_l} como Local (Orden Cronológico)**")
        if not p_l.empty:
            cols_l = [c for c in ["Fecha_Fmt", "AwayTeam", "FTHG", "FTAG", "HC", "AC", "HS", "HST", "HY"] if c in p_l.columns]
            st.dataframe(p_l[cols_l].rename(columns=ren_cols), use_container_width=True, hide_index=True)
    with col_t2:
        st.markdown(f"**✈️ Últimos 5 de {eq_v} como Visita (Orden Cronológico)**")
        if not p_v.empty:
            cols_v = [c for c in ["Fecha_Fmt", "HomeTeam", "FTAG", "FTHG", "AC", "HC", "AS", "AST", "AY"] if c in p_v.columns]
            st.dataframe(p_v[cols_v].rename(columns=ren_cols), use_container_width=True, hide_index=True)
    if not h2h_df.empty:
        st.markdown(f"**⚔️ H2H Directo ({eq_l} Local vs. {eq_v} Visita)**")
        cols_h = [c for c in ["Fecha_Fmt", "FTHG", "FTAG", "HC", "AC", "HY", "AY"] if c in h2h_df.columns]
        st.dataframe(h2h_df[cols_h].rename(columns=ren_cols), use_container_width=True, hide_index=True)

    df_merc = construir_tabla_mercados(candidatos, "Mercado", banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    sel = renderizar_tabla_bitacora_check(df_merc, "Mercado", f"ed_fut_{eq_l}_{eq_v}")
    renderizar_validador_bitacora(sel, "⚽ Fútbol", f"{eq_l} vs {eq_v}", banca_usuario, f"fut_{eq_l}_{eq_v}", aplicar_impuesto_sri)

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

    df_nh_l = extraer_ultimos_nhl_condicion(mapa_nhl[nh_l], "HOME", 5)
    df_nh_v = extraer_ultimos_nhl_condicion(mapa_nhl[nh_v], "AWAY", 5)
    st_l = stats_nhl.get(nh_l, {"home_gf_pg": 3.1, "home_ga_pg": 2.9})
    st_v = stats_nhl.get(nh_v, {"road_gf_pg": 2.9, "road_ga_pg": 3.1})

    p_limp_nh, _ = calcular_probabilidades_limpias_devig([c_ml_l, c_ml_v])
    xg_mkt_l, xg_mkt_v = estimar_xg_implicito_mercado(p_limp_nh[0], p_limp_nh[1], 6.05)
    peso_b = 0.65 if usar_sos_bayes else 1.0
    lam_nh_l = float(np.clip((peso_b * ((st_l["home_gf_pg"] + st_v["road_ga_pg"]) / 2.0) + (1.0 - peso_b) * xg_mkt_l) * (1.0 + (peso_forma_pct / 100.0) * 0.2), 1.2, 5.2))
    lam_nh_v = float(np.clip((peso_b * ((st_v["road_gf_pg"] + st_l["home_ga_pg"]) / 2.0) + (1.0 - peso_b) * xg_mkt_v) * (1.0 + (peso_forma_pct / 100.0) * 0.2), 1.2, 5.2))
    mat_nh = np.array([[poisson.pmf(i, lam_nh_l) * poisson.pmf(j, lam_nh_v) for j in range(12)] for i in range(12)])
    p_reg_l, p_emp = float(np.sum(np.tril(mat_nh, -1))), float(np.sum(np.diag(mat_nh)))
    p_ml_l = float(np.clip(p_reg_l + p_emp * (lam_nh_l / max(lam_nh_l + lam_nh_v, 0.1)), 0.05, 0.95))
    p_ml_v = 1.0 - p_ml_l
    p_ov_nhl = float(1.0 - sum(poisson.pmf(k, lam_nh_l + lam_nh_v + p_emp) for k in range(7)))

    logo_l, fb_l = buscar_logo_equipo(nh_l, logos_nhl, "#ff6b00")
    logo_v, fb_v = buscar_logo_equipo(nh_v, logos_nhl, "#38bdf8")

    n1, n2 = st.columns(2)
    n1.metric("🏒 Goles Casa/Rec (Local)", f"{st_l['home_gf_pg']:.2f} / {st_l['home_ga_pg']:.2f}")
    n2.metric("🏒 Goles Gira/Rec (Visita)", f"{st_v['road_gf_pg']:.2f} / {st_v['road_ga_pg']:.2f}")
    renderizar_hero_card(nh_l, nh_v, logo_l, fb_l, logo_v, fb_v, "🏒 NHL", f"{lam_nh_l:.2f} — {lam_nh_v:.2f}", f"Bayes: {'ON' if usar_sos_bayes else 'OFF'} | Forma: {peso_forma_pct}%")

    col_n1, col_n2 = st.columns(2)
    with col_n1:
        st.markdown(f"**🏠 Últimos 5 de {nh_l} como Local**")
        if not df_nh_l.empty:
            st.dataframe(df_nh_l[["Fecha_Fmt", "Rival", "Goles a Favor", "Goles en Contra", "Resultado"]].rename(columns={"Fecha_Fmt": "Fecha"}), use_container_width=True, hide_index=True)
    with col_n2:
        st.markdown(f"**✈️ Últimos 5 de {nh_v} como Visita**")
        if not df_nh_v.empty:
            st.dataframe(df_nh_v[["Fecha_Fmt", "Rival", "Goles a Favor", "Goles en Contra", "Resultado"]].rename(columns={"Fecha_Fmt": "Fecha"}), use_container_width=True, hide_index=True)

    cand_nhl = [
        (f"Moneyline: {nh_l}", p_ml_l, c_ml_l, f"Cruce Bayes {lam_nh_l:.2f}."),
        (f"Moneyline: {nh_v}", p_ml_v, c_ml_v, f"Cruce Bayes {lam_nh_v:.2f}."),
        ("Total: Over 6.0 Goles", p_ov_nhl, c_ov_nhl, f"Ritmo {lam_nh_l+lam_nh_v:.2f} + OT."),
        ("Total: Under 6.0 Goles", 1.0 - p_ov_nhl, c_un_nhl, f"Cruce defensivo {lam_nh_l+lam_nh_v:.2f}.")
    ]
    renderizar_top3_condicionado(cand_nhl, banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    df_nh_m = construir_tabla_mercados(cand_nhl, "Mercado NHL", banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    sel_nh = renderizar_tabla_bitacora_check(df_nh_m, "Mercado NHL", f"ed_nhl_{nh_l}_{nh_v}")
    renderizar_validador_bitacora(sel_nh, "🏒 Hockey (NHL)", f"{nh_l} vs {nh_v}", banca_usuario, f"nhl_{nh_l}_{nh_v}", aplicar_impuesto_sri)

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
    p_a = float(np.clip(0.50 + (np.log10(max(rk_b, 1)) - np.log10(max(rk_a, 1))) * (0.16 if usar_sos_bayes else 0.12), 0.12, 0.88))
    p_b = 1.0 - p_a
    c_ta = st.sidebar.number_input(f"Cuota {ja}", 1.01, 20.0, 1.75, 0.05)
    c_tb = st.sidebar.number_input(f"Cuota {jb}", 1.01, 20.0, 2.10, 0.05)
    linea_j = st.sidebar.number_input("Línea Juegos", 17.5, 42.5, 22.5, 0.5)
    c_ov_j = st.sidebar.number_input("Cuota Over Juegos", 1.01, 15.0, 1.87, 0.05)
    c_un_j = st.sidebar.number_input("Cuota Under Juegos", 1.01, 15.0, 1.90, 0.05)

    fb_a, fb_b = generar_avatar_tenista_svg(ja, "#ff6b00"), generar_avatar_tenista_svg(jb, "#38bdf8")
    renderizar_hero_card(ja, jb, cat_ten[ja]["foto"] or fb_a, fb_a, cat_ten[jb]["foto"] or fb_b, fb_b, circuito, f"{p_a*100:.1f}% — {p_b*100:.1f}%", f"Ranking oficial: #{rk_a} vs #{rk_b}", es_foto=True)

    p_ov_j = float(1.0 - norm.cdf(linea_j, loc=22.4, scale=3.6))
    cand_ten = [
        (f"Moneyline: {ja}", p_a, c_ta, f"Ranking #{rk_a} vs #{rk_b}."),
        (f"Moneyline: {jb}", p_b, c_tb, f"Ranking #{rk_b} vs #{rk_a}."),
        (f"Juegos: Over {linea_j}", p_ov_j, c_ov_j, "Referencia de juegos."),
        (f"Juegos: Under {linea_j}", 1.0 - p_ov_j, c_un_j, "Referencia de juegos.")
    ]
    renderizar_top3_condicionado(cand_ten, banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    df_ten = construir_tabla_mercados(cand_ten, "Mercado Tenis", banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    sel_t = renderizar_tabla_bitacora_check(df_ten, "Mercado Tenis", f"ed_ten_{ja}_{jb}")
    renderizar_validador_bitacora(sel_t, "🎾 Tenis (ATP / WTA)", f"{ja} vs {jb}", banca_usuario, f"ten_{ja}_{jb}", aplicar_impuesto_sri)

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

    df_ul = extraer_ultimos_espn_condicion(sp_k, lg_k, mapa_ids[u_l], u_l, 5, "HOME")
    df_uv = extraer_ultimos_espn_condicion(sp_k, lg_k, mapa_ids[u_v], u_v, 5, "AWAY")

    pf_l_r = float(df_ul["Puntos/Carreras a Favor"].mean()) if not df_ul.empty else def_pts
    pc_l_r = float(df_ul["Puntos/Carreras en Contra"].mean()) if not df_ul.empty else def_pts
    pf_v_r = float(df_uv["Puntos/Carreras a Favor"].mean()) if not df_uv.empty else def_pts
    pc_v_r = float(df_uv["Puntos/Carreras en Contra"].mean()) if not df_uv.empty else def_pts

    peso_b = 0.70 if usar_sos_bayes else 1.0
    pf_l = peso_b * pf_l_r + (1.0 - peso_b) * def_pts
    pc_l = peso_b * pc_l_r + (1.0 - peso_b) * def_pts
    pf_v = peso_b * pf_v_r + (1.0 - peso_b) * def_pts
    pc_v = peso_b * pc_v_r + (1.0 - peso_b) * def_pts

    proy_l = ((pf_l + pc_v) / 2.0) * (1.0 + (peso_forma_pct / 100.0) * 0.1)
    proy_v = ((pf_v + pc_l) / 2.0) * (1.0 + (peso_forma_pct / 100.0) * 0.1)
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

    um1, um2 = st.columns(2)
    um1.metric("📊 Promedio A/R Local", f"{pf_l_r:.1f} / {pc_l_r:.1f}")
    um2.metric("📊 Promedio A/R Visita", f"{pf_v_r:.1f} / {pc_v_r:.1f}")
    renderizar_hero_card(u_l, u_v, logo_l, fb_l, logo_v, fb_v, dep_lbl, f"{proy_l:.1f} — {proy_v:.1f}", f"Bayes: {'ON' if usar_sos_bayes else 'OFF'} | Total: {tot_u:.1f}")

    col_u1, col_u2 = st.columns(2)
    with col_u1:
        st.markdown(f"**🏠 Últimos 5 de {u_l} como Local**")
        if not df_ul.empty:
            st.dataframe(df_ul[["Fecha_Fmt", "Rival", "Puntos/Carreras a Favor", "Puntos/Carreras en Contra", "Resultado"]].rename(columns={"Fecha_Fmt": "Fecha"}), use_container_width=True, hide_index=True)
    with col_u2:
        st.markdown(f"**✈️ Últimos 5 de {u_v} como Visita**")
        if not df_uv.empty:
            st.dataframe(df_uv[["Fecha_Fmt", "Rival", "Puntos/Carreras a Favor", "Puntos/Carreras en Contra", "Resultado"]].rename(columns={"Fecha_Fmt": "Fecha"}), use_container_width=True, hide_index=True)

    p_ov_u = float(1.0 - norm.cdf(linea_u, loc=tot_u, scale=sigma_d * 1.12))
    cand_u = [
        (f"Moneyline: {u_l}", p_ml_l, c_ml_l, f"Promedio Bayes {pf_l:.1f} vs {pc_v:.1f}."),
        (f"Moneyline: {u_v}", p_ml_v, c_ml_v, f"Promedio Bayes {pf_v:.1f} vs {pc_l:.1f}."),
        (f"Total: Over {linea_u}", p_ov_u, c_ov_u, f"Total {tot_u:.1f}."),
        (f"Total: Under {linea_u}", 1.0 - p_ov_u, c_un_u, f"Total {tot_u:.1f}.")
    ]
    renderizar_top3_condicionado(cand_u, banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    df_u_m = construir_tabla_mercados(cand_u, "Mercado", banca_usuario, fraccion_kelly_val, min_prob_filtro, min_edge_filtro, aplicar_impuesto_sri)
    sel_u = renderizar_tabla_bitacora_check(df_u_m, "Mercado", f"ed_{sp_k}_{u_l}_{u_v}")
    renderizar_validador_bitacora(sel_u, dep_lbl, f"{u_l} vs {u_v}", banca_usuario, f"{sp_k}_{u_l}_{u_v}", aplicar_impuesto_sri)
