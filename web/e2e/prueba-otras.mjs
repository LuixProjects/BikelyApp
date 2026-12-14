// Prueba de extremo a extremo de Simular, Generar datos y Herramientas (guarda las descargas en una carpeta).
// Uso: node e2e/prueba-otras.mjs <url> <carpeta Datos> <carpeta referencias> <carpeta salida>
import { chromium } from "playwright";
import fs from "node:fs";
const [URL = "http://localhost:4173/", DATOS, REF, SAL = "/tmp/e2e_out"] = process.argv.slice(2);
fs.rmSync(SAL, { recursive: true, force: true }); fs.mkdirSync(SAL, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
const errores = [];
page.on("pageerror", (e) => errores.push(e.message));
const bajar = async (selector, nombre) => {
  const [d] = await Promise.all([page.waitForEvent("download", { timeout: 300000 }), page.click(selector)]);
  await d.saveAs(`${SAL}/${nombre}`);
  console.log("descargado", nombre, d.suggestedFilename());
};
await page.goto(URL + "#simular");
await page.waitForSelector(".estado-py.listo", { timeout: 180000 });
// Simular: Marzo_Reales, coste 2, días 1;2;3 (escenario marzo_reales_coste2_dias)
await page.setInputFiles("#sim-carpeta", `${DATOS}/Marzo_Reales`);
await page.fill("#sim-coste", "2");
await page.fill("#sim-dias", "1;2;3");
await page.click("#sim-ejecutar");
await page.waitForSelector("#sim-resultado button", { timeout: 300000 });
await page.screenshot({ path: `${SAL}/simular.png` });
await bajar("#sim-resultado button", "simulacion.zip");
// Analizar los resultados recién simulados
await page.click("#sim-resultado button.secundario");
await page.waitForSelector("body.con-datos");
await page.waitForSelector("#ocupado", { state: "hidden", timeout: 120000 });
await page.waitForTimeout(1500);
await page.screenshot({ path: `${SAL}/analizar_simulados.png` });
// Generar datos: ruleta, 2 días, semilla 3
await page.click("button[data-vista=generar]");
const deltas = fs.readdirSync(`${DATOS}/Marzo_Reales`).find((f) => f.includes("deltas"));
await page.setInputFiles("#gen-fichero", `${DATOS}/Marzo_Reales/${deltas}`);
await page.fill("#gen-dias", "2");
await page.fill("#gen-semilla", "3");
await bajar("#gen-ejecutar", "generador_ruleta.csv");
// Restar marzo_reales - capacidad21_reales
await page.click("button[data-vista=herramientas]");
await page.setInputFiles("#res-a", `${REF}/marzo_reales`);
await page.setInputFiles("#res-b", `${REF}/capacidad21_reales`);
await bajar("#restar-ejecutar", "resta.zip");
// Entropía y lote sobre los resultados abiertos (los simulados)
await bajar("#entropia-ejecutar", "entropia.csv");
fs.writeFileSync(`${SAL}/lote.csv`, "cabecera\nent;sal;1;60;_;3-1\nent;sal;0;_;_;_;_;_;_;_;_;_;4\n");
await page.setInputFiles("#lote-fichero", `${SAL}/lote.csv`);
await bajar("#lote-ejecutar", "lote.zip");
await page.screenshot({ path: `${SAL}/herramientas.png` });
console.log("errores:", errores);
await browser.close();
