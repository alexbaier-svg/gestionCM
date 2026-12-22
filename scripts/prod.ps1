# Ejecuta un script Python o un comando manage.py contra la base de PRODUCCION (Railway).
# La URL de la base se obtiene en el momento con la CLI de Railway y vive solo en la
# memoria de este proceso: nunca se escribe en disco. Ver REUNIONES.md, seccion 0.
#
# Uso (desde cualquier carpeta):
#   .\scripts\prod.ps1 -Script C:\ruta\script.py              # manage.py shell -c exec(...)
#   .\scripts\prod.ps1 -Script manage -ManageArgs recalcular_oferta_mes,--mes,2026-12,...
param([Parameter(Mandatory)][string]$Script, [string[]]$ManageArgs)

# La terminal de VS Code no ve programas instalados despues de abrirla: refrescar PATH.
$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")
Set-Location (Split-Path $PSScriptRoot -Parent)

$vars = railway.cmd variables --service Postgres --json | ConvertFrom-Json
if (-not $vars.DATABASE_PUBLIC_URL) { throw "Sin DATABASE_PUBLIC_URL: revisar 'railway.cmd login' y 'railway.cmd link'." }
$env:DATABASE_URL = $vars.DATABASE_PUBLIC_URL
$env:DJANGO_SETTINGS_MODULE = "config.settings"
$env:PYTHONIOENCODING = "utf-8"

if ($Script -eq "manage") {
    & .venv\Scripts\python.exe manage.py @ManageArgs
} else {
    # utf-8-sig: tolera archivos guardados con BOM por PowerShell.
    & .venv\Scripts\python.exe manage.py shell -c "exec(open(r'$Script', encoding='utf-8-sig').read())"
}
