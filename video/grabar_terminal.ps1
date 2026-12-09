# =============================================================================
# Orquestador del BLOQUE C: abre la consola de verificacion y la graba.
#
# Por que no se captura la ventana por su titulo (-i title=...): Windows dibuja
# las consolas modernas de una forma que GDI no puede leer si la ventana no
# esta al frente, y ffmpeg falla con "Failed to capture image".
#
# Lo que se hace en su lugar: se fija la ventana como TOPMOST, se trae al
# frente, se consulta su rectangulo exacto y se graba SOLO ese recorte del
# escritorio. El resto de la pantalla no entra en el video.
# =============================================================================

$ErrorActionPreference = "Stop"
$raiz     = Split-Path -Parent $PSScriptRoot
$script   = Join-Path $PSScriptRoot "verificacion_motores.ps1"
$destino  = Join-Path $PSScriptRoot "bruto\bloque_c_terminal.mp4"
$segundos = 100

Add-Type @"
using System;
using System.Runtime.InteropServices;
public struct RECT { public int Left, Top, Right, Bottom; }
public class Ventana {
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string clase, string titulo);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
    public static readonly IntPtr TOPMOST = new IntPtr(-1);
    public const uint SIN_TAMANO = 0x0001 | 0x0002; // SWP_NOSIZE | SWP_NOMOVE
}
"@

New-Item -ItemType Directory -Force -Path (Split-Path $destino) | Out-Null
if (Test-Path $destino) { Remove-Item $destino -Force }

Write-Host "Abriendo la consola de verificacion..."
$consola = Start-Process powershell.exe `
    -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$script`"" `
    -WorkingDirectory $raiz -PassThru

# Se busca por TITULO, no por MainWindowHandle: en una consola el handle lo
# tiene el proceso anfitrion (conhost), asi que la propiedad del proceso de
# PowerShell puede quedarse en cero indefinidamente.
$h = [IntPtr]::Zero
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Milliseconds 300
    $h = [Ventana]::FindWindow($null, "VERIFICACION BD2")
    if ($h -ne [IntPtr]::Zero) { break }
}
if ($h -eq [IntPtr]::Zero) {
    Write-Host "FALLO: no se encontro la ventana 'VERIFICACION BD2'."
    if (-not $consola.HasExited) { $consola | Stop-Process -Force -ErrorAction SilentlyContinue }
    exit 1
}

# Al frente y por encima de todo, que es lo unico que permite capturarla bien
[Ventana]::ShowWindow($h, 9) | Out-Null          # SW_RESTORE
[Ventana]::SetWindowPos($h, [Ventana]::TOPMOST, 0, 0, 0, 0, [Ventana]::SIN_TAMANO) | Out-Null
[Ventana]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 1200

$r = New-Object RECT
[Ventana]::GetWindowRect($h, [ref]$r) | Out-Null
# Se recorta el borde de la ventana y se deja par el ancho y el alto (lo exige h264)
$x = $r.Left + 8
$y = $r.Top + 1
$w = ($r.Right - $r.Left - 16); if ($w % 2) { $w-- }
$hh = ($r.Bottom - $r.Top - 9);  if ($hh % 2) { $hh-- }

Write-Host "Ventana en ${x},${y} de ${w}x${hh}. Grabando $segundos s..."

$argumentos = @(
    "-y", "-hide_banner", "-loglevel", "error",
    "-f", "gdigrab", "-framerate", "12",
    "-offset_x", "$x", "-offset_y", "$y", "-video_size", "${w}x${hh}",
    "-i", "desktop",
    "-t", "$segundos",
    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
    "-vf", "scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=0x0f1420",
    "$destino"
)
& ffmpeg @argumentos

if (-not $consola.HasExited) { $consola | Stop-Process -Force -ErrorAction SilentlyContinue }

if ((Test-Path $destino) -and (Get-Item $destino).Length -gt 200KB) {
    $mb = [math]::Round((Get-Item $destino).Length / 1MB, 2)
    Write-Host "Bloque C grabado: $destino ($mb MB)"
} else {
    Write-Host "FALLO: el archivo quedo vacio o demasiado pequeno."
    exit 1
}
