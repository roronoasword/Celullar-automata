import osmnx as ox
import folium
from folium.plugins import TimestampedGeoJson
import numpy as np
import networkx as nx
import webbrowser
import os
from datetime import datetime, timedelta
from shapely.geometry import LineString

# 1. AJUSTES DE POTENCIA
ox.settings.max_query_area_size = 2500000000 
ox.settings.use_cache = True

print("--- NAVEGADOR BOGOTÁ: MODO CORREDOR (RUTAS LARGAS) ---")

def normalizar(t): return f"{t}, Bogota, Colombia"

orig_txt = input("¿Origen? (ej: Portal Norte): ")
dest_txt = input("¿Destino? (ej: Virrey): ")

try:
    coords_a = ox.geocoder.geocode(normalizar(orig_txt))
    coords_b = ox.geocoder.geocode(normalizar(dest_txt))
    
    print("Calculando corredor óptimo para descarga...")
    # Creamos una línea entre A y B y le damos un margen (buffer) de 0.005 grados (~500m)
    linea_trayecto = LineString([coords_a[::-1], coords_b[::-1]])
    poligono_busqueda = linea_trayecto.buffer(0.008) # El área de búsqueda ahora es un tubo, no un cuadro gigante
    
    # DESCARGA POR POLÍGONO (Mucho más ligero)
    print("Descargando vías principales del corredor...")
    filtro = '["highway"~"primary|secondary|trunk|motorway"]'
    G = ox.graph_from_polygon(poligono_busqueda, custom_filter=filtro, retain_all=True)
    
    n_a = ox.distance.nearest_nodes(G, X=coords_a[1], Y=coords_a[0])
    n_b = ox.distance.nearest_nodes(G, X=coords_b[1], Y=coords_b[0])
    ruta = nx.shortest_path(G, n_a, n_b, weight='length')
    
except Exception as e:
    print(f"Error técnico: {e}. Intenta puntos más específicos o más cerca de vías principales.")
    exit()

# 2. MODELO DE TRÁFICO (AUTÓMATA)
def color_trafico(m):
    # Simulación rápida Nagel-Schreckenberg
    v_sim = np.random.choice([0, 1, 2], p=[0.2, 0.3, 0.5]) # Probabilidad según flujo
    return "#C0392B" if v_sim == 0 else "#F1C40F" if v_sim == 1 else "#27AE60"

# 3. CONSTRUCCIÓN DEL MAPA
m = folium.Map(location=[(coords_a[0]+coords_b[0])/2, (coords_a[1]+coords_b[1])/2], zoom_start=13, tiles="cartodbpositron")

for u, v, k, data in G.edges(keys=True, data=True):
    color = color_trafico(data.get('length', 10))
    pts = [[lat, lon] for lon, lat in (data['geometry'].coords if 'geometry' in data else [(G.nodes[u]['y'], G.nodes[u]['x']), (G.nodes[v]['y'], G.nodes[v]['x'])])]
    folium.PolyLine(pts, color=color, weight=3, opacity=0.4).add_to(m)

# Marcadores Letras A y B
folium.Marker(coords_a, icon=folium.DivIcon(html='<div style="background:#27AE60; color:white; border-radius:50%; width:30px; height:30px; display:flex; align-items:center; justify-content:center; font-weight:bold; border:2px solid white;">A</div>')).add_to(m)
folium.Marker(coords_b, icon=folium.DivIcon(html='<div style="background:#C0392B; color:white; border-radius:50%; width:30px; height:30px; display:flex; align-items:center; justify-content:center; font-weight:bold; border:2px solid white;">B</div>')).add_to(m)

# Animación Blue Dot
features = []
t_s = datetime.now()
for i, node in enumerate(ruta):
    features.append({
        'type': 'Feature',
        'geometry': {'type': 'Point', 'coordinates': [float(G.nodes[node]['x']), float(G.nodes[node]['y'])]},
        'properties': {
            'time': (t_s + timedelta(seconds=i*3)).strftime('%Y-%m-%dT%H:%M:%S'),
            'style': {'color': 'blue', 'fillColor': 'blue', 'radius': 6},
            'icon': 'circle',
            'iconstyle': {'fillColor': 'blue', 'fillOpacity': 0.8, 'radius': 7}
        }
    })

TimestampedGeoJson({'type': 'FeatureCollection', 'features': features}, period='PT3S', add_last_point=True, auto_play=True).add_to(m)

m.fit_bounds([coords_a, coords_b])
f_name = "navegacion_corredor_bogota.html"
m.save(f_name)
webbrowser.open("file://" + os.path.abspath(f_name))
print(f"¡Éxito! Mapa generado filtrando el corredor vial.")