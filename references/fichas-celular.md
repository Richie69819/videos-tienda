# Fichas de producto desde el celular

Dos caminos. El primero es para hoy, con los PSD que ya tienes. El segundo es
para no volver a abrir Photoshop para una ficha.

---

## Camino 1 — abrir tus PSD en el telefono

Las tres opciones reales, en orden de utilidad:

| | Abre PSD con capas | Costo | Como se siente en el movil |
|---|---|---|---|
| **Photoshop movil** (app de Adobe) | si, con capas y mascaras | gratis el nivel basico; las funciones premium van con plan de pago | hecho para dedo: es lo mas comodo de los tres |
| **Photopea** (photopea.com, en el navegador) | si, y tambien guarda PSD | gratis con anuncios, sin cuenta | es la interfaz de escritorio apretada en la pantalla; para un cambio rapido va, para mover capas cansa |
| **Canva** | no de verdad: su importador aplana casi todo | gratis con limites | comodisimo, pero la plantilla habria que rehacerla ahi |

Photoshop movil salio para iPhone en febrero de 2025 y para Android despues
(pide Android 11 y 6 GB de RAM). El nivel gratuito incluye capas y mascaras y
guarda en PSD; lo premium va con el plan Photoshop Mobile & Web. Confirma el
precio en la tienda de apps antes de pagar: cambia seguido.

**Si eliges Photoshop movil:** mete los PSD por Creative Cloud desde la
computadora y en el telefono los abres como documentos en la nube. Es la forma
en que menos se rompe nada.

**Si eliges Photopea:** entra a photopea.com desde Chrome o Safari, `File >
Open`, elige el PSD del almacenamiento del telefono. Tres cosas que salvan el rato:

- **Las fuentes.** Photopea no tiene las tuyas instaladas: si el PSD usa
  Montserrat la sustituye y el texto se recorre. Sube el `.ttf` con
  `File > Open` una vez y ya la reconoce en esa sesion.
- **Pon el telefono horizontal.** La barra de capas vive a la derecha y en
  vertical no cabe.
- **PSD pesados se atoran.** Si tu plantilla trae muchos objetos inteligentes,
  la pestana se pone lenta. Guarda una version plana con solo las capas que de
  verdad cambias (foto, nombre, precio) y edita esa.

Honestamente: para dos o tres fichas al mes esto alcanza. Para mas, el camino 2
te ahorra la tarde.

---

## Camino 2 — que la ficha se llene sola

`scripts/ficha.py` dibuja la misma composicion que tu plantilla, pero calculada:
foto, nombre, hasta tres bullets, precio y pie con la direccion, en 1080x1350,
1080x1080 y 1080x1920. Lo que en Photoshop son seis capas que mover, aqui es una
linea de texto, y veinte productos salen en un comando con todo alineado igual.

### a) Pidiendoselo a Claude desde el movil

Lo mas rapido: abre Claude Code en el telefono, adjunta las fotos y escribe algo
como *"hazme las fichas de estos tres productos, $149, $229 y $899"*. La skill ya
sabe que eso es el Flujo E y corre el script.

### b) Con la accion de GitHub (sin Claude, sin computadora)

Sirve cuando solo quieres repetir lo de siempre:

1. En la app o el navegador de GitHub, entra al repo y abre la carpeta
   `entradas/`. Boton **Add file > Upload files** y sube la foto.
2. Pestana **Actions > Fichas de producto > Run workflow**.
3. Llena los campos: `imagen` es `entradas/loquesubiste.jpg`, luego nombre,
   precio, bullets separados por `||`, formato.
4. Al terminar, las imagenes quedan commiteadas en la carpeta `fichas/`. Las
   abres ahi mismo y las guardas al carrete con una pulsacion larga. Tambien
   quedan como artefacto `.zip` si prefieres bajarlas todas juntas.

Para varios productos de una vez, deja `nombre` vacio y sube un
`entradas/productos.json` con la lista (el formato esta en SKILL.md, Flujo E).

---

## Pasar tu plantilla de Photoshop al script

Si quieres que la ficha generada quede **igual** a tu PSD y no solo parecida,
mide estas cosas en Photoshop y se ajustan en `scripts/ficha.py`:

| Lo que mides en el PSD | Donde se cambia |
|---|---|
| Margen lateral del contenido | `MARGEN` |
| Esquina redondeada de la foto | `RADIO` |
| Alto de la barra inferior | `ALTO_PIE` |
| Cuerpo del nombre, bullets, precio | el diccionario `TAM` |
| Colores | `OLIVO`, `CREMA`, `NARANJA` en `scripts/common.py` |
| Tipografias | los `.ttf` de `assets/fonts/` |

El resto (donde empieza cada bloque, cuanto le toca a la foto, cuando encoger el
texto) se calcula solo a partir de esos numeros, que es justo lo que en
Photoshop se hace a ojo cada vez.

La diferencia que no se puede copiar: el script **recorta la foto al centro**
para llenar la tarjeta. En Photoshop tu acomodas la foto dentro del marco; aqui
conviene tomar la foto con el producto centrado y aire alrededor.
