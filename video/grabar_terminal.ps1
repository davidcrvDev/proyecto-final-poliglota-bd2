# =============================================================================
# BLOQUE 3 — graba una TERMINAL REAL ejecutando la verificacion.
#
# Dos cosas que hay que saber para que esto funcione en Windows actual:
#
#   1. La consola no se puede buscar con FindWindow. El anfitrion por defecto
#      ya no es conhost sino Windows Terminal, asi que la ventana pertenece al
#      proceso WindowsTerminal. Se localiza por su MainWindowTitle.
#
#   2. ffmpeg -f gdigrab -i title="..." FALLA sobre Windows Terminal, porque se
#      dibuja con DirectX y GDI no puede leer su contenido ("Failed to capture
#      image"). Lo que si funciona es capturar el ESCRITORIO recortado al
#      rectangulo exacto de la ventana, con la ventana puesta al frente.
#
# Se graba unicamente ese rectangulo: ninguna otra parte de la pantalla entra
# en el video.
# =============================================================================

$ErrorActionPreference = "Stop"
$raiz     = Split-Path -Parent $PSScriptRoot
$script   = Join-Path $PSScriptRoot "verificacion_motores.ps1"
$destino  = Join-Path $PSScriptRoot "bruto\bloque_c_terminal.mp4"
$titulo   = "VERIFICACION BD2"
$segundos = 72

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
    public const uint SIN_TAMANO = 0x0001;              // SWP_NOSIZE
    public const uint MOSTRAR    = 0x0040;              // SWP_SHOWWINDOW
}
"@

New-Item -ItemType Directory -Force -Path (Split-Path $destino) | Out-Null
if (Test-Path $destino) { Remove-Item $destino -Force }

Write-Host "Abriendo la consola de verificacion..."
$consola = Start-Process powershell.exe `
    -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $script `
    -WorkingDirectory $raiz -PassThru

# --- localizar la ventana por su titulo, no por FindWindow -------------------
$h = [IntPtr]::Zero
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Milliseconds 300
    $v = Get-Process -ErrorAction SilentlyContinue |
         Where-Object { $_.MainWindowTitle -eq $titulo } |
         Select-Object -First 1
    if ($v) { $h = $v.MainWindowHandle; break }
}
if ($h -eq [IntPtr]::Zero) {
    Write-Host "FALLO: no aparecio ninguna ventana titulada '$titulo'."
    if (-not $consola.HasExited) { $consola | Stop-Process -Force -ErrorAction SilentlyContinue }
    exit 1
}

# --- al frente, encima de todo y pegada a la esquina -------------------------
[Ventana]::ShowWindow($h, 9) | Out-Null                      # SW_RESTORE
[Ventana]::SetWindowPos($h, [Ventana]::TOPMOST, 0, 0, 0, 0,
                        [Ventana]::SIN_TAMANO -bor [Ventana]::MOSTRAR) | Out-Null
[Ventana]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 1500

$r = New-Object RECT
[Ventana]::GetWindowRect($h, [ref]$r) | Out-Null
$x = [Math]::Max(0, $r.Left)
$y = [Math]::Max(0, $r.Top)
$w = $r.Right - $r.Left;  if ($w % 2) { $w-- }
$hh = $r.Bottom - $r.Top; if ($hh % 2) { $hh-- }

Write-Host "Ventana en ${x},${y} de ${w}x${hh}. Grabando $segundos s..."

& ffmpeg -y -hide_banner -loglevel error `
    -f gdigrab -framerate 15 `
    -offset_x $x -offset_y $y -video_size "${w}x${hh}" -i desktop `
    -t $segundos `
    -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p `
    -vf "scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=0x0f1420" `
    $destino

# --- devolver la ventana a su sitio y cerrarla -------------------------------
[Ventana]::SetWindowPos($h, [Ventana]::NOTOPMOST, 0, 0, 0, 0,
                        [Ventana]::SIN_TAMANO) | Out-Null
if (-not $consola.HasExited) { $consola | Stop-Process -Force -ErrorAction SilentlyContinue }

if ((Test-Path $destino) -and (Get-Item $destino).Length -gt 300KB) {
    $mb = [math]::Round((Get-Item $destino).Length / 1MB, 2)
    Write-Host "Bloque 3 grabado: $destino ($mb MB)"
} else {
    Write-Host "FALLO: el archivo quedo vacio o demasiado pequeno."
    exit 1
}
