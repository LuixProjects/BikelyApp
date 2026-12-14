// Punto de entrada de la webapp.
import "./style.css";
import { iniciarAnalizar, retraducirAnalizar } from "./analizar";
import { getIdioma, setIdioma, t, traducir, type Idioma } from "./i18n";
import { iniciarOtras } from "./otras";
import { estadoPython, iniciarPython } from "./py";
import { $ } from "./util";
import { registrarCambioDeVista } from "./vistas";

export function mostrarVista(nombre: string) {
  document.querySelectorAll<HTMLButtonElement>(".pestanas button").forEach((b) => b.classList.toggle("activa", b.dataset.vista === nombre));
  document.querySelectorAll<HTMLElement>(".vista").forEach((v) => v.classList.toggle("activa", v.id === "vista-" + nombre));
  history.replaceState(null, "", "#" + nombre);
  window.dispatchEvent(new Event("resize"));
}

function pintarEstadoPython(fase: string) {
  const el = $("estado-py");
  const err = fase.startsWith("error");
  el.textContent = t(err ? "py_error" : "py_" + fase);
  el.classList.toggle("listo", fase === "listo");
  el.classList.toggle("error", err);
  if (err) el.title = fase.slice(6);
}

registrarCambioDeVista(mostrarVista);
document.querySelectorAll<HTMLButtonElement>(".pestanas button").forEach((b) => b.addEventListener("click", () => mostrarVista(b.dataset.vista!)));
const selIdioma = $("idioma") as HTMLSelectElement;
selIdioma.value = getIdioma();
selIdioma.addEventListener("change", () => {
  setIdioma(selIdioma.value as Idioma);
  pintarEstadoPython(estadoPython.fase);
  retraducirAnalizar();
});
setIdioma(getIdioma());
traducir(document.body);

const dlg = $("dlg-ajustes") as HTMLDialogElement;
$("btn-ajustes").addEventListener("click", () => {
  ($("clave-ors") as HTMLInputElement).value = localStorage.getItem("claveORS") ?? "";
  dlg.showModal();
});
dlg.addEventListener("close", () => {
  if (dlg.returnValue !== "guardar") return;
  const v = ($("clave-ors") as HTMLInputElement).value.trim();
  v ? localStorage.setItem("claveORS", v) : localStorage.removeItem("claveORS");
});

estadoPython.oyentes.push(pintarEstadoPython);
pintarEstadoPython("inicio");
iniciarAnalizar();
iniciarOtras(() => mostrarVista("analizar"));
const inicial = location.hash.slice(1);
if (["analizar", "simular", "generar", "herramientas"].includes(inicial)) mostrarVista(inicial);
// Python se empieza a cargar en segundo plano nada más abrir la página.
iniciarPython().catch((e) => pintarEstadoPython("error:" + e.message));
