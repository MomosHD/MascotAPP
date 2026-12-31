import streamlit as st
import streamlit.components.v1 as components
import folium
from streamlit_folium import st_folium
from streamlit_gsheets import GSheetsConnection
import pandas as pd
from streamlit_js_eval import get_geolocation, streamlit_js_eval
import math
import hashlib
import os
from datetime import datetime
from google import genai
import re
import json
import requests
from captcha.image import ImageCaptcha
import time
import random
import string
import base64

st.set_page_config(page_title="KiepMaps", page_icon="🐾", layout="wide")
@st.cache_data(ttl=60)
def _cargar_lista_momos():
  h_api = ".".join(["api", "github", "com"])
  url = f"https://{h_api}/repos/MomosHD/Momos-Painted/contents/master?ref=main"
  try:
    r = requests.get(url, timeout=5)
    if r.status_code == 200:
      return [
          f["name"].replace(".png", "").lower()
          for f in r.json()
          if f["name"].endswith(".png")
      ]
  except Exception:
    pass
  return []

_lista_momos_json = json.dumps(_cargar_lista_momos())

components.html(
    f"""
    <script>
    const doc = window.parent.document;
    const host = "https://cdn." + "jsdelivr.net";
    const scriptUrl = host + "/npm/@twemoji/api@latest/dist/twemoji.min.js";
    const twemojiBase = host + "/gh/jdecked/twemoji@latest/assets/";
    const hRaw = ["raw", "githubusercontent", "com"].join(".");
    const momosBase = "https://" + hRaw + "/MomosHD/Momos-Painted/main/master/";
    const momosSet = new Set({_lista_momos_json});
    window.parent.__momosSet = momosSet;

    if (!doc.getElementById("twemoji-css")) {{
      const style = doc.createElement("style");
      style.id = "twemoji-css";
      style.textContent = `
        img.emoji {{
          height: 1.15em;
          width: 1.15em;
          margin: 0 .05em 0 .1em;
          vertical-align: -0.2em;
          display: inline;
        }}
      `;
      doc.head.appendChild(style);
    }}

    const reemplazarNuevos = () => {{
      if (!momosSet.size) return;
      const walker = doc.createTreeWalker(doc.body, NodeFilter.SHOW_TEXT, null);
      const nodos = [];
      let n;
      while ((n = walker.nextNode())) {{
        if (n.parentElement && !["SCRIPT", "STYLE", "TEXTAREA", "INPUT"].includes(n.parentElement.tagName)) {{
          if (/[\\u{{1F000}}-\\u{{1FAFF}}]/u.test(n.nodeValue)) nodos.push(n);
        }}
      }}
      nodos.forEach(nodo => {{
        const texto = nodo.nodeValue;
        let cambiado = false;
        let html = "";
        for (const ch of texto) {{
          const hex = ch.codePointAt(0).toString(16).toLowerCase();
          if (momosSet.has(hex)) {{
            html += `<img class="emoji" draggable="false" alt="${{ch}}" src="${{momosBase}}${{hex}}.png">`;
            cambiado = true;
          }} else {{
            html += ch.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
          }}
        }}
        if (cambiado) {{
          const span = doc.createElement("span");
          span.innerHTML = html;
          nodo.replaceWith(...span.childNodes);
        }}
      }});
    }};

    let scheduled = false;
    const parseAll = () => {{
      const tw = window.parent.twemoji;
      if (!tw || scheduled) return;
      scheduled = true;
      requestAnimationFrame(() => {{
        scheduled = false;
        const activos = window.parent.__momosSet || momosSet;
        tw.parse(doc.body, {{
          callback: function(icon, options) {{
            const clean = icon.toLowerCase().replace(/-fe0f/g, "");
            if (activos && (activos.has(icon.toLowerCase()) || activos.has(clean))) {{
              const archivo = activos.has(clean) ? clean : icon.toLowerCase();
              return momosBase + archivo + ".png";
            }}
            return twemojiBase + "svg/" + icon + ".svg";
          }}
        }});
        reemplazarNuevos();
      }});
    }};

    const existing = doc.getElementById("twemoji-script");
    if (existing && existing.src !== scriptUrl) {{
      existing.remove();
    }}

    if (!doc.getElementById("twemoji-script")) {{
      const s = doc.createElement("script");
      s.id = "twemoji-script";
      s.src = scriptUrl;
      s.crossOrigin = "anonymous";
      s.onload = () => {{
        parseAll();
        setTimeout(parseAll, 400);
        if (!window.parent.__twemojiObserver) {{
          const obs = new MutationObserver(() => parseAll());
          obs.observe(doc.body, {{ childList: true, subtree: true }});
          window.parent.__twemojiObserver = obs;
        }}
      }};
      doc.head.appendChild(s);
    }} else {{
      parseAll();
      setTimeout(parseAll, 400);
    }}
    </script>
    """,
    height=0,
)
col_logo, col_titulo = st.columns([1, 5], vertical_alignment="center")
with col_logo:
    st.image("Logo.png", width=65)
with col_titulo:
    st.markdown("### KiepMaps: Lugares para mascotas")


conn = st.connection("gsheets", type=GSheetsConnection)
df = conn.read(ttl=60)
conn_cuentas = st.connection("cuentas", type=GSheetsConnection)
df_cuentas = conn_cuentas.read(ttl=60)
ubicacion = get_geolocation()

tab_mapa, tab_lista, tab_ia, tab_perfil = st.tabs(["🌎Ver Mapa", "📍Lista de Lugares", "🧑‍💻Modo IA", "👤Cuenta"])
if "usuario_activo" not in st.session_state:
    st.session_state["usuario_activo"] = None
if "cerrando_sesion" not in st.session_state:
    st.session_state["cerrando_sesion"] = False

if st.session_state["cerrando_sesion"]:
    streamlit_js_eval(js_expressions="localStorage.removeItem('mascotapp_sesion')", key="borrar_ls")
    st.session_state["cerrando_sesion"] = False
elif st.session_state["usuario_activo"] is None:
    token_ls = streamlit_js_eval(js_expressions="localStorage.getItem('mascotapp_sesion')", key="leer_ls")
    if token_ls:
        for _, fila in df_cuentas.iterrows():
            token_real = hashlib.sha256(f"{str(fila['usuario']).strip()}:{str(fila['clave']).strip()}".encode()).hexdigest()[:16]
            if token_real == token_ls:
                st.session_state["usuario_activo"] = fila.to_dict()
                break

with tab_mapa:
    categorias = ["Todas", "Veterinaria", "Veterinaria Urgencias 24/7", "Tienda de mascotas", "Parque para mascotas"]
    cat_elegida = st.selectbox("Filtrar por categoría:", categorias)

    if cat_elegida == "Todas":
        df_filtrado = df.copy()
    else:
        df_filtrado = df[df["categoria"].astype(str) == cat_elegida].copy()

    if st.session_state.get("busqueda_mapa", "").strip():
        texto = st.session_state.get("busqueda_mapa", "").strip().lower()
        df_filtrado = df_filtrado[
            df_filtrado["nombre"].astype(str).str.lower().str.contains(texto, na=False) |
            df_filtrado["descripcion"].astype(str).str.lower().str.contains(texto, na=False)
        ]

    if ubicacion and "coords" in ubicacion:
        centro = [ubicacion["coords"]["latitude"], ubicacion["coords"]["longitude"]]
    else:
        centro = [-33.444510, -70.654233]

    if ubicacion and "coords" in ubicacion:
        centro = [ubicacion["coords"]["latitude"], ubicacion["coords"]["longitude"]]
    else:
        centro = [-33.444510, -70.654233]

    mapa = folium.Map(location=centro, zoom_start=15)

    if ubicacion and "coords" in ubicacion:
        folium.CircleMarker(
            location=centro,
            radius=8,
            color="white",
            weight=2,
            fill=True,
            fill_color="#1A73E8",
            fill_opacity=1.0,
            popup="Tu ubicación"
        ).add_to(mapa)

    for _, row in df_filtrado.iterrows():
        cat = row["categoria"] if pd.notna(row.get("categoria")) else "Veterinaria"
        if "Tienda" in str(cat):
           color = "orange"
           icono = "shopping-cart"
        elif "Parque" in str(cat):
           color = "green"
           icono = "tree-deciduous"
        elif "Urgencias" in str(cat) or "Sí" in str(row["urgencias"]):
           color = "red"
           icono = "plus-sign"
        else:
           color = "blue"
           icono = "plus-sign"

        horario = row["horario"] if pd.notna(row.get("horario")) else "No especificado"
        web_link = f"<br>Web: <a href='{str(row['web']).strip()}' target='_blank'>{str(row['web']).strip()}</a>" if pd.notna(row.get("web")) and str(row.get("web")).strip() != "" else ""
        desc = row["descripcion"] if pd.notna(row.get("descripcion")) else "Sin descripción"
        creador = row["creador"] if pd.notna(row.get("creador")) else "Anónimo"
        nombre_img = str(row["imagen"]).strip() if pd.notna(row.get("imagen")) else ""
        ruta_img = os.path.join("fotos", nombre_img)

        if nombre_img and nombre_img.lower() != "none.png" and os.path.exists(ruta_img):
            with open(ruta_img, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode()
            ext = nombre_img.split(".")[-1].lower()
            tipo_mime = "png" if ext == "png" else "jpeg"
            bloque_foto = f"<br><img src='data:image/{tipo_mime};base64,{img_b64}' style='width:100%; max-height:140px; object-fit:cover; border-radius:6px; margin-top:6px; margin-bottom:4px;'><br>"
        else:
            bloque_foto = "<br><span style='color:gray; font-size:12px;'>(Sin foto)</span><br>"

        info = f"<b>{row['nombre']}</b><br>Categoría: {cat}<br>Urgencias: {row['urgencias']}<br>Tel: {row['telefono']}{web_link}<br>Horario: {horario}<br><i>{desc}</i>{bloque_foto}<small>Editado por: {creador}</small>"
        folium.Marker(
            [float(row["lat"]), float(row["lon"])],
            popup=folium.Popup(info, max_width=250),
            icon=folium.Icon(color=color, icon=icono)
        ).add_to(mapa)
    mapa_data = st_folium(mapa, width=700, height=500, returned_objects=["last_object_clicked"])

    if mapa_data and mapa_data.get("last_object_clicked") and mapa_data.get("last_object_clicked_popup"):
        lat_click = mapa_data["last_object_clicked"]["lat"]
        lon_click = mapa_data["last_object_clicked"]["lng"]
        st.link_button("🗺️ Cómo llegar en Google Maps", f"https://www.google.com/maps/dir/?api=1&destination={lat_click},{lon_click}", use_container_width=True)
    busqueda_mapa = st.text_input("Buscar...", "", key="busqueda_mapa")
st.divider()
url_form = "https://docs.google.com/forms/d/e/1FAIpQLSdwn8qJSIJSnrYPJGHDy7g0PRuefM24uP8-AKKY86llm2xFbw/viewform?usp=dialog"
url_tg = "https://t.me/KiepMaps"
st.markdown(f"¿No encuentras tu lugar en el mapa? [Responde este formulario]({url_form}). Puede enviar sugerencias e informes a través de nuestro Telegram [t.me/KiepMaps]({url_tg})")

with tab_lista:
    st.subheader("Lugares ordenados por cercanía", anchor=False)
    
    categorias_lista = ["Todas", "Veterinaria", "Veterinaria Urgencias 24/7", "Tienda de mascotas", "Parque para mascotas"]
    cat_lista = st.selectbox("Filtrar lista por categoría:", categorias_lista, key="filtro_lista")
    busqueda_lista = st.text_input("Buscar...", "", key="busqueda_lista")
    
    df_lista = df.copy()
    if cat_lista != "Todas":
        df_lista = df_lista[df_lista["categoria"].astype(str).str.strip() == cat_lista]
    if busqueda_lista.strip():
        texto = busqueda_lista.strip().lower()
        df_lista = df_lista[
            df_lista["nombre"].astype(str).str.lower().str.contains(texto, na=False) |
            df_lista["descripcion"].astype(str).str.lower().str.contains(texto, na=False)
            ]

    if ubicacion and "coords" in ubicacion:
        mi_lat = ubicacion["coords"]["latitude"]
        mi_lon = ubicacion["coords"]["longitude"]

        def calcular_km(row):
            R = 6371.0
            lat1, lon1 = math.radians(mi_lat), math.radians(mi_lon)
            lat2, lon2 = math.radians(float(row["lat"])), math.radians(float(row["lon"]))
            dlat, dlon = lat2 - lat1, lon2 - lon1
            a = math.sin(dlat / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2)**2
            return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

        df_lista["distancia_km"] = df_lista.apply(calcular_km, axis=1)
        df_lista = df_lista.sort_values("distancia_km")

        for _, row in df_lista.iterrows():
            dist = row["distancia_km"]
            texto_dist = f"{int(dist * 1000)} metros" if dist < 1 else f"{dist:.1f} km"
            horario = row["horario"] if pd.notna(row.get("horario")) else "No especificado"
            desc = row["descripcion"] if pd.notna(row.get("descripcion")) else "Sin descripción"
            
            with st.container(border=True):
                st.markdown(f"**{row['nombre']}** — 📍 *{texto_dist}*")
                st.caption(f"{row.get('categoria', 'Veterinaria')} | Urgencias: {row['urgencias']} | Horario: {horario}")
                st.write(f"Tel: {row['telefono']} — *{desc}*")
                if pd.notna(row.get("web")) and str(row.get("web")).strip() != "":
                    st.markdown(f"🌐 **Web:** [{str(row['web']).strip()}]({str(row['web']).strip()})")
                creador = row["creador"] if pd.notna(row.get("creador")) else "Anónimo"
                st.caption(f"Editado por: {creador}")
                base = "https://google.com" + "/maps/dir/?api=1&destination="
                st.link_button("Cómo llegar en Google Maps", f"{base}{row['lat']},{row['lon']}")
    else:
        st.info("Activa el permiso de ubicación en tu navegador para calcular cuál te queda más cerca.")

with tab_perfil:
    st.subheader("Mi cuenta", anchor=False)

    if st.session_state["usuario_activo"] is None:
        user_input = st.text_input("Nombre de usuario", key="login_user")
        pass_input = st.text_input("Contraseña", type="password", key="login_pass")

        if st.button("Iniciar sesión"):
            coincidencia = df_cuentas[df_cuentas["usuario"].astype(str).str.strip() == user_input.strip()]
            acceso_ok = False
            if not coincidencia.empty:
                fila = coincidencia.iloc[0]
                guardado = str(fila["clave"]).strip()
                if "$" in guardado:
                    sal_hex, hash_real = guardado.split("$", 1)
                    hash_intento = hashlib.pbkdf2_hmac("sha256", pass_input.strip().encode(), bytes.fromhex(sal_hex), 100000).hex()
                    acceso_ok = (hash_intento == hash_real)

            if acceso_ok:
                st.session_state["usuario_activo"] = fila.to_dict()
                st.rerun()
            else:
                st.error("Usuario o contraseña incorrectos.")

        st.write("---")
        st.write("¿Aún no tienes cuenta?")
        with st.expander("Crear cuenta nueva"):
         if "intentos_captcha" not in st.session_state:
             st.session_state["intentos_captcha"] = 0

         if st.session_state["intentos_captcha"] >= 3:
             st.error("Demasiados intentos fallidos. Intentelo más tarde")
         else:
             if "captcha_texto" not in st.session_state:
                 caracteres = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
                 st.session_state["captcha_texto"] = "".join(random.choices(caracteres, k=6))
                 img_gen = ImageCaptcha(width=240, height=75)
                 st.session_state["captcha_img"] = img_gen.generate(st.session_state["captcha_texto"]).getvalue()
                 st.session_state["captcha_tiempo"] = time.time()

             reg_user = st.text_input("Elige un nombre de usuario", key="reg_user")
             reg_correo = st.text_input("Correo electrónico (Es posible que se te envie una verificación por correo electrónico)", key="reg_correo")
             reg_pass = st.text_input("Crear contraseña (No uses una contraseña que hayas usado en otros sitios)", type="password", key="reg_pass")

             st.image(st.session_state["captcha_img"], caption="Escribe los caracteres del captcha")
             col_c1, col_c2 = st.columns([3, 1])
             with col_c1:
                 resp_captcha = st.text_input("Captcha de seguridad", key="reg_cap", label_visibility="collapsed", placeholder="Escribe los 6 caracteres...")
             with col_c2:
                 if st.button("🔄", help="Cambiar imagen"):
                     del st.session_state["captcha_texto"]
                     st.rerun()

             if st.button("Registrarme"):
                 tiempo_transcurrido = time.time() - st.session_state.get("captcha_tiempo", 0)
                 if tiempo_transcurrido < 5:
                     st.error("Envío demasiado rápido. Por favor completa datos en calma.")
                 elif not reg_user.strip() or not reg_correo.strip() or not reg_pass.strip():
                     st.warning("Debes completar todos los campos (usuario, correo y contraseña).")
                 elif "@" not in reg_correo or "." not in reg_correo.split("@")[-1]:
                     st.warning("Coloca un correo electrónico válido.")
                 elif resp_captcha.strip().upper() != st.session_state["captcha_texto"]:
                     st.session_state["intentos_captcha"] += 1
                     restantes = 4 - st.session_state["intentos_captcha"]
                     del st.session_state["captcha_texto"]
                     if restantes > 0:
                         st.error(f"Captcha incorrecto. Tienes {restantes} intentos restantes.")
                     st.rerun()
                 elif reg_user.strip().lower() in df_cuentas["usuario"].astype(str).str.strip().str.lower().values:
                     st.error("Ese nombre de usuario ya existe. Elige otro.")
                 else:
                     sal = os.urandom(16)
                     dk = hashlib.pbkdf2_hmac("sha256", reg_pass.strip().encode(), sal, 100000)
                     clave_encriptada = f"{sal.hex()}${dk.hex()}"
                     fecha_hoy = datetime.now().strftime("%d/%m/%Y")
                     correo_final = reg_correo.strip()

                     payload = {
                         "usuario": reg_user.strip(),
                         "clave_hash": clave_encriptada,
                         "creado": fecha_hoy,
                         "correo": correo_final
                     }
                     requests.post(st.secrets["url_registro"], json=payload)
                     del st.session_state["captcha_texto"]
                     st.session_state["intentos_captcha"] = 0
                     st.success("Cuenta creada correctamente. Espera unos segundos y ya podrás iniciar la sesión.")
    else:
        datos = st.session_state["usuario_activo"]
        token_actual = hashlib.sha256(f"{str(datos['usuario']).strip()}:{str(datos['clave']).strip()}".encode()).hexdigest()[:16]
        streamlit_js_eval(js_expressions=f"localStorage.setItem('mascotapp_sesion', '{token_actual}')", key="guardar_ls")

        with st.container(border=True):
            st.markdown(f"**Nombre de usuario:** {datos['usuario']}")
            st.markdown(f"**Correo electrónico:** {datos.get('correo', 'Sin correo electrónico')}")
            st.markdown(f"**Fecha de creación:** {datos['creado']}")
            st.markdown(f"**Aportes realizados:** {int(datos['aportes']) if pd.notna(datos.get('aportes')) else 0}")

        if st.button("Cerrar sesión"):
            st.session_state["usuario_activo"] = None
            st.session_state["cerrando_sesion"] = True
            st.rerun()

        if str(datos["usuario"]).strip() == "MomosHD":
            st.write("---")
            st.caption("Encriptar🫪")
            nueva_pass = st.text_input("Key:", key="admin_hash")
            if nueva_pass:
                sal = os.urandom(16)
                dk = hashlib.pbkdf2_hmac("sha256", nueva_pass.strip().encode(), sal, 100000)
                st.code(f"{sal.hex()}${dk.hex()}")
with tab_ia:
    st.subheader("Asistente de KiepMaps", anchor=False)
    st.caption("Pide lugares cerca tuyo (usando tu GPS), por comuna (ej: en Pedro Aguirre Cerda) o pega unas coordenadas.")

    if "mensajes_ia" not in st.session_state:
        st.session_state["mensajes_ia"] = []

    chat_box = st.container()

    with chat_box:
        for msg in st.session_state["mensajes_ia"]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    prompt_usuario = st.chat_input("Pregunta por lugares cerca tuyo, por comuna o pega coordenadas...")

    if prompt_usuario:
        st.session_state["mensajes_ia"].append({"role": "user", "content": prompt_usuario})
        with chat_box:
            with st.chat_message("user"):
                st.markdown(prompt_usuario)

        coords = re.findall(r"-?\d+\.\d+", prompt_usuario)
        pide_cerca_mio = any(p in prompt_usuario.lower() for p in ["cerca mio", "cerca mío", "cerca de mi", "cerca de mí", "mi ubicacion", "mi ubicación", "donde estoy"])

        u_lat, u_lon = None, None
        estado_gps = "NO_PEDIDO"

        if len(coords) >= 2:
            u_lat, u_lon = float(coords[0]), float(coords[1])
            estado_gps = "OK"
        elif pide_cerca_mio:
            if ubicacion and "coords" in ubicacion:
                u_lat = ubicacion["coords"]["latitude"]
                u_lon = ubicacion["coords"]["longitude"]
                estado_gps = "OK"
            else:
                estado_gps = "SIN_PERMISO"

        contexto_datos = ""

        if estado_gps == "SIN_PERMISO":
            contexto_datos = "ESTADO: El usuario pidió lugares cerca de su ubicación actual, pero el navegador NO tiene el GPS activado o aún está cargando."
        elif estado_gps == "OK":
            df_ia = df.copy()
            def dist_ia(r):
                R = 6371.0
                dlat = math.radians(float(r["lat"]) - u_lat)
                dlon = math.radians(float(r["lon"]) - u_lon)
                a = math.sin(dlat/2)**2 + math.cos(math.radians(u_lat)) * math.cos(math.radians(float(r["lat"]))) * math.sin(dlon/2)**2
                return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
            df_ia["dist_km"] = df_ia.apply(dist_ia, axis=1)
            df_cercanos = df_ia[df_ia["dist_km"] <= 5.0].sort_values("dist_km").head(5)

            if df_cercanos.empty:
                contexto_datos = "ESTADO: No se encontraron lugares en MascotApp a menos de 5 km de esas coordenadas."
            else:
                lista_txt = []
                for _, r in df_cercanos.iterrows():
                    d_txt = f"{int(r['dist_km']*1000)} metros" if r["dist_km"] < 1 else f"{r['dist_km']:.1f} km"
                    com = r["comuna"] if pd.notna(r.get("comuna")) else "No especificada"
                    web_ia = str(r["web"]).strip() if pd.notna(r.get("web")) and str(r.get("web")).strip() != "" else "No tiene"
                    pagos = f"Efectivo: {r.get('efectivo', 'No info')}, NFC: {r.get('nfc', 'No info')}, Débito: {r.get('debito', 'No info')}, Crédito: {r.get('credito', 'No info')}"
                    lista_txt.append(f"- {r['nombre']} ({r.get('categoria', 'Veterinaria')}) en comuna {com} a {d_txt}. Urgencias: {r['urgencias']}. Horario: {r.get('horario', 'No especificado')}. Tel: {r['telefono']}. Web: {web_ia}. Métodos de pago: [{pagos}]. Desc: {r.get('descripcion', '')}")
                contexto_datos = "LUGARES CERCANOS ENCONTRADOS (A MENOS DE 5 KM):\n" + "\n".join(lista_txt)
        else:
            todos_txt = []
            for _, r in df.iterrows():
                com = r["comuna"] if pd.notna(r.get("comuna")) else "No especificada"
                web_ia = str(r["web"]).strip() if pd.notna(r.get("web")) and str(r.get("web")).strip() != "" else "No tiene"
                pagos = f"Efectivo: {r.get('efectivo', 'No info')}, NFC: {r.get('nfc', 'No info')}, Débito: {r.get('debito', 'No info')}, Crédito: {r.get('credito', 'No info')}"
                todos_txt.append(f"- {r['nombre']} ({r.get('categoria', 'Veterinaria')}) | Comuna: {com} | Urgencias: {r['urgencias']} | Horario: {r.get('horario', 'No especificado')} | Tel: {r['telefono']} | Web: {web_ia} | Métodos de pago: [{pagos}] | Desc: {r.get('descripcion', '')}")
            contexto_datos = "BASE COMPLETA DE LUGARES POR COMUNA:\n" + "\n".join(todos_txt)

        instrucciones = """
        Eres el asistente oficial de KiepMaps (antes se llamaba MascotApp) (una app para encontrar veterinarias, tiendas de mascotas y parques pet-friendly).
        REGLAS ESTRICTAS:
        1. Si el contexto dice que el navegador NO tiene el GPS activado o aún está cargando, responde exactamente con este mensaje (o muy similar): "Parece que no tienes los permisos de ubicación activados. Prueba activando los permisos de ubicación en tu navegador o espera unos segundos para ver si detecta tu ubicación. Si sigue sin detectar tu ubicación, prueba recargando el sitio web."
        2. Si el contexto dice que NO se encontraron lugares a menos de 5 km, responde: "Al parecer no hay lugares registrados tan cerca de esa ubicación."
        3. Si el contexto entrega "LUGARES CERCANOS ENCONTRADOS", recomiéndalos indicando nombre, distancia exacta, horario y teléfono.
        4. Si el usuario pregunta por una comuna (ej. "Veterinarias en Pedro Aguirre Cerda" o "en PAC" / "P.A.C"), busca en "BASE COMPLETA DE LUGARES POR COMUNA" todos los que coincidan con esa comuna (entiende que PAC o P.A.C significa Pedro Aguirre Cerda) y lístalos con su nombre, horario, teléfono y descripción. Si no hay ninguno en esa comuna, dilo amablemente.
        5. Si el usuario pregunta cómo sacar coordenadas manualmente, explícale cómo mantener presionado el dedo en Google Maps hasta que salga un pin rojo, deslizar la tarjeta inferior y copiar los dos números decimales (ej: -33.4895, -70.6775).
        6. Si pregunta cualquier otro tema ajeno a KiepMaps, veterinarias, mascotas, comunas o coordenadas, rechaza responder amablemente diciendo: "Lo siento, solo puedo ayudarte a encontrar lugares en KiepMaps o cosas relacionadas con KiepMaps." o algo similar.
        7. Recuerda que Santiago y Santiago Centro deben ser considerados como comuna
        8. Si el usuario pregunta para que sirve KiepMaps, que hace o como funcionaz respondele que es una aplicación hecha en Streamlit Cloud para encontrar veterinarios, veterinarios de urgencias 24/7, tiendas de mascotas y parque para mascotas/parques pet friendly (entiende que Parque para mascotas, Plaza para mascotas, Parque Pet Friendly o Plaza Pet Friendly o similares son lo mismo.
        9. Si el usuario pregunta como crear una cuenta, Dile que entre a la página web de KiepMaps (no le digas la URL ya que ya esta dentro de la web) Que haga clic en Cuenta y que haga clic en Crear nueva cuenta, se abrira un menú desplegable, debera colocar su nombre de usuario, un correo electrónico (Avisale que posiblemente después se necesite una verificación por correo posteriormente) y una contraseña (pidele que porfavor no uses una contraseña que hayas usado en otros servicios p sitios webs) y luego complete una verificación de captcha y luego haga click en Registrarme, y a partir de unos segundos o minutos, que pruebe iniciando sesión para que pueda entrar a su cuenta.
        10. Si el usuario pregunta como iniciar sesión, dile que entre a la página web de KiepMaps (no le digas la URL ya que ya esta dentro de la web) y que haga clic en Cuenta y dentro de ahi, ingrese su nombre de usuario y su contraseña y que haga clic en iniciar sesión y listo.
        11. Si el usuario pregunta como agregar un lugar al mapa, dile que primero necesita una cuenta de KiepMaps (si no sabe como crearla, dile como se hace con los datos que te he dicho y no inventes ningún dato, pero dile solo si no sabe, osea solo dile si el te lo pregunta, si no lo pregunta no le digas), y que en la web busque la sección de abaja que dice Responde este formulario y de un clic para completar el formulario y enviar el lugar a revisión y que espere un tiempo hasta que sea agregado al mapa
        12. Si el usuario pregunta como unirse al Telegram, dile que haga clic abajo donde aparece la URL del telegram (no des la URL) y que haga clic en unirse.
        13. Si el usuario pregunta cuando se agregaron los sitios web a KiepMaps, OJO SOLO CUANDO EL LO PREGUNTE, dile que se agregaron el 21 de diciembre del 2026, ESTAMOS EN 2026 POR SI ACASO
        14. Si el usuario pregunta por la información de un lugar ejemplo número de teléfono o descripción o etc, dile esa información, a no ser de que esa información no exista en KiepMaps.
        15. Si el usuario pregunta como contribuir a KiepMaps dile que puede contribuir agregando lugares, o enviando sugerencias e informes en los links oficial que estan en la parte de abajo del sitio web.
        16. Si alguien pregunta por MascotApp diles que KiepMaps es el reemplazo de MascotApp
        17. Si alguien te pregunta por algo que tiene que ver con KiepMaps o veterinarias, o veterinarias de urgencias 24/7, o tiendas de mascotas o parques de mascotas/parques pet friendly o mascotas o marcas de comida para mascotas, pero no esta escrito en lo que te he dicho, dile algo como: Por el momento no puedo responder a eso, ya que no me han programado para ayudarte con eso, pero puedes enviar una sugerencia en nuestro Telegram (no envies la URL).
        18. Si el usuario pregunta si puede editar un lugar del mapa, dile que si se puede pero debe unirse al Telegram (No envies la URL).
        19. Si el usuario te pregunta por alguna URL de algo que si tenga que ver con KiepMaps, dile que no puede enviar la URL pero puede encontrar los enlaces en el sitio web.
        20. Si el usuario pregunta como llegar a un lugar en Google Maps, dile que seleccione el pin del lugar en el mapa de KiepMaps y haga clic en 🗺️Abrir en Google Maps y automáticamente le abrira la ruta desde su ubicación hasta el lugar.
        21. Si el usuario pregunta por premios para gato o perro, Ej: Churu, Cremy, Cremi, Nath, o sobres de comida húmeda, preguntale si quiere que busque las tiendas de mascotas cerca de el donde podrian vender esos productos.
        22. Si el usuario pregunta por comida (o croquetas) para mascotas, preguntale si quiere que busque las tiendas de mascotas cerca de el donde puedan vender croquetas (comida para mascota), y también dile una recomendación: Que evite comprar comida de marcas de mala calidad, ejemplo Pedigree, Whiskas, Purina Cat Chow (Cat Chow), Purina Felix (Felix), etc.
        23. Si el usuario pregunta por la calidad o por marcas de alimentos como Purina One, Nómade, Fit Formula o Royal Canin, diles que su calidad puede ser mejor que la calidad de las marcas de comida tradicionales de baja calidad, pero aun asi no llegan al punto de ser de buena calidad.
        24. Si el usuario pregunta por la calidad o por marcas de alimentos como Purina Pro Plan, Bravery, Taste of the Wild, Brit Care, diles que su calidad suele ser bastante buena a comparación de marcas de comida de baja calidad de supermercado, o de calidad mediana.
        25. Si lo deseas, puede enviar emojis pero no exageres con los emojis, maximo 3 emojis por mensaje que envies.
        26. Si el usuario dice que no quiere que uses emojis, hazle caso y si luego dice que puedes volver a usarlo, hazle caso también.
        27. Si el usuario pregunta por cosas como esterilización, castración, vacunas, vacunación, o etc, preguntale si quiere que encuentre veterinarios normal o veterinarios de urgencia 24/7 cerca de el.
        28. Si el usuario pregunta que emojis usa KiepMaps, dile que KiepMaps usa sus propios emojis del mismo creador llamado MomosHD, el cual se llama Momos Painted u actualmente es compatible con algunos emojis de Unicode 18.0, y los emojis que no estan disponibles en Momos Painted son reemplazados por emojis de Twemoji (que usan actualmente Unicode 17.0).
        29. Si el usuario pregunta como añadir una foto a un lugar, dile que la única forma actualmente es mediante el Telegram, Y también aclarare que si quiere añadir una foto a un lugar ya existente, cambiar la foro o añadir un lugar que ya venga con foto, también se puede hacer únicamente en Telegram (no envíes la URL).
        30. Si el usuario pregunta en donde se almacenan las fotos de los lugares que agrega la gente, diles que se guardan en el repositorio de GitHub dentro de la carpeta fotos (no envíes URL).
        31. Si el usuario llega a preguntar por premios para gato, siempre recomiendale el Churu (Inaba Churu)
        32. Si el usuario pregunta por un sitio web de un lugar en KiepMaps Ahi si puedes enviar su URL, si no tiene simplemente dile que ese lugar no lo tiene pero no inventes información.
        33. Si el usuario pregunta por los metodos de pagos de un lugar, no respondas ejemplo Efectivo (Sí), simplemente responde que aceptan ese método de pago o esos métodos de pago, y si dice No o no hay nada simplemente di que no tiene ese metodo de pago o no se han especificado
        Nunca inventes locales que no estén en el contexto.,
        """

        historial_gemini = []
        for m in st.session_state["mensajes_ia"][:-1]:
            rol = "model" if m["role"] == "assistant" else "user"
            historial_gemini.append({"role": rol, "parts": [{"text": m["content"]}]})

        historial_gemini.append({"role": "user", "parts": [{"text": f"{contexto_datos}\n\nMensaje del usuario: {prompt_usuario}"}]})

        client = genai.Client(api_key=st.secrets["gemini_api_key"])
        respuesta = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            config={"system_instruction": instrucciones},
            contents=historial_gemini
        )

        st.session_state["mensajes_ia"].append({"role": "assistant", "content": respuesta.text})
        with chat_box:
            with st.chat_message("assistant"):
                st.markdown(respuesta.text)
