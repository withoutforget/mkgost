param(
    [switch]$Yes,
    [switch]$AddPath,
    [switch]$NoPath,
    [switch]$NoExample,
    [string]$Example = ''
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
try {
    if ($env:MKGOST_SETUP) {
        $base = Split-Path -Parent $env:MKGOST_SETUP
    } else {
        $base = $PSScriptRoot
    }
    $base = Split-Path -Parent $base
    $base = [IO.Path]::GetFullPath($base)
    $main = Join-Path $base 'src\main.py'
    $venv = Join-Path $base '.venv'
    $python = Join-Path $venv 'Scripts\python.exe'
    if (!(Test-Path -LiteralPath $main)) {
        throw 'Не найден src/main.py рядом с установщиком.'
    }
    $check = 'import sys; sys.exit(sys.version_info < (3, 13))'
    if (Test-Path -LiteralPath $venv) {
        if (!(Test-Path -LiteralPath $python)) {
            throw 'Существующая .venv повреждена. Перенесите её.'
        }
        & $python -c $check
        if ($LASTEXITCODE -ne 0) {
            throw 'Существующая .venv требует Python 3.13+.'
        }
    } else {
        $candidate = ''
        $launcher = Get-Command py -ErrorAction SilentlyContinue
        if ($launcher) {
            try {
                $probe = 'import sys; '
                $probe += 'sys.exit(1) if '
                $probe += 'sys.version_info < (3, 13) else '
                $probe += 'print(sys.executable)'
                $candidate = & $launcher.Source -3 -c $probe 2>$null
                if ($LASTEXITCODE -ne 0) { $candidate = '' }
            } catch {
                $candidate = ''
            }
        }
        if (!$candidate) {
            $command = Get-Command python -ErrorAction `
                SilentlyContinue
            if ($command -and
                $command.Source -notlike '*WindowsApps*') {
                & $command.Source -c $check
                if ($LASTEXITCODE -eq 0) {
                    $candidate = $command.Source
                }
            }
        }
        if (!$candidate) {
            $uv = Get-Command uv -ErrorAction SilentlyContinue
            if ($uv) {
                Write-Host 'Выбираем Python 3.13 через uv.'
                & $uv.Source python install 3.13
                if ($LASTEXITCODE -ne 0) {
                    throw 'Не удалось подготовить Python через uv.'
                }
                $candidate = & $uv.Source python find --system 3.13
                if ($LASTEXITCODE -ne 0) {
                    throw 'uv не нашёл Python 3.13.'
                }
            }
        }
        if (!$candidate) {
            throw 'Установите Python 3.13+ с venv или uv.'
        }
        & $candidate -m venv --without-pip $venv
        if ($LASTEXITCODE -ne 0) {
            throw 'Не удалось создать виртуальную среду.'
        }
    }
    if (!$NoPath -and !$AddPath -and !$Yes) {
        $reply = Read-Host 'Добавить mkgost в PATH? [д/Н]'
        $AddPath = $reply -match '^(д|да|y|yes)$'
    }
    if ($AddPath -and !$NoPath) {
        $scripts = Join-Path $base 'scripts'
        $userPath = [Environment]::GetEnvironmentVariable(
            'Path', 'User')
        $entries = @($userPath -split ';' | Where-Object { $_ })
        if ($entries -notcontains $scripts) {
            $newPath = (@($entries) + $scripts) -join ';'
            [Environment]::SetEnvironmentVariable(
                'Path', $newPath, 'User')
        }
        $env:Path = $scripts + ';' + $env:Path
        Write-Host 'PATH настроен. Откройте новый терминал.'
    }
    if (!$NoExample -and !$Example -and !$Yes) {
        $reply = Read-Host 'Создать hello-world здесь? [д/Н]'
        if ($reply -match '^(д|да|y|yes)$') {
            $Example = Join-Path (Get-Location) 'hello-world'
        }
    }
    if ($Example -and !$NoExample) {
        & $python -X utf8 $main init $Example
        if ($LASTEXITCODE -ne 0) {
            throw 'Учебный проект не создан.'
        }
    }
    Write-Host 'mkgost установлен. Проверка внешних движков:'
    & $python -X utf8 $main doctor
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'venv готова; движки ставятся отдельно.'
    }
    Write-Host "Без PATH: $base\scripts\mkgost.bat --help"
    exit 0
} catch {
    Write-Host ('Ошибка: ' + $_.Exception.Message)
    exit 2
}
