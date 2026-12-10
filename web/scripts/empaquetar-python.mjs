// Empaqueta el paquete Python bicicore en public/bicicore.zip para cargarlo en Pyodide.
import { zipSync } from "fflate";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const raiz = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const src = path.join(raiz, "bicicore");
const ficheros = {};
for (const f of fs.readdirSync(src).sort()) {
  if (f.endsWith(".py")) ficheros["bicicore/" + f] = [fs.readFileSync(path.join(src, f)), { mtime: new Date(2024, 0, 1) }];
}
fs.mkdirSync(path.join(raiz, "web", "public"), { recursive: true });
fs.writeFileSync(path.join(raiz, "web", "public", "bicicore.zip"), zipSync(ficheros, { level: 9 }));
console.log(`bicicore.zip: ${Object.keys(ficheros).length} ficheros`);
