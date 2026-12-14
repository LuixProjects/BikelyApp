// Prueba del flujo completo (carga, simular, popup, mapas, panel, aviso 60 y ventanas flotantes). Requiere servir dist-local en :8123 y datos locales.
import { chromium } from "playwright";
import zlib from "node:zlib";
const b = await chromium.launch({ channel: "chrome" });
const p = await b.newPage({ viewport: { width: 1440, height: 900 }, locale: "es-ES" });
const errs=[]; p.on("console", (m) => { if (m.type()==="error" && !/TUNNEL|tile/.test(m.text())) errs.push(m.text().slice(0,200)); });
p.on("pageerror", (e) => console.log("pageerror", e.message));
// teselas de prueba: PNG 256x256 beige (el sandbox no llega a OpenStreetMap)
const crc = (buf) => { let c, t = []; for (let n = 0; n < 256; n++) { c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } let x = 0xffffffff; for (const v of buf) x = t[(x ^ v) & 255] ^ (x >>> 8); return (x ^ 0xffffffff) >>> 0; };
const chunk = (tipo, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(tipo), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(256, 0); ihdr.writeUInt32BE(256, 4); ihdr[8] = 8; ihdr[9] = 2;
const raw = Buffer.alloc(256 * (1 + 768)); for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) { const o = y * 769 + 1 + x * 3; const g = (x % 64 === 0 || y % 64 === 0) ? 200 : 235; raw[o] = g; raw[o + 1] = g; raw[o + 2] = g - 10; }
const png = Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", zlib.deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
await p.route("https://tile.openstreetmap.org/**", (r) => r.fulfill({ status: 200, contentType: "image/png", body: png }));

await p.goto("http://localhost:8123/");
// 1) pantalla de carga con porcentaje
await p.waitForSelector("#ocupado:not([hidden])", { timeout: 5000 });
const pcts = new Set();
for (let i = 0; i < 40 && !(await p.$("#ocupado[hidden]")); i++) { pcts.add(await p.textContent("#ocupado-pct")); await p.waitForTimeout(250); }
console.log("porcentajes vistos al cargar:", [...pcts].slice(0, 8).join(" "));
await p.waitForSelector(".estado-py.listo");
await p.waitForSelector("#ocupado", { state: "hidden" });
console.log("pestañas:", (await p.$$eval(".pestanas button", (bs) => bs.map((x) => x.textContent))).join(" | "), "| vista activa simular:", await p.isVisible("#vista-simular"));
// 2) simular -> popup
await p.setInputFiles("#sim-carpeta", "/home/user/work/legacy/Datos/Marzo_Euclideo");
await p.fill("#sim-dias", "1;2;3");
await p.click("#sim-ejecutar");
await p.waitForSelector("#ocupado:not([hidden])");
await p.waitForTimeout(3000);
console.log("durante la simulación:", await p.textContent("#ocupado-pct"), await p.textContent("#ocupado-texto"));
await p.waitForSelector("#dlg-simulado[open]", { timeout: 300000 });
await p.screenshot({ path: "/tmp/f1_popup.png" });
console.log("popup:", (await p.textContent("#dlg-simulado h2")));
await p.click("#dlg-simulado button[value=analizar]");
await p.waitForSelector("body.con-datos"); await p.waitForSelector("#ocupado", { state: "hidden", timeout: 120000 });
console.log("analizar visible:", await p.isVisible("#vista-analizar"), "| ficheros listados:", await p.$$eval("#lista-ficheros div", (d) => d.length));
await p.click("details.subdetalle summary");
const [dl] = await Promise.all([p.waitForEvent("download", {timeout: 8000}).catch(e => (console.log("sin descarga; errs:", errs), {suggestedFilename: () => "NINGUNA"})), p.click("#lista-ficheros div button")]);
console.log("descarga fichero:", dl.suggestedFilename());
// 3) voronoi: valor al pasar por el área, sin pulsar la estación
await p.selectOption("#tipo-mapa", "voronoi");
await p.fill("#tiempo", "40"); await p.dispatchEvent("#tiempo", "input");
await p.waitForTimeout(3000);
const pos = async (i) => p.evaluate((i) => { const m = window.__bici.mapa1; const e = m.estaciones[i]; const r = m.map.getCanvas().getBoundingClientRect(); const q = m.map.project([e.lon, e.lat]); return { x: r.x + q.x, y: r.y + q.y }; }, i);
const e1 = await pos(172);
await p.mouse.move(e1.x + 14, e1.y + 14); await p.mouse.move(e1.x + 15, e1.y + 15);
await p.waitForTimeout(800);
console.log("popup del área (sin tocar la estación):", await p.$$eval(".maplibregl-popup-content", (e) => e.map((x) => x.textContent)));
await p.screenshot({ path: "/tmp/f2_voronoi.png" });
await p.mouse.click(e1.x + 15, e1.y + 15);
await p.waitForTimeout(800);
console.log("selección tras clic en el área:", await p.inputValue("#estaciones"));
// círculos
await p.selectOption("#tipo-mapa", "circulos"); await p.waitForTimeout(2000);
await p.mouse.move(e1.x + 1, e1.y + 1); await p.mouse.move(e1.x, e1.y); await p.waitForTimeout(600);
console.log("popup círculos:", await p.$$eval(".maplibregl-popup-content", (e) => e.map((x) => x.textContent)));
// 4) panel plegable y mapa grande
const anchoAntes = await p.evaluate(() => document.querySelector("#mapa1").getBoundingClientRect().width);
await p.click("#btn-sidebar"); await p.waitForTimeout(600);
const anchoDespues = await p.evaluate(() => document.querySelector("#mapa1").getBoundingClientRect().width);
await p.click("#btn-ampliar"); await p.waitForTimeout(400);
const alto = await p.evaluate(() => document.querySelector("#mapa1").getBoundingClientRect().height);
console.log("ancho mapa:", anchoAntes, "->", anchoDespues, "| alto con mapa grande:", alto, "canvas:", await p.evaluate(() => document.querySelector("#mapa1 canvas").width));
await p.screenshot({ path: "/tmp/f3_grande.png" });
await p.click("#btn-ampliar"); await p.click("#btn-sidebar"); await p.waitForTimeout(500);
// 5) gráfica que necesita 60 -> popup, y ventanas flotantes
await p.selectOption("#tipo-grafica", "media");
await p.waitForSelector("#dlg-60[open]");
console.log("aviso 60:", await p.textContent("#dlg-60-texto"));
await p.screenshot({ path: "/tmp/f4_aviso60.png" });
await p.click("#dlg-60 button[value=si]");
await p.waitForSelector("#grafica .main-svg", { timeout: 60000 });
await p.waitForSelector("#ocupado", { state: "hidden" });
await p.click("#btn-flotante");
await p.selectOption("#tipo-grafica", "acumulada");
await p.waitForTimeout(2500);
await p.click("#btn-flotante");
await p.waitForTimeout(1500);
console.log("ventanas flotantes:", await p.$$eval(".flotante", (f) => f.length), "| delta de los mapas sigue:", await p.inputValue("#delta-nuevo") || "(original)");
const cab = await p.$(".flotante header");
const bx = await cab.boundingBox();
await p.mouse.move(bx.x + 40, bx.y + 8); await p.mouse.down(); await p.mouse.move(bx.x + 340, bx.y + 160, { steps: 5 }); await p.mouse.up();
await p.screenshot({ path: "/tmp/f5_flotantes.png" });
console.log("errores:", errs);
await b.close();
