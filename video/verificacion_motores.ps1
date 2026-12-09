# =============================================================================
# BLOQUE 3 del video - verificacion en los motores desde una terminal real.
#
# Este script corre dentro de una ventana de consola con un titulo conocido.
# grabar_terminal.ps1 la localiza, la pone al frente y graba SOLO el rectangulo
# de esa ventana: nada mas del escritorio entra en el video.
#
# Los tiempos estan ajustados para que el bloque dure ~65 s, que es lo que cabe
# sin que el video final pase de los 5 minutos que fija la guia.
# =============================================================================

$Host.UI.RawUI.WindowTitle = "VERIFICACION BD2"
try {
    $Host.UI.RawUI.BufferSize = New-Object Management.Automation.Host.Size(104, 600)
    $Host.UI.RawUI.WindowSize  = New-Object Management.Automation.Host.Size(104, 30)
} catch {}

$ESC = [char]27
function Titulo($texto) {
    Write-Host ""
    Write-Host "$ESC[96m=== $texto ===$ESC[0m"
}
function Comando($texto) {
    Write-Host "$ESC[92m`$$ESC[0m $texto"
}

Clear-Host
# Margen para que la grabacion enganche la ventana antes de que empiece lo bueno
Start-Sleep -Seconds 5

Write-Host "$ESC[96m  VERIFICACION DE LOS DATOS MIGRADOS$ESC[0m"
Write-Host "  Proyecto Final - Bases de Datos II"
Start-Sleep -Seconds 2

# ---------------------------------------------------------------- compose ---
Titulo "Los seis servicios en Docker"
Comando "docker compose ps"
docker compose ps --format "table {{.Name}}`t{{.Status}}"
Start-Sleep -Seconds 6

# -------------------------------------------------------------- PostgreSQL --
Titulo "PostgreSQL - el origen relacional"
Comando 'docker exec bd2_postgres psql -U admin -d sandbox -c "\dt"'
docker exec bd2_postgres psql -U admin -d sandbox -c "\dt"
Start-Sleep -Seconds 4

Comando 'psql -c "SELECT id, documento, nombre, ciudad FROM duenos LIMIT 3;"'
docker exec bd2_postgres psql -U admin -d sandbox -c "SELECT id, documento, nombre, ciudad FROM duenos LIMIT 3;"
Start-Sleep -Seconds 6

# ----------------------------------------------------------------- MongoDB --
Titulo "MongoDB - modelo documental"
Comando "docker exec bd2_mongo mongosh migracion_sandbox"
docker exec bd2_mongo mongosh migracion_sandbox --quiet --eval "db.getCollectionNames().forEach(c => print('  ' + c + ': ' + db[c].countDocuments({}) + ' documentos'))"
Start-Sleep -Seconds 4

Comando "db.duenos.findOne()   // lo que el agente decidio embeber"
docker exec bd2_mongo mongosh migracion_sandbox --quiet --eval "const c = db.getCollectionNames()[0]; printjson(db[c].findOne());"
Start-Sleep -Seconds 8

# --------------------------------------------------------------- Cassandra --
Titulo "Apache Cassandra - modelo columnar"
Comando 'cqlsh -e "DESCRIBE TABLES"'
docker exec bd2_cassandra cqlsh -e "USE migracion_sandbox; DESCRIBE TABLES;"
Start-Sleep -Seconds 4

Comando 'cqlsh -e "SELECT * FROM mascotas_por_dueno LIMIT 3;"   // desnormalizado'
docker exec bd2_cassandra cqlsh -e "SELECT * FROM migracion_sandbox.mascotas_por_dueno LIMIT 3;"
Start-Sleep -Seconds 7

# ------------------------------------------------------------------- cierre -
Titulo "Los cuatro destinos verificados, consultando a cada motor"
Write-Host "  PostgreSQL  ->  tablas y filas"
Write-Host "  MongoDB     ->  colecciones y documentos"
Write-Host "  Cassandra   ->  tablas CQL desnormalizadas"
Write-Host "  Neo4j       ->  grafo (visto en Neo4j Browser)"

# La ventana tiene que seguir abierta HASTA DESPUES de que la grabacion
# termine. Si se cierra antes, la captura sigue grabando el rectangulo y lo
# que queda ahi es el escritorio que hubiera debajo. Este margen lo evita.
Start-Sleep -Seconds 30
