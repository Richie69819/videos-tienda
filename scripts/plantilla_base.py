"""Fabrica el pliego en blanco a partir de una caja ya terminada.

Sirve cuando no se tiene el PSD original: toma un pliego impreso (el PDF o PNG de
una caja hecha) y borra lo que cambia de un pedido a otro, dejando lo que no.

    se borra      figura (5 lugares), nombre (3), digitos de los 4 discos, frase
    se conserva   globos POP!, el QR, la advertencia legal, el troquel, los
                  textos fijos de la trasera

Las zonas se repintan con el fondo que les toca, que casi siempre es plano
(negro, blanco o el gris del flap). La excepcion es el frente, donde detras de la
figura hay un degradado: ese se reconstruye ajustando un polinomio de segundo
grado a los pixeles limpios del propio archivo.

El resultado es aproximado por definicion. Si algun dia aparece el PSD, exporta
el pliego con las capas variables ocultas y usa ese PNG: sale exacto.

Uso:
    python plantilla_base.py caja-terminada.pdf --out assets/caja/plantilla-base.png
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from common import die, ensure_dir

Image.MAX_IMAGE_PIXELS = None

NEGRO, BLANCO, FLAP = (1, 0, 0), (255, 255, 255), (225, 224, 223)
GRIS_CIRC, NEGRO_CIRC = (110, 101, 99), (17, 18, 17)
VX0, VY0, VX1, VY1 = 1308, 1570, 3091, 2670      # el degradado del frente
FX0, FX1, FY0, FY1 = 1055, 1725, 1500, 3085      # franja del frente a repintar
MEZCLA = 70                                      # fundido contra el original

PLANAS = [   # (x0, y0, x1, y1, color)
    (230, 1800,  815, 2645, NEGRO),     # cuerpo, panel lateral
    (395, 2645,  660, 2750, NEGRO),     # nombre, panel lateral
    (3700, 1765, 4365, 2680, NEGRO),    # cuerpo, panel trasero
    (4120, 1370, 4500, 1440, NEGRO),    # nombre, panel trasero
    (1320, 2740, 2290, 2945, NEGRO),    # frase del frente
    (2495, 2680, 3000, 3090, BLANCO),   # cabeza, panel angosto
    (3085, 1680, 3400, 2580, BLANCO),   # nombre vertical
    (1180,  735, 1740, 1175, FLAP),     # cabeza, flap superior
]
DISCOS = [   # (cx, cy, diametro, color, recuadro donde el disco existe)
    (512,  2825, 205, GRIS_CIRC,  (395, 2715, 640, 2940)),
    (2151, 1404, 238, GRIS_CIRC,  (2020, 1301, 2290, 1517)),
    (4471, 1626, 244, GRIS_CIRC,  (4340, 1495, 4605, 1760)),
    (3229, 2880, 207, NEGRO_CIRC, (3110, 2765, 3350, 3000)),
]


def abrir(ruta: Path, dpi: int) -> Image.Image:
    """Abre PNG/JPG, o rasteriza un PDF a los dpi pedidos."""
    if ruta.suffix.lower() == ".pdf":
        destino = ruta.with_suffix("")
        try:
            subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile",
                            str(ruta), str(destino)], check=True, capture_output=True)
        except FileNotFoundError:
            die("para leer un PDF hace falta 'pdftoppm' (paquete poppler-utils)")
        except subprocess.CalledProcessError as exc:
            die(f"pdftoppm fallo: {exc.stderr.decode(errors='replace')[:300]}")
        ruta = destino.with_suffix(".png")
    return Image.open(ruta).convert("RGB")


def degradado(a: np.ndarray):
    """Ajusta el degradado del frente con los pixeles que la figura no tapa."""
    ys, xs = np.mgrid[VY0:VY1, VX0:VX1]
    sub = a[VY0:VY1, VX0:VX1]
    lum = sub.mean(axis=2)
    limpio = (lum > 38) & (lum < 95) & (xs > 1800)
    if limpio.sum() < 10000:
        die("no encuentro suficiente degradado limpio; revisa que el pliego mida 4800x3273")
    X, Y = xs[limpio].astype(float), ys[limpio].astype(float)
    A = np.column_stack([np.ones_like(X), X, Y, X * X, Y * Y, X * Y])
    coef = [np.linalg.lstsq(A, sub[:, :, c][limpio], rcond=None)[0] for c in range(3)]
    err = float(np.abs(A @ coef[0] - sub[:, :, 0][limpio]).mean())
    XF, YF = xs.astype(float), ys.astype(float)
    AF = np.stack([np.ones_like(XF), XF, YF, XF * XF, YF * YF, XF * YF], axis=-1)
    return np.stack([AF @ coef[c] for c in range(3)], axis=-1).clip(0, 255), err


def main():
    p = argparse.ArgumentParser(description="Pliego en blanco a partir de una caja terminada.")
    p.add_argument("entrada", help="PDF o PNG de una caja ya hecha (4800x3273 a 300 dpi)")
    p.add_argument("--out", default="assets/caja/plantilla-base.png")
    p.add_argument("--dpi", type=int, default=300)
    args = p.parse_args()

    ruta = Path(args.entrada)
    if not ruta.exists():
        die(f"no existe: {ruta}")
    im = abrir(ruta, args.dpi)
    if im.size != (4800, 3273):
        print(f"  aviso: esperaba 4800x3273 y vino {im.size[0]}x{im.size[1]}; "
              "las coordenadas de este script no van a cuadrar")
    a = np.asarray(im).astype(float).copy()

    grad, err = degradado(a)
    print(f"degradado reconstruido, error medio {err:.1f} de 255")

    for x0, y0, x1, y1, col in PLANAS:
        a[y0:y1, x0:x1] = col

    for y in range(FY0, FY1):
        for x in range(FX0, FX1):
            if y >= 2968 and x >= 1600:          # la advertencia legal no se toca
                continue
            if   x < 1113:   c = BLANCO
            elif x <= 1252:  c = NEGRO if y < 2964 else BLANCO
            elif x <= 1307:  c = NEGRO if 2734 <= y < 2964 else BLANCO
            elif y < 1570:   c = NEGRO if y < 1510 else BLANCO
            elif y < VY1:    c = grad[y - VY0, x - VX0]
            elif y < 2734:   c = BLANCO
            elif y < 2964:   c = NEGRO
            else:            c = BLANCO
            if x > FX1 - MEZCLA:                 # fundido: evita la costura vertical
                t = (x - (FX1 - MEZCLA)) / MEZCLA
                c = np.asarray(c, float) * (1 - t) + a[y, x] * t
            a[y, x] = c

    for cx, cy, diam, col, (rx0, ry0, rx1, ry1) in DISCOS:
        r = diam / 2 - 1
        yy, xx = np.mgrid[ry0:ry1, rx0:rx1]
        reg = a[ry0:ry1, rx0:rx1]
        dentro = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
        reg[dentro & (reg.mean(axis=2) > sum(col) / 3 + 12)] = col

    destino = Path(args.out)
    ensure_dir(destino.parent)
    Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(destino, dpi=(args.dpi, args.dpi))
    print(f"{destino}  ({im.width}x{im.height} a {args.dpi} dpi)")


if __name__ == "__main__":
    main()
