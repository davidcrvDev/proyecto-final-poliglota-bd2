# =============================================================================
# Capturas de terminal para el informe tecnico.
#
# Abre una consola, la pone al frente, y fotografia UNICAMENTE el rectangulo de
# esa ventana. Ninguna otra parte del escritorio entra en las imagenes.
#
# La sincronizacion no es por tiempo: capturas_comandos.ps1 crea un archivo
# señal cuando la pantalla ya muestra lo que debe salir, y este script dispara
# la captura y borra la señal para que el otro continue.
# =============================================================================

$ErrorActionPreference = "Stop"
$raiz     = $PSScriptRoot
$hijo     = Join-Path $raiz "capturas_comandos.ps1"
$salida   = Join-Path $raiz "docs\capturas"
$marcador = Join-Path $env:TEMP "captura_bd2.marcador"
$titulo   = "CAPTURAS BD2"

$ARCHIVOS = @(
    "11_compose_ps.png",
    "07_postgresql.png",
    "08_mongodb.png",
    "09_cassandra.png"
)

Add-Type -AssemblyName System.Drawing, System.Windows.Forms
Add-Type @"
using System;
using System.Runtime.InteropServices;
public struct RECT { public int Left, Top, Right, Bottom; }
public class Ventana {
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr tras, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
    public static readonly IntPtr TOPMOST   = new IntPtr(-1);
    public static readonly IntPtr NOTOPMOST = new IntPtr(-2);
    public const uint SIN_TAMANO = 0x0001;
    public const uint MOSTRAR    = 0x0040;
}
"@

New-Item -ItemType Directory -Force -Path $salida | Out-Null
Remove-Item $marcador -ErrorAction SilentlyContinue

Write-Host "Abriendo la consola de capturas..."
$consola = Start-Process powershell.exe `
    -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $hijo, "-Marcador", $marcador `
    -WorkingDirectory $raiz -PassThru

# La consola la hospeda Windows Terminal, asi que se busca por MainWindowTitle
$h = [IntPtr]::Zero
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Milliseconds 300
    $v = Get-Process -ErrorAction SilentlyContinue |
         Where-Object { $_.MainWindowTitle -eq $titulo } | Select-Object -First 1
    if ($v) { $h = $v.MainWindowHandle; break }
}
if ($h -eq [IntPtr]::Zero) {
    Write-Host "FALLO: no aparecio la ventana '$titulo'."
    if (-not $consola.HasExited) { $consola | Stop-Process -Force -ErrorAction SilentlyContinue }
    exit 1
}

[Ventana]::ShowWindow($h, 9) | Out-Null
[Ventana]::SetWindowPos($h, [Ventana]::TOPMOST, 0, 0, 0, 0,
                        [Ventana]::SIN_TAMANO -bor [Ventana]::MOSTRAR) | Out-Null
[Ventana]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 1200

foreach ($archivo in $ARCHIVOS) {
    # Espera la señal de que la pantalla ya tiene lo que debe salir
    $esperado = 0
    while (-not (Test-Path $marcador)) {
        Start-Sleep -Milliseconds 200
        $esperado += 200
        if ($esperado -gt 90000) { Write-Host "FALLO: tiempo agotado en $archivo"; exit 1 }
    }
    Start-Sleep -Milliseconds 700   # deja asentar el repintado

    $r = New-Object RECT
    [Ventana]::GetWindowRect($h, [ref]$r) | Out-Null
    $w  = $r.Right - $r.Left
    $hh = $r.Bottom - $r.Top

    $bmp = New-Object System.Drawing.Bitmap $w, $hh
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($r.Left, $r.Top, 0, 0, (New-Object System.Drawing.Size($w, $hh)))
    $ruta = Join-Path $salida $archivo
    $bmp.Save($ruta, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()

    Write-Host ("  {0}  ({1}x{2})" -f $archivo, $w, $hh)
    Remove-Item $marcador -Force
}

[Ventana]::SetWindowPos($h, [Ventana]::NOTOPMOST, 0, 0, 0, 0, [Ventana]::SIN_TAMANO) | Out-Null
Start-Sleep -Seconds 2
if (-not $consola.HasExited) { $consola | Stop-Process -Force -ErrorAction SilentlyContinue }

Write-Host ""
Write-Host "Capturas de terminal listas en $salida"
