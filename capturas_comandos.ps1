# =============================================================================
# Comandos de verificacion para las capturas del informe.
#
# Corre dentro de una consola que capturas_terminal.ps1 fotografia. La
# coordinacion no es por tiempo adivinado: este script avisa con un archivo
# señal cuando la pantalla ya tiene lo que debe salir en la foto, y espera a
# que el padre lo borre tras disparar la captura.
# =============================================================================

param([string]$Marcador)

$Host.UI.RawUI.WindowTitle = "CAPTURAS BD2"
try {
    $Host.UI.RawUI.BufferSize = New-Object Management.Automation.Host.Size(118, 600)
    $Host.UI.RawUI.WindowSize  = New-Object Management.Automation.Host.Size(118, 32)
} catch {}

$ESC = [char]27
function Titulo($t) { Write-Host ""; Write-Host "$ESC[96m=== $t ===$ESC[0m"; Write-Host "" }
function Comando($t) { Write-Host "$ESC[92m`$$ESC[0m $t" }

function Foto {
    New-Item -ItemType File -Path $Marcador -Force | Out-Null
    while (Test-Path $Marcador) { Start-Sleep -Milliseconds 200 }
}

Start-Sleep -Seconds 2

# ------------------------------------------------- 11 · infraestructura ------
Clear-Host
Titulo "Los seis servicios en Docker"
Comando "docker compose ps"
docker compose ps --format "table {{.Name}}`t{{.Status}}`t{{.Ports}}"
Foto

# ------------------------------------------------- 07 · PostgreSQL -----------
Clear-Host
Titulo "PostgreSQL - verificacion del origen relacional"
Comando 'docker exec bd2_postgres psql -U admin -d sandbox -c "\dt"'
docker exec bd2_postgres psql -U admin -d sandbox -c "\dt"
Comando 'psql -c "SELECT id, documento, nombre, ciudad FROM duenos LIMIT 5;"'
docker exec bd2_postgres psql -U admin -d sandbox -c "SELECT id, documento, nombre, ciudad FROM duenos LIMIT 5;"
Foto

# ------------------------------------------------- 08 · MongoDB --------------
Clear-Host
Titulo "MongoDB - colecciones y documento embebido"
Comando "mongosh migracion_sandbox --eval db.getCollectionNames()..."
docker exec bd2_mongo mongosh migracion_sandbox --quiet --eval "db.getCollectionNames().forEach(c => print('  ' + c + ': ' + db[c].countDocuments({}) + ' documentos'))"
Comando "db.duenos.findOne()   // lo que el agente decidio embeber"
docker exec bd2_mongo mongosh migracion_sandbox --quiet --eval "const c = db.getCollectionNames()[0]; printjson(db[c].findOne());"
Foto

# ------------------------------------------------- 09 · Cassandra ------------
Clear-Host
Titulo "Apache Cassandra - tablas CQL y datos desnormalizados"
Comando 'cqlsh -e "DESCRIBE TABLES"'
docker exec bd2_cassandra cqlsh -e "USE migracion_sandbox; DESCRIBE TABLES;"
Comando 'cqlsh -e "SELECT * FROM mascotas_por_dueno LIMIT 5;"'
docker exec bd2_cassandra cqlsh -e "SELECT * FROM migracion_sandbox.mascotas_por_dueno LIMIT 5;"
Foto

Write-Host ""
Write-Host "Capturas completadas."
Start-Sleep -Seconds 3
