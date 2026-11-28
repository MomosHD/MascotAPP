import streamlit as st
import folium
from streamlit_folium import st_folium
import pandas as pd
import os

st.set_page_config(page_title="VetCerca", page_icon="🐾", layout="wide")
st.title("Veterinarios Cerca")

ARCHIVO_DATOS = "veterinarias.csv"

if not os.path.exists(ARCHIVO_DATOS):
    datos_iniciales = pd.DataFrame([
        {"nombre": "Veterinaria Ejemplo Lo Espejo", "lat": -33.5225, "lon": -70.6865, "urgencias": "Sí (24h)", "telefono": "+56 9 1234 5678"},
        {"nombre": "Clínica Mascotas Sur", "lat": -33.5180, "lon": -70.6800, "urgencias": "No", "telefono": "+56 9 8765 4321"}
    ])
    datos_iniciales.to_csv(ARCHIVO_DATOS, index=False)

df = pd.read_csv(ARCHIVO_DATOS)

tab_mapa, tab_agregar = st.tabs(["Ver Mapa", "Agregar Veterinaria"])

with tab_mapa:
    solo_urgencias = st.checkbox("Mostrar solo atención de urgencias 24h")
    df_filtrado = df[df["urgencias"].str.contains("Sí")] if solo_urgencias else df

    mapa = folium.Map(location=[-33.5225, -70.6865], zoom_start=14)

    for _, row in df_filtrado.iterrows():
        color = "red" if "Sí" in str(row["urgencias"]) else "blue"
        info = f"<b>{row['nombre']}</b><br>Urgencias: {row['urgencias']}<br>Tel: {row['telefono']}"
        folium.Marker(
            [row["lat"], row["lon"]],
            popup=folium.Popup(info, max_width=250),
            icon=folium.Icon(color=color, icon="plus-sign")
        ).add_to(mapa)

    st_folium(mapa, width=700, height=450)

with tab_agregar:
    st.subheader("Agregar nuevo punto al mapa")
    clave = st.text_input("Clave de administrador", type="password")
    
    if clave == "addtheplace":
        with st.form("nueva_vet"):
            nombre = st.text_input("Nombre de la veterinaria")
            lat = st.number_input("Latitud (ej: -33.5225)", format="%.6f", value=-33.5225)
            lon = st.number_input("Longitud (ej: -70.6865)", format="%.6f", value=-70.6865)
            urgencias = st.selectbox("¿Atiende urgencias?", ["No", "Sí (24h)"])
            telefono = st.text_input("Teléfono o WhatsApp")
            
            if st.form_submit_button("Guardar en el mapa"):
                nuevo = pd.DataFrame([{"nombre": nombre, "lat": lat, "lon": lon, "urgencias": urgencias, "telefono": telefono}])
                df = pd.concat([df, nuevo], ignore_index=True)
                df.to_csv(ARCHIVO_DATOS, index=False)
                st.success("¡Veterinaria guardada! Recarga la pestaña del mapa.")
    elif clave != "":
        st.error("Clave incorrecta")
