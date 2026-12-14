// Gráficas con Plotly a partir de los diccionarios que devuelve bicicore.
import Plotly from "plotly.js-dist-min";
import { t } from "./i18n";

export interface Grafica {
  tipo: "barras" | "lineas" | "histograma" | "serie";
  titulo?: string; eje_x?: string; eje_y?: string;
  x?: number[]; y?: number[]; series?: { nombre: string; y: number[]; x?: number[] }[];
  cuentas?: number[]; bordes?: number[]; marca?: number;
}

const COLORES = ["#1f6feb", "#e8590c", "#2b8a3e", "#c2255c", "#7048e8", "#0c8599", "#e67700", "#495057"];

export async function dibujar(div: HTMLElement, g: Grafica) {
  let trazas: any[] = [];
  if (g.tipo === "barras") trazas = [{ type: "bar", x: g.x, y: g.y, marker: { color: COLORES[0] } }];
  else if (g.tipo === "lineas" || g.tipo === "serie")
    trazas = (g.series ?? []).map((s, i) => ({
      type: "scatter", mode: "lines", name: s.nombre, x: s.x ?? g.x, y: s.y, line: { color: COLORES[i % COLORES.length], width: 1.6 },
    }));
  else if (g.tipo === "histograma") {
    const b = g.bordes ?? [];
    trazas = [{ type: "bar", x: b.slice(0, -1).map((v, i) => (v + b[i + 1]) / 2), y: g.cuentas,
      width: b.length > 1 ? b.slice(0, -1).map((v, i) => b[i + 1] - v) : undefined, marker: { color: COLORES[0] } }];
  }
  const layout: Partial<Plotly.Layout> = {
    title: { text: g.titulo ?? "", font: { size: 14 } },
    margin: { l: 55, r: 15, t: 36, b: 40 },
    xaxis: { title: { text: g.eje_x ?? "" } }, yaxis: { title: { text: g.eje_y ?? "" } },
    showlegend: (trazas.length > 1), legend: { orientation: "h", y: -0.2 },
    shapes: g.marca !== undefined ? [{ type: "line", x0: g.marca, x1: g.marca, yref: "paper", y0: 0, y1: 1, line: { color: "#c62828", width: 1.5, dash: "dot" } }] : [],
    paper_bgcolor: "#fff", plot_bgcolor: "#fff",
  };
  await Plotly.react(div, trazas, layout, { responsive: true, displaylogo: false });
}

/** Mueve la marca del instante actual sin redibujar toda la gráfica. */
export function moverMarca(div: HTMLElement, x: number) {
  if (!(div as any).data) return;
  Plotly.relayout(div, { "shapes[0].x0": x, "shapes[0].x1": x } as any);
}

export const pngGrafica = (div: HTMLElement) => Plotly.toImage(div, { format: "png", width: 1200, height: 600 });
export const limpiarGrafica = (div: HTMLElement) => Plotly.purge(div);
export const redimensionarGrafica = (div: HTMLElement) => { if ((div as any).data) Plotly.Plots.resize(div); };
export const tituloSerie = () => t("g_serie");

// ---------- Ventanas flotantes ----------
let contadorFlotantes = 0;

/** Copia la gráfica en una ventana flotante (arrastrable, redimensionable, minimizable) para compararla con otras. */
export async function crearFlotante(g: Grafica, titulo: string) {
  const n = contadorFlotantes++;
  const w = document.createElement("div");
  w.className = "flotante";
  w.style.width = "520px"; w.style.height = "340px";
  w.style.left = `${120 + (n % 6) * 36}px`; w.style.top = `${90 + (n % 6) * 36}px`;
  w.innerHTML = `<header><b></b><button data-a="min" title="–">–</button><button data-a="png" title="PNG">⤓</button><button data-a="x" title="×">×</button></header><div class="cuerpo"></div>`;
  w.querySelector("b")!.textContent = titulo;
  const cuerpo = w.querySelector<HTMLElement>(".cuerpo")!;
  document.getElementById("flotantes")!.appendChild(w);
  const copia: Grafica = JSON.parse(JSON.stringify(g));
  delete copia.marca;
  await dibujar(cuerpo, copia);
  new ResizeObserver(() => redimensionarGrafica(cuerpo)).observe(w);
  const cab = w.querySelector("header")!;
  cab.addEventListener("pointerdown", (e) => {
    if ((e.target as HTMLElement).closest("button")) return;
    const dx = e.clientX - w.offsetLeft, dy = e.clientY - w.offsetTop;
    document.querySelectorAll<HTMLElement>(".flotante").forEach((o) => (o.style.zIndex = "30"));
    w.style.zIndex = "31";
    cab.setPointerCapture(e.pointerId);
    const mover = (ev: PointerEvent) => {
      w.style.left = Math.max(0, Math.min(innerWidth - 80, ev.clientX - dx)) + "px";
      w.style.top = Math.max(0, Math.min(innerHeight - 40, ev.clientY - dy)) + "px";
    };
    const soltar = () => { cab.removeEventListener("pointermove", mover); cab.removeEventListener("pointerup", soltar); };
    cab.addEventListener("pointermove", mover);
    cab.addEventListener("pointerup", soltar);
  });
  w.addEventListener("click", async (e) => {
    const a = (e.target as HTMLElement).closest("button")?.dataset.a;
    if (a === "x") { limpiarGrafica(cuerpo); w.remove(); }
    else if (a === "min") w.classList.toggle("minimizada");
    else if (a === "png") {
      const url = await pngGrafica(cuerpo);
      const l = document.createElement("a"); l.href = url; l.download = "grafica.png"; l.click();
    }
  });
}
