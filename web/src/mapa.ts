// Mapa interactivo (MapLibre GL): densidad, Voronoi, círculos y desplazamientos.
import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, Map as MLMap } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import urlWorkerMapa from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { t } from "./i18n";
import { formato } from "./util";

maplibregl.setWorkerUrl(urlWorkerMapa);

export type TipoMapa = "densidad" | "voronoi" | "circulos" | "desplazamientos" | "ninguno";
export interface Estacion { id: number; lat: number; lon: number }

const ESTILO: maplibregl.StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, maxzoom: 19,
      attribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap</a>',
    },
  },
  layers: [{ id: "osm", type: "raster", source: "osm", paint: { "raster-saturation": -0.35 } }],
};

// Rampa de color del mapa de calor (la misma que usa por defecto leaflet.heat / folium HeatMap).
const RAMPA_CALOR: [number, string][] = [[0, "rgba(0,0,255,0)"], [0.4, "blue"], [0.6, "cyan"], [0.7, "lime"], [0.8, "yellow"], [1, "red"]];
const VACIO: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };

/** Radio en metros a píxeles de MapLibre (teselas de 512 px) a una latitud dada. */
function radioMetros(metros: number, lat: number): maplibregl.ExpressionSpecification {
  const mpp = (z: number) => (78271.517 * Math.cos((lat * Math.PI) / 180)) / 2 ** z;
  return ["interpolate", ["exponential", 2], ["zoom"], 8, metros / mpp(8), 22, metros / mpp(22)];
}

export class VistaMapa {
  map: MLMap;
  private listo: Promise<void>;
  private estaciones: Estacion[] = [];
  private datos: any = null;
  tipo: TipoMapa = "densidad";
  onClickEstacion: (i: number) => void = () => {};
  private popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 8 });

  constructor(private contenedor: HTMLElement, private leyenda: HTMLElement) {
    this.map = new maplibregl.Map({
      container: contenedor, style: ESTILO, center: [-5.98, 37.39], zoom: 12.3,
      canvasContextAttributes: { preserveDrawingBuffer: true }, attributionControl: { compact: true },
    });
    this.map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-left");
    this.map.addControl(new maplibregl.ScaleControl({}), "bottom-left");
    this.listo = new Promise((ok) => this.map.on("load", () => { this.crearCapas(); ok(); }));
  }

  private crearCapas() {
    const m = this.map;
    m.addSource("datos", { type: "geojson", data: VACIO });
    m.addSource("estaciones", { type: "geojson", data: VACIO });
    m.addSource("inicios", { type: "geojson", data: VACIO });
    m.addLayer({ id: "voronoi-relleno", type: "fill", source: "datos", filter: ["==", ["geometry-type"], "Polygon"],
      paint: { "fill-color": ["coalesce", ["get", "color"], "rgba(0,0,0,0)"], "fill-opacity": 0.6 } });
    m.addLayer({ id: "voronoi-borde", type: "line", source: "datos", filter: ["==", ["geometry-type"], "Polygon"],
      paint: { "line-color": "#000", "line-width": 0.7 } });
    m.addLayer({ id: "calor", type: "heatmap", source: "datos", filter: ["==", ["get", "capa"], "calor"],
      paint: {
        "heatmap-weight": ["coalesce", ["get", "peso"], 0],
        "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 10, 18, 13, 40, 16, 90],
        "heatmap-intensity": 1, "heatmap-opacity": 0.75,
        "heatmap-color": ["interpolate", ["linear"], ["heatmap-density"], ...RAMPA_CALOR.flat()] as any,
      } });
    m.addLayer({ id: "circulos", type: "circle", source: "datos", filter: ["==", ["get", "capa"], "circulo"],
      paint: { "circle-radius": 6, "circle-color": ["get", "color"], "circle-opacity": 0.4,
        "circle-stroke-color": ["get", "color"], "circle-stroke-width": 1.5 } });
    m.addLayer({ id: "desp-lineas", type: "line", source: "datos", filter: ["==", ["geometry-type"], "LineString"],
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": ["get", "color"], "line-width": ["max", 1.5, ["get", "grosor"]], "line-opacity": 0.85 } });
    m.addLayer({ id: "desp-inicio", type: "circle", source: "inicios", filter: ["==", ["get", "extremo"], "inicio"],
      paint: { "circle-radius": 5, "circle-color": "#2a81cb", "circle-stroke-color": "#fff", "circle-stroke-width": 1.5 } });
    m.addLayer({ id: "desp-fin", type: "circle", source: "inicios", filter: ["==", ["get", "extremo"], "fin"],
      paint: { "circle-radius": 5, "circle-color": "red", "circle-stroke-color": "#fff", "circle-stroke-width": 1.5 } });
    m.addLayer({ id: "voronoi-hover", type: "line", source: "datos", filter: ["==", ["get", "estacion"], -1],
      paint: { "line-color": "#0b3d91", "line-width": 3 } });
    // Estaciones: más grandes y con una zona de captura invisible aún mayor para poder pasar el ratón o pulsar con facilidad.
    const zoomRadio = (a: number, b: number, c: number): maplibregl.ExpressionSpecification =>
      ["interpolate", ["linear"], ["zoom"], 10, a, 13, b, 16, c];
    m.addLayer({ id: "estaciones-hit", type: "circle", source: "estaciones",
      paint: { "circle-radius": zoomRadio(9, 12, 16), "circle-opacity": 0, "circle-stroke-width": 0 } });
    m.addLayer({ id: "estaciones", type: "circle", source: "estaciones",
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"],
          10, ["case", ["get", "sel"], 6.5, ["get", "res"], 5.5, 3.5],
          13, ["case", ["get", "sel"], 9, ["get", "res"], 8, 5],
          16, ["case", ["get", "sel"], 12, ["get", "res"], 11, 7.5]],
        "circle-color": ["case", ["get", "sel"], "#ffd60a", ["get", "res"], "#ff00aa", "#222"],
        "circle-stroke-color": "#fff", "circle-stroke-width": ["case", ["any", ["get", "sel"], ["get", "res"]], 2, 1],
        "circle-opacity": ["case", ["get", "oculta"], 0.15, 1],
      } });
    const capas = ["estaciones-hit", "circulos", "voronoi-relleno", "desp-lineas"];
    const consultar = (punto: maplibregl.PointLike) =>
      m.queryRenderedFeatures(punto, { layers: capas.filter((c) => m.getLayer(c)) });
    m.on("mousemove", (e) => {
      const fs = consultar(e.point);
      const f = capas.map((c) => fs.find((x) => x.layer.id === c)).find(Boolean);
      m.setFilter("voronoi-hover", ["==", ["get", "estacion"], f && f.layer.id === "voronoi-relleno" ? f.properties.estacion : -1]);
      if (!f) { m.getCanvas().style.cursor = ""; this.popup.remove(); return; }
      m.getCanvas().style.cursor = f.layer.id === "desp-lineas" ? "" : "pointer";
      this.popup.setLngLat(e.lngLat).setHTML(this.htmlPopup(f)).addTo(m);
    });
    m.on("mouseout", () => { this.popup.remove(); m.setFilter("voronoi-hover", ["==", ["get", "estacion"], -1]); });
    m.on("click", (e) => {
      const fs = consultar(e.point);
      const f = capas.map((c) => fs.find((x) => x.layer.id === c)).find(Boolean);
      if (!f || f.layer.id === "desp-lineas") return;
      const i = f.layer.id === "estaciones-hit" ? f.properties.i : this.idAIndice.get(f.properties.estacion);
      if (i !== undefined) this.onClickEstacion(i);
    });
  }

  private idAIndice = new Map<number, number>();

  private htmlPopup(f: maplibregl.MapGeoJSONFeature): string {
    const p = f.properties;
    if (f.layer.id === "desp-lineas")
      return `<b>${t("ruta")}</b><br>${t("origen")}: ${p.origen}<br>${t("destino")}: ${p.destino}<br>${t("cantidad")}: ${formato(p.cantidad)}`;
    const i = f.layer.id === "estaciones-hit" ? (p.i as number) : this.idAIndice.get(p.estacion);
    const est = f.layer.id === "estaciones-hit" ? this.estaciones[p.i as number]?.id : p.estacion;
    const v = f.layer.id === "estaciones-hit" ? this.valorEstacion(p.i) : p.valor;
    return `<b>${t("estacion")} ${est}</b>` + (v !== undefined && v !== null ? `<br>${t("valor")}: <b>${formato(v)}</b>` : "") +
      (i !== undefined ? `<br><small>${t("ayuda_clic")}</small>` : "");
  }

  private valorEstacion(i: number): number | undefined {
    if (!this.datos || this.tipo === "desplazamientos") return undefined;
    const id = this.estaciones[i]?.id;
    const f = this.datos.features.find((f: any) => f.properties.estacion === id);
    return f?.properties.valor ?? undefined;
  }

  async ponerEstaciones(est: Estacion[], centro?: [number, number]) {
    await this.listo;
    this.estaciones = est;
    this.idAIndice = new Map(est.map((e, i) => [e.id, i]));
    this.marcar(new Set(), new Set(), null);
    this.ajustarA = est.length ? est : null;
    if (est.length) this.ajustar();
    else if (centro) this.map.setCenter(centro);
  }

  private ajustarA: Estacion[] | null = null;
  private pendienteAjuste = false;

  /** Encuadra todas las estaciones; si el mapa está oculto (pestaña inactiva) lo hace al mostrarse. */
  ajustar() {
    if (!this.ajustarA) return;
    if (this.contenedor.clientWidth === 0 || this.contenedor.clientHeight === 0) { this.pendienteAjuste = true; return; }
    const b = new maplibregl.LngLatBounds();
    this.ajustarA.forEach((e) => b.extend([e.lon, e.lat]));
    this.map.resize();
    this.map.fitBounds(b, { padding: 40, duration: 0 });
    this.pendienteAjuste = false;
  }

  /** Marca estaciones seleccionadas (amarillo) y resaltadas por un filtro (rosa). */
  async marcar(sel: Set<number>, res: Set<number>, visibles: Set<number> | null) {
    await this.listo;
    const fc: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: this.estaciones.map((e, i) => ({
        type: "Feature", geometry: { type: "Point", coordinates: [e.lon, e.lat] },
        properties: { i, sel: sel.has(i), res: res.has(i), oculta: visibles ? !visibles.has(i) : false },
      })),
    };
    (this.map.getSource("estaciones") as GeoJSONSource).setData(fc);
  }

  /** Dibuja los datos de un mapa calculados por bicicore (GeoJSON con propiedades). */
  async mostrar(tipo: TipoMapa, datos: any) {
    await this.listo;
    this.tipo = tipo;
    this.datos = datos;
    const fuente = this.map.getSource("datos") as GeoJSONSource;
    const inicios = this.map.getSource("inicios") as GeoJSONSource;
    if (tipo === "ninguno" || !datos) {
      fuente.setData(VACIO); inicios.setData(VACIO); this.leyenda.innerHTML = ""; return;
    }
    let fc: GeoJSON.FeatureCollection = datos;
    inicios.setData(VACIO);
    if (tipo === "densidad") {
      const vmax = datos.vmax || 0;
      fc = { type: "FeatureCollection", features: datos.features.filter((f: any) => f.properties.valor !== null && f.properties.valor > 0)
        .map((f: any) => ({ ...f, properties: { ...f.properties, capa: "calor", peso: vmax ? f.properties.valor / vmax : 0 } })) };
      this.leyenda.innerHTML = this.htmlLeyenda(t("m_densidad"), RAMPA_CALOR.slice(1).map((r) => r[1]), 0, vmax, datos.opacidad === 0);
    } else if (tipo === "circulos") {
      const lat = datos.features[0]?.geometry.coordinates[1] ?? 37.39;
      this.map.setPaintProperty("circulos", "circle-radius", radioMetros(datos.radio_m || 150, lat));
      fc = { type: "FeatureCollection", features: datos.features.map((f: any) => ({ ...f, properties: { ...f.properties, capa: "circulo" } })) };
      this.leyenda.innerHTML = this.htmlLeyenda(t("m_circulos"), ["#0000ff", "#ff0000"], 0, datos.vmax, false, datos.leyenda_negativa, datos.vmin);
    } else if (tipo === "voronoi") {
      this.leyenda.innerHTML = this.htmlLeyenda(t("m_voronoi"), datos.leyenda_positiva, 0, datos.vmax, false, datos.leyenda_negativa, datos.vmin);
    } else if (tipo === "desplazamientos") {
      fc = { type: "FeatureCollection", features: datos.features.map((f: any) => ({ ...f, properties: { ...f.properties, color: datos.color } })) };
      const extremos: GeoJSON.Feature[] = [];
      for (const f of datos.features) {
        const c = f.geometry.coordinates;
        extremos.push({ type: "Feature", geometry: { type: "Point", coordinates: c[0] }, properties: { extremo: "inicio" } });
        extremos.push({ type: "Feature", geometry: { type: "Point", coordinates: c[c.length - 1] }, properties: { extremo: "fin" } });
      }
      inicios.setData({ type: "FeatureCollection", features: extremos });
      const total = datos.features.reduce((s: number, f: any) => s + f.properties.cantidad, 0);
      this.leyenda.innerHTML = `<b>${t("m_desplazamientos")}</b><br><span style="color:${datos.color}">━━</span> ${datos.features.length} ${t("rutas")} (${formato(total)})`;
    }
    fuente.setData(fc);
  }

  private htmlLeyenda(titulo: string, colores: string[], vmin: number, vmax: number, sinDatos: boolean, negativos: string[] = [], vneg = 0) {
    const grad = (c: string[]) => `linear-gradient(to right, ${c.length > 1 ? c.join(",") : `${c[0] ?? "#000"},${c[0] ?? "#000"}`})`;
    let h = `<b>${titulo}</b>`;
    if (sinDatos) h += `<br><i>${t("sin_datos_instante")}</i>`;
    if (negativos?.length && vneg < 0)
      h += `<div class="degradado" style="background:${grad([...negativos].reverse())}"></div><div class="extremos"><span>${formato(vneg)}</span><span>0</span></div>`;
    if (colores?.length && vmax > 0)
      h += `<div class="degradado" style="background:${grad(colores)}"></div><div class="extremos"><span>${formato(vmin)}</span><span>${formato(vmax)}</span></div>`;
    return h;
  }

  redimensionar() {
    this.map.resize();
    if (this.pendienteAjuste) this.ajustar();
  }

  /** Imagen PNG del mapa tal y como se ve. */
  async png(): Promise<Blob> {
    await new Promise<void>((ok) => { this.map.once("render", () => ok()); this.map.triggerRepaint(); });
    const origen = this.map.getCanvas();
    const c = document.createElement("canvas");
    c.width = origen.width; c.height = origen.height;
    const ctx = c.getContext("2d")!;
    ctx.drawImage(origen, 0, 0);
    return new Promise((ok) => c.toBlob((b) => ok(b!), "image/png"));
  }

  canvas() { return this.map.getCanvas(); }
}

/** Sincroniza la cámara de dos mapas. */
export function sincronizar(a: MLMap, b: MLMap) {
  let moviendo = false;
  const copiar = (de: MLMap, a2: MLMap) => () => {
    if (moviendo) return;
    moviendo = true;
    a2.jumpTo({ center: de.getCenter(), zoom: de.getZoom(), bearing: de.getBearing(), pitch: de.getPitch() });
    moviendo = false;
  };
  a.on("move", copiar(a, b));
  b.on("move", copiar(b, a));
}

/** Rutas por calle con openrouteservice (opcional; la clave la pone el usuario en Ajustes). */
const cacheRutas = new Map<string, number[][]>();
export async function rutasReales(datos: any, clave: string): Promise<any> {
  const feats = await Promise.all(datos.features.map(async (f: any) => {
    const c = f.geometry.coordinates;
    const k = `${datos.modo}|${c[0]}|${c[c.length - 1]}`;
    if (!cacheRutas.has(k)) {
      const r = await fetch(`https://api.openrouteservice.org/v2/directions/${datos.modo}/geojson`, {
        method: "POST", headers: { Authorization: clave, "Content-Type": "application/json" },
        body: JSON.stringify({ coordinates: [c[0], c[c.length - 1]] }),
      });
      if (!r.ok) throw new Error(`openrouteservice ${r.status}`);
      cacheRutas.set(k, (await r.json()).features[0].geometry.coordinates);
    }
    return { ...f, geometry: { type: "LineString", coordinates: cacheRutas.get(k) } };
  }));
  return { ...datos, features: feats };
}
