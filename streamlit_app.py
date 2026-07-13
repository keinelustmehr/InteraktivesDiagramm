import streamlit as st

import io

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
import streamlit as st
import base64

st.set_page_config(
    page_title="Interaktive Diagramme",
    page_icon="📊",
    layout="wide",
)

page_style = """
<style>
body, .stApp, section.main, div[data-testid="stToolbar"] {
    background-color: #fff9db !important;
    color: #2c2c2c !important;
}
[data-testid="stSidebar"] {
    display: none !important;
}
.css-18e3th9, .css-1d391kg, .css-ffhzg2 {
    background-color: #fff9db !important;
    color: #2c2c2c !important;
}
button, .stButton>button {
    border-radius: 14px !important;
    background-color: #f6d77e !important;
    color: #2c2c2c !important;
    font-weight: 600;
}
.st-badge, .stAlert {
    background-color: #fff7cc !important;
    color: #2c2c2c !important;
}
.Widget>label, .css-1offfwp, .css-1lcbmhc {
    color: #2c2c2c !important;
}
hr {
    border-color: #e1d69d !important;
}
</style>
"""

st.markdown(page_style, unsafe_allow_html=True)

st.title("📊 Viktorias interaktives Diagramm")
st.markdown(
    "Diese App erstellt aus deinen Daten ein Ternärdiagramm für Olivin/Opx/Cpx, einen "
    "Scatterplot für SiO2 vs. MgO und einen interaktiven Spidergramm-Plot. "
    "Lade eigene CSV/Excel-Daten hoch oder nutze die integrierten Beispieldaten."
)


def read_data(uploaded_file):
    if uploaded_file is None:
        return None

    try:
        if uploaded_file.name.lower().endswith((".xls", ".xlsx")):
            return pd.read_excel(uploaded_file)
        return pd.read_csv(uploaded_file)
    except Exception as exc:
        st.error(f"Fehler beim Lesen der Datei: {exc}")
        return None


def normalize_ternary(df, ol_col, opx_col, cpx_col):
    temp = df[[ol_col, opx_col, cpx_col]].copy()
    temp = temp.apply(pd.to_numeric, errors="coerce")
    temp = temp.dropna()
    if temp.empty:
        return temp

    row_sums = temp.sum(axis=1)
    needs_scaling = ~row_sums.between(0.99, 1.01) & ~row_sums.between(99, 101)
    if needs_scaling.any():
        temp.loc[needs_scaling] = temp.loc[needs_scaling].div(row_sums[needs_scaling], axis=0) * 100
    elif row_sums.between(0.99, 1.01).all():
        temp = temp * 100

    temp.columns = ["Ol", "Opx", "Cpx"]
    return temp


def classify_rock(ol_percent, opx_percent, cpx_percent):
    if ol_percent + opx_percent + cpx_percent == 0:
        return "Unbekannt (keine Daten)"

    total = ol_percent + opx_percent + cpx_percent
    if total == 0:
        return "Unbekannt"

    ol_norm = ol_percent / total * 100
    opx_norm = opx_percent / total * 100
    cpx_norm = cpx_percent / total * 100

    if ol_norm > 90:
        return "Olivinit (fast reiner Olivin)"
    if opx_norm > 90:
        return "Orthopyroxenit (fast reiner Orthopyroxen)"
    if cpx_norm > 90:
        return "Klinopyroxenit (fast reiner Klinopyroxen)"
    if ol_norm > opx_norm and ol_norm > cpx_norm:
        if opx_norm > 5 or cpx_norm > 5:
            return "Peridotit (olivindominiertes Gestein)"
        return "Dunite (Olivin-reicher Peridotit)"
    if opx_norm > ol_norm and opx_norm > cpx_norm:
        if ol_norm > 5 or cpx_norm > 5:
            return "Harzburgit (Orthopyroxen-reicher Peridotit)"
        return "Orthopyroxenit"
    if cpx_norm > ol_norm and cpx_norm > opx_norm:
        if ol_norm > 5 or opx_norm > 5:
            return "Wehrlit (Klinopyroxen-reicher Peridotit)"
        return "Klinopyroxenit"
    if ol_norm >= 10 and opx_norm >= 10 and cpx_norm >= 10:
        return "Lherzolith (ausgewogener Peridotit)"
    return "Gemischter Pyroxenit oder undefiniert"


def find_ternary_columns(columns):
    ol_patterns = ["ol", "olivin", "olivine"]
    opx_patterns = ["opx", "orthopyroxen", "orthopyroxene"]
    cpx_patterns = ["cpx", "clinopyroxen", "clinopyroxene"]

    ol_col = opx_col = cpx_col = None
    for col in columns:
        key = col.lower().replace("_wt%", "").replace("(wt%)", "").replace("_norm", "").strip()
        if ol_col is None and any(pat in key for pat in ol_patterns):
            ol_col = col
        if opx_col is None and any(pat in key for pat in opx_patterns):
            opx_col = col
        if cpx_col is None and any(pat in key for pat in cpx_patterns):
            cpx_col = col
        if ol_col and opx_col and cpx_col:
            break
    return ol_col, opx_col, cpx_col


def find_sio2_mgo_columns(columns):
    sio2_patterns = ["sio2", "silica", "siliziumdioxid"]
    mgo_patterns = ["mgo", "magnesia", "magnesiumoxid"]

    sio2_col = mgo_col = None
    for col in columns:
        key = col.lower().replace("_wt%", "").replace("(wt%)", "").replace("_norm", "").strip()
        if sio2_col is None and any(pat in key for pat in sio2_patterns):
            sio2_col = col
        if mgo_col is None and any(pat in key for pat in mgo_patterns):
            mgo_col = col
        if sio2_col and mgo_col:
            break
    return sio2_col, mgo_col


def find_spidergram_columns(columns):
    oxide_patterns = ["sio2", "tio2", "al2o3", "feo", "mgo", "cao", "na2o", "k2o", "p2o5", "mno", "cr2o3"]
    found = [col for col in columns if any(pat in col.lower() for pat in oxide_patterns)]
    return found


def find_rare_earth_columns(columns):
    # Common REE element short names and ordering
    ree_order = [
        "La", "Ce", "Pr", "Nd", "Pm", "Sm", "Eu", "Gd", "Tb", "Dy",
        "Ho", "Er", "Tm", "Yb", "Lu", "Y"
    ]
    found = []
    lower_cols = {c: c.lower() for c in columns}
    for el in ree_order:
        for col, lcol in lower_cols.items():
            # match element name exactly or with common suffixes (e.g., La_ppm, La(ppm), La_wt%)
            if lcol == el.lower() or lcol.startswith(el.lower() + "_") or el.lower() in lcol:
                if col not in found:
                    found.append(col)
                break
    return found


def add_spider_annotation(fig):
    fig.add_annotation(
        text="🕷️",
        xref="paper",
        yref="paper",
        x=0.95,
        y=0.08,
        showarrow=False,
        font=dict(size=24, color="rgba(44, 44, 44, 0.18)"),
    )


def build_spidergram_plot(df, oxide_cols, source_name=None):
    title_source = f" ({source_name})" if source_name else ""
    # Prefer REE-style Spidergramm (x = seltene Erde, y = ppm) when REE columns found
    ree_cols = find_rare_earth_columns(df.columns) if df is not None else []
    if df is None or df.empty:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=[""], y=[0], mode="markers", marker=dict(opacity=0)))
        fig.update_layout(
            title=f"SEE-Spidergramm (keine Daten){title_source}",
            xaxis_title="Element",
            yaxis_title="Konzentration (ppm)",
            margin=dict(l=40, r=40, t=60, b=40),
        )
        add_spider_annotation(fig)
        return fig

    df_plot = df.copy()
    # If REE columns present, build REE plot (elements on x, ppm on y)
    if ree_cols:
        # If some detected REE columns are ratios (e.g. 'Nd/Sm'), prefer the base element (left side) if available
        sanitized = []
        lower_map = {c.lower(): c for c in df.columns}
        for col in ree_cols:
            if "/" in col or "\\" in col or "-" in col:
                base = col.split("/")[0].split("\\")[0].split("-")[0].strip()
                # find exact-case column matching base
                match = None
                for c in df.columns:
                    if c.lower() == base.lower():
                        match = c
                        break
                if match:
                    sanitized.append(match)
                else:
                    sanitized.append(col)
            else:
                sanitized.append(col)
        # keep order and uniqueness
        seen = set()
        ree_cols = [x for x in sanitized if not (x in seen or seen.add(x))]
        df_plot = df_plot[ree_cols].apply(pd.to_numeric, errors="coerce")
        df_plot = df_plot.dropna(axis=0, how="all")
        if df_plot.empty:
            return build_spidergram_plot(None, None)

        # Convert to ppm if values look like wt% (typical wt% values < 100)
        if df_plot.max().max() <= 100:
            df_plot = df_plot * 1e4

        fig = go.Figure()
        for idx, row in df_plot.iterrows():
            values = row[ree_cols].tolist()
            fig.add_trace(go.Scatter(
                x=ree_cols,
                y=values,
                mode="lines+markers",
                name=str(idx),
                hovertemplate="%{x}: %{y:.2f} ppm<extra>%{fullData.name}</extra>",
            ))

        fig.update_layout(
            title=f"SEE-Spidergramm (Seltene Erden){title_source}",
            xaxis_title="Seltene Erde",
            yaxis_title="Konzentration (ppm)",
            xaxis=dict(tickmode="array"),
            yaxis=dict(showgrid=True),
            legend_title_text="Samples",
            margin=dict(l=40, r=40, t=80, b=40),
        )
        add_spider_annotation(fig)
        # add subtle spider background image
        try:
            spider_svg = '''<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 200'>
  <g fill='black' stroke='black' stroke-linecap='round' stroke-linejoin='round'>
    <ellipse cx='100' cy='115' rx='18' ry='28' />
    <circle cx='100' cy='82' r='10' />
    <path d='M100 90 L70 70' stroke-width='3' />
    <path d='M100 90 L60 85' stroke-width='3' />
    <path d='M100 95 L70 110' stroke-width='3' />
    <path d='M100 95 L60 120' stroke-width='3' />
    <path d='M100 90 L130 70' stroke-width='3' />
    <path d='M100 90 L140 85' stroke-width='3' />
    <path d='M100 95 L130 110' stroke-width='3' />
    <path d='M100 95 L140 120' stroke-width='3' />
  </g>
</svg>'''
            b = base64.b64encode(spider_svg.encode('utf-8')).decode('ascii')
            src = f"data:image/svg+xml;base64,{b}"
            fig.update_layout(images=[dict(source=src, xref='paper', yref='paper', x=0.5, y=0.5, sizex=1.2, sizey=1.2, xanchor='center', yanchor='middle', opacity=0.12, layer='below')])
        except Exception:
            pass
        return fig

    # If no REE columns and no oxide columns provided, nothing to plot
    if not ree_cols and not oxide_cols:
        return build_spidergram_plot(None, None)

    # Fallback: plot oxide spidergram as radial (legacy behaviour)
    df_plot = df_plot[oxide_cols].apply(pd.to_numeric, errors="coerce")
    df_plot = df_plot.dropna(axis=0, how="all")
    if df_plot.empty:
        return build_spidergram_plot(None, None)

    element_order = oxide_cols
    fig = go.Figure()
    for idx, row in df_plot.iterrows():
        values = row[element_order].tolist()
        fig.add_trace(go.Scatterpolar(
            r=values + [values[0]],
            theta=element_order + [element_order[0]],
            mode="lines+markers",
            name=str(idx),
            hovertemplate="%{theta}: %{r:.2f}%<extra>%{fullData.name}</extra>",
        ))

    fig.update_layout(
        title=f"SEE-Spidergramm: Elementverteilungen{title_source}",
        polar=dict(
            bgcolor="#fff7cc",
            radialaxis=dict(showline=True, gridcolor="#e7e2be", linewidth=1, tickfont=dict(color="#333")),
            angularaxis=dict(rotation=90, direction="clockwise", gridcolor="#e7e2be"),
        ),
        legend_title_text="Samples",
        margin=dict(l=40, r=40, t=80, b=40),
    )
    add_spider_annotation(fig)
    # add subtle spider background image for radial spidergram
    try:
        spider_svg = '''<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 200'>
  <g fill='black' stroke='black' stroke-linecap='round' stroke-linejoin='round'>
    <ellipse cx='100' cy='115' rx='18' ry='28' />
    <circle cx='100' cy='82' r='10' />
    <path d='M100 90 L70 70' stroke-width='3' />
    <path d='M100 90 L60 85' stroke-width='3' />
    <path d='M100 95 L70 110' stroke-width='3' />
    <path d='M100 95 L60 120' stroke-width='3' />
    <path d='M100 90 L130 70' stroke-width='3' />
    <path d='M100 90 L140 85' stroke-width='3' />
    <path d='M100 95 L130 110' stroke-width='3' />
    <path d='M100 95 L140 120' stroke-width='3' />
  </g>
</svg>'''
        b = base64.b64encode(spider_svg.encode('utf-8')).decode('ascii')
        src = f"data:image/svg+xml;base64,{b}"
        fig.update_layout(images=[dict(source=src, xref='paper', yref='paper', x=0.5, y=0.5, sizex=1.2, sizey=1.2, xanchor='center', yanchor='middle', opacity=0.12, layer='below')])
    except Exception:
        pass
    return fig


def build_ternary_plot(df, ol_col, opx_col, cpx_col, source_name=None):
    title_source = f" ({source_name})" if source_name else ""
    if df is None or df.empty or not ol_col or not opx_col or not cpx_col:
        fig = go.Figure(go.Scatterternary(
            a=[0.5], b=[0.5], c=[0],
            mode="markers",
            marker=dict(opacity=0),
        ))
        fig.update_layout(
            title=f"Ternärdiagramm: Ol-Opx-Cpx (keine Daten){title_source}",
            ternary=dict(sum=100,
                         aaxis=dict(title="Olivin (Ol)"),
                         baxis=dict(title="Orthopyroxen (Opx)"),
                         caxis=dict(title="Klinopyroxen (Cpx)")),
        )
        return fig, "Keine Daten geladen"

    temp = normalize_ternary(df, ol_col, opx_col, cpx_col)
    if temp.empty:
        return build_ternary_plot(None, None, None, None)

    sample_ids = df.index.to_series().astype(str).tolist()
    if "Sample ID" in df.columns:
        sample_ids = df["Sample ID"].astype(str).tolist()

    rock_names = temp.apply(lambda row: classify_rock(row["Ol"], row["Opx"], row["Cpx"]), axis=1)

    fig = go.Figure(go.Scatterternary(
        a=temp["Ol"],
        b=temp["Opx"],
        c=temp["Cpx"],
        mode="markers",
        marker=dict(symbol="circle", size=10, opacity=0.8, line=dict(width=1, color="DarkSlateGrey")),
        text=sample_ids,
        customdata=np.array(rock_names).reshape(-1, 1),
        hovertemplate="<b>Sample:</b> %{text}<br><b>Ol:</b> %{a:.1f}%<br><b>Opx:</b> %{b:.1f}%<br><b>Cpx:</b> %{c:.1f}%<br><b>Gestein:</b> %{customdata[0]}<extra></extra>",
    ))

    first_row = temp.iloc[0]
    classification = classify_rock(first_row["Ol"], first_row["Opx"], first_row["Cpx"])
    title = f"Ternärdiagramm: Ol-Opx-Cpx{title_source}"
    fig.update_layout(
        title=title,
        ternary=dict(
            sum=100,
            aaxis=dict(title="Olivin (Ol)", min=0, ticks="outside", ticklen=5, showgrid=True),
            baxis=dict(title="Orthopyroxen (Opx)", min=0, ticks="outside", ticklen=5, showgrid=True),
            caxis=dict(title="Klinopyroxen (Cpx)", min=0, ticks="outside", ticklen=5, showgrid=True),
        ),
        margin=dict(l=50, r=50, t=80, b=50),
    )
    return fig, classification


def build_scatter_plot(df, sio2_col, mgo_col, show_trend=None, source_name=None):
    title_source = f" ({source_name})" if source_name else ""
    if df is None or df.empty or not sio2_col or not mgo_col:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=[], y=[]))
        fig.update_layout(
            title=f"SiO2 vs MgO{title_source or ' (keine Daten)'}",
            xaxis_title="SiO2",
            yaxis_title="MgO",
            xaxis=dict(showgrid=True),
            yaxis=dict(showgrid=True),
            margin=dict(l=40, r=40, t=60, b=40),
        )
        return fig

    # Main scatter
    fig = px.scatter(
        df,
        x=sio2_col,
        y=mgo_col,
        hover_data={sio2_col: True, mgo_col: True},
        labels={sio2_col: "SiO2 (wt%)", mgo_col: "MgO (wt%)"},
        title=f"SiO2 vs MgO{title_source}",
    )

    # Trendline: explicit control only (show_trend=True forces a line)
    try:
        if show_trend:
            x = pd.to_numeric(df[sio2_col], errors="coerce")
            y = pd.to_numeric(df[mgo_col], errors="coerce")
            mask = x.notna() & y.notna()
            if mask.sum() >= 2:
                slope, intercept = np.polyfit(x[mask], y[mask], 1)
                x_line = np.linspace(x[mask].min(), x[mask].max(), 100)
                y_line = slope * x_line + intercept
                fig.add_trace(go.Scatter(x=x_line, y=y_line, mode="lines", name=f"Trend", line=dict(color="red")))
    except Exception:
        pass

    fig.update_layout(xaxis=dict(showgrid=True), yaxis=dict(showgrid=True), margin=dict(l=40, r=40, t=60, b=40))
    return fig


def main():
    if "ternary_df" not in st.session_state:
        st.session_state.ternary_df = pd.DataFrame()
        st.session_state.ternary_source = None
        st.session_state.ternary_columns = (None, None, None)

    if "scatter_df" not in st.session_state:
        st.session_state.scatter_df = pd.DataFrame()
        st.session_state.scatter_source = None
        st.session_state.scatter_columns = (None, None)

    if "spidergram_df" not in st.session_state:
        st.session_state.spidergram_df = pd.DataFrame()
        st.session_state.spidergram_source = None
        st.session_state.spidergram_columns = []

    st.markdown("## Datensteuerung")
    center_col1, center_col2, center_col3 = st.columns([1, 2, 1])
    with center_col2:
        st.subheader("Ternärdiagramm")
        st.markdown("<div style='text-align:center;'>Lade eine Datei mit Olivin, Orthopyroxen und Klinopyroxen hoch.</div>", unsafe_allow_html=True)
        ternary_file = st.file_uploader("Ternärdaten hochladen", type=["csv", "xls", "xlsx"], key="ternary_upload")
        if ternary_file is not None:
            df = read_data(ternary_file)
            if df is not None:
                ol_col, opx_col, cpx_col = find_ternary_columns(df.columns)
                if ol_col and opx_col and cpx_col:
                    st.session_state.ternary_df = df
                    st.session_state.ternary_columns = (ol_col, opx_col, cpx_col)
                    st.session_state.ternary_source = ternary_file.name
                    st.success(f"Ternärdaten geladen: {ternary_file.name}")
                    st.write(f"Erkannte Spalten: Ol={ol_col}, Opx={opx_col}, Cpx={cpx_col}")
                    # Anzeige direkt nach Upload
                    fig, classification = build_ternary_plot(st.session_state.ternary_df, ol_col, opx_col, cpx_col, source_name=st.session_state.ternary_source)
                    st.plotly_chart(fig, width="stretch")
                else:
                    st.error("Konnte nicht alle ternären Spalten erkennen. Bitte stelle sicher, dass die Datei Ol-, Opx- und Cpx-Werte enthält.")
                    st.write("Verfügbare Spalten:", list(df.columns))

        if st.button("Beispieldaten für das Ternärdiagramm laden"):
            example = pd.DataFrame({
                "Ol": [60, 20, 10, 40],
                "Opx": [30, 70, 20, 30],
                "Cpx": [10, 10, 70, 30],
            })
            st.session_state.ternary_df = example
            st.session_state.ternary_columns = ("Ol", "Opx", "Cpx")
            st.session_state.ternary_source = "Beispieldaten"
            fig, classification = build_ternary_plot(st.session_state.ternary_df, "Ol", "Opx", "Cpx", source_name=st.session_state.ternary_source)
            st.plotly_chart(fig, width="stretch")

        if st.button("Ternärdaten zurücksetzen"):
            st.session_state.ternary_df = pd.DataFrame()
            st.session_state.ternary_columns = (None, None, None)
            st.session_state.ternary_source = None

    st.markdown("---")
    center_col1, center_col2, center_col3 = st.columns([1, 2, 1])
    with center_col2:
        st.subheader("SiO2 vs. MgO")
        st.markdown("<div style='text-align:center;'>Lade eine Datei mit SiO2- und MgO-Daten hoch.</div>", unsafe_allow_html=True)
        scatter_file = st.file_uploader("Scatter-Daten hochladen", type=["csv", "xls", "xlsx"], key="scatter_upload")
        if scatter_file is not None:
            # If Excel, allow choosing a worksheet
            df = None
            if scatter_file.name.lower().endswith((".xls", ".xlsx")):
                try:
                    sheets = pd.read_excel(scatter_file, sheet_name=None)
                except Exception as exc:
                    st.error(f"Fehler beim Lesen der Excel-Datei: {exc}")
                    sheets = None

                if sheets:
                    if len(sheets) > 1:
                        choices = list(sheets.keys())
                        selected = st.multiselect("Wähle Worksheets für Scatterplot (mehrere möglich)", choices, default=choices, key="scatter_sheet_multiselect")
                        # build combined df traces per selected sheet
                        sheet_dfs = {name: sheets[name] for name in selected}
                        dfs_to_plot = []
                        missing = []
                        for name, sdf in sheet_dfs.items():
                            sio2_col, mgo_col = find_sio2_mgo_columns(sdf.columns)
                            if sio2_col and mgo_col:
                                dfs_to_plot.append((name, sdf, sio2_col, mgo_col))
                            else:
                                missing.append(name)
                        if dfs_to_plot:
                            # construct a combined figure with one trace per sheet (markers first)
                            fig_comb = go.Figure()
                            for name, sdf, sio2_col, mgo_col in dfs_to_plot:
                                fig_comb.add_trace(go.Scatter(
                                    x=sdf[sio2_col],
                                    y=sdf[mgo_col],
                                    mode="markers",
                                    name=name,
                                    hovertemplate=f"{name}<br>%{{x}}: %{{x:.2f}}<br>%{{y}}: %{{y:.2f}}",
                                ))
                            fig_comb.update_layout(title=f"SiO2 vs. MgO (Sheets: {', '.join([n for n, *_ in dfs_to_plot])})", xaxis_title="SiO2 (wt%)", yaxis_title="MgO (wt%)")
                            # place plot and control side-by-side; compute trendlines after reading checkbox
                            col_plot, col_ctrl = st.columns([9, 1])
                            with col_ctrl:
                                show_trend = st.checkbox("Trendlinie", value=False, key=f"trend_comb_{scatter_file.name}")
                            if show_trend:
                                for name, sdf, sio2_col, mgo_col in dfs_to_plot:
                                    try:
                                        x = pd.to_numeric(sdf[sio2_col], errors="coerce")
                                        y = pd.to_numeric(sdf[mgo_col], errors="coerce")
                                        mask = x.notna() & y.notna()
                                        if mask.sum() >= 2:
                                            slope, intercept = np.polyfit(x[mask], y[mask], 1)
                                            x_line = np.linspace(x[mask].min(), x[mask].max(), 100)
                                            y_line = slope * x_line + intercept
                                            fig_comb.add_trace(go.Scatter(x=x_line, y=y_line, mode="lines", name=f"Trend {name}", line=dict(dash="dash")))
                                    except Exception:
                                        pass
                            with col_plot:
                                st.plotly_chart(fig_comb, width="stretch")
                            st.session_state.scatter_df = pd.DataFrame()
                            st.session_state.scatter_columns = (None, None)
                            st.session_state.scatter_source = scatter_file.name
                        else:
                            st.error(f"In den ausgewählten Worksheets wurden keine SiO2/MgO-Spalten gefunden: {missing}")
                            df = None
                    else:
                        df = next(iter(sheets.values()))
            else:
                df = read_data(scatter_file)

            if df is not None:
                sio2_col, mgo_col = find_sio2_mgo_columns(df.columns)
                if sio2_col and mgo_col:
                    st.session_state.scatter_df = df
                    st.session_state.scatter_columns = (sio2_col, mgo_col)
                    st.session_state.scatter_source = scatter_file.name
                    st.success(f"Scatterdaten geladen: {scatter_file.name}")
                    st.write(f"Erkannte Spalten: SiO2={sio2_col}, MgO={mgo_col}")
                    # Anzeige direkt nach Upload: Plot mit Checkbox rechts
                    col_plot, col_ctrl = st.columns([9, 1])
                    with col_ctrl:
                        show_trend_local = st.checkbox("Trendlinie", value=False, key=f"trend_single_{scatter_file.name}")
                    with col_plot:
                        fig2 = build_scatter_plot(st.session_state.scatter_df, sio2_col, mgo_col, show_trend=show_trend_local, source_name=st.session_state.scatter_source)
                        st.plotly_chart(fig2, width="stretch")
                else:
                    st.error("Konnte nicht beide Spalten für den Scatterplot erkennen. Bitte stellen Sie sicher, dass die Datei SiO2- und MgO-Werte enthält.")
                    st.write("Verfügbare Spalten:", list(df.columns))

        if st.button("Beispieldaten für den Scatterplot laden"):
            example = pd.DataFrame({
                "Sio2_wt%": [45, 50, 55, 60, 65, 70],
                "Mgo_wt%": [12, 10, 8, 6, 4, 3],
            })
            st.session_state.scatter_df = example
            st.session_state.scatter_columns = ("Sio2_wt%", "Mgo_wt%")
            st.session_state.scatter_source = "Beispieldaten"
            col_plot, col_ctrl = st.columns([9, 1])
            with col_ctrl:
                show_trend_local = st.checkbox("Trendlinie", value=False, key="trend_example_scatter")
            with col_plot:
                fig2 = build_scatter_plot(st.session_state.scatter_df, "Sio2_wt%", "Mgo_wt%", show_trend=show_trend_local, source_name=st.session_state.scatter_source)
                st.plotly_chart(fig2, width="stretch")

        if st.button("Scatterdaten zurücksetzen"):
            st.session_state.scatter_df = pd.DataFrame()
            st.session_state.scatter_columns = (None, None)
            st.session_state.scatter_source = None

    st.markdown("---")
    center_col1, center_col2, center_col3 = st.columns([1, 2, 1])
    with center_col2:
        st.subheader("SEE-Spidergramm")
        st.markdown("<div style='text-align:center;'>Lade eine Datei mit Oxid- oder REE-Daten für den SEE-Spidergramm-Plot hoch.</div>", unsafe_allow_html=True)
        spidergram_file = st.file_uploader("SEE-Spidergramm-Daten hochladen", type=["csv", "xls", "xlsx"], key="spidergram_upload")
        if spidergram_file is not None:
            df = read_data(spidergram_file)
            if df is not None:
                oxide_cols = find_spidergram_columns(df.columns)
                if oxide_cols:
                    st.session_state.spidergram_df = df
                    st.session_state.spidergram_columns = oxide_cols
                    st.session_state.spidergram_source = spidergram_file.name
                    st.success(f"SEE-Spidergrammdaten geladen: {spidergram_file.name}")
                    st.write("Verwendete Oxid-/REE-Spalten:", oxide_cols)
                    # Anzeige direkt nach Upload
                    fig3 = build_spidergram_plot(st.session_state.spidergram_df, oxide_cols, source_name=st.session_state.spidergram_source)
                    st.plotly_chart(fig3, width="stretch")
                else:
                    st.error("Konnte keine Oxid- oder REE-Spalten für das SEE-Spidergramm erkennen. Bitte stelle sicher, dass die Datei Oxide oder REE-Namen (z. B. La, Ce, Nd) enthält.")
                    st.write("Verfügbare Spalten:", list(df.columns))

        if st.button("Beispieldaten für das SEE-Spidergramm laden"):
            example = pd.DataFrame([
                {
                    "SiO2": 50,
                    "TiO2": 1.2,
                    "Al2O3": 15,
                    "FeO": 8,
                    "MgO": 10,
                    "CaO": 7,
                    "Na2O": 4,
                    "K2O": 0.5,
                }
            ])
            st.session_state.spidergram_df = example
            st.session_state.spidergram_columns = ["SiO2", "TiO2", "Al2O3", "FeO", "MgO", "CaO", "Na2O", "K2O"]
            st.session_state.spidergram_source = "Beispieldaten"
            fig3 = build_spidergram_plot(st.session_state.spidergram_df, st.session_state.spidergram_columns, source_name=st.session_state.spidergram_source)
            st.plotly_chart(fig3, width="stretch")

        if st.button("Spidergrammdaten zurücksetzen"):
            st.session_state.spidergram_df = pd.DataFrame()
            st.session_state.spidergram_columns = []
            st.session_state.spidergram_source = None

    st.markdown("---")
    st.info("Die Diagramme werden direkt nach dem Upload oben angezeigt. Verwende die Upload-Buttons oder die Beispieldaten, um die Plots zu sehen.")


if __name__ == "__main__":
    main()
