# Instalador de BASTIUM para Windows (pedido del despacho, 01/12/2026).
#
# El paquete que se descarga es liviano (solo el código). Este instalador explica qué
# va a descargar, PIDE AUTORIZACIÓN y luego:
#   1. Instala Python 3.13 si el equipo no tiene Python 3.13 o superior (con winget,
#      el instalador oficial de Windows; solo para este usuario, sin permisos de
#      administrador).
#   2. Crea el entorno de BASTIUM (.venv) dentro de esta carpeta.
#   3. Descarga los componentes de requirements-app.txt.
#   4. Crea accesos directos "BASTIUM" en el Escritorio y en el menú Inicio, que
#      abren la aplicación sin ventana de consola.
# Todo queda en este equipo: BASTIUM trabaja en local. El registro de la instalación
# queda en %LOCALAPPDATA%\BASTIUM\instalacion.log.

# "Continue": en Windows PowerShell 5.1, con "Stop" cualquier aviso que un programa
# escriba en stderr (pip, winget) aborta el script. Cada paso revisa $LASTEXITCODE.
$ErrorActionPreference = "Continue"
Add-Type -AssemblyName System.Windows.Forms

$Raiz = Split-Path -Parent $PSScriptRoot
$CarpetaDatos = Join-Path $env:LOCALAPPDATA "BASTIUM"
New-Item -ItemType Directory -Force -Path $CarpetaDatos | Out-Null
$Registro = Join-Path $CarpetaDatos "instalacion.log"
$Titulo = "Instalar BASTIUM"

function Write-Paso([string]$Texto) {
    $linea = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Texto
    Write-Host $Texto
    Add-Content -Path $Registro -Value $linea -Encoding UTF8
}

function Show-Mensaje([string]$Texto, [string]$Icono = "Information") {
    [System.Windows.Forms.MessageBox]::Show($Texto, $Titulo, "OK", $Icono) | Out-Null
}

function Stop-Instalacion([string]$Texto) {
    Write-Paso "ERROR: $Texto"
    Show-Mensaje "$Texto`n`nEl detalle quedó en:`n$Registro" "Error"
    exit 1
}

function Find-Python {
    # Devuelve la ruta de un Python 3.13 o superior, o $null.
    $candidatos = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($version in "3.15", "3.14", "3.13") {
            $ruta = & py "-$version" -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $ruta) { $candidatos += $ruta.Trim() }
        }
    }
    foreach ($carpeta in "Python315", "Python314", "Python313") {
        $ruta = Join-Path $env:LOCALAPPDATA "Programs\Python\$carpeta\python.exe"
        if (Test-Path $ruta) { $candidatos += $ruta }
    }
    foreach ($ruta in $candidatos) {
        & $ruta -c "import sys; sys.exit(0 if sys.version_info >= (3, 13) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { return $ruta }
    }
    return $null
}

function New-AccesoDirecto([string]$Ruta, [string]$Pythonw) {
    $shell = New-Object -ComObject WScript.Shell
    $acceso = $shell.CreateShortcut($Ruta)
    $acceso.TargetPath = $Pythonw
    $acceso.Arguments = "`"$(Join-Path $Raiz 'BASTIUM.pyw')`""
    $acceso.WorkingDirectory = $Raiz
    $acceso.IconLocation = Join-Path $Raiz "app\assets\marca\bastium-icono.ico"
    $acceso.Description = "BASTIUM - La ciencia de resolver lo complejo"
    $acceso.Save()
}

Write-Paso "Instalación de BASTIUM en $Raiz"

$python = Find-Python
$venvPython = Join-Path $Raiz ".venv\Scripts\python.exe"
$yaInstalado = Test-Path $venvPython

$lista = @()
if (-not $python) { $lista += "  - Python 3.13 (unos 30 MB, instalador oficial de Windows)" }
if (-not $yaInstalado) {
    $lista += "  - Componentes de BASTIUM: interfaz, PDF, Word y gráficas (unos 400 MB)"
} else {
    $lista += "  - Revisión de los componentes ya instalados (descarga solo lo que falte)"
}
$lista += "  - Accesos directos 'BASTIUM' en el Escritorio y el menú Inicio"

$pregunta = "BASTIUM necesita descargar e instalar lo siguiente en este equipo:`n`n" +
    ($lista -join "`n") +
    "`n`nSe necesita internet y puede tardar entre 5 y 15 minutos. No se piden " +
    "permisos de administrador y sus datos no salen de este equipo.`n`n¿Autoriza la instalación?"

$respuesta = [System.Windows.Forms.MessageBox]::Show($pregunta, $Titulo, "YesNo", "Question")
if ($respuesta -ne "Yes") {
    Write-Paso "El usuario no autorizó la instalación."
    Show-Mensaje "No se instaló nada. Puede volver a abrir 'Instalar BASTIUM' cuando quiera."
    exit 0
}
Write-Paso "Instalación autorizada por el usuario."

# 1. Python
if (-not $python) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Start-Process "https://www.python.org/downloads/windows/"
        Stop-Instalacion ("Este equipo no tiene el instalador de aplicaciones de Windows " +
            "(winget). Se abrió la página de Python: instale Python 3.13 marcando " +
            "'Add python.exe to PATH' y vuelva a abrir 'Instalar BASTIUM'.")
    }
    Write-Paso "1/4 Instalando Python 3.13..."
    & winget install --id Python.Python.3.13 --exact --scope user --silent `
        --accept-package-agreements --accept-source-agreements *>> $Registro
    $python = Find-Python
    if (-not $python) {
        Stop-Instalacion "No se pudo instalar Python 3.13. Revise la conexión a internet e intente de nuevo."
    }
} else {
    Write-Paso "1/4 Python ya está instalado: $python"
}

# 2. Entorno de BASTIUM
if (-not $yaInstalado) {
    Write-Paso "2/4 Preparando el entorno de BASTIUM..."
    & $python -m venv (Join-Path $Raiz ".venv") *>> $Registro
    if (-not (Test-Path $venvPython)) { Stop-Instalacion "No se pudo crear el entorno de BASTIUM." }
} else {
    Write-Paso "2/4 El entorno de BASTIUM ya existe."
}

# 3. Componentes
Write-Paso "3/4 Descargando componentes (esto es lo que más tarda)..."
& $venvPython -m pip install --upgrade pip --quiet *>> $Registro
& $venvPython -m pip install --prefer-binary --quiet -r (Join-Path $Raiz "requirements-app.txt") *>> $Registro
if ($LASTEXITCODE -ne 0) {
    Stop-Instalacion "No se pudieron descargar los componentes. Revise la conexión a internet e intente de nuevo."
}
& $venvPython -c "import PySide6, sqlalchemy, docx, reportlab, matplotlib, holidays" *>> $Registro
if ($LASTEXITCODE -ne 0) { Stop-Instalacion "Los componentes quedaron incompletos." }

# 4. Accesos directos
Write-Paso "4/4 Creando accesos directos..."
$pythonw = Join-Path $Raiz ".venv\Scripts\pythonw.exe"
New-AccesoDirecto (Join-Path ([Environment]::GetFolderPath("Desktop")) "BASTIUM.lnk") $pythonw
New-AccesoDirecto (Join-Path ([Environment]::GetFolderPath("Programs")) "BASTIUM.lnk") $pythonw

Write-Paso "Instalación terminada."
$abrir = [System.Windows.Forms.MessageBox]::Show(
    "BASTIUM quedó instalado.`n`nDesde ahora ábralo con el ícono 'BASTIUM' del Escritorio.`n`n¿Abrirlo ahora?",
    $Titulo, "YesNo", "Information")
if ($abrir -eq "Yes") {
    Start-Process -FilePath $pythonw -ArgumentList "`"$(Join-Path $Raiz 'BASTIUM.pyw')`"" -WorkingDirectory $Raiz
}
