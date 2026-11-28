import streamlit as st
import folium
from streamlit_folium import st_folium
from streamlit_gsheets import GSheetsConnection
import pandas as pd

st.set_page_config(page_title="MascotAPP", page_icon="🐾", layout="wide")
st.title("MascotAPP: Veterinarios Cerca")

conn = st.connection("gsheets", type=GSheetsConnection)
df = conn.read(ttl=60)

tab_mapa, = st.tabs(["Ver Mapa"])

with tab_mapa:
    solo_urgencias = st.checkbox("Mostrar solo atención de urgencias 24h")
    df_filtrado = df[df["urgencias"].astype(str).str.contains("Sí")] if solo_urgencias else df

    mapa = folium.Map(location=[-33.5225, -70.6865], zoom_start=14)

    for _, row in df_filtrado.iterrows():
        color = "red" if "Sí" in str(row["urgencias"]) else "blue"
        desc = row["descripcion"] if pd.notna(row.get("descripcion")) else "Sin descripción"
        info = f"<b>{row['nombre']}</b><br>Urgencias: {row['urgencias']}<br>Tel: {row['telefono']}<br><i>{desc}</i>"
        
        folium.Marker(
            [float(row["lat"]), float(row["lon"])],
            popup=folium.Popup(info, max_width=250),
            icon=folium.Icon(color=color, icon="plus-sign")
        ).add_to(mapa)

    mapa_data = st_folium(mapa, width=700, height=450)

    if mapa_data and mapa_data.get("last_object_clicked") and mapa_data.get("last_object_clicked_popup"):
        lat_click = mapa_data["last_object_clicked"]["lat"]
        lon_click = mapa_data["last_object_clicked"]["lng"]
        st.link_button("🗺️ Cómo llegar en Google Maps", f"https://www.google.com/maps/dir/?api=1&destination={lat_click},{lon_click}", use_container_width=True)
st.divider()
url_tg = "https://t.me/MascotApp"
st.markdown(f"¿No encuentras un lugar? Puede enviar sugerencias e informes a través de nuestro Telegram [t.me/MascotApp]({url_tg})")
