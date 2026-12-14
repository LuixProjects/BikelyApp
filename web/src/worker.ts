// Web Worker: ejecuta el núcleo Python (bicicore) dentro de Pyodide sin bloquear la interfaz.
import { loadPyodide, type PyodideInterface } from "pyodide";

const PYODIDE_URL: string = new URL(import.meta.env.VITE_PYODIDE_URL || "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/", import.meta.url).href;

type Peticion = { id: number; fn: string; args: unknown[] };

let listo: Promise<{ py: PyodideInterface; web: any }> | null = null;

function aviso(tipo: string, datos: unknown) {
  (self as unknown as Worker).postMessage({ tipo, datos });
}

async function iniciar() {
  aviso("estado", "pyodide");
  const py = await loadPyodide({ indexURL: PYODIDE_URL });
  aviso("estado", "paquetes");
  await py.loadPackage(["numpy", "pandas", "scipy", "shapely"]);
  aviso("estado", "bicicore");
  // El worker está en assets/ (compilado) o en src/ (desarrollo): bicicore.zip está un nivel por encima.
  const nombreZip = "bicicore.zip";
  const zip = await (await fetch(new URL("../" + nombreZip, import.meta.url))).arrayBuffer();
  py.unpackArchive(zip, "zip", { extractDir: "/app" });
  py.runPython("import sys; sys.path.insert(0, '/app')");
  const web = py.pyimport("bicicore.web");
  aviso("estado", "listo");
  return { py, web };
}

function aJs(r: any): unknown {
  if (r && typeof r === "object" && typeof r.toJs === "function") {
    const v = r.toJs({ create_pyproxies: false });
    r.destroy();
    return v;
  }
  return r;
}

self.onmessage = async (e: MessageEvent<Peticion>) => {
  const { id, fn, args } = e.data;
  try {
    listo ??= iniciar();
    const { web } = await listo;
    if (fn === "__iniciar") return aviso("respuesta", { id, ok: true, valor: null });
    const progreso = (f: number, fase?: string) => aviso("progreso", { id, valor: f, fase });
    const a = fn === "simular" ? [...args, progreso] : args;
    const valor = aJs(web[fn](...a));
    const transferibles = Array.isArray(valor) ? valor.filter((v) => v instanceof Uint8Array).map((v) => v.buffer) : [];
    (self as unknown as Worker).postMessage({ tipo: "respuesta", datos: { id, ok: true, valor } }, transferibles);
  } catch (err: any) {
    let msg = String(err?.message ?? err);
    const m = msg.match(/(\w*Error: [^\n]*)\n?$/);
    aviso("respuesta", { id, ok: false, error: m ? m[1] : msg });
  }
};
