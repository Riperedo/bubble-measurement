# BubbleCV — Sistema de Análisis de Evaporación de Burbujas

Herramienta de visión por computadora para medir la geometría de burbujas
a partir de imágenes y videos de microscopio DinoLite bajo condiciones
de baja iluminación.

## Tabla de Contenidos

1. [Requisitos Previos](#requisitos-previos)
2. [Instalación](#instalación)
3. [Calibración](#calibración)
4. [Uso — Imágenes](#uso--imágenes)
5. [Uso — Videos](#uso--videos)
6. [Formato de Salida CSV](#formato-de-salida-csv)
7. [Solución de Problemas](#solución-de-problemas)

---

## Requisitos Previos

- **Python ≥ 3.12** (se recomienda la última versión estable)
- **pip** (gestor de paquetes de Python, incluido con Python)

### Instalación de Python

#### macOS

**Opción A — Homebrew (recomendada):**
```bash
# Instalar Homebrew si no está instalado
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Instalar Python
brew install python
```

**Opción B — Instalador oficial:**
1. Descargar desde [python.org/downloads](https://www.python.org/downloads/)
2. Ejecutar el instalador `.pkg`
3. Verificar: `python3 --version`

#### Linux (Ubuntu/Debian)

```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv
```

Verificar: `python3 --version`

#### Windows

1. Descargar desde [python.org/downloads](https://www.python.org/downloads/)
2. Ejecutar el instalador `.exe`
3. **Importante:** Marcar la casilla **"Add Python to PATH"** durante la instalación
4. Verificar abriendo PowerShell o CMD:
```
python --version
```

---

## Instalación

### 1. Descargar el proyecto

Copiar la carpeta completa del proyecto a la computadora destino.
La estructura debe ser:

```
Manuel/
├── bubble_cv/          # Paquete de análisis
├── DinoLite/           # Datos experimentales
├── analyze_image.py    # Script para imágenes
├── analyze_video.py    # Script para videos
├── requirements.txt    # Dependencias
└── README.md           # Este archivo
```

### 2. Crear entorno virtual

Abrir la Terminal (o PowerShell en Windows) y navegar a la carpeta del proyecto:

```bash
cd /ruta/al/proyecto/Manuel

# Crear entorno virtual
python3 -m venv venv
```

**Activar el entorno virtual:**

| Sistema | Comando |
|---------|--------|
| **macOS / Linux** | `source venv/bin/activate` |
| **Windows (PowerShell)** | `venv\Scripts\Activate.ps1` |
| **Windows (CMD)** | `venv\Scripts\activate.bat` |

> **Nota:** Cada vez que abras una nueva Terminal para usar BubbleCV,
> debes activar el entorno virtual. Sabrás que está activo cuando veas
> `(venv)` al inicio de la línea de comandos.
>
> En Windows, si PowerShell bloquea la ejecución de scripts, ejecuta
> primero: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### 3. Instalar dependencias

Con el entorno virtual activado:

```bash
pip install -r requirements.txt
```

### 4. Verificar instalación

```bash
python analyze_image.py --help
```

Si ves el mensaje de ayuda con las opciones disponibles, la instalación
fue exitosa.

---

## Calibración

Antes de obtener mediciones en milímetros, necesitas establecer la
relación **píxeles a milímetros** (px/mm).

### Método A — Calibración manual

1. Abre una imagen de la esfera de referencia (4 mm de diámetro)
2. Mide el diámetro de la esfera en píxeles usando cualquier visor de
   imágenes (por ejemplo, Preview en macOS)
3. Calcula la relación: `px_to_mm = diámetro_en_pixeles / 4.0`
4. Usa este valor con la bandera `--calibration`:

```bash
python analyze_image.py --input imagen.png --calibration 100.0
```

### Método B — Calibración automática

Usa una imagen de la esfera de referencia para calibrar automáticamente:

```bash
python analyze_image.py \
    --input imagen_burbuja.png \
    --calibrate-from imagen_referencia.png \
    --ref-diameter 4.0
```

---

## Uso — Imágenes

### Imagen individual

```bash
python analyze_image.py --input DinoLite/Default/imagen.png --calibration 100.0
```

### Directorio completo de imágenes

```bash
python analyze_image.py --input DinoLite/Default/ --calibration 100.0
```

### Con visualización (imágenes anotadas)

```bash
python analyze_image.py \
    --input DinoLite/Default/ \
    --calibration 100.0 \
    --visualize \
    --vis-dir resultados_anotados
```

Esto guardará imágenes con la elipse detectada superpuesta en la
carpeta `resultados_anotados/`.

### Opciones disponibles

| Bandera | Descripción | Valor por defecto |
|---------|-------------|-------------------|
| `--input`, `-i` | Imagen o directorio de entrada | (requerido) |
| `--output`, `-o` | Archivo CSV de salida | `results_images.csv` |
| `--calibration`, `-c` | Relación px/mm manual | Sin calibrar |
| `--calibrate-from` | Imagen de referencia para auto-calibración | — |
| `--ref-diameter` | Diámetro conocido de referencia (mm) | `4.0` |
| `--min-radius` | Radio mínimo de burbuja (px) | `50` |
| `--max-radius` | Radio máximo de burbuja (px) | `500` |
| `--clip-limit` | Límite CLAHE para mejora de contraste | `3.0` |
| `--visualize`, `-v` | Guardar imágenes con detección superpuesta | No |
| `--vis-dir` | Directorio para imágenes anotadas | `annotated/` |
| `--verbose` | Activar salida detallada de log | No |

---

## Uso — Videos

### Análisis básico

```bash
python analyze_video.py --input DinoLite/video.mov --calibration 100.0 --fps 30
```

### Con salto de cuadros y suavizado temporal

```bash
python analyze_video.py \
    --input DinoLite/video.mov \
    --calibration 100.0 \
    --fps 30 \
    --skip 30 \
    --smooth 5
```

- `--skip 30`: Procesa 1 de cada 30 cuadros (1 por segundo a 30fps)
- `--smooth 5`: Aplica filtro de mediana con ventana de 5 puntos

### Con gráficas y visualización

```bash
python analyze_video.py \
    --input DinoLite/video.mov \
    --calibration 100.0 \
    --fps 30 \
    --plot \
    --visualize
```

### Opciones disponibles

| Bandera | Descripción | Valor por defecto |
|---------|-------------|-------------------|
| `--input`, `-i` | Archivo de video | (requerido) |
| `--output`, `-o` | Archivo CSV de salida | `results_video.csv` |
| `--fps` | Cuadros por segundo del video | `30.0` |
| `--skip`, `-s` | Procesar cada N cuadros | `1` |
| `--calibration`, `-c` | Relación px/mm manual | Sin calibrar |
| `--calibrate-from` | Imagen de referencia para auto-calibración | — |
| `--ref-diameter` | Diámetro conocido de referencia (mm) | `4.0` |
| `--min-radius` | Radio mínimo de burbuja (px) | `50` |
| `--max-radius` | Radio máximo de burbuja (px) | `500` |
| `--clip-limit` | Límite CLAHE para mejora de contraste | `3.0` |
| `--smooth` | Tamaño de ventana para suavizado temporal | `0` (sin suavizado) |
| `--visualize`, `-v` | Guardar cuadros anotados | No |
| `--vis-dir` | Directorio para cuadros anotados | `annotated_frames/` |
| `--plot`, `-p` | Generar gráficas de series de tiempo | No |
| `--verbose` | Activar salida detallada de log | No |

---

## Formato de Salida CSV

### Imágenes (`results_images.csv`)

| Columna | Descripción |
|---------|-------------|
| `filename` | Nombre del archivo de imagen |
| `center_x_px` | Posición X del centro (píxeles) |
| `center_y_px` | Posición Y del centro (píxeles) |
| `major_axis_px` | Eje mayor de la elipse (píxeles) |
| `minor_axis_px` | Eje menor de la elipse (píxeles) |
| `angle_deg` | Ángulo de orientación de la elipse (grados) |
| `equiv_diameter_px` | Diámetro equivalente (píxeles) |
| `eccentricity` | Excentricidad (0=circular, 1=lineal) |
| `major_axis_mm`* | Eje mayor (mm) |
| `minor_axis_mm`* | Eje menor (mm) |
| `equiv_diameter_mm`* | Diámetro equivalente (mm) |
| `area_mm2`* | Área proyectada (mm²) |
| `surface_mm2`* | Superficie del esferoide (mm²) |
| `volume_mm3`* | Volumen del esferoide (mm³) |
| `confidence` | Confianza de la detección (0–1) |
| `method` | Método utilizado (`hough+ellipse` o `hough_only`) |

*Solo disponibles cuando se proporciona calibración.

> **Nota importante:** Las columnas marcadas con `*` (todas las que terminan
> en `_mm`, `_mm2`, `_mm3`) aparecerán **vacías** si no se proporciona
> una calibración al ejecutar el análisis. Esto es porque sin la relación
> píxeles/milímetros, el sistema no puede convertir las mediciones de
> píxeles a unidades físicas.
>
> Para obtener valores en milímetros, ejecuta con la bandera `--calibration`:
>
> ```bash
> # Ejemplo: si la esfera de referencia de 4mm mide 456 px en la imagen
> # entonces px_to_mm = 456 / 4 = 114
> python analyze_image.py --input DinoLite/Default/ --calibration 114.0
> ```
>
> Las columnas en píxeles (`_px`) **siempre** se llenan, independientemente
> de la calibración.

### Videos (`results_video.csv`)

Incluye las mismas columnas anteriores más:

| Columna | Descripción |
|---------|-------------|
| `frame_id` | Número de cuadro |
| `timestamp_s` | Tiempo en segundos |
| `evap_rate_mm3_s`* | Tasa de evaporación instantánea (mm³/s) |

---

## Solución de Problemas

### "No bubble detected"

- Ajustar `--min-radius` y `--max-radius` al tamaño esperado de la burbuja
- Aumentar `--clip-limit` (ej: `5.0`) para imágenes con muy poco contraste
- Usar `--verbose` para ver el log detallado del proceso

### "Failed to load image"

- Verificar que la ruta al archivo es correcta
- Verificar que el formato es soportado (.png, .jpg, .bmp, .tiff)

### "Failed to open video"

- Verificar que OpenCV puede leer el formato del video
- Para archivos `.mov`, puede ser necesario instalar codecs adicionales:
  ```bash
  brew install ffmpeg
  pip install opencv-python-headless
  ```

### La elipse detectada no coincide con la burbuja

- Ajustar `--clip-limit` (valores más altos = más contraste)
- Ajustar `--min-radius` / `--max-radius` para restringir el rango de búsqueda
- Verificar la imagen con `--visualize` para diagnosticar visualmente

### Mediciones ruidosas en video

- Usar `--smooth` con un valor de ventana (ej: `--smooth 5`)
- Aumentar `--skip` para reducir el número de cuadros procesados

---

## Estructura del Proyecto

```
bubble_cv/
├── __init__.py          # Información del paquete
├── preprocessing.py     # CLAHE, selección de canal, filtrado
├── detection.py         # Detección Hough + ajuste elíptico
├── geometry.py          # Fórmulas de esferoide
├── calibration.py       # Calibración px/mm
├── visualization.py     # Superposición de elipses, gráficas
└── io_utils.py          # Exportación CSV, iteración de video
```
