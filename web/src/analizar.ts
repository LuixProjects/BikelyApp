// Vista "Analizar": panel lateral con todas las opciones, mapas en el centro, línea de tiempo y gráficas.
import { usarComoEntradaDeSimulacion } from "./otras";
import { irAVista } from "./vistas";
import { getIdioma, t } from "./i18n";
import { crearFlotante, dibujar, limpiarGrafica, moverMarca, pngGrafica, redimensionarGrafica, type Grafica } from "./graficas";
import { rutasReales, sincronizar, VistaMapa, type Estacion, type TipoMapa } from "./mapa";
import { llamar, llamarJson } from "./py";
import { $, aviso, debounce, descargar, formato, leerFicheros, listaEnteros, marcaTiempo, nombreCarpeta, ocupado, type Ficheros } from "./util";

interface Info {
  nombre: string; delta: number; stress: number; n_estaciones: number; n_instantes: number;
  resumen: Record<string, number | string>; hay_custom: boolean; matrices: string[];
  nombres: Record<string, Record<string, string>>; estaciones: Estacion[]; centro: [number, number];
}
interface Prep { filas: number; delta: number; min: number; max: number; instantes: number[]; dias: number; por_dia: number }

const S = {
  info: null as Info | null,
  prep: null as Prep | null,
  indice: 0,
  seleccion: new Set<number>(),
  resaltadas: new Set<number>(),
  reproduciendo: false,
  grabando: false,
  graficaActual: null as Grafica | null,
  conf60: false,      // el usuario ya aceptó convertir a 60 con la matriz actual
  siempre60: false,   // "no volver a preguntar" (esta sesión)
};

let mapa1: VistaMapa, mapa2: VistaMapa | null = null;
const val = (id: string) => ($(id) as HTMLInputElement).value;
const marcado = (id: string) => ($(id) as HTMLInputElement).checked;
const radio = (n: string) => (document.querySelector(`input[name=${n}]:checked`) as HTMLInputElement).value;

export function iniciarAnalizar() {
  mapa1 = new VistaMapa($("mapa1"), $("leyenda1"));
  (window as any).__bici = { get mapa1() { return mapa1; } }; // para las pruebas automáticas
  mapa1.onClickEstacion = alternarEstacion;

  const abrir = async (lista: FileList | null) => {
    if (!lista?.length) return;
    const fich = await leerFicheros(lista);
    const nombres = Object.keys(fich);
    // Una carpeta de datos de ENTRADA (deltas, coordenadas...) no tiene resultados que analizar: hay que simularla.
    if (!nombres.some((n) => /resumen/i.test(n)) && nombres.some((n) => /deltas|coordenadas/i.test(n))) {
      usarComoEntradaDeSimulacion(fich, nombreCarpeta(lista));
      irAVista("simular");
      aviso(t("es_entrada"), false);
      return;
    }
    await cargarResultados(fich, nombreCarpeta(lista));
  };
  $("in-carpeta").addEventListener("change", (e) => abrir((e.target as HTMLInputElement).files));
  $("in-zip").addEventListener("change", (e) => abrir((e.target as HTMLInputElement).files));
  $("in-custom").addEventListener("change", async (e) => {
    const f = await leerFicheros((e.target as HTMLInputElement).files);
    const r = await ocupado(llamarJson("cargar_custom", [f]));
    if (r && S.info) { S.info.hay_custom = true; pintarMatrices(); aviso(`${t("custom")}: ${r.columnas} ${t("estaciones").toLowerCase()}, ${r.filas} ${t("filas")}`); }
  });

  const vista = $("vista-analizar");
  const plegarPanel = (plegado: boolean) => {
    vista.classList.toggle("sin-panel", plegado);
    $("pestana-panel").textContent = plegado ? "›" : "‹";
    localStorage.setItem("panelPlegado", plegado ? "1" : "0");
    setTimeout(() => { mapa1.redimensionar(); mapa2?.redimensionar(); redimensionarGrafica($("grafica")); }, 250);
  };
  const alternarPanel = () => plegarPanel(!vista.classList.contains("sin-panel"));
  $("btn-sidebar").addEventListener("click", alternarPanel);
  $("pestana-panel").addEventListener("click", alternarPanel);
  if (localStorage.getItem("panelPlegado") === "1") plegarPanel(true);
  $("btn-ampliar").addEventListener("click", () => {
    const grande = vista.classList.toggle("mapa-grande");
    $("btn-ampliar").title = t(grande ? "reducir_mapa" : "ampliar_mapa");
    $("btn-ampliar").textContent = grande ? "⤡" : "⤢";
    setTimeout(() => { mapa1.redimensionar(); mapa2?.redimensionar(); }, 50);
  });
  $("btn-pantalla").addEventListener("click", () => {
    const el = document.querySelector<HTMLElement>(".mapas")!;
    document.fullscreenElement ? document.exitFullscreen() : el.requestFullscreen?.();
  });
  document.addEventListener("fullscreenchange", () => setTimeout(() => { mapa1.redimensionar(); mapa2?.redimensionar(); }, 100));
  $("ir-simular").addEventListener("click", () => irAVista("simular"));
  $("btn-flotante").addEventListener("click", () => {
    if (S.graficaActual) crearFlotante(S.graficaActual, S.graficaActual.titulo ?? t("tipo_grafica"));
  });
  $("zip-resultados").addEventListener("click", async () => {
    const z = await ocupado(llamar<Uint8Array>("resultados_zip"));
    if (z) descargar(z, `${marcaTiempo()}_${S.info?.nombre || "resultados"}.zip`, "application/zip");
  });

  const recalcular = debounce(() => preparar(), 300);
  $("lista-matrices").addEventListener("change", recalcular);
  document.querySelectorAll("input[name=combinar], input[name=agregado]").forEach((e) => e.addEventListener("change", recalcular));
  $("delta-nuevo").addEventListener("input", recalcular);

  $("estaciones").addEventListener("change", () => {
    S.seleccion = new Set(listaEnteros(val("estaciones")).filter((i) => i >= 0 && i < (S.info?.n_estaciones ?? 0)));
    trasCambiarSeleccion();
  });
  $("limpiar-estaciones").addEventListener("click", () => { S.seleccion.clear(); S.resaltadas.clear(); trasCambiarSeleccion(); });
  $("solo-seleccion").addEventListener("change", () => { marcarEstaciones(); actualizarMapas(); });
  $("dias").addEventListener("change", () => actualizarGrafica());
  $("dias-por-estacion").addEventListener("change", () => actualizarGrafica());

  $("tipo-mapa").addEventListener("change", () => { $("opciones-desp").hidden = val("tipo-mapa") !== "desplazamientos" && val("tipo-mapa2") !== "desplazamientos"; actualizarMapas(); });
  ["desp-accion", "desp-real", "desp-rutas", "paleta-pos", "paleta-neg"].forEach((id) => $(id).addEventListener("change", () => actualizarMapas()));
  $("segundo-mapa").addEventListener("change", () => alternarSegundoMapa());
  $("tipo-mapa2").addEventListener("change", () => { $("opciones-desp").hidden = val("tipo-mapa") !== "desplazamientos" && val("tipo-mapa2") !== "desplazamientos"; actualizarMapas(); });
  $("tipo-grafica").addEventListener("change", () => { visibilidadOpcionesGrafica(); actualizarGrafica(); });
  ["g-frecuencia", "g-media", "g-delta-custom", "g-estaciones-custom"].forEach((id) => $(id).addEventListener("change", () => actualizarGrafica()));
  visibilidadOpcionesGrafica();

  const tiempo = $("tiempo") as HTMLInputElement;
  tiempo.addEventListener("input", () => irA(+tiempo.value));
  $("play").addEventListener("click", () => (S.reproduciendo ? parar() : reproducir()));
  document.addEventListener("keydown", (e) => {
    if (!S.prep || (e.target as HTMLElement).closest("input, select, textarea")) return;
    if (e.key === "ArrowRight") irA(Math.min(S.indice + 1, S.prep.filas - 1));
    else if (e.key === "ArrowLeft") irA(Math.max(S.indice - 1, 0));
    else if (e.key === " ") { e.preventDefault(); S.reproduciendo ? parar() : reproducir(); }
  });

  $("tipo-filtro").addEventListener("change", visibilidadFiltros);
  visibilidadFiltros();
  $("btn-filtrar").addEventListener("click", filtrar);

  $("exp-csv").addEventListener("click", async () => {
    const csv = await ocupado(llamar<string>("matriz_csv"));
    if (csv) descargar(csv, `${marcaTiempo()}_ficheroMatrizDeseada.csv`, "text/csv");
  });
  $("exp-png-mapa").addEventListener("click", async () => descargar(await mapa1.png(), `${marcaTiempo()}_Mapa_${val("tipo-mapa")}_instante${instanteActual()}.png`));
  $("exp-html-mapa").addEventListener("click", async () => {
    const tipo = val("tipo-mapa");
    if (tipo === "ninguno") return;
    const html = await ocupado(llamar<string>("mapa_html", [tipo, instanteActual(), JSON.stringify(opcionesMapa())]));
    if (html) descargar(html, `${marcaTiempo()}_Mapa_${tipo}_instante${instanteActual()}.html`, "text/html");
  });
  $("exp-png-grafica").addEventListener("click", async () => {
    if (!S.graficaActual) return;
    const url = await pngGrafica($("grafica"));
    descargar(await (await fetch(url)).blob(), `${marcaTiempo()}_Grafica.png`);
  });
  $("exp-html-grafica").addEventListener("click", async () => {
    if (!S.graficaActual) return;
    const g = S.graficaActual.tipo === "serie" ? { ...S.graficaActual, tipo: "lineas", x: S.graficaActual.series?.[0]?.x } : S.graficaActual;
    const html = await ocupado(llamar<string>("grafica_html", [JSON.stringify(g)]));
    if (html) descargar(html, `${marcaTiempo()}_Grafica.html`, "text/html");
  });
  $("exp-webm").addEventListener("click", grabarVideo);
  $("exp-video-html").addEventListener("click", async () => {
    if (!S.prep) return;
    const [a, b] = rangoVideo();
    const html = await ocupado(llamar<string>("video_html", [a, b, JSON.stringify(opcionesMapa())]));
    if (html) descargar(html, `${marcaTiempo()}_video_densidad${a}__${b}.html`, "text/html");
  });
  $("exp-zip").addEventListener("click", exportarAnalisis);

  new ResizeObserver(() => { mapa1.redimensionar(); mapa2?.redimensionar(); redimensionarGrafica($("grafica")); }).observe($("vista-analizar"));
}

/** Carga unos resultados (desde la carpeta elegida o justo después de simular). */
export async function cargarResultados(fich: Ficheros | null, nombre = "", infoPrevia?: Info) {
  const info: Info | undefined = infoPrevia ?? (await ocupado(llamarJson<Info>("cargar_resultados", [fich])));
  if (!info) return;
  S.info = { ...info, nombre: nombre || info.nombre };
  S.seleccion.clear(); S.resaltadas.clear();
  document.body.classList.add("con-datos");
  pintarInfo();
  pintarFicheros();
  pintarMatrices();
  ($("delta-nuevo") as HTMLInputElement).value = "";
  ($("delta-nuevo") as HTMLInputElement).placeholder = `${t("original")}: ${info.delta}`;
  await mapa1.ponerEstaciones(info.estaciones, info.centro);
  await mapa2?.ponerEstaciones(info.estaciones, info.centro);
  await preparar();
}

export async function pintarFicheros(destino: HTMLElement = $("lista-ficheros")) {
  const lista = await llamarJson<{ nombre: string; bytes: number }[]>("resultados_ficheros");
  destino.innerHTML = "";
  for (const f of lista) {
    const fila = document.createElement("div");
    const nombre = document.createElement("span");
    nombre.textContent = f.nombre; nombre.title = f.nombre;
    const b = document.createElement("button");
    b.className = "secundario"; b.textContent = "⤓";
    b.onclick = async () => descargar(await llamar<Uint8Array>("resultado_fichero", [f.nombre]), f.nombre);
    fila.append(nombre, b);
    destino.append(fila);
  }
}

function pintarInfo() {
  const i = S.info!;
  const filas = Object.entries(i.resumen).map(([k, v]) => `<tr><td>${i.nombres[getIdioma()][k] ?? k}</td><td>${typeof v === "number" ? formato(v) : v}</td></tr>`).join("");
  $("info-resultados").innerHTML = `<b>${i.nombre || ""}</b><table>
    <tr><td>${t("estaciones")}</td><td>${i.n_estaciones}</td></tr><tr><td>${t("instantes")}</td><td>${i.n_instantes}</td></tr>
    <tr><td>Δ (min)</td><td>${i.delta}</td></tr><tr><td>Stress</td><td>${i.stress}</td></tr></table>
    <details><summary>${t("resumen")}</summary><table>${filas}</table></details>`;
}

function pintarMatrices() {
  const i = S.info!;
  const previas = new Set(Array.from(document.querySelectorAll<HTMLInputElement>("#lista-matrices input:checked")).map((e) => +e.value));
  if (!previas.size) previas.add(0);
  const nombres = i.nombres[getIdioma()];
  const opciones = i.matrices.slice(0, -1).map((m, k) => [k, nombres[m] ?? m] as [number, string]);
  if (i.hay_custom) opciones.push([-1, t("custom")]);
  $("lista-matrices").innerHTML = opciones.map(([k, n]) =>
    `<label><input type="checkbox" value="${k}" ${previas.has(k) ? "checked" : ""}/> <span>${k >= 0 ? k + ". " : ""}${n}</span></label>`).join("");
}

export function retraducirAnalizar() {
  if (!S.info) return;
  pintarInfo(); pintarMatrices(); etiquetaTiempo(); actualizarGrafica(); actualizarMapas();
}

function idsSeleccionados() {
  const ids = Array.from(document.querySelectorAll<HTMLInputElement>("#lista-matrices input:checked")).map((e) => +e.value);
  // La matriz personalizada va primero (como en la versión original).
  return ids.sort((a, b) => (a === -1 ? -1 : b === -1 ? 1 : 0));
}

async function preparar() {
  if (!S.info) return;
  const ids = idsSeleccionados();
  if (!ids.length) return;
  parar();
  const dn = val("delta-nuevo");
  const prep = await ocupado(llamarJson<Prep>("preparar", [JSON.stringify({
    ids, restar: radio("combinar") === "restar", delta_nuevo: dn ? +dn : null, media: radio("agregado") === "media",
  })]));
  if (!prep) return;
  S.prep = prep;
  S.conf60 = false;
  const tiempo = $("tiempo") as HTMLInputElement;
  tiempo.max = String(prep.filas - 1);
  S.indice = Math.min(S.indice, prep.filas - 1);
  tiempo.value = String(S.indice);
  ($("video-hasta") as HTMLInputElement).value ||= String(prep.filas - 1);
  ($("video-hasta") as HTMLInputElement).max = String(prep.filas - 1);
  etiquetaTiempo();
  await Promise.all([actualizarMapas(), actualizarGrafica()]);
}

const instanteActual = () => S.prep?.instantes[S.indice] ?? 0;

function etiquetaTiempo() {
  if (!S.prep) return;
  const minutos = instanteActual() * S.prep.delta;
  const d = Math.floor(minutos / 1440);
  const h = `${String(Math.floor((minutos % 1440) / 60)).padStart(2, "0")}:${String(minutos % 60).padStart(2, "0")}`;
  $("etiqueta-tiempo").textContent = `${t("instante")} ${instanteActual()} · ${t("dia_hora", { d, h })}`;
}

function opcionesMapa() {
  const solo = marcado("solo-seleccion") && S.seleccion.size ? [...S.seleccion].sort((a, b) => a - b) : null;
  return {
    estaciones: solo, accion: +val("desp-accion"), real: val("desp-real") === "true",
    delta_nuevo: val("delta-nuevo") ? +val("delta-nuevo") : null,
    paleta_positiva: val("paleta-pos"), paleta_negativa: val("paleta-neg"),
  };
}

async function datosMapa(tipo: TipoMapa) {
  if (tipo === "ninguno" || !S.prep) return null;
  let datos = await llamarJson("mapa", [tipo, instanteActual(), JSON.stringify(opcionesMapa())]);
  if (tipo === "desplazamientos" && marcado("desp-rutas") && datos.features.length) {
    // En desarrollo (npm run dev) se puede usar web/.env.local (VITE_ORS_KEY); en producción nunca se incrusta una clave.
    const clave = localStorage.getItem("claveORS") || (import.meta.env.DEV ? import.meta.env.VITE_ORS_KEY : "") || "";
    if (!clave) aviso(t("necesita_clave"), true);
    else datos = await rutasReales(datos, clave).catch((e) => { aviso(String(e), true); return datos; });
  }
  return datos;
}

let pidiendo = 0;
async function actualizarMapas() {
  if (!S.prep) return;
  const n = ++pidiendo;
  const t1 = val("tipo-mapa") as TipoMapa, t2 = val("tipo-mapa2") as TipoMapa;
  try {
    const [d1, d2] = await Promise.all([datosMapa(t1), mapa2 ? datosMapa(t2) : null]);
    if (n !== pidiendo && !S.reproduciendo) return; // llegó una petición más reciente
    await mapa1.mostrar(t1, d1);
    if (mapa2) await mapa2.mostrar(t2, d2);
  } catch (e: any) {
    aviso(`${t("error")}: ${e.message}`, true);
  }
}

function marcarEstaciones() {
  const visibles = marcado("solo-seleccion") && S.seleccion.size ? S.seleccion : null;
  mapa1.marcar(S.seleccion, S.resaltadas, visibles);
  mapa2?.marcar(S.seleccion, S.resaltadas, visibles);
}

function alternarEstacion(i: number) {
  S.seleccion.has(i) ? S.seleccion.delete(i) : S.seleccion.add(i);
  trasCambiarSeleccion();
}

function trasCambiarSeleccion() {
  ($("estaciones") as HTMLInputElement).value = [...S.seleccion].sort((a, b) => a - b).join(";");
  marcarEstaciones();
  if (marcado("solo-seleccion")) actualizarMapas();
  actualizarGrafica();
}

async function alternarSegundoMapa() {
  const activo = marcado("segundo-mapa");
  $("contenedor-mapa2").hidden = !activo;
  $("campo-tipo-mapa2").hidden = !activo;
  if (activo && !mapa2) {
    mapa2 = new VistaMapa($("mapa2"), $("leyenda2"));
    mapa2.onClickEstacion = alternarEstacion;
    sincronizar(mapa1.map, mapa2.map);
    if (S.info) await mapa2.ponerEstaciones(S.info.estaciones, S.info.centro);
    mapa2.map.jumpTo({ center: mapa1.map.getCenter(), zoom: mapa1.map.getZoom() });
    marcarEstaciones();
  } else if (!activo && mapa2) {
    mapa2.map.remove();
    mapa2 = null;
  }
  mapa1.redimensionar();
  await actualizarMapas();
}

async function irA(i: number) {
  S.indice = i;
  ($("tiempo") as HTMLInputElement).value = String(i);
  etiquetaTiempo();
  if (S.graficaActual?.tipo === "serie") moverMarca($("grafica"), instanteActual());
  await actualizarMapas();
}

async function reproducir(hasta?: number) {
  if (!S.prep || S.reproduciendo) return;
  S.reproduciendo = true;
  $("play").textContent = "⏸";
  const fin = hasta ?? S.prep.filas - 1;
  if (S.indice >= fin) S.indice = 0;
  while (S.reproduciendo && S.indice < fin) {
    const t0 = performance.now();
    await irA(S.indice + 1);
    const espera = +val("velocidad") - (performance.now() - t0);
    if (espera > 0) await new Promise((r) => setTimeout(r, espera));
  }
  parar();
}

function parar() {
  S.reproduciendo = false;
  $("play").textContent = "▶";
}

// ---------- Gráficas ----------

function visibilidadOpcionesGrafica() {
  const tg = val("tipo-grafica");
  document.querySelectorAll<HTMLElement>("#opciones-grafica [data-g]").forEach((e) => (e.hidden = !e.dataset.g!.split(" ").includes(tg)));
  $("zona-grafica").classList.toggle("oculta", tg === "ninguna");
  setTimeout(() => { mapa1.redimensionar(); mapa2?.redimensionar(); }, 0);
}

function diasGraficas(): number[] {
  const l = listaEnteros(val("dias"));
  if (l.length) return l;
  return Array.from({ length: Math.max(S.prep?.dias ?? 1, 1) }, (_, i) => i);
}

async function actualizarGrafica() {
  if (!S.prep) return;
  const tg = val("tipo-grafica");
  const avisoEl = $("aviso-grafica");
  avisoEl.hidden = true;
  if (tg === "ninguna") return;
  const sel = [...S.seleccion].sort((a, b) => a - b);
  const necesitaEstacion = ["serie", "media", "acumulada", "comparar_estaciones", "comparar_matrices"].includes(tg);
  if (necesitaEstacion && !sel.length) {
    avisoEl.textContent = t("ayuda_estaciones");
    avisoEl.hidden = false;
    limpiarGrafica($("grafica"));
    S.graficaActual = null;
    return;
  }
  let convertir = false;
  if (["media", "acumulada", "comparar_estaciones", "comparar_matrices"].includes(tg) && S.prep.delta !== 60) {
    const d = S.prep.delta;
    if (d > 60 || 60 % d !== 0) {
      avisoEl.textContent = t("aviso_60_no", { d });
      avisoEl.hidden = false;
      S.graficaActual = null;
      limpiarGrafica($("grafica"));
      return;
    }
    if (!S.conf60 && !S.siempre60) {
      const ok = await preguntar60(d);
      if (!ok) {
        avisoEl.textContent = t("necesita_60");
        avisoEl.hidden = false;
        S.graficaActual = null;
        limpiarGrafica($("grafica"));
        return;
      }
    }
    S.conf60 = true;
    convertir = true;
  }
  const g = await ocupado(async (): Promise<Grafica> => {
    if (tg === "serie") {
      const series = [];
      for (const e of sel.slice(0, 8)) {
        const s = await llamarJson("serie_estacion", [e]);
        series.push({ nombre: `${t("estacion")} ${e}`, x: s.x, y: s.y });
      }
      return { tipo: "serie", series, titulo: t("g_serie"), eje_x: t("instante"), eje_y: t("valor"), marca: instanteActual() };
    }
    const dias = diasGraficas();
    const o: Record<string, unknown> = { dias, media: marcado("g-media"), frecuencia: marcado("g-frecuencia"), convertir_a_60: convertir, media_conversion: radio("agregado") === "media" };
    if (tg === "media" || tg === "acumulada") o.estacion = sel[0];
    if (tg === "comparar_estaciones") {
      o.estaciones = sel;
      const grupos = val("dias-por-estacion").split("#").map(listaEnteros);
      o.dias_por_estacion = sel.map((_, i) => (grupos[i]?.length ? grupos[i] : dias));
    }
    if (tg === "comparar_matrices") {
      o.estaciones = sel;
      o.estaciones_custom = listaEnteros(val("g-estaciones-custom"));
      o.delta_custom = +val("g-delta-custom") || 60;
    }
    return llamarJson<Grafica>("grafica", [tg, JSON.stringify(o)]);
  });
  if (!g) return;
  traducirGrafica(g, tg, sel[0]);
  S.graficaActual = g;
  await dibujar($("grafica"), g);
}

/** Popup que avisa de que la matriz se convertirá a 60 minutos solo para esta gráfica. */
function preguntar60(d: number): Promise<boolean> {
  const dlg = $("dlg-60") as HTMLDialogElement;
  const como = t(radio("agregado") === "media" ? "como_media" : "como_acumulado");
  $("dlg-60-texto").textContent = t("aviso_60", { d, m: como });
  ($("dlg-60-recordar") as HTMLInputElement).checked = false;
  return new Promise((ok) => {
    dlg.addEventListener("close", () => {
      const si = dlg.returnValue === "si";
      if (si && marcado("dlg-60-recordar")) S.siempre60 = true;
      ok(si);
    }, { once: true });
    dlg.returnValue = "no";
    dlg.showModal();
  });
}

/** Títulos y ejes en el idioma de la interfaz (bicicore los devuelve en español). */
function traducirGrafica(g: Grafica, tg: string, estacion?: number) {
  const titulos: Record<string, string> = {
    media: `${t("g_media")}: ${estacion}`, acumulada: `${t("g_acumulada")}: ${estacion}`,
    todas: `${t("g_todas")}${g.tipo === "histograma" ? ` (${t("histograma").toLowerCase()})` : ""}`,
    comparar_estaciones: t("g_comparar"), comparar_matrices: t("g_matrices"),
  };
  if (titulos[tg]) g.titulo = titulos[tg];
  const ejes: Record<string, string> = { hora: t("hora"), valor: t("valor"), frecuencia: t("frecuencia"), "estación": t("estacion") };
  g.eje_x = ejes[g.eje_x ?? ""] ?? g.eje_x;
  g.eje_y = ejes[g.eje_y ?? ""] ?? g.eje_y;
  g.series?.forEach((s) => (s.nombre = s.nombre.replace("Estación", t("estacion")).replace("matriz", t("matriz_n")).replace(" días ", ` ${t("dias_min")} `)));
}

// ---------- Filtros ----------

function visibilidadFiltros() {
  const tf = val("tipo-filtro");
  document.querySelectorAll<HTMLElement>("[data-f]").forEach((e) => (e.hidden = !e.dataset.f!.split(" ").includes(tf)));
}

async function filtrar() {
  if (!S.prep) return;
  const tf = val("tipo-filtro");
  const o = {
    condicion: val("f-op") + val("f-valor"), veces: +val("f-veces"), dia: +val("f-dia"),
    dias: listaEnteros(val("f-dias")), dias_perdon: +val("f-perdon"), porcentaje: +val("f-porcentaje"),
    estaciones: [...S.seleccion].sort((a, b) => a - b),
  };
  const r = await ocupado(llamarJson("filtrar", [tf, JSON.stringify(o)]));
  if (!r) return;
  const caja = $("resultado-filtro");
  if (tf === "porcentaje_tiempo") {
    caja.innerHTML = `<b>${t("resultado")}:</b> ${formato(r.resultado)} %`;
    return;
  }
  const lista: number[] = r.resultado;
  const etiqueta = tf === "horas_valor" ? (h: number) => String(h) : (e: number) => `${t("estacion")} ${e}`;
  caja.innerHTML = `<b>${t("resultado")}:</b> ${lista.length}<div class="chips">${lista.map((x) => `<span class="chip">${etiqueta(x)}</span>`).join("")}</div>`;
  if (tf !== "horas_valor") {
    const fila = document.createElement("div");
    fila.className = "botonera";
    const b1 = document.createElement("button");
    b1.className = "secundario pequeno"; b1.textContent = t("resaltar");
    b1.onclick = () => { S.resaltadas = new Set(lista); marcarEstaciones(); };
    const b2 = document.createElement("button");
    b2.className = "secundario pequeno"; b2.textContent = t("usar_seleccion");
    b2.onclick = () => { S.seleccion = new Set(lista); trasCambiarSeleccion(); };
    fila.append(b1, b2);
    caja.append(fila);
    S.resaltadas = new Set(lista);
    marcarEstaciones();
  }
}

// ---------- Exportar ----------

function rangoVideo(): [number, number] {
  const max = (S.prep?.filas ?? 1) - 1;
  const a = Math.max(0, Math.min(+val("video-desde") || 0, max));
  const b = Math.max(a, Math.min(+(val("video-hasta") || max), max));
  return [a, b];
}

async function grabarVideo() {
  if (!S.prep || S.grabando) return;
  const [a, b] = rangoVideo();
  const canvas = mapa1.canvas();
  const flujo = canvas.captureStream(30);
  const tipo = MediaRecorder.isTypeSupported("video/webm;codecs=vp9") ? "video/webm;codecs=vp9" : "video/webm";
  const rec = new MediaRecorder(flujo, { mimeType: tipo, videoBitsPerSecond: 6_000_000 });
  const trozos: Blob[] = [];
  rec.ondataavailable = (e) => e.data.size && trozos.push(e.data);
  const fin = new Promise((ok) => (rec.onstop = ok));
  S.grabando = true;
  await irA(a);
  rec.start();
  await reproducir(b);
  await new Promise((r) => setTimeout(r, 300));
  rec.stop();
  await fin;
  S.grabando = false;
  descargar(new Blob(trozos, { type: "video/webm" }), `${marcaTiempo()}_video_${val("tipo-mapa")}_${a}__${b}.webm`);
}

/** Construye las 17 opciones de la versión original con lo que hay en pantalla y descarga los ficheros en un ZIP. */
async function exportarAnalisis() {
  if (!S.prep) return;
  const ids = idsSeleccionados();
  const restar = radio("combinar") === "restar";
  const dn = val("delta-nuevo");
  const media = radio("agregado") === "media";
  const sel = [...S.seleccion].sort((a, b) => a - b);
  const dias = listaEnteros(val("dias"));
  const diasTxt = dias.length ? dias.join(";") : "all";
  const inst = instanteActual();
  const estTxt = marcado("solo-seleccion") && sel.length ? "+" + sel.join(";") : "";
  const o: Record<string, string | null> = {
    matrices: (restar ? "(-)" : "") + ids.join(";"),
    delta_media: dn && media ? dn : null,
    delta_acumulado: dn && !media ? dn : null,
  };
  // Las gráficas por horas solo funcionan con la matriz agrupada a 60 minutos (igual que en la versión original).
  const tg60 = ["media", "acumulada", "comparar_estaciones", "comparar_matrices"].includes(val("tipo-grafica"));
  if (tg60 && S.prep.delta !== 60) aviso(t("necesita_60"), true);
  const tg = tg60 && S.prep.delta !== 60 ? "" : val("tipo-grafica");
  if (tg === "media" && sel.length) o.grafica_media_estacion = `${sel[0]}-${diasTxt}`;
  if (tg === "acumulada" && sel.length) o.grafica_acumulada_estacion = `${sel[0]}-${diasTxt}`;
  if (tg === "todas") o.grafica_dias = `${diasTxt}-${marcado("g-media") ? "M" : "A"}${marcado("g-frecuencia") ? "-Frec" : ""}`;
  if (tg === "comparar_estaciones" && sel.length) {
    const grupos = val("dias-por-estacion").split("#").map((g) => (listaEnteros(g).length ? listaEnteros(g).join(";") : diasTxt));
    o.grafica_comparar_estaciones = `${sel.join(";")}-${sel.map((_, i) => grupos[i] ?? diasTxt).join("#")}`;
  }
  if (tg === "comparar_matrices" && sel.length)
    o.grafica_comparar_matrices = `${+val("g-delta-custom") || 60}-${sel.join(";")}-${listaEnteros(val("g-estaciones-custom")).join(";")}-${marcado("g-media") ? "M" : "A"}`;
  const tm = val("tipo-mapa");
  if (tm === "densidad") o.mapa_densidad = `${inst}${estTxt}`;
  if (tm === "voronoi") o.mapa_voronoi = String(S.indice);
  if (tm === "circulos") o.mapa_circulos = `${inst}${estTxt}`;
  if (tm === "desplazamientos") o.mapa_desplazamientos = `${inst};${S.info!.delta};${dn || S.info!.delta};${val("desp-accion")};${val("desp-real") === "true" ? 1 : 0}`;
  const tf = val("tipo-filtro");
  const cond = val("f-op") + val("f-valor");
  if (tf === "estaciones_valor") o.filtro_estaciones_valor = `${cond};${val("f-veces")};${val("f-dia")}`;
  if (tf === "estaciones_valor_dias") {
    const fd = listaEnteros(val("f-dias"));
    o.filtro_estaciones_valor_dias = `${cond};${val("f-veces")};${fd.length ? fd.join("#") : "all"};${val("f-perdon")}`;
  }
  if (tf === "horas_valor") o.filtro_horas_valor = `${cond};${val("f-porcentaje")}`;
  if (tf === "porcentaje_tiempo" && sel.length) o.filtro_porcentaje_tiempo = `${cond}-${sel.join(";")}`;
  const r = await ocupado(llamar<[Uint8Array, string]>("analizar_opciones", [JSON.stringify(o)]));
  if (r) descargar(r[0], `${marcaTiempo()}_analisis_${S.info?.nombre || "resultados"}.zip`, "application/zip");
}

export const hayResultados = () => S.info !== null;
