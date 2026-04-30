# 1. Plan de Desarrollo: Sistema de Análisis de Evaporación

## Fase 1: Preprocesamiento y Calibración
*   **Conversión a Escala de Grises:** Extracción del canal con mejor contraste (probablemente el rojo o verde en este caso).
*   **Filtrado de Ruido:** Aplicación de filtros Gaussianos o Mediana para suavizar texturas del fondo.
*   **Calibración Espacial:** Establecer la relación **píxeles a milímetros** ($\text{px/mm}$) usando el diámetro conocido de tu esfera de referencia (4 mm).

## Fase 2: Segmentación y Extracción de Contornos
*   **Umbralización Adaptativa:** Para separar la burbuja del fondo, incluso si la iluminación varía.
*   **Operaciones Morfológicas:** *Closing* y *Opening* para cerrar huecos en el centro de la burbuja y eliminar puntos de ruido externos.
*   **Detección de Bordes:** Uso de algoritmos como Canny o detección directa de contornos con OpenCV.

## Fase 3: Cálculo de Propiedades Geométricas
*   **Ajuste de Elipse/Círculo:** Dado que las burbujas pueden deformarse ligeramente, un ajuste elíptico es más preciso que un círculo perfecto.
*   **Cálculos Físicos:**
    *   **Diámetro Equivalente ($D$):** Basado en el área del contorno.
    *   **Área Superficial ($A$):** $A = 4 \pi r^2$ (asumiendo esfericidad).
    *   **Volumen ($V$):** $V = \frac{4}{3} \pi r^3$.

## Fase 4: Procesamiento de Video y Exportación
*   **Iteración por Cuadros:** Aplicar la lógica de la Fase 2 y 3 a cada frame.
*   **Almacenamiento de Datos:** Guardar resultados en un archivo CSV o Excel para su posterior análisis termodinámico.

---

## 2. Prototipo en Python (OpenCV + NumPy)

Este código utiliza `OpenCV` para la detección. Está diseñado para procesar una imagen, pero la lógica de la función `analyze_frame` es directamente aplicable a un bucle de video.

```python
import cv2
import numpy as np
import pandas as pd

def analyze_frame(frame, px_to_mm_ratio=None):
    # 1. Preprocesamiento
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (7, 7), 0)
    
    # 2. Umbralización (Inversa porque la burbuja es oscura)
    _, thresh = cv2.threshold(blurred, 50, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    
    # Limpieza morfológica
    kernel = np.ones((5,5), np.uint8)
    thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

    # 3. Encontrar contornos
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if not contours:
        return None

    # Tomar el contorno más grande (la burbuja)
    cnt = max(contours, key=cv2.contourArea)
    
    # Obtener el círculo mínimo que la contiene
    (x, y), radius_px = cv2.minEnclosingCircle(cnt)
    area_px = cv2.contourArea(cnt)
    
    # 4. Cálculos Geométricos
    if px_to_mm_ratio:
        radius_mm = radius_px / px_to_mm_ratio
        diameter_mm = radius_mm * 2
        # Fórmulas para esfera
        surface_mm2 = 4 * np.pi * (radius_mm**2)
        volume_mm3 = (4/3) * np.pi * (radius_mm**3)
    else:
        # Valores en píxeles si no hay calibración
        diameter_mm = radius_px * 2
        surface_mm2 = area_px # Aproximación 2D
        volume_mm3 = 0

    return {
        "diameter": diameter_mm,
        "surface": surface_mm2,
        "volume": volume_mm3,
        "center": (int(x), int(y))
    }

# --- Ejemplo de uso para calibración ---
# Si tu esfera de 4mm mide, por ejemplo, 400px en la imagen:
# px_to_mm = 400 / 4 = 100 px/mm
```

---

## 3. Consideraciones Técnicas para tu Experimento

*   **Reflejos:** En la imagen se observa un pequeño gradiente de luz. Si la burbuja es muy transparente, podrías tener un "brillo" central. El uso de `cv2.THRESH_OTSU` ayuda, pero si el brillo es muy fuerte, podrías necesitar un paso de `cv2.floodFill` para rellenar el interior.
*   **Velocidad de Evaporación:** Si la evaporación es lenta, no necesitas procesar todos los frames del video. Puedes saltar frames (ej. procesar 1 de cada 30) para optimizar el tiempo de cómputo.
*   **Calibración Dinámica:** Si la cámara se mueve, el factor `px_to_mm` cambiará. Asegúrate de que la cámara esté fija o incluye un objeto de referencia estático en el encuadre.


---

## 4. Formatos de salida

Buscamos que en caso de imágenes estáticas, se exporte un texto sencillo en formato `.csv` con los datos de la burbuja y que en caso de videos se exporten los mismos datos en un formato `.csv` pero con los datos de la burbuja para cada frame de forma ordenada.