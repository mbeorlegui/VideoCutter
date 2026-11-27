# VideoCutter — Roadmap & Futuras Líneas de Trabajo

## Alcance v1.0 (Actual)
- Aplicación de escritorio para Windows 64 bits (monousuario, sin login).
- Interfaz multi-idioma en tiempo real: **Español** (por defecto), **Inglés** e **Italiano**.
- Pantalla única integrada (sin reproductor/preview).
- Fuentes soportadas:
  - Archivo de video local.
  - Link de YouTube (público / no listado) o enlace directo/compatible con `yt-dlp`, con selector de resolución (por defecto **720p**).
- Entrada de momentos por rangos de tiempo del video (pegado de texto, importación `.txt` y tabla editable), preservando el orden exacto ingresado y marcando errores de formato antes de procesar.
- Corte preciso cuadro a cuadro con FFmpeg.
- Exportación como **un único video concatenado en orden** o **clips separados** en la carpeta elegida por el usuario.
- Etiquetas opcionales por momento:
  - Se usan como nombre de pista/archivo al exportar.
  - Opción para mostrar un cartel discreto en la esquina superior durante **3 segundos** (tanto en clips separados como al inicio de cada clip dentro del video unido).
- Persistencia local de historial de sesiones (almacenando únicamente rutas locales o URLs, sin duplicar videos).
- Empaquetado como aplicación Windows con instalador `.exe` (Inno Setup) y carpeta portable.

## Futuras líneas de trabajo (Post v1.0)
- **Plataformas con autenticación / login:** soporte para descargar videos privados desde Google Drive, Veo, Dropbox, Hudl u otras plataformas con inicio de sesión (mediante cookies del navegador o flujos OAuth).
- **Previsualización rápida / ajuste fino:** mini reproductor opcional o captura de fotograma inicial/final por segmento.
- **Actualizador automático de `yt-dlp`:** actualización con un clic ante cambios frecuentes en YouTube sin reinstalar toda la aplicación.
- **Aceleración por hardware (NVENC / QuickSync / AMF):** detección automática de GPU para acelerar exportaciones largas manteniendo corte preciso.
- **Perfiles / plantillas de análisis:** categorías rápidas de etiquetas (ej. Salida, Presión, Pelota parada, Transición) para el cuerpo técnico.
- **Exportación de marcadores / capítulos:** metadatos de capítulos navegables dentro del `.mp4` unido.
