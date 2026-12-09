# =============================================================================
# BLOQUE C del video - verificacion en los motores desde la terminal.
#
# Este script corre dentro de una ventana de consola con un titulo conocido,
# que es la que ffmpeg captura. Solo se graba ESA ventana: nada mas del
# escritorio queda en el video.
# =============================================================================

$Host.UI.RawUI.WindowTitle = "VERIFICACION BD2"
try {
    $Host.UI.RawUI.BufferSize  = New-Object Management.Automation.Host.Size(104, 500)
    $Host.UI.RawUI.WindowSize   = New-Object Management.Automation.Host.Size(104, 30)
} catch {}

$ESC = [char]27
function Titulo($texto) {
    Write-Host ""
    Write-Host "$ESC[96m=== $texto ===$ESC[0m"
    Write-Host ""
}
function Comando($texto) {
    Write-Host "$ESC[93mPS>$ESC[0m $texto"
}

Clear-Host
# Margen para que ffmpeg alcance a enganchar la ventana
Start-Sleep -Seconds 4

Write-Host "$ESC[96m"
Write-Host "  VERIFICACION DE LOS DATOS MIGRADOS"
Write-Host "  Proyecto Final - Bases de Datos II"
Write-Host "$ESC[0m"
Start-Sleep -Seconds 3

# ---------------------------------------------------------------- compose ---
Titulo "1. Los seis servicios en Docker"
Comando "docker compose ps"
docker compose ps --format "table {{.Name}}\t{{.Status}}"
Start-Sleep -Seconds 7

# -------------------------------------------------------------- PostgreSQL --
Titulo "2. PostgreSQL - el origen relacional"
Comando 'docker exec bd2_postgres psql -U admin -d sandbox -c "\dt"'
docker exec bd2_postgres psql -U admin -d sandbox -c "\dt"
Start-Sleep -Seconds 5

Comando 'psql -c "SELECT * FROM duenos LIMIT 3;"'
docker exec bd2_postgres psql -U admin -d sandbox -c "SELECT id, documento, nombre, ciudad FROM duenos LIMIT 3;"
Start-Sleep -Seconds 7

# ----------------------------------------------------------------- MongoDB --
Titulo "3. MongoDB - modelo documental"
Comando 'docker exec bd2_mongo mongosh migracion_sandbox'
docker exec bd2_mongo mongosh migracion_sandbox --quiet --eval "db.getCollectionNames().forEach(c => print('  ' + c + ': ' + db[c].countDocuments({}) + ' documentos'))"
Start-Sleep -Seconds 5

Comando "db.<coleccion>.findOne()   // un documento real, con lo que el agente embebio"
docker exec bd2_mongo mongosh migracion_sandbox --quiet --eval "const c = db.getCollectionNames()[0]; printjson(db[c].findOne());"
Start-Sleep -Seconds 9

# --------------------------------------------------------------- Cassandra --
Titulo "4. Apache Cassandra - modelo columnar"
Comando 'docker exec bd2_cassandra cqlsh -e "DESCRIBE TABLES"'
docker exec bd2_cassandra cqlsh -e "USE migracion_sandbox; DESCRIBE TABLES;"
Start-Sleep -Seconds 6

Comando "cqlsh -e 'SELECT * FROM ... LIMIT 3'   // datos desnormalizados de verdad"
$tabla = (docker exec bd2_cassandra cqlsh -e "SELECT table_name FROM system_schema.tables WHERE keyspace_name='migracion_sandbox';" 2>$null |
          Select-String -Pattern '^\s{2,}\w+\s*$' | Select-Object -First 1).ToString().Trim()
if ($tabla) {
    docker exec bd2_cassandra cqlsh -e "SELECT * FROM migracion_sandbox.$tabla LIMIT 3;"
}
Start-Sleep -Seconds 9

# ------------------------------------------------------------------- cierre -
Titulo "Los cuatro destinos verificados consultando a cada motor"
Write-Host "  PostgreSQL  ->  tablas y filas"
Write-Host "  MongoDB     ->  colecciones y documentos"
Write-Host "  Cassandra   ->  tablas CQL desnormalizadas"
Write-Host "  Neo4j       ->  grafo (visto en Neo4j Browser)"
Write-Host ""
Start-Sleep -Seconds 7
