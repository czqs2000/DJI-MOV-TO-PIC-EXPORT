# DJI MOV-TO-PIC EXPORT

[English](README.md) | [简体中文](README.zh-CN.md) | [한국어](README.ko.md) | [日本語](README.ja.md) | **Español** | [Português](README.pt.md) | [العربية](README.ar.md)

Una herramienta de escritorio para Windows que convierte fotogramas de vídeos de drones DJI en fotos de alta resolución con GPS y EXIF, y exporta la trayectoria de vuelo como KML / GPX.

Carga un vídeo MOV/MP4 junto con su archivo `.srt` del mismo nombre (el archivo de telemetría que genera DJI FLY cuando se activa «Vídeo Subtitles»), permite reproducir, pausar y avanzar fotograma a fotograma, y exporta el fotograma pausado como JPG o PNG escribiendo en EXIF las coordenadas GPS, la hora de captura, los parámetros de cámara y los derechos de autor.

---

## ¿Por qué existe este software?

La resolución de los vídeos de los drones DJI no deja de aumentar. Un solo fotograma extraído de un vídeo 4K o 5.1K ya es una fotografía de alta resolución utilizable. Por tanto, no hace falta tomar fotos por separado mientras se graba, lo que ahorra batería y aumenta el tiempo de vuelo. Esta herramienta automatiza la extracción y, sobre todo, traslada la telemetría registrada en el archivo de subtítulos de DJI a los metadatos de la foto.

## Funcionalidades

**Vídeo y reproducción**
- Admite `.mov`, `.mp4`, `.m4v`, `.avi`, `.mkv`; adición múltiple, añadir carpeta, lista con arrastrar y soltar, botón «Abrir ubicación del archivo».
- Reproducir / pausar / paso de fotograma, barra de búsqueda, código de tiempo, carpeta de salida que sigue al archivo seleccionado.
- Decodificación por GPU (D3D11VA) o por software, seleccionable en la interfaz con el backend activo mostrado en tiempo real; si la GPU no está disponible, vuelve automáticamente a software y lo indica.
- La decodificación se ejecuta en un hilo independiente y la vista previa se reduce al tamaño de pantalla, para que la reproducción 4K / 5.1K no bloquee la interfaz.

**Exportar imágenes**
- JPG (calidad 1–100) o PNG (sin pérdidas, compresión 0–9).
- Busca el cue del SRT correspondiente al código de tiempo `[start, end)` y escribe estos campos EXIF:

  | Campo EXIF | Origen en el SRT |
  | --- | --- |
  | GPSLatitude / GPSLongitude / GPSLatitudeRef / GPSLongitudeRef | `latitude`, `longitude` (acepta el error tipográfico `longtitude` de DJI) |
  | GPSAltitude | `abs_alt` |
  | DateTimeOriginal | línea de hora de grabación |
  | ExposureTime | `shutter` |
  | FNumber | `fnum` (valor DJI dividido entre 100) |
  | ISOSpeedRatings | `iso` |
  | ExposureBiasValue | `ev` |
  | FocalLength | `focal_len` (valor DJI dividido entre 10) |
  | UserComment | texto completo de parámetros |
  | Copyright | campo editable, por defecto `Xiaolu Chu / 初晓璐` |

- Los selectores N/S y E/O determinan el signo de las coordenadas (por defecto N, E).
- Dos casillas desactivadas por defecto y que nunca se guardan en la configuración: **No escribir información EXIF** (omite todos los metadatos) y **No escribir información de ubicación** (omite solo latitud/longitud).
- JPG usa el segmento APP1/EXIF; PNG usa el chunk estándar `eXIf` insertado después de `IHDR`.
- Nombre de salida: `{nombre_original}_{mm}{ss}{tt}.{ext}` — `mm` minutos, `ss` segundos, `tt` centésimas de segundo (dos dígitos), p. ej. `DJI_0052_000160.jpg`.

**Exportar trayectoria GPS**
- Sección dedicada «3 · Exportar trayectoria GPS»: elegir KML o GPX, hemisferio y archivo de destino.
- KML 2.2 genera una sola trayectoria `LineString` (un único Placemark), con `<TimeSpan>` entre la primera y la última hora UTC y una descripción con el rango de códigos de tiempo SRT y el número de puntos.
- GPX 1.1 genera un `<trk>` con puntos `<trkseg>/<trkpt>` que incluyen `<ele>`, `<time>` UTC y el código de tiempo SRT.
- Los códigos de tiempo siempre aparecen en nombres/descripciones; las marcas de tiempo UTC se añaden solo si el SRT contiene hora de grabación.
- Exportación por lotes: seleccione varios vídeos en la lista y elija en **Modo por lotes** **Combinar en un archivo** (varios Placemark KML / trk GPX) o **Exportar por separado** (un archivo por vídeo).

**Ver la ruta en el mapa**
- Pulse **Ver ruta en el mapa** en la ventana principal (o **Archivo → Ver ruta GPS en el mapa…**) para dibujar las coordenadas GPS del archivo de subtítulos sobre un mapa en línea interactivo: línea de ruta roja, marcador de inicio verde y marcador final rojo. Haga clic en cualquier punto de la ruta para ver su código de tiempo, coordenadas y altitud.
- El mapa base ofrece Amap Mapa, Amap Satélite, Mapa OSM y Satélite OSM. Las rutas dentro de China usan teselas de AMap (con corrección automática WGS84 → GCJ-02); fuera de China se usan las de Esri, sin clave de API. El Mapa OSM usa teselas estándar de OpenStreetMap (WGS84, sin corrección); OSM no ofrece imágenes satelitales propias, por lo que Satélite OSM usa Esri World Imagery. Las peticiones de teselas OSM envían un User-Agent propio de la aplicación y respetan las cabeceras de caché según la política de uso de OSM.
- Control total con el ratón: rueda para acercar o alejar, arrastrar para desplazar, doble clic para acercar, clic en la ruta para ver detalles y botón **Ajustar a la ruta** que encuadra todo el recorrido. Se recuerda el último mapa base elegido.
- Sincronización bidireccional con el reproductor: la ventana del mapa no es modal, así que puede seguir reproduciendo en la ventana principal. Mientras el vídeo se reproduce o mueve la barra de tiempo, un punto azul marca en tiempo real la posición actual sobre la ruta (interpolada entre los puntos GPS vecinos) con su código de tiempo, y la barra muestra el punto actual y su código de tiempo. Con **Seguir reproducción** activado, el mapa se desplaza para mantener el punto visible. A la inversa, haga clic en cualquier punto de la ruta y el vídeo salta a ese fotograma (se queda ahí en pausa o continúa desde allí).
- La ventana del mapa incluye sus propios controles de reproducción (reproducir/pausar, fotograma anterior/siguiente, barra de progreso y lectura de tiempo) totalmente sincronizados en ambos sentidos con los de la ventana principal: reproduce, pausa, avanza fotograma a fotograma o arrastra la barra en cualquiera de las dos y la otra se actualiza al instante.
- Al cambiar de vídeo o subtítulos en la ventana principal el mapa no se cierra: un clip ya presente en la lista pasa a ser la ruta activa, y reproducir un vídeo cuya ruta no está en el mapa la añade al final. Un vídeo sin datos GPS conserva la lista existente y solo borra el punto azul de posición.
- La colocación es inteligente: si hay espacio libre junto a la ventana principal, el mapa se coloca a su lado sin taparla; si la ventana principal está maximizada o a pantalla completa, el mapa se reduce a su tamaño mínimo y se pega al borde de la pantalla para obstruir lo menos posible la imagen de vídeo, y vuelve junto a la ventana principal al salir de pantalla completa. También evita el botón de exportación y los controles de reproducción, por lo que puede exportar imágenes con varios clips seleccionados y el mapa abierto.
- En la esquina superior derecha se muestran en tiempo real el punto actual, el código de tiempo y la altitud (interpolada entre puntos vecinos); al hacer clic en cualquiera de las dos líneas de tiempo durante la reproducción se salta con precisión al fotograma correspondiente.
- La lista admite selección múltiple: varias rutas se dibujan juntas en distintos colores; al hacer clic en otra ruta de color o elegirla en el desplegable **Rutas** o en la lista inferior, se cambia a su vídeo sin reproducción automática. La barra espaciadora controla la reproducción en ambas ventanas. La lectura superior derecha de punto, código de tiempo y altitud tiene ancho fijo y no se desplaza durante la reproducción.
- Bajo el mapa se listan todas las rutas visibles (icono de color + entrada activa en negrita) y los clips ya añadidos al mapa se resaltan en la lista. Al pulsar de nuevo **Ver ruta en el mapa** con la ventana abierta, el contenido se actualiza en el sitio según la selección actual: desplegable, lista, resaltado y líneas del mapa se sincronizan sin cambiar el vídeo ni el estado de reproducción por accidente.
- La lista de rutas es ahora más grande (iconos de color y texto mayores). Al reproducir un vídeo cuya ruta no está en el mapa se añade automáticamente; seleccione varias entradas y use el botón derecho para quitar una o varias, o arrastre vídeos desde la lista de material a la lista de rutas. Política de sincronización: solo **Ver ruta en el mapa** sustituye la lista; la adición automática y el arrastre solo añaden, el botón derecho solo quita, y la actualización bloquea las señales del desplegable y la lista para no cambiar vídeo ni reproducción.
- La lectura superior derecha de punto, código de tiempo y altitud ocupa su propia fila alineada a la derecha, con un ancho fijo calculado según el idioma y la fuente, por lo que se ve completa incluso en la ventana mínima de 560×420. La capa base del mapa (teselas, rutas, escala, atribución y botones de zoom) se cachea en un mapa de bits fuera de pantalla; durante la reproducción solo se dibuja el marcador sobre una copia de la caché en lugar de redibujar todas las teselas cada fotograma, manteniendo fluidos el vídeo y el mapa a la vez.
- Los controles de reproducción añaden un botón **Pantalla completa** (pasa a **Salir de pantalla completa** mientras está activo; F11 / Esc también lo alternan). En reproducción a pantalla completa solo quedan el vídeo y la barra de controles, y la ventana de ruta se mueve automáticamente a la esquina superior derecha de la pantalla. Hacer doble clic en un vídeo de la lista de archivos abre el mapa de ruta y empieza a reproducirlo. Seleccionar otra ruta en el mapa, en el desplegable de rutas o en la lista inferior mantiene el nivel de zoom y el centro del mapa actuales (sin reajustar). Al cargar muchas rutas seleccionadas se muestra un diálogo **Cargando rutas** con barra de progreso que indica el avance 1/N por ruta y el paso «Generando rutas en el mapa…», de modo que la interfaz no se bloquea. La ventana del mapa añade un botón Modo minimalista que deja solo el mapa (la ventana se puede redimensionar con el ratón) con un botón Volver al modo normal en la esquina superior derecha del mapa; al entrar en pantalla completa se abre automáticamente la ventana de ruta en modo minimalista, el mapa se ajusta a la ruta actual, ocupa aproximadamente 1/16 de la pantalla y se coloca arriba a la derecha (al salir se restaura el estado anterior). Las coordenadas 0.000000/0.000000 escritas cuando el dron no tenía GPS se consideran inválidas y se omiten, por lo que la ruta ya no aparece frente a la costa oeste de África ni se graba en el GPS EXIF de las imágenes exportadas. Además, hacer doble clic en el vídeo entra en pantalla completa y otro doble clic sale; al pasar el ratón sobre una ruta del mapa el puntero cambia a una mano clicable. El mapa base añade Mapa OSM (teselas estándar de OpenStreetMap) y Satélite OSM (OSM no ofrece imágenes satelitales propias, por lo que se usa Esri World Imagery); se ha eliminado la fuente Satélite Jilin-1. Tras cargar las rutas, si algún archivo no se pudo cargar por faltar el SRT correspondiente, por una posición GPS no válida (latitud/longitud 0 o fuera de rango) o porque el subtítulo no tenía coordenadas GPS, un cuadro de diálogo muestra el resultado y el nombre y motivo de cada archivo fallido. Al vaciar la lista de materiales también se vacía la lista de rutas de la ventana de mapa (la ventana permanece abierta). La ventana de mapa añade un botón Pantalla completa (alternar con F11 / Esc): en pantalla completa se ocultan la barra de herramientas y la lista de rutas, los controles de reproducción del vídeo (reproducir/pausar, avance de fotograma, barra de progreso y código de tiempo) flotan de forma independiente en la esquina superior derecha y siguen sincronizados con la reproducción en la ventana principal, y un botón Salir de pantalla completa aparece en la esquina superior izquierda; al salir se restauran la posición y el tamaño anteriores de la ventana.
- Requiere conexión a Internet. En zonas de montaña sin detalle de calles a gran aumento, la aplicación avisa de que conviene cambiar a la vista de satélite.

**Interfaz**
- Siete idiomas: 中文, English, 한국어, 日本語, Español, Português, العربية (con disposición RTL automática para árabe).
- Barra de menú: Archivo / Idioma / Cómo obtener subtítulos / Buy me a coffee / Acerca de, más ayuda integrada con la captura del ajuste «Video Subtitles» de DJI FLY y una introducción al software.

---

## Descarga e instalación

Descargue `DJI MOV-TO-PIC EXPORT.exe` desde [Releases](https://github.com/czqs2000/DJI-MOV-TO-PIC-EXPORT/releases). Es un único archivo: no requiere instalar Python.

Mantenga estas tres imágenes **en la misma carpeta que el exe** (se leen en tiempo de ejecución, no se empaquetan):

| Archivo | Uso |
| --- | --- |
| `dji.jpg` | captura en la ayuda «Cómo obtener subtítulos» |
| `ko-fi_qrcode.jpg` | código QR de donación Ko-Fi |
| `alipay_qrcode.jpg` | código QR de donación Alipay |

Si falta alguna, el diálogo muestra un aviso en lugar de fallar.

## Inicio rápido

1. En DJI FLY, active **Vídeo Subtitles** en la interfaz de Cámara / 拍摄 (véase más abajo); tras grabar obtendrá un `.srt` con el mismo nombre que el vídeo.
2. Añada el vídeo (deje el `.srt` junto a él o cárguelo manualmente).
3. Reproduzca o arrastre hasta el fotograma deseado y pause.
4. Elija JPG/PNG, calidad, carpeta de salida, derechos de autor, hemisferio y las dos opciones EXIF.
5. Pulse **Exportar fotograma actual**.
6. Para la trayectoria de vuelo, use la sección «Exportar trayectoria GPS» y elija KML o GPX.
7. Para ver la ruta de forma visual, pulse **Ver ruta en el mapa** (o **Archivo → Ver ruta GPS en el mapa…**) y amplíe o desplace el mapa.

### Cómo obtener los subtítulos de DJI

![Ajuste Video Subtitles en DJI FLY](docs/dji_fly_subtitles.jpg)

1. Abra la interfaz de vuelo en DJI FLY.
2. Cambie el modo de captura a vídeo.
3. Toque «...» en la esquina superior derecha.
4. Seleccione la pestaña «拍摄» (Camera en la versión inglesa).
5. Active **Vídeo Subtitles** (视频字幕).

Después de grabar aparece un archivo `.srt` con el mismo nombre que el vídeo.

## El formato SRT de DJI

Cada cue cubre un intervalo breve y repite la telemetría de ese fotograma:

```
1
00:00:00,000 --> 00:00:00,040
<font size="28">FrameCnt : 1, DiffTime : 40ms
2026-12-13 12:00:00,000,000
[iso : 100] [shutter : 1/500.0] [fnum : 280] [ev : -0.3] [ct : 5600] [focal_len : 240] [latitude : 30.123456] [longtitude : 120.654321] [abs_alt : 123.45]</font>
```

El analizador lee `latitude`, `longitude`/`longtitude`, `shutter`, `fnum`, `iso`, `ev`, `focal_len`, `abs_alt` y la línea de hora de grabación. DJI guarda `fnum` y `focal_len` multiplicados por 100 y 10, así que la herramienta los convierte de vuelta. La coincidencia de cue usa un intervalo cerrado por la izquierda y abierto por la derecha `[start, end)`; los huecos usan el cue anterior más cercano.

## Decodificación y rendimiento

El desplegable «Modo de decodificación» ofrece Automático (GPU primero) / GPU / Software, y la etiqueta muestra el backend real, p. ej. `FFMPEG · GPU (D3D11VA)`.

Medido con un `DJI_0052.MOV` real (HEVC 5120×2700, 29,97 fps, 1550 fotogramas):

| Modo | Fotogramas mostrados | Sincronía de línea de tiempo | Bloqueo de GUI |
| --- | --- | --- | --- |
| Automático / GPU | ~21 fps | 29 fps | 0,5 ms |
| Software | ~6 fps | 18,7 fps | 0,28 ms |

La GPU ofrece unas 3,5 veces más fotogramas en pantalla. El HEVC 5.1K no alcanza 30 fps porque OpenCV debe convertir cada fotograma a resolución completa de vuelta a BGR en memoria del sistema; esa copia no se puede evitar en esta arquitectura de archivo único. Los fotogramas exportados se leen siempre a resolución original con decodificación por software para garantizar calidad estable.

## Compilar desde el código fuente

- Python 3.13 (probado en 3.13.14), Windows.
- Dependencias: PySide6 6.9.3, opencv-python 5.1.0.95, numpy 2.5.5, piexif, PyInstaller 6.22.3.

```bat
pip install PySide6 opencv-python numpy piexif pyinstaller
build.bat
```

`build.bat` invoca PyInstaller con `--onefile --windowed`, incrusta `app.ico` y excluye QtWebEngine/QML/Quick/tkinter. El mapa de ruta se dibuja directamente con QPainter y descarga las teselas con QtNetwork, sin motor de navegador, por lo que el exe sigue rondando los 96 MB. `tools/fetch_wheels.py` descarga wheels offline y `tools/make_icon.py` regenera el icono.

Ejecute el código con `python mov_gps_exporter.py`; las pruebas están en `tests/` (p. ej. `python tests/selftest.py`, `python tests/gui_track_export.py`).

## Estructura del proyecto

```
mov_gps_exporter.py     ventana principal, hilo de reproducción, análisis SRT, escritura EXIF, exportación
track_export.py         generación KML / GPX (solo biblioteca estándar)
map_view.py             ventana del mapa de ruta (teselas dibujadas con QPainter + QtNetwork, sin navegador)
dialogs.py              diálogos de autor / idioma / donación / ayuda de subtítulos / funciones
i18n.py                 166 cadenas en 7 idiomas
menu_icons.py           iconos vectoriales dibujados a mano
menubar_style.py        corrección QProxyStyle para icono+texto en Qt6
tools/                  generador de icono y descargador de wheels
tests/                  autopruebas, pruebas GUI de humo, benchmarks de decodificación
docs/                   imágenes de documentación
```

## Limitaciones conocidas

- Sin reproducción de audio (solo fotogramas de vídeo).
- La reproducción HEVC 5.1K es fluida pero por debajo de la tasa original; véase la tabla anterior.
- Las imágenes QR no se empaquetan: al mover el exe hay que mover también las tres imágenes.
- El mapa de ruta carga teselas en línea; sin conexión el mapa base queda en blanco, pero la exportación de fotogramas, EXIF y KML/GPX siguen funcionando.
- Los derechos de autor en chino se escriben en UTF-8 en EXIF (bytes correctos), pero pueden verse mal en el panel de propiedades de Windows antiguo.
- La decodificación GPU depende del controlador y del códec; con H.264 4K ambos modos alcanzan 25 fps.

## Autor

**Xiaolu Chu / 初晓璐** — fotógrafo de Getty Images, aficionado al todoterreno, guía bilingüe en China.

- Correo: czqs2000@163.com
- Sitio web: https://www.ChinaTravelBigBang.com
- Instagram: https://www.instagram.com/chinatravelbigbang/
- X: https://x.com/cntravelbigbang

Si le resulta útil, puede invitar al autor a un café por Ko-Fi o Alipay desde el menú «Buy me a coffee».

---

© Xiaolu Chu / 初晓璐
