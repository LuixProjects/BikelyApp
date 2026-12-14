// Cliente del worker de Python: llamadas asíncronas a las funciones de bicicore.web.
import Trabajador from "./worker?worker";

type Pendiente = { ok: (v: any) => void; ko: (e: Error) => void; progreso?: (f: number, fase?: string) => void };

const worker = new Trabajador();
const pendientes = new Map<number, Pendiente>();
let siguiente = 1;
export const estadoPython = { fase: "inicio", oyentes: [] as ((f: string) => void)[] };

worker.onmessage = (e: MessageEvent) => {
  const { tipo, datos } = e.data;
  if (tipo === "estado") {
    estadoPython.fase = datos;
    estadoPython.oyentes.forEach((f) => f(datos));
  } else if (tipo === "progreso") {
    pendientes.get(datos.id)?.progreso?.(datos.valor, datos.fase);
  } else if (tipo === "respuesta") {
    const p = pendientes.get(datos.id);
    pendientes.delete(datos.id);
    if (!p) return;
    datos.ok ? p.ok(datos.valor) : p.ko(new Error(datos.error));
  }
};
worker.onerror = (e) => {
  estadoPython.fase = "error";
  estadoPython.oyentes.forEach((f) => f("error:" + (e.message || "")));
};

let cola: Promise<unknown> = Promise.resolve();

/** Llama a bicicore.web.<fn>(...args). Las llamadas se encadenan (Python es de un solo hilo). */
export function llamar<T = any>(fn: string, args: unknown[] = [], progreso?: (f: number, fase?: string) => void): Promise<T> {
  const p = cola.then(
    () =>
      new Promise<T>((ok, ko) => {
        const id = siguiente++;
        pendientes.set(id, { ok, ko, progreso });
        worker.postMessage({ id, fn, args });
      }),
  );
  cola = p.catch(() => undefined);
  return p;
}

export const llamarJson = async <T = any>(fn: string, args: unknown[] = [], progreso?: (f: number, fase?: string) => void) =>
  JSON.parse(await llamar<string>(fn, args, progreso)) as T;

export const iniciarPython = () => llamar("__iniciar");
