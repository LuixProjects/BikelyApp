// Cambio de pestaña desde otros módulos (evita importaciones circulares con main.ts).
let cambiar: (v: string) => void = () => {};
export const registrarCambioDeVista = (f: (v: string) => void) => (cambiar = f);
export const irAVista = (v: string) => cambiar(v);
