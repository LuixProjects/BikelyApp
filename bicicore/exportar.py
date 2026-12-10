"""Exportación de mapas y gráficas a ficheros (HTML autónomo o PNG), para la CLI.

La webapp dibuja lo mismo de forma interactiva; aquí se generan ficheros equivalentes a los que producía
la versión original (mapas HTML de folium/plotly y gráficas PNG de matplotlib).
"""
import json

_LEAFLET = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>{titulo}</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js"></script>
<style>html,body,#m{{height:100%;margin:0}}.ley{{background:#fff;padding:6px 8px;font:12px sans-serif;border-radius:4px}}</style>
</head><body><div id="m"></div><script>
const D = {datos};
const tipo = "{tipo}";
const c = D.centro || [-5.98, 37.39];
const map = L.map('m').setView([c[1], c[0]], 13);
L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{attribution: '© OpenStreetMap'}}).addTo(map);
const etiqueta = p => 'Estación ' + p.estacion + (p.valor !== null && p.valor !== undefined ? '<br>Valor: ' + (+p.valor).toFixed(2) : '');
if (tipo === 'densidad') {{
  const pts = D.features.filter(f => f.properties.valor !== null).map(f => [f.geometry.coordinates[1], f.geometry.coordinates[0], D.vmax ? f.properties.valor / D.vmax : 0]);
  L.heatLayer(pts, {{radius: 40, blur: 25, max: 1}}).addTo(map);
  D.features.forEach(f => L.circleMarker([f.geometry.coordinates[1], f.geometry.coordinates[0]], {{radius: 2, color: '#333'}}).bindPopup(etiqueta(f.properties)).addTo(map));
}} else if (tipo === 'voronoi') {{
  L.geoJSON(D, {{style: f => ({{color: 'black', weight: 1, fillColor: f.properties.color || '#00000000', fillOpacity: f.properties.color ? 0.6 : 0}}),
    onEachFeature: (f, l) => l.bindPopup(etiqueta(f.properties))}}).addTo(map);
}} else if (tipo === 'circulos') {{
  D.features.forEach(f => L.circle([f.geometry.coordinates[1], f.geometry.coordinates[0]], {{radius: D.radio_m || 150, color: f.properties.color, fillOpacity: 0.4}}).bindPopup(etiqueta(f.properties)).addTo(map));
}} else if (tipo === 'desplazamientos') {{
  D.features.forEach((f, i) => {{
    const ll = f.geometry.coordinates.map(p => [p[1], p[0]]);
    L.polyline(ll, {{color: D.color, weight: Math.max(1, f.properties.grosor)}}).addTo(map);
    L.marker(ll[0]).bindPopup('Inicio de la ruta ' + (i + 1) + ': estación ' + f.properties.origen).addTo(map);
    L.circleMarker(ll[ll.length - 1], {{color: 'red'}}).bindPopup('Fin de la ruta ' + (i + 1) + ': estación ' + f.properties.destino).addTo(map);
  }});
}}
const ley = L.control({{position: 'bottomright'}});
ley.onAdd = () => {{ const d = L.DomUtil.create('div', 'ley'); d.innerHTML = '{titulo}' + (D.vmax !== undefined ? '<br>máx: ' + (+D.vmax).toFixed(2) : ''); return d; }};
ley.addTo(map);
</script></body></html>"""

_PLOTLY = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>{titulo}</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script></head>
<body style="margin:0"><div id="g" style="width:100%;height:100vh"></div><script>
const G = {datos};
let trazas = [];
if (G.tipo === 'barras') trazas = [{{type: 'bar', x: G.x, y: G.y}}];
else if (G.tipo === 'lineas') trazas = G.series.map(s => ({{type: 'scatter', mode: 'lines', name: s.nombre, x: G.x, y: s.y}}));
else if (G.tipo === 'histograma') trazas = [{{type: 'bar', x: G.bordes.slice(0, -1).map((b, i) => (b + G.bordes[i + 1]) / 2), y: G.cuentas}}];
Plotly.newPlot('g', trazas, {{title: G.titulo, xaxis: {{title: G.eje_x}}, yaxis: {{title: G.eje_y}}}});
</script></body></html>"""


def html_mapa(datos: dict, tipo: str, titulo="Mapa") -> str:
    return _LEAFLET.format(datos=json.dumps(datos), tipo=tipo, titulo=titulo)


def html_grafica(grafica: dict) -> str:
    return _PLOTLY.format(datos=json.dumps(grafica), titulo=grafica.get("titulo", "Gráfica"))


def png_grafica(grafica: dict):
    """PNG con matplotlib (si está instalado), con el mismo estilo que la versión original."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib import pyplot as plt
    except ImportError:
        return None
    import io
    fig = plt.figure()
    if grafica["tipo"] == "barras":
        plt.bar(grafica["x"], grafica["y"])
    elif grafica["tipo"] == "histograma":
        plt.hist(grafica["valores"], bins=30)
        plt.gca().get_yaxis().set_major_locator(plt.MaxNLocator(integer=True))
    else:
        for s in grafica["series"]:
            plt.plot(grafica["x"], s["y"], label=s["nombre"])
        plt.legend()
    plt.xlabel(grafica.get("eje_x", ""))
    plt.ylabel(grafica.get("eje_y", ""))
    plt.title(grafica.get("titulo", ""))
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return buf.getvalue()


_ANIMADO = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>{titulo}</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js"></script>
<style>html,body{{height:100%;margin:0;font:13px sans-serif}}#m{{height:calc(100% - 44px)}}#b{{padding:8px;display:flex;gap:8px;align-items:center}}</style>
</head><body><div id="m"></div><div id="b"><button id="p">▶</button><input id="s" type="range" min="0" style="flex:1"><span id="t"></span></div><script>
const F = {datos};
const c = F.centro;
const map = L.map('m').setView([c[1], c[0]], 13);
L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{attribution: '© OpenStreetMap'}}).addTo(map);
const capa = L.heatLayer([], {{radius: 40, blur: 25, max: 1}}).addTo(map);
const s = document.getElementById('s'); s.max = F.instantes.length - 1;
function ver(i) {{
  const v = F.valores[i];
  capa.setLatLngs(F.coordenadas.map((p, k) => [p[1], p[0], F.vmax ? v[k] / F.vmax : 0]));
  document.getElementById('t').textContent = 'instante ' + F.instantes[i]; s.value = i;
}}
s.oninput = () => ver(+s.value);
let timer = null;
document.getElementById('p').onclick = () => {{
  if (timer) {{ clearInterval(timer); timer = null; return; }}
  timer = setInterval(() => ver((+s.value + 1) % F.instantes.length), 1000);
}};
ver(0);
</script></body></html>"""


def html_densidad_animada(matriz, coordenadas, inicio, fin, estaciones=None, titulo="Vídeo de densidad"):
    """Sustituye al vídeo MP4: mapa de densidad con reproducción instante a instante (1 por segundo)."""
    import numpy as np
    coordenadas = np.asarray(coordenadas)
    datos = matriz.iloc[:, 1:]
    if estaciones:
        datos = datos.iloc[:, estaciones]
        coordenadas = coordenadas[estaciones]
    instantes = list(range(int(inicio), int(fin) + 1))
    t = matriz.iloc[:, 0].to_numpy()
    valores = []
    for i in instantes:
        fila = datos[t == i]
        valores.append([0.0] * datos.shape[1] if fila.empty else [float(x) for x in fila.iloc[0].tolist()])
    centro = coordenadas[len(coordenadas) // 2]
    payload = {"instantes": instantes, "valores": valores, "vmax": float(np.nanmax(datos.to_numpy(dtype=float))),
               "coordenadas": [[float(p[2]), float(p[1])] for p in coordenadas],
               "centro": [float(centro[2]), float(centro[1])]}
    return _ANIMADO.format(datos=json.dumps(payload), titulo=titulo)
