// Utilidades de la interfaz: ficheros, descargas, avisos y listas.
import { t } from "./i18n";

export type Ficheros = Record<string, Uint8Array>;

export const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

/** Lee los ficheros elegidos (carpeta o ZIP) como {nombre: bytes}. Ignora ficheros ocultos. */
export async function leerFicheros(lista: FileList | null): Promise<Ficheros> {
  const r: Ficheros = {};
  if (!lista) return r;
  for (const f of Array.from(lista)) {
    if (f.name.startsWith(".")) continue;
    r[f.name] = new Uint8Array(await f.arrayBuffer());
  }
  return r;
}

export function nombreCarpeta(lista: FileList | null): string {
  const f = lista?.[0] as (File & { webkitRelativePath?: string }) | undefined;
  if (!f) return "";
  return f.webkitRelativePath ? f.webkitRelativePath.split("/")[0] : f.name.replace(/\.zip$/i, "");
}

export function descargar(datos: string | Uint8Array | Blob, nombre: string, tipo = "application/octet-stream") {
  const blob = datos instanceof Blob ? datos : new Blob([datos as BlobPart], { type: tipo });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = nombre;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

export function marcaTiempo() {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
}

let temporizador: number | undefined;
export function aviso(texto: string, error = false) {
  const el = $("toast");
  el.textContent = texto;
  el.classList.toggle("error", error);
  el.hidden = false;
  clearTimeout(temporizador);
  temporizador = window.setTimeout(() => (el.hidden = true), error ? 8000 : 3000);
}

// ---------- Pantalla de carga: congela la web y muestra una barra con porcentaje ----------
let ocupados = 0;
let pct = 0;
let real = false; // true cuando quien trabaja informa del porcentaje real
let relojCarga: number | undefined;
let inicioCarga = 0;
let tau = 1500;
let retrasoCarga: number | undefined;
let retraso = 150;

export function ponerProgreso(f: number) {
  real = true;
  pct = Math.max(pct, Math.min(100, Math.round(f * 100)));
  pintarCarga();
}

function pintarCarga() {
  $("ocupado-barra").style.width = pct + "%";
  $("ocupado-pct").textContent = pct + " %";
}

/** Muestra la pantalla de carga hasta que se llame a ocultarCarga (el porcentaje avanza solo si nadie lo informa). */
export function mostrarCarga(texto: string, constante = 1500, inmediata = false) {
  ocupados++;
  if (ocupados === 1) {
    pct = 0; real = false; tau = constante; retraso = inmediata ? 0 : 150; inicioCarga = performance.now();
    pintarCarga();
    // Las operaciones muy rápidas no enseñan la pantalla de carga (evita parpadeos).
    retrasoCarga = window.setTimeout(() => ($("ocupado").hidden = false), retraso);
    relojCarga = window.setInterval(() => {
      if (!real) { pct = Math.max(pct, Math.min(92, Math.round(92 * (1 - Math.exp(-(performance.now() - inicioCarga) / tau))))); pintarCarga(); }
    }, 100);
  }
  $("ocupado-texto").textContent = texto;
}

export async function ocultarCarga() {
  if (--ocupados > 0) return;
  ocupados = 0;
  clearInterval(relojCarga);
  clearTimeout(retrasoCarga);
  if (!$("ocupado").hidden) {
    pct = 100; pintarCarga();
    await new Promise((r) => setTimeout(r, 250));
  }
  if (ocupados === 0) $("ocupado").hidden = true;
}

export function textoCarga(texto: string) { $("ocupado-texto").textContent = texto; }
export function cargaVisible() { return !$("ocupado").hidden; }

/** Congela la web con la barra de carga mientras dura la promesa y avisa de los errores. */
export async function ocupado<T>(p: Promise<T> | (() => Promise<T>), texto = t("trabajando"), constante = 1500): Promise<T | undefined> {
  mostrarCarga(texto, constante);
  try {
    return await (typeof p === "function" ? p() : p);
  } catch (e: any) {
    console.error(e);
    aviso(`${t("error")}: ${e?.message ?? e}`, true);
    return undefined;
  } finally {
    await ocultarCarga();
  }
}

/** "1;2;3", "1,2 3" o "1-4" -> [1,2,3,4]. Vacío -> []. */
export function listaEnteros(texto: string): number[] {
  const r: number[] = [];
  for (const parte of texto.split(/[;,\s]+/).filter(Boolean)) {
    const m = parte.match(/^(\d+)-(\d+)$/);
    if (m) for (let i = +m[1]; i <= +m[2]; i++) r.push(i);
    else if (/^-?\d+$/.test(parte)) r.push(+parte);
  }
  return r;
}

export const formato = (v: number | null | undefined, dec = 2) =>
  v === null || v === undefined || Number.isNaN(v) ? "–" : Number.isInteger(v) ? String(v) : v.toFixed(dec);

export function debounce<A extends unknown[]>(f: (...a: A) => void, ms = 250) {
  let h: number | undefined;
  return (...a: A) => {
    clearTimeout(h);
    h = window.setTimeout(() => f(...a), ms);
  };
}
