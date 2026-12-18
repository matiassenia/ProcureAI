param(
    [ValidatePattern('^[a-z0-9][a-z0-9_-]*$')][string]$Project = 'procureai-demo',
    [ValidateRange(1024, 65535)][int]$Port = 5180
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$local = Join-Path $root ".demo\$Project"
if (!(Test-Path -LiteralPath $root)) { throw 'Repositorio inexistente' }
if (!(Test-Path -LiteralPath (Join-Path $root '.demo'))) { New-Item -ItemType Directory -Path (Join-Path $root '.demo') | Out-Null }
if (!(Test-Path -LiteralPath $local)) { New-Item -ItemType Directory -Path $local | Out-Null }
$envFile = Join-Path $local 'demo.env'
# Mantener el secreto de la instancia anterior al actualizar los scripts.
if ($Project -eq 'procureai-demo' -and !(Test-Path -LiteralPath $envFile) -and (Test-Path -LiteralPath (Join-Path $root '.demo\demo.env'))) {
    Copy-Item -LiteralPath (Join-Path $root '.demo\demo.env') -Destination $envFile
}
if (!(Test-Path -LiteralPath $envFile)) {
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $password = -join ($bytes | ForEach-Object { $_.ToString('x2') })
    [IO.File]::WriteAllText($envFile, "DEMO_DB_PASSWORD=$password`n", [Text.Encoding]::ASCII)
}
# Limitar ACL a la identidad local; fallar si Windows no permite proteger los secretos.
& icacls $local /inheritance:r /grant:r "$([Security.Principal.WindowsIdentity]::GetCurrent().Name):(OI)(CI)F" | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'No se pudieron proteger las credenciales locales' }
$env:DEMO_PORT = "$Port"
$compose = @('compose', '--project-directory', $root, '--env-file', $envFile, '-p', $Project, '-f', (Join-Path $root 'compose.demo.yaml'))
& docker @compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Configuración Docker inválida' }
& docker @compose up -d --build --wait --wait-timeout 240
if ($LASTEXITCODE -ne 0) { throw 'La demo no inició; consulte docker compose logs con los mismos argumentos' }
& docker @compose cp seed:/data/demo/credentials.json (Join-Path $local 'credentials.json')
if ($LASTEXITCODE -ne 0) { throw 'No se pudieron recuperar las credenciales' }
$response = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$Port/" -TimeoutSec 10
if ($response.StatusCode -ne 200) { throw 'El frontend no está disponible' }
"Demo: http://127.0.0.1:$Port/"
"Credenciales locales: $local\credentials.json"
"Guía: docs/EVALUATOR.md"
