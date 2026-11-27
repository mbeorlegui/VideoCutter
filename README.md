# VideoCutter

Aplicación de escritorio para Windows (64 bits) pensada para análisis de video deportivo: permite cargar un video local o un enlace (YouTube o link directo), ingresar o importar una lista de rangos de tiempo con títulos opcionales y exportar los cortes precisos ya sea como **un único video unido en orden** o como **clips separados**.

## Desarrollo local

1. Instalar dependencias con `uv`:
   ```powershell
   uv sync --extra dev
   ```
2. Descargar `ffmpeg.exe` y `ffprobe.exe` locales en `bin/`:
   ```powershell
   powershell -ExecutionPolicy Bypass -File packaging\fetch_ffmpeg.ps1
   ```
3. Ejecutar la aplicación:
   ```powershell
   uv run videocutter
   ```
4. Ejecutar tests:
   ```powershell
   uv run pytest
   ```

## Compilar instalador `.exe` (Windows)

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

Genera:
- Carpeta portable en `dist\VideoCutter\`
- Instalador `.exe` en `packaging\output\VideoCutter-Setup.exe` (si Inno Setup está instalado).

Ver [ROADMAP.md](ROADMAP.md) para el alcance completo y futuras líneas de trabajo (incluyendo soporte para plataformas con login).
