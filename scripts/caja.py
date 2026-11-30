"""Caja de Funko custom: la plantilla de Photoshop, llenada sola.

Toma el pliego en blanco (assets/caja/plantilla-base.png, 4800x3273 a 300 dpi,
40.64 x 27.70 cm) y le pone encima lo unico que cambia de un pedido a otro:

    la figura    render con fondo transparente; va en 3 paneles de cuerpo
                 entero y en 2 recortes de cabeza, todos sacados del mismo PNG
    el nombre    en el panel lateral, vertical en el costado y en la trasera
    el numero    dentro de los 4 discos
    la frase     la linea grande del frente

Lo que no cambia (globos POP!, el QR, la advertencia, el troquel) ya viene en el
pliego base y no se toca.

Salida: PNG de 300 dpi y PDF del tamano fisico exacto, listo para imprenta.

Uso:
    python caja.py --figura mary.png --nombre MARY --numero 50 \
        --frase "Felices primeros 50 MARY" --out cajas/

    python caja.py --lote pedidos.json --out cajas/
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from common import die, ensure_dir, fonts_dir, skill_root

Image.MAX_IMAGE_PIXELS = None

BLANCO = (255, 255, 255)
NEGRO = (17, 18, 17)


# --------------------------------------------------------------------------- #
# Utilidades
# --------------------------------------------------------------------------- #
def cargar_config(ruta: Path | None = None) -> dict:
    p = Path(ruta) if ruta else skill_root() / "assets" / "caja" / "caja.json"
    if not p.exists():
        die(f"no encuentro la configuracion de la caja: {p}")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        die(f"{p} no es JSON valido ({exc})")


def slug(texto: str) -> str:
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "-", plano).strip("-").lower() or "caja"


def _fuente(archivo: str, tam: int):
    ruta = fonts_dir() / archivo
    if not ruta.exists():
        die(f"falta la tipografia {ruta}")
    return ImageFont.truetype(str(ruta), max(6, int(tam)))


def _por_versal(archivo: str, versal: int, grosor: int):
    """Devuelve la fuente cuyo alto de versal (la 'H') mide lo pedido."""
    objetivo = max(4, versal - 2 * grosor)
    tam = 8
    while tam < 800:
        f = _fuente(archivo, tam)
        bb = f.getbbox("H")
        if (bb[3] - bb[1]) >= objetivo:
            return f
        tam += 1
    return _fuente(archivo, tam)


def _texto(lienzo: Image.Image, txt: str, centro, versal: int, color, archivo: str,
           grosor: int = 0, track: int = 0, giro: int = 0, largo_max: int = 0):
    """Dibuja texto centrado en 'centro', con tracking y engrose opcional.

    Con 'largo_max' el cuerpo se encoge hasta que el renglon cabe: un nombre
    largo no se sale del panel ni se encima con el disco del numero."""
    if not txt:
        return
    m = ImageDraw.Draw(Image.new("L", (1, 1)))
    f = _por_versal(archivo, versal, grosor)
    if largo_max:
        for _ in range(40):
            largo = sum(m.textlength(c, font=f) for c in txt) + track * max(0, len(txt) - 1)
            if largo <= largo_max or versal <= 10:
                break
            versal = max(10, int(versal * min(0.94, largo_max / largo)))
            track = max(0, int(track * 0.94))
            f = _por_versal(archivo, versal, grosor)
    ancho = sum(m.textlength(c, font=f) for c in txt) + track * max(0, len(txt) - 1) + 2 * grosor
    alto = versal + 4 * grosor + 20

    capa = Image.new("RGBA", (int(ancho) + 40, int(alto) + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    bb = f.getbbox("H")
    x, y = 20 + grosor, 20 + grosor - bb[1]
    for ch in txt:
        d.text((x, y), ch, font=f, fill=color + (255,),
               stroke_width=grosor, stroke_fill=color + (255,))
        x += m.textlength(ch, font=f) + track

    rec = capa.getbbox()
    if rec is None:
        return
    capa = capa.crop(rec)
    if giro:
        capa = capa.rotate(giro, expand=True, resample=Image.BICUBIC)
    lienzo.alpha_composite(capa, (int(centro[0] - capa.width / 2),
                                  int(centro[1] - capa.height / 2)))


def _encajar(fig: Image.Image, caja, anclaje: str = "abajo") -> tuple:
    """Escala la figura para que quepa entera en la caja. Devuelve (img, x, y)."""
    x0, y0, x1, y1 = caja
    cw, ch = x1 - x0, y1 - y0
    esc = min(cw / fig.width, ch / fig.height)
    nw, nh = max(1, int(fig.width * esc)), max(1, int(fig.height * esc))
    fig = fig.resize((nw, nh), Image.LANCZOS)
    x = x0 + (cw - nw) // 2
    y = y1 - nh if anclaje == "abajo" else y0 + (ch - nh) // 2
    return fig, x, y


def _pegar(hoja: Image.Image, img: Image.Image, x: int, y: int, recorte=None):
    """Pega la pieza. Con 'recorte', lo que se salga de ese rectangulo no se dibuja:
    asi la figura del frente queda cortada por el borde del panel, como en el original."""
    if recorte:
        rx0, ry0, rx1, ry1 = recorte
        nx0, ny0 = max(x, rx0), max(y, ry0)
        nx1, ny1 = min(x + img.width, rx1), min(y + img.height, ry1)
        if nx1 <= nx0 or ny1 <= ny0:
            return
        img = img.crop((nx0 - x, ny0 - y, nx1 - x, ny1 - y))
        x, y = nx0, ny0
    hoja.alpha_composite(img, (int(x), int(y)))


def _recortar_cabeza(fig: Image.Image, fraccion: float) -> Image.Image:
    """La parte de arriba de la figura: la cabeza, sin tener que subir otro PNG."""
    rec = fig.getbbox()
    if rec is None:
        die("el PNG de la figura esta vacio o no tiene transparencia")
    x0, y0, x1, y1 = rec
    alto = int((y1 - y0) * fraccion)
    cab = fig.crop((x0, y0, x1, y0 + alto))
    rec2 = cab.getbbox()
    return cab.crop(rec2) if rec2 else cab


# --------------------------------------------------------------------------- #
# Composicion
# --------------------------------------------------------------------------- #
def componer(cfg: dict, figura: Path, nombre: str, numero: str, frase: str) -> Image.Image:
    base_p = skill_root() / cfg["base"]
    if not base_p.exists():
        die(f"no encuentro el pliego base: {base_p}")
    hoja = Image.open(base_p).convert("RGBA")

    fig_p = Path(figura)
    if not fig_p.exists():
        die(f"no existe el PNG de la figura: {fig_p}")
    fig = Image.open(fig_p).convert("RGBA")
    if fig.getchannel("A").getextrema()[0] == 255:
        print("  aviso: el PNG no trae transparencia; se vera el fondo cuadrado")
    rec = fig.getbbox()
    if rec:
        fig = fig.crop(rec)

    arch, grosor = cfg["fuente"], int(cfg.get("grosor_extra", 0))
    col = {"blanco": BLANCO, "negro": NEGRO}

    for datos in cfg["figura"].values():
        img, x, y = _encajar(fig, datos["caja"], datos.get("anclaje", "abajo"))
        _pegar(hoja, img, x, y, datos.get("recorte"))

    for datos in cfg["cabeza"].values():
        cab = _recortar_cabeza(fig, float(datos.get("recorte_alto", 0.4)))
        img, x, y = _encajar(cab, datos["caja"], datos.get("anclaje", "abajo"))
        _pegar(hoja, img, x, y, datos.get("recorte"))

    for n in cfg["nombre"]:
        _texto(hoja, nombre.upper(), n["centro"], n["versal"], col[n["color"]], arch,
               grosor, int(n.get("track", 0)), int(n.get("giro", 0)),
               int(n.get("largo_max", 0)))

    prop = float(cfg.get("proporcion_digito", 0.58))
    for c in cfg["numero"]:
        _texto(hoja, str(numero), c["centro"], int(c["diametro"] * prop), BLANCO, arch,
               grosor, 0, 0)

    fr = cfg["frase"]
    lineas = _partir(frase.upper(), arch, fr, grosor)
    n = len(lineas)
    y0 = fr["centro"][1] - (n - 1) * fr["interlinea"] / 2
    for i, ln in enumerate(lineas):
        _texto(hoja, ln, (fr["centro"][0], y0 + i * fr["interlinea"]),
               fr["versal"], col[fr["color"]], arch, grosor, int(fr.get("track", 0)))

    return hoja.convert("RGB")


def _partir(txt: str, arch: str, fr: dict, grosor: int) -> list:
    """Parte la frase en lineas que caben a lo ancho de la barra."""
    if not txt:
        return []
    f = _por_versal(arch, fr["versal"], grosor)
    m = ImageDraw.Draw(Image.new("L", (1, 1)))
    track = int(fr.get("track", 0))
    mide = lambda s: sum(m.textlength(c, font=f) for c in s) + track * max(0, len(s) - 1)

    lineas, actual = [], ""
    for p in txt.split():
        pr = f"{actual} {p}".strip()
        if mide(pr) <= fr["ancho_max"] or not actual:
            actual = pr
        else:
            lineas.append(actual); actual = p
    if actual:
        lineas.append(actual)
    maxl = int(fr.get("max_lineas", 2))
    if len(lineas) > maxl:
        print(f"  aviso: la frase no cabe en {maxl} lineas; se recorta")
        lineas = lineas[:maxl]
    return lineas


def guardar(hoja: Image.Image, destino: Path, dpi: int):
    destino.parent.mkdir(parents=True, exist_ok=True)
    png = destino.with_suffix(".png")
    hoja.save(png, "PNG", dpi=(dpi, dpi))
    pdf = destino.with_suffix(".pdf")
    hoja.save(pdf, "PDF", resolution=dpi)
    cm = (hoja.width / dpi * 2.54, hoja.height / dpi * 2.54)
    print(f"  {png}")
    print(f"  {pdf}   ({cm[0]:.2f} x {cm[1]:.2f} cm a {dpi} dpi)")


def main():
    p = argparse.ArgumentParser(description="Pliego de caja de Funko custom, listo para imprimir.")
    p.add_argument("--lote", help="JSON con varios pedidos")
    p.add_argument("--figura", help="PNG del personaje, con fondo transparente")
    p.add_argument("--nombre", help="el nombre que va en la caja")
    p.add_argument("--numero", default="", help="el numero del disco, p.ej. 50")
    p.add_argument("--frase", default="", help="la linea grande del frente")
    p.add_argument("--config", help="otro caja.json (por defecto el de assets/caja/)")
    p.add_argument("--out", default="cajas", help="carpeta de salida")
    p.add_argument("--revisar", action="store_true",
                   help="dibuja encima las cajas de cada hueco, para cuadrar posiciones")
    args = p.parse_args()

    cfg = cargar_config(args.config)
    salida = ensure_dir(args.out)

    pedidos = []
    if args.lote:
        rp = Path(args.lote)
        if not rp.exists():
            die(f"no existe el lote: {rp}")
        try:
            datos = json.loads(rp.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            die(f"el lote no es JSON valido ({exc})")
        pedidos = datos if isinstance(datos, list) else [datos]
    else:
        if not args.figura or not args.nombre:
            die("pasa --figura y --nombre, o un --lote con la lista de pedidos")
        pedidos = [{"figura": args.figura, "nombre": args.nombre,
                    "numero": args.numero, "frase": args.frase}]

    print(f"{len(pedidos)} caja(s)")
    for ped in pedidos:
        if not ped.get("figura") or not ped.get("nombre"):
            die("cada pedido necesita 'figura' y 'nombre'")
        hoja = componer(cfg, ped["figura"], ped["nombre"],
                        str(ped.get("numero", "")), ped.get("frase", ""))
        if args.revisar:
            d = ImageDraw.Draw(hoja)
            for grupo in ("figura", "cabeza"):
                for datos in cfg[grupo].values():
                    d.rectangle(datos["caja"], outline=(255, 0, 0), width=8)
            for c in cfg["numero"]:
                r = c["diametro"] / 2
                d.ellipse([c["centro"][0]-r, c["centro"][1]-r,
                           c["centro"][0]+r, c["centro"][1]+r], outline=(0, 170, 255), width=8)
        guardar(hoja, salida / slug(ped["nombre"]), int(cfg.get("dpi", 300)))
    print(f"Listo en {salida}")


if __name__ == "__main__":
    main()
