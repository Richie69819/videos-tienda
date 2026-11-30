# Cajas de Funko desde el celular

Dos caminos. El primero es para editar a mano lo que ya tienes. El segundo es
para no volver a abrir Photoshop por una caja.

---

## Camino 1 — abrir el pliego en el telefono

Un pliego de caja es un archivo grande (4800 x 3273 px, CMYK, 8 MB) con capas
que hay que mover con precision. En el movil eso es incomodo en cualquier app.
Aun asi, las opciones reales, en orden de utilidad:

| | Abre PSD con capas | Costo | En el movil |
|---|---|---|---|
| **Photoshop movil** (app de Adobe) | si, con capas y mascaras | gratis el nivel basico; premium con plan | hecho para dedo, el mas comodo |
| **Photopea** (photopea.com) | si, y tambien guarda PSD | gratis con anuncios, sin cuenta | la interfaz de escritorio apretada; para un cambio rapido va |
| **Canva** | no: su importador aplana casi todo | gratis con limites | comodo, pero el troquel no sobrevive |

Photoshop movil salio para iPhone en febrero de 2025 y despues para Android
(pide Android 11 y 6 GB de RAM). El nivel gratuito incluye capas y mascaras y
guarda en PSD; lo premium va con el plan Photoshop Mobile & Web. Confirma el
precio en la tienda de apps antes de pagar.

Tres cosas que salvan el rato con un pliego:

- **Pon el telefono horizontal.** La barra de capas vive a la derecha y en
  vertical no cabe.
- **Las fuentes.** Photopea no tiene las tuyas instaladas: si el pliego usa una
  condensada y no esta, la sustituye y los textos se recorren. Sube el `.ttf`
  con `File > Open` una vez y la reconoce en esa sesion.
- **Archivos pesados se atoran.** Un pliego con muchos objetos inteligentes pone
  lenta la pestana. Guarda una version con solo las capas que de verdad cambias.

Para una caja suelta esto alcanza. Para un pedido de varias, el camino 2 te
ahorra la tarde.

---

## Camino 2 — que la caja se arme sola

`scripts/caja.py` toma el pliego en blanco y le pone encima lo unico que cambia:
la figura, el nombre, el numero y la frase. Lo fijo (globos POP!, el QR, la
advertencia, el troquel) ya viene en el pliego y no se toca.

### a) Pidiendoselo a Claude desde el movil

Lo mas rapido: abre Claude Code en el telefono, adjunta el render del personaje
(PNG con fondo transparente) y escribe algo como *"caja para LUIS, numero 30,
que diga Felices 30 LUIS"*. La skill ya sabe que eso es el Flujo F.

### b) Con la accion de GitHub (sin Claude, sin computadora)

1. En la app o el navegador de GitHub, entra a la carpeta `entradas/`, boton
   **Add file > Upload files**, y sube el PNG del personaje.
2. Pestana **Actions > Cajas de Funko > Run workflow**.
3. Llena los campos: `figura` es `entradas/loquesubiste.png`, luego nombre,
   numero y frase.
4. Al terminar, el pliego queda commiteado en `cajas/` (PNG y PDF) y tambien
   como artefacto `.zip`. El PDF es el que va a la imprenta.

Para varias cajas de un tiron, deja `nombre` vacio y sube un
`entradas/pedidos.json` con la lista (el formato esta en SKILL.md, Flujo F).

---

## Cuadrar las posiciones

Si algo sale corrido, **no se toca el codigo**: todo vive en
`assets/caja/caja.json`, en pixeles del pliego de 4800 x 3273 (300 px = 25.4 mm).

```
python scripts/caja.py --figura render.png --nombre PRUEBA --numero 1 --revisar --out pruebas/
```

Eso dibuja encima el hueco de cada pieza: rojo las figuras y las cabezas, azul
los discos del numero. Se mueve el numero en el JSON y se vuelve a correr.

| Lo que quieres mover | Donde |
|---|---|
| Figura en un panel | `figura.<panel>.caja` |
| Que la figura se corte contra el borde | `figura.<panel>.recorte` |
| Cuanto de la figura se usa como cabeza | `cabeza.<lugar>.recorte_alto` |
| Nombre (posicion, tamano, giro) | `nombre[]` |
| Discos del numero | `numero[]` y `proporcion_digito` |
| Frase del frente | `frase` |
| Tipografia | `fuente` + el `.ttf` en `assets/fonts/` |

## De donde salio el pliego en blanco

No habia PSD a la mano, asi que se fabrico a partir de una caja ya terminada con
`scripts/plantilla_base.py`: borra lo variable y conserva lo fijo. Casi todo el
fondo es plano y sale exacto; la excepcion es el frente, donde detras de la
figura hay un degradado que se **reconstruye por ajuste** (error medio de 5 sobre
255, invisible a simple vista pero no identico).

Si aparece el PSD original, exporta el pliego con las capas variables ocultas,
guardalo como `assets/caja/plantilla-base.png` a 300 dpi y todo lo demas sigue
funcionando igual, ya sin aproximacion.
