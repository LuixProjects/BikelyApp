// Vistas "Simular", "Generar datos" y "Herramientas" (restar, entropía y análisis por lotes).
import { cargarResultados, hayResultados, pintarFicheros } from "./analizar";
import { getIdioma, t } from "./i18n";
import { llamar } from "./py";
import { $, aviso, descargar, formato, leerFicheros, listaEnteros, marcaTiempo, nombreCarpeta, ocupado, ponerProgreso, textoCarga, type Ficheros } from "./util";

const val = (id: string) => ($(id) as HTMLInputElement).value;

let alDetectarEntrada: (f: Ficheros, nombre: string) => void = () => {};
/** Pasa unos datos de entrada (elegidos por error en Analizar) a la vista Simular. */
export const usarComoEntradaDeSimulacion = (f: Ficheros, nombre: string) => alDetectarEntrada(f, nombre);

export function iniciarOtras(irAAnalizar: () => void) {
  // ----- Simular -----
  let entrada: Ficheros | null = null;
  let nombreEntrada = "";
  const ponerEntrada = (f: Ficheros, nombre: string) => {
    entrada = f;
    nombreEntrada = nombre;
    const n = Object.keys(entrada);
    $("sim-info").innerHTML = `<b>${nombreEntrada}</b>: ${n.length} ${t("ficheros")}<div class="chips">${n.map((x) => `<span class="chip">${x}</span>`).join("")}</div>`;
    ($("sim-ejecutar") as HTMLButtonElement).disabled = false;
  };
  const elegir = async (l: FileList | null) => {
    if (l?.length) ponerEntrada(await leerFicheros(l), nombreCarpeta(l));
  };
  alDetectarEntrada = ponerEntrada;
  $("sim-carpeta").addEventListener("change", (e) => elegir((e.target as HTMLInputElement).files));
  $("sim-zip").addEventListener("change", (e) => elegir((e.target as HTMLInputElement).files));
  $("sim-ejecutar").addEventListener("click", async () => {
    if (!entrada) return;
    const p: Record<string, unknown> = {
      delta: +val("sim-delta") || 15, coste_andar: +val("sim-coste") || 1, stress: +val("sim-stress") || 0,
      tipo_stress: +val("sim-tipo-stress"),
    };
    const est = listaEnteros(val("sim-est-stress"));
    if (est.length) p.estaciones_stress = est;
    const dias = listaEnteros(val("sim-dias"));
    if (dias.length) p.dias = dias;
    if (val("sim-semilla") !== "") p.semilla = +val("sim-semilla");
    const boton = $("sim-ejecutar") as HTMLButtonElement;
    boton.disabled = true;
    const r = await ocupado(llamar<[Uint8Array, string]>("simular", [entrada, JSON.stringify(p)], (f, fase) => { ponerProgreso(f); if (fase) textoCarga(t("fase_" + fase)); }), t("simulando"), 20000);
    boton.disabled = false;
    if (!r) return;
    const [zip, txt] = r;
    const info = JSON.parse(txt);
    const nombre = `${marcaTiempo()}_Resultados_${nombreEntrada || "simulacion"}_D${p.delta}S${p.stress}C${p.coste_andar}`;
    const nombres = info.info.nombres[getIdioma()];
    const filas = Object.entries(info.info.resumen).map(([k, v]) => `<tr><td>${nombres[k] ?? k}</td><td>${typeof v === "number" ? formato(v) : v}</td></tr>`).join("");
    const tabla = `<table>${filas}</table>`;
    const caja = $("sim-resultado");
    caja.innerHTML = `<p><b>${t("hecho")}</b>: ${info.ficheros.length} ${t("ficheros")}</p>${tabla}
      <details class="subdetalle"><summary>${t("ficheros_resultados")}</summary><div class="lista-ficheros" id="sim-lista-ficheros"></div></details>`;
    pintarFicheros($("sim-lista-ficheros"));
    const fila = document.createElement("div");
    fila.className = "botonera";
    const b1 = document.createElement("button");
    b1.textContent = t("descargar_zip");
    b1.onclick = () => descargar(zip, nombre + ".zip", "application/zip");
    const b2 = document.createElement("button");
    b2.className = "secundario"; b2.textContent = t("ver_analisis");
    const analizarAhora = async () => { irAAnalizar(); await cargarResultados(null, nombre, info.info); };
    b2.onclick = analizarAhora;
    fila.append(b1, b2);
    caja.append(fila);
    // Popup: ¿pasar al analizador?
    const dlg = $("dlg-simulado") as HTMLDialogElement;
    $("dlg-simulado-info").innerHTML = tabla;
    for (;;) {
      await new Promise<void>((ok) => { dlg.addEventListener("close", () => ok(), { once: true }); dlg.returnValue = "quedarme"; dlg.showModal(); });
      if (dlg.returnValue === "zip") { descargar(zip, nombre + ".zip", "application/zip"); continue; }
      if (dlg.returnValue === "analizar") await analizarAhora();
      break;
    }
  });

  // ----- Generar datos -----
  $("gen-ejecutar").addEventListener("click", async () => {
    const f = await leerFicheros(($("gen-fichero") as HTMLInputElement).files);
    if (!Object.keys(f).length) return aviso(t("fichero_deltas"), true);
    const o: Record<string, unknown> = { delta: +val("gen-delta") || 15, dias: +val("gen-dias") || 1, metodo: val("gen-metodo") };
    if (val("gen-semilla") !== "") o.semilla = +val("gen-semilla");
    const csv = await ocupado(llamar<string>("generar_deltas", [f, JSON.stringify(o)]));
    if (!csv) return;
    const nfilas = csv.trim().split("\n").length - 1;
    $("gen-resultado").innerHTML = `<p><b>${t("hecho")}</b>: ${nfilas} ${t("filas")}</p>`;
    const b = document.createElement("button");
    b.textContent = t("descargar_csv");
    const nombre = `${marcaTiempo()}_deltasGeneradosEstadisticaD${o.delta}S0.0C1.0.csv`;
    b.onclick = () => descargar(csv, nombre, "text/csv");
    $("gen-resultado").append(b);
    descargar(csv, nombre, "text/csv");
  });

  // ----- Restar -----
  $("restar-ejecutar").addEventListener("click", async () => {
    const a = await leerFicheros(($("res-a") as HTMLInputElement).files);
    const b = await leerFicheros(($("res-b") as HTMLInputElement).files);
    if (!Object.keys(a).length || !Object.keys(b).length) return aviso(`${t("resultados_a")} / ${t("resultados_b")}`, true);
    const zip = await ocupado(llamar<Uint8Array>("restar", [a, b]));
    if (!zip) return;
    $("restar-resultado").innerHTML = `<p><b>${t("hecho")}</b></p>`;
    descargar(zip, `${marcaTiempo()}_Resta.zip`, "application/zip");
  });

  // ----- Entropía -----
  $("entropia-ejecutar").addEventListener("click", async () => {
    if (!hayResultados()) return aviso(t("primero_resultados"), true);
    const csv = await ocupado(llamar<string>("entropia_resultados"));
    if (!csv) return;
    $("entropia-resultado").innerHTML = `<p><b>${t("hecho")}</b>: ${csv.trim().split("\n").length - 1} ${t("filas")}</p>`;
    descargar(csv, `${marcaTiempo()}_entropia.csv`, "text/csv");
  });

  // ----- Lote (macroCSV) -----
  $("lote-ejecutar").addEventListener("click", async () => {
    if (!hayResultados()) return aviso(t("primero_resultados"), true);
    const f = ($("lote-fichero") as HTMLInputElement).files?.[0];
    if (!f) return aviso(t("fichero_csv"), true);
    const r = await ocupado(llamar<[Uint8Array, string]>("analizar_lote", [await f.text()]));
    if (!r) return;
    const resumen = JSON.parse(r[1]) as { fila: number; ficheros: number }[];
    $("lote-resultado").innerHTML = `<p><b>${t("hecho")}</b>: ${resumen.map((x) => `#${x.fila}: ${x.ficheros} ${t("ficheros")}`).join(", ")}</p>`;
    descargar(r[0], `${marcaTiempo()}_lote_analisis.zip`, "application/zip");
  });
}
