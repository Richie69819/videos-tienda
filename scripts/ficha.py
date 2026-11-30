"""Ficha de producto: la plantilla de Photoshop, pero que se llena sola.

Una ficha es la imagen fija que vende: foto del producto, nombre, por que
conviene y cuanto cuesta. En Photoshop eso son 6 capas que hay que mover a mano
cada vez. Aqui se pasan como texto y la composicion la calcula el script, asi
que 20 productos salen en un comando y todos quedan alineados igual.

Se dibuja con Pillow (sin FFmpeg): corre en cualquier maquina con Python y
tambien dentro de una GitHub Action, que es lo que permite dispararlo desde el
celular.

Formatos:
    feed      1080x1350  el que mas superficie ocupa en el feed de Instagram
    cuadrado  1080x1080  catalogo, Marketplace, miniatura de tienda
    story     1080x1920  historia; respeta la zona segura de la interfaz

Uso:
    python ficha.py --imagen fotos/anillo.jpg --nombre "Anillo dona" \
        --precio "$149" --bullets "PETG resistente||Se imprime por pedido" \
        --etiqueta "Envio gratis" --url michilab.store --out fichas/

    python ficha.py --lote productos.json --formato todos --out fichas/
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from common import CREMA, NARANJA, OLIVO, W, die, ensure_dir, fonts_dir

# --------------------------------------------------------------------------- #
# Geometria
# --------------------------------------------------------------------------- #
# Todos los formatos miden 1080 de ancho, asi que las tipografias se definen una
# sola vez y lo que cambia entre formatos es cuanto alto le sobra a la foto.
FORMATOS = {
    "feed":     {"alto": 1350, "arriba": 0,   "abajo": 0},
    "cuadrado": {"alto": 1080, "arriba": 0,   "abajo": 0},
    # La interfaz de las historias tapa ~210 px arriba y ~420 abajo.
    "story":    {"alto": 1920, "arriba": 210, "abajo": 420},
}

MARGEN = 64          # aire lateral de toda la pieza
PAD = 46             # separacion entre bloques
ALTO_PIE = 112       # barra inferior con la direccion
MIN_FOTO = 360       # si la foto queda mas chica que esto, se encoge el texto
RADIO = 34           # esquinas redondeadas de la tarjeta de foto

TAM = {              # tamanos base (se multiplican por la escala del bloque)
    "nombre": 78,
    "bullet": 42,
    "precio": 104,
    "etiqueta": 34,
    "url": 42,
}


def _rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mezclar(a: tuple, b: tuple, peso: float) -> tuple:
    """Interpola dos colores. Sirve para filos tenues sobre un lienzo sin alfa."""
    return tuple(int(round(ca + (cb - ca) * peso)) for ca, cb in zip(a, b))


def _fuente(tam: int, archivo: str = "Montserrat-Bold.ttf"):
    ruta = fonts_dir() / archivo
    if ruta.exists():
        return ImageFont.truetype(str(ruta), max(8, int(tam)))
    return ImageFont.load_default()


def _medir(d, texto: str, fuente) -> tuple:
    caja = d.textbbox((0, 0), texto, font=fuente)
    return caja[2] - caja[0], caja[3] - caja[1], caja[0], caja[1]


def _envolver(d, texto: str, fuente, ancho_max: int) -> list:
    """Parte el texto en lineas que caben en ancho_max. Nunca corta palabras."""
    lineas, actual = [], ""
    for palabra in texto.split():
        prueba = f"{actual} {palabra}".strip()
        if _medir(d, prueba, fuente)[0] <= ancho_max or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


def _ajustar(d, texto: str, archivo: str, tam: int, ancho_max: int,
             max_lineas: int, minimo: int = 40) -> tuple:
    """Baja el tamano hasta que el texto quepa en max_lineas. Devuelve (fuente, lineas)."""
    while tam >= minimo:
        fuente = _fuente(tam, archivo)
        lineas = _envolver(d, texto, fuente, ancho_max)
        if len(lineas) <= max_lineas:
            return fuente, lineas
        tam -= 4
    fuente = _fuente(minimo, archivo)
    return fuente, _envolver(d, texto, fuente, ancho_max)[:max_lineas]


def _cubrir(img: Image.Image, ancho: int, alto: int) -> Image.Image:
    """Escala y recorta al centro para llenar ancho x alto sin deformar (object-fit: cover)."""
    escala = max(ancho / img.width, alto / img.height)
    nuevo = (max(1, int(img.width * escala + 0.5)), max(1, int(img.height * escala + 0.5)))
    img = img.resize(nuevo, Image.LANCZOS)
    x = (img.width - ancho) // 2
    y = (img.height - alto) // 2
    return img.crop((x, y, x + ancho, y + alto))


def _redondear(img: Image.Image, radio: int) -> Image.Image:
    mascara = Image.new("L", img.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, img.width - 1, img.height - 1],
                                              radius=radio, fill=255)
    salida = img.convert("RGBA")
    salida.putalpha(mascara)
    return salida


def slug(texto: str) -> str:
    """Nombre de archivo seguro a partir del nombre del producto."""
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    plano = re.sub(r"[^a-zA-Z0-9]+", "-", plano).strip("-").lower()
    return plano or "ficha"


# --------------------------------------------------------------------------- #
# Composicion
# --------------------------------------------------------------------------- #
def dibujar(imagen: Path, nombre: str, precio: str = "", bullets: list | None = None,
            etiqueta: str = "", url: str = "", formato: str = "feed",
            fondo: str = "crema") -> Image.Image:
    """Devuelve la ficha como imagen RGB lista para exportar."""
    if formato not in FORMATOS:
        die(f"formato desconocido: {formato}. Usa uno de: {', '.join(FORMATOS)}")
    bullets = [b for b in (bullets or []) if b]
    geo = FORMATOS[formato]
    H = geo["alto"]

    claro = fondo == "crema"
    col_fondo = _rgb(CREMA) if claro else _rgb(OLIVO)
    col_texto = _rgb(OLIVO) if claro else _rgb(CREMA)
    col_pie_fondo = _rgb(OLIVO) if claro else _rgb(CREMA)
    col_pie_texto = _rgb(CREMA) if claro else _rgb(OLIVO)
    naranja = _rgb(NARANJA)

    lienzo = Image.new("RGB", (W, H), col_fondo)
    d = ImageDraw.Draw(lienzo)
    ancho_texto = W - 2 * MARGEN

    # --- 1. Medir el bloque de texto, encogiendolo si la foto se queda sin aire --
    for paso in range(8):
        escala = 1.0 - paso * 0.05
        f_nombre, l_nombre = _ajustar(d, nombre, "Montserrat-Bold.ttf",
                                      int(TAM["nombre"] * escala), ancho_texto, 2,
                                      minimo=int(44 * escala))
        f_bullet = _fuente(int(TAM["bullet"] * escala), "Inter-Bold.ttf")
        f_precio = _fuente(int(TAM["precio"] * escala))

        alto_nombre = int(len(l_nombre) * f_nombre.size * 1.22)
        alto_bullets = int(len(bullets) * f_bullet.size * 1.62) if bullets else 0
        alto_precio = int(f_precio.size * 1.18) if precio else 0

        h_texto = alto_nombre
        if alto_bullets:
            h_texto += int(PAD * 0.6) + alto_bullets
        if alto_precio:
            h_texto += int(PAD * 0.7) + alto_precio

        y_pie = H - geo["abajo"] - (ALTO_PIE if url else 0)
        y_texto = y_pie - (PAD if url else MARGEN) - h_texto
        foto_y0 = geo["arriba"] + MARGEN
        foto_h = int(y_texto - PAD - foto_y0)
        if foto_h >= MIN_FOTO:
            break

    # --- 2. Tarjeta de foto -------------------------------------------------- #
    ruta = Path(imagen)
    if not ruta.exists():
        die(f"no existe la foto: {ruta}")
    try:
        foto = Image.open(ruta).convert("RGB")
    except Exception as exc:                                  # noqa: BLE001
        die(f"no pude abrir la foto {ruta}: {exc}")
    foto_w = W - 2 * MARGEN
    tarjeta = _redondear(_cubrir(foto, foto_w, foto_h), RADIO)
    lienzo.paste(tarjeta, (MARGEN, int(foto_y0)), tarjeta)

    # Filo tenue: separa la foto del fondo cuando el producto sale sobre blanco
    d.rounded_rectangle([MARGEN, int(foto_y0), MARGEN + foto_w - 1, int(foto_y0) + foto_h - 1],
                        radius=RADIO, outline=_mezclar(col_fondo, col_texto, 0.20), width=2)

    # --- 3. Etiqueta sobre la foto ------------------------------------------ #
    if etiqueta:
        f_etq = _fuente(TAM["etiqueta"])
        txt = etiqueta.upper()
        tw, th, ox, oy = _medir(d, txt, f_etq)
        pad_x, pad_y = 30, 18
        ex, ey = MARGEN + 26, int(foto_y0) + 26
        d.rounded_rectangle([ex, ey, ex + tw + 2 * pad_x, ey + th + 2 * pad_y],
                            radius=16, fill=naranja)
        d.text((ex + pad_x - ox, ey + pad_y - oy), txt, font=f_etq, fill=_rgb(CREMA))

    # --- 4. Nombre ----------------------------------------------------------- #
    y = int(y_texto)
    for linea in l_nombre:
        _, _, ox, oy = _medir(d, linea, f_nombre)
        d.text((MARGEN - ox, y - oy), linea, font=f_nombre, fill=col_texto)
        y += int(f_nombre.size * 1.22)

    # --- 5. Bullets: lo que el cliente pregunta antes de comprar ------------- #
    if bullets:
        y += int(PAD * 0.6)
        paso = int(f_bullet.size * 1.62)
        for texto in bullets:
            r = max(5, int(f_bullet.size * 0.14))
            cy = y + f_bullet.size * 0.44
            d.ellipse([MARGEN, cy - r, MARGEN + 2 * r, cy + r], fill=naranja)
            linea = _envolver(d, texto, f_bullet, ancho_texto - (4 * r + 22))[0]
            _, _, ox, oy = _medir(d, linea, f_bullet)
            d.text((MARGEN + 4 * r + 22 - ox, y - oy), linea, font=f_bullet, fill=col_texto)
            y += paso

    # --- 6. Precio: el dato que decide, en el color de acento ---------------- #
    if precio:
        y += int(PAD * 0.7)
        _, _, ox, oy = _medir(d, precio, f_precio)
        d.text((MARGEN - ox, y - oy), precio, font=f_precio, fill=naranja)

    # --- 7. Pie con la direccion -------------------------------------------- #
    if url:
        # Sangra hasta el borde: en story la zona segura deja 420 px que la
        # interfaz tapa, y cortar la barra ahi dejaria una franja vacia.
        d.rectangle([0, int(y_pie), W, H], fill=col_pie_fondo)
        f_url = _fuente(TAM["url"])
        tw, th, ox, oy = _medir(d, url, f_url)
        d.text(((W - tw) / 2 - ox, int(y_pie) + (ALTO_PIE - th) / 2 - oy),
               url, font=f_url, fill=col_pie_texto)

    return lienzo


def una(item: dict, formatos: list, salida: Path, url: str, fondo: str,
        calidad: int = 92) -> list:
    """Renderiza un producto en todos los formatos pedidos. Devuelve las rutas."""
    nombre = (item.get("nombre") or "").strip()
    if not nombre:
        die("cada producto necesita 'nombre'")
    if not item.get("imagen"):
        die(f"'{nombre}' no trae 'imagen'")

    bullets = item.get("bullets") or []
    if isinstance(bullets, str):
        bullets = [b.strip() for b in bullets.split("||") if b.strip()]

    hechas = []
    for formato in formatos:
        img = dibujar(
            imagen=item["imagen"],
            nombre=nombre,
            precio=str(item.get("precio") or ""),
            bullets=bullets,
            etiqueta=item.get("etiqueta") or "",
            url=item.get("url") or url,
            formato=formato,
            fondo=item.get("fondo") or fondo,
        )
        sufijo = f"-{formato}" if len(formatos) > 1 else ""
        destino = salida / f"{slug(nombre)}{sufijo}.jpg"
        img.save(destino, "JPEG", quality=calidad, subsampling=0, optimize=True)
        print(f"  {destino}  ({img.width}x{img.height})")
        hechas.append(destino)
    return hechas


def main():
    p = argparse.ArgumentParser(
        description="Ficha de producto 1080 px: foto, nombre, bullets, precio y direccion.")
    p.add_argument("--lote", help="JSON con una lista de productos (en vez de las banderas)")
    p.add_argument("--imagen", help="foto del producto")
    p.add_argument("--nombre", help="nombre del producto")
    p.add_argument("--precio", default="", help='por ejemplo "$149"')
    p.add_argument("--bullets", default="",
                   help='hasta 3, separados por || ("PETG resistente||Envio gratis")')
    p.add_argument("--etiqueta", default="", help='sello naranja sobre la foto ("Nuevo")')
    p.add_argument("--url", default="michilab.store", help="direccion del pie")
    p.add_argument("--formato", default="feed",
                   help="feed | cuadrado | story | todos (o varios con coma)")
    p.add_argument("--fondo", default="crema", choices=["crema", "olivo"])
    p.add_argument("--calidad", type=int, default=92, help="calidad JPEG (default 92)")
    p.add_argument("--out", default="fichas", help="carpeta de salida")
    args = p.parse_args()

    if args.formato == "todos":
        formatos = list(FORMATOS)
    else:
        formatos = [f.strip() for f in args.formato.split(",") if f.strip()]
    for f in formatos:
        if f not in FORMATOS:
            die(f"formato desconocido: {f}. Usa uno de: {', '.join(FORMATOS)}, todos")

    salida = ensure_dir(args.out)

    if args.lote:
        ruta = Path(args.lote)
        if not ruta.exists():
            die(f"no existe el lote: {ruta}")
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            die(f"el lote no es JSON valido ({exc})")
        if isinstance(datos, dict):
            datos = datos.get("productos") or [datos]
        if not isinstance(datos, list) or not datos:
            die("el lote debe ser una lista de productos")
        print(f"Lote: {len(datos)} productos x {len(formatos)} formato(s)")
        total = 0
        for item in datos:
            total += len(una(item, formatos, salida, args.url, args.fondo, args.calidad))
        print(f"Listo: {total} imagenes en {salida}")
        return

    if not args.imagen or not args.nombre:
        die("pasa --imagen y --nombre, o un --lote con la lista de productos")

    una({"imagen": args.imagen, "nombre": args.nombre, "precio": args.precio,
         "bullets": args.bullets, "etiqueta": args.etiqueta},
        formatos, salida, args.url, args.fondo, args.calidad)
    print(f"Listo en {salida}")


if __name__ == "__main__":
    main()
