## Descargar

Descarga **Atalaya-Setup-x.y.z.exe**, ábrelo y sigue el asistente. No necesita
permisos de administrador: se instala en tu usuario (`%LOCALAPPDATA%\Programs\Atalaya`).
Windows 10 u 11 de 64 bits.

**Aviso de SmartScreen.** El instalador todavía no está firmado, así que Windows
puede decir que "protegió tu PC". Pulsa *Más información* y luego *Ejecutar de todas
formas*. Si quieres comprobar que el archivo es el que publica este repositorio,
compara su huella con el `.sha256`:

```powershell
Get-FileHash .\Atalaya-Setup-x.y.z.exe -Algorithm SHA256
```

La primera vez se abre un asistente para elegir módulos y pantalla. Para buscar
música necesitas tu propia clave de YouTube: [cómo conseguirla](https://github.com/juanmazh/atalaya#clave-de-youtube).

Para desinstalar: *Configuración > Aplicaciones > Atalaya*. Tus preferencias se
quedan en `%LOCALAPPDATA%\Atalaya` por si vuelves a instalarla.
