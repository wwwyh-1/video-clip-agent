<#
.SYNOPSIS
    视频剪辑智能体 - 启动引导脚本
.DESCRIPTION
    自动检测并补全运行环境：Python、Node.js、FFmpeg、Whisper 模型、Python 依赖。
    所有路径根据脚本自身位置动态计算，支持中文路径和空格。
    安装日志写入 bootstrap/bootstrap.log，不污染标准输出。
.NOTES
    版本: 1.0.0
    作者: AiPy
#>
#Requires -Version 5.1
# ========== 初始化 ==========
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
# 脚本所在目录 = 项目根目录
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
# 日志文件
$LogFile = Join-Path $ScriptDir "bootstrap.log"
$StartTime = Get-Date
function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $logLine = "[$timestamp] [$Level] $Message"
    Add-Content -Path $LogFile -Value $logLine -Encoding UTF8
    if ($Level -eq "ERROR") {
        Write-Host "  ❌ $Message" -ForegroundColor Red
    } elseif ($Level -eq "WARN") {
        Write-Host "  ⚠️  $Message" -ForegroundColor Yellow
    } elseif ($Level -eq "SUCCESS") {
        Write-Host "  ✅ $Message" -ForegroundColor Green
    } elseif ($Level -eq "SKIP") {
        Write-Host "  ⏭️  $Message" -ForegroundColor Cyan
    } else {
        Write-Host "  ℹ️  $Message" -ForegroundColor Gray
    }
}
# 确保日志目录存在
$null = New-Item -ItemType Directory -Force -Path $ScriptDir
Write-Log "===== 视频剪辑智能体 - 启动引导 ====="
Write-Log "项目根目录: $ProjectRoot"
Write-Log "开始时间: $StartTime"
# ========== 完成标志 ==========
$ReadyFlag = Join-Path $ScriptDir ".bootstrap_ready"
$ReadyVersion = "1.0.0"
# 检查是否已经完成引导
if (Test-Path $ReadyFlag) {
    $flagContent = Get-Content $ReadyFlag -Raw -ErrorAction SilentlyContinue
    if ($flagContent -and $flagContent.Trim() -eq $ReadyVersion) {
        Write-Log "引导已完成 (版本 $ReadyVersion)，跳过依赖检查" "SKIP"
        Write-Log "如需重新检查，请删除文件: $ReadyFlag"
        # 输出成功信号
        Write-Host "BOOTSTRAP_READY=true"
        exit 0
    }
}
# ========== 工具函数 ==========
function Get-FileHashSha256 {
    param([string]$FilePath)
    if (-not (Test-Path $FilePath)) { return $null }
    try {
        $hash = Get-FileHash -Path $FilePath -Algorithm SHA256
        return $hash.Hash.ToLower()
    } catch {
        return $null
    }
}
function Test-PathExists {
    param([string]$Path)
    return (Test-Path $Path -PathType Leaf)
}
function Get-SystemPython {
    <#
    .SYNOPSIS
        查找系统中可用的 Python
    #>
    # 1. 检查 python3.11
    $candidates = @(
        "python3.11", "python3", "python"
    )
    foreach ($cmd in $candidates) {
        try {
            $result = & $cmd --version 2>&1
            if ($LASTEXITCODE -eq 0 -and $result -match "Python (\d+\.\d+)") {
                $ver = [version]$Matches[1]
                if ($ver -ge [version]"3.11.0" -and $ver -le [version]"3.12.99") {
                    $path = (Get-Command $cmd -ErrorAction SilentlyContinue).Source
                    if ($path) {
                        return @{ Path = $path; Version = $ver.ToString() }
                    }
                }
            }
        } catch { }
    }
    # 2. 检查常见安装路径
    $commonPaths = @(
        "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
        "${env:ProgramFiles}\Python311\python.exe",
        "${env:ProgramFiles}\Python312\python.exe",
        "${env:ProgramFiles(x86)}\Python311\python.exe",
        "C:\Python311\python.exe",
        "C:\Python312\python.exe"
    )
    foreach ($p in $commonPaths) {
        if (Test-Path $p) {
            try {
                $result = & $p --version 2>&1
                if ($LASTEXITCODE -eq 0 -and $result -match "Python (\d+\.\d+)") {
                    $ver = [version]$Matches[1]
                    if ($ver -ge [version]"3.11.0" -and $ver -le [version]"3.12.99") {
                        return @{ Path = $p; Version = $ver.ToString() }
                    }
                }
            } catch { }
        }
    }
    return $null
}
function Get-SystemNode {
    <#
    .SYNOPSIS
        查找系统中可用的 Node.js
    #>
    try {
        $result = & node --version 2>&1
        if ($LASTEXITCODE -eq 0 -and $result -match "v(\d+)") {
            $major = [int]$Matches[1]
            if ($major -ge 18) {
                $path = (Get-Command node -ErrorAction SilentlyContinue).Source
                if ($path) {
                    return @{ Path = $path; Version = $result.Trim() }
                }
            }
        }
    } catch { }
    return $null
}
function Get-SystemFFmpeg {
    <#
    .SYNOPSIS
        查找系统中可用的 FFmpeg
    #>
    # 1. PATH 中查找
    try {
        $result = & ffmpeg -version 2>&1
        if ($LASTEXITCODE -eq 0 -and $result -match "ffmpeg version (\S+)") {
            $path = (Get-Command ffmpeg -ErrorAction SilentlyContinue).Source
            if ($path) {
                return @{ Path = $path; Version = $Matches[1] }
            }
        }
    } catch { }
    # 2. 常见安装路径
    $commonPaths = @(
        "${env:ProgramFiles}\ffmpeg\bin\ffmpeg.exe",
        "${env:ProgramFiles(x86)}\ffmpeg\bin\ffmpeg.exe",
        "$env:LOCALAPPDATA\ffmpeg\bin\ffmpeg.exe",
        "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\*\ffmpeg.exe",
        "$env:LOCALAPPDATA\scoop\apps\ffmpeg\current\bin\ffmpeg.exe",
        "${env:ProgramData}\chocolatey\bin\ffmpeg.exe"
    )
    foreach ($pattern in $commonPaths) {
        $matches = Get-ChildItem -Path $pattern -ErrorAction SilentlyContinue
        foreach ($m in $matches) {
            if (Test-Path $m.FullName) {
                return @{ Path = $m.FullName; Version = "system" }
            }
        }
    }
    return $null
}
function Get-SystemFFprobe {
    <#
    .SYNOPSIS
        查找系统中可用的 FFprobe
    #>
    # 1. 与 ffmpeg 同目录
    $ffmpeg = Get-SystemFFmpeg
    if ($ffmpeg) {
        $ffprobePath = Join-Path (Split-Path $ffmpeg.Path -Parent) "ffprobe.exe"
        if (Test-Path $ffprobePath) {
            return @{ Path = $ffprobePath; Version = $ffmpeg.Version }
        }
    }
    # 2. PATH 中查找
    try {
        $result = & ffprobe -version 2>&1
        if ($LASTEXITCODE -eq 0 -and $result -match "ffprobe version") {
            $path = (Get-Command ffprobe -ErrorAction SilentlyContinue).Source
            if ($path) {
                return @{ Path = $path; Version = "system" }
            }
        }
    } catch { }
    return $null
}
function Test-WhisperModel {
    <#
    .SYNOPSIS
        检查 Whisper 模型是否完整
    #>
    param([string]$ModelDir)
    $requiredFiles = @("model.bin", "config.json", "tokenizer.json")
    foreach ($file in $requiredFiles) {
        $filePath = Join-Path $ModelDir $file
        if (-not (Test-Path $filePath)) {
            return $false
        }
    }
    return $true
}
function Invoke-DownloadWithResume {
    <#
    .SYNOPSIS
        断点续传下载文件
    #>
    param(
        [string]$Url,
        [string]$OutputPath,
        [string]$ExpectedHash = $null,
        [int]$TimeoutSeconds = 300
    )
    $outputDir = Split-Path $OutputPath -Parent
    $null = New-Item -ItemType Directory -Force -Path $outputDir
    
    # 临时文件
    $tempPath = "$OutputPath.tmp"
    
    # 检查是否已有部分下载
    $startOffset = 0
    if (Test-Path $tempPath) {
        $startOffset = (Get-Item $tempPath).Length
        Write-Log "检测到部分下载 ($startOffset 字节)，尝试续传" "WARN"
    }
    
    try {
        # 使用 .NET WebClient 支持续传
        $client = New-Object System.Net.WebClient
        if ($startOffset -gt 0) {
            $client.AddRange($startOffset)
        }
        $downloadJob = $client.DownloadFileTaskAsync($Url, $tempPath)
        $timeout = [TimeSpan]::FromSeconds($TimeoutSeconds)
        if (-not $downloadJob.Wait($timeout)) {
            $client.CancelAsync()
            throw "下载超时 ($TimeoutSeconds 秒)"
        }
        $client.Dispose()
        
        # 验证文件
        if (-not (Test-Path $tempPath)) {
            throw "下载失败：文件未生成"
        }
        $fileSize = (Get-Item $tempPath).Length
        if ($fileSize -eq 0) {
            Remove-Item $tempPath -Force -ErrorAction SilentlyContinue
            throw "下载失败：文件为空"
        }
        
        # 校验 SHA-256
        if ($ExpectedHash) {
            $actualHash = Get-FileHashSha256 -FilePath $tempPath
            if ($actualHash -ne $ExpectedHash.ToLower()) {
                Remove-Item $tempPath -Force -ErrorAction SilentlyContinue
                throw "SHA-256 校验失败：期望 $ExpectedHash，实际 $actualHash"
            }
        }
        
        # 原子移动
        if (Test-Path $OutputPath) {
            Remove-Item $OutputPath -Force -ErrorAction SilentlyContinue
        }
        Move-Item $tempPath $OutputPath -Force
        
        return @{ Success = $true; Size = $fileSize }
    } catch {
        Write-Log "下载失败: $_" "ERROR"
        return @{ Success = $false; Error = $_.Exception.Message }
    }
}
function Invoke-DownloadHuggingFaceFile {
    <#
    .SYNOPSIS
        下载 Hugging Face 模型文件
    #>
    param(
        [string]$RepoId,
        [string]$FileName,
        [string]$OutputDir,
        [int]$TimeoutSeconds = 600
    )
    $url = "https://huggingface.co/$RepoId/resolve/main/$FileName"
    $outputPath = Join-Path $OutputDir $FileName
    $null = New-Item -ItemType Directory -Force -Path $OutputDir
    
    # 检查是否已存在
    if (Test-Path $outputPath) {
        $fileSize = (Get-Item $outputPath).Length
        if ($fileSize -gt 0) {
            Write-Log "文件已存在: $FileName ($([math]::Round($fileSize/1MB, 2)) MB)" "SKIP"
            return @{ Success = $true; Skipped = $true }
        }
    }
    
    Write-Log "正在下载: $FileName"
    return Invoke-DownloadWithResume -Url $url -OutputPath $outputPath -TimeoutSeconds $TimeoutSeconds
}
# ========== 阶段 1: 检查 Python ==========
Write-Log "===== 阶段 1: Python ====="
$PythonPath = $null
$PythonVersion = $null
# 1. 检查项目内置 Python
$BuiltinPython = Join-Path $ProjectRoot "runtime\python\python.exe"
if (Test-Path $BuiltinPython) {
    try {
        $result = & $BuiltinPython --version 2>&1
        if ($LASTEXITCODE -eq 0 -and $result -match "Python (\d+\.\d+)") {
            $ver = [version]$Matches[1]
            if ($ver -ge [version]"3.11.0" -and $ver -le [version]"3.12.99") {
                $PythonPath = $BuiltinPython
                $PythonVersion = $result.Trim()
                Write-Log "使用项目内置 Python: $PythonPath ($PythonVersion)" "SUCCESS"
            }
        }
    } catch {
        Write-Log "项目内置 Python 不可用: $_" "WARN"
    }
}
# 2. 检查系统 Python
if (-not $PythonPath) {
    $sysPython = Get-SystemPython
    if ($sysPython) {
        $PythonPath = $sysPython.Path
        $PythonVersion = $sysPython.Version
        Write-Log "使用系统 Python: $PythonPath (v$PythonVersion)" "SUCCESS"
    }
}
# 3. 下载 Python
if (-not $PythonPath) {
    Write-Log "未找到兼容的 Python，需要下载便携版" "WARN"
    Write-Log "注意：下载 Python 需要网络连接" "WARN"
    $pythonUrl = "https://www.python.org/ftp/python/3.11.9/python-3.11.9-embed-amd64.zip"
    $pythonZip = Join-Path $ProjectRoot "runtime\python.zip"
    $pythonDir = Join-Path $ProjectRoot "runtime\python"
    
    $result = Invoke-DownloadWithResume -Url $pythonUrl -OutputPath $pythonZip -TimeoutSeconds 300
    if ($result.Success) {
        Write-Log "下载完成，正在解压..."
        try {
            # 解压
            $null = New-Item -ItemType Directory -Force -Path $pythonDir
            Expand-Archive -Path $pythonZip -DestinationPath $pythonDir -Force
            Remove-Item $pythonZip -Force -ErrorAction SilentlyContinue
            
            # 验证
            $BuiltinPython = Join-Path $pythonDir "python.exe"
            if (Test-Path $BuiltinPython) {
                $result = & $BuiltinPython --version 2>&1
                if ($LASTEXITCODE -eq 0) {
                    $PythonPath = $BuiltinPython
                    $PythonVersion = $result.Trim()
                    Write-Log "Python 便携版已安装: $PythonPath ($PythonVersion)" "SUCCESS"
                    
                    # 嵌入式 Python 需要启用 site-packages
                    $pthFile = Join-Path $pythonDir "python311._pth"
                    if (Test-Path $pthFile) {
                        $content = Get-Content $pthFile -Raw
                        if ($content -notmatch "^import site") {
                            $content = $content.TrimEnd() + "`r`nimport site`r`n"
                            Set-Content -Path $pthFile -Value $content -Encoding UTF8
                            Write-Log "已启用嵌入式 Python 的 site-packages" "INFO"
                        }
                    }
                    
                    # 安装 pip
                    $getPipUrl = "https://bootstrap.pypa.io/get-pip.py"
                    $getPipPath = Join-Path $pythonDir "get-pip.py"
                    try {
                        Invoke-WebRequest -Uri $getPipUrl -OutFile $getPipPath -UseBasicParsing -TimeoutSec 60
                        & $PythonPath $getPipPath --no-warn-script-location 2>&1 | Out-Null
                        Remove-Item $getPipPath -Force -ErrorAction SilentlyContinue
                        Write-Log "pip 已安装" "SUCCESS"
                    } catch {
                        Write-Log "pip 安装失败（可手动安装）: $_" "WARN"
                    }
                } else {
                    throw "Python 验证失败"
                }
            } else {
                throw "解压后未找到 python.exe"
            }
        } catch {
            Write-Log "Python 安装失败: $_" "ERROR"
            Remove-Item $pythonZip -Force -ErrorAction SilentlyContinue
        }
    } else {
        Write-Log "Python 下载失败: $($result.Error)" "ERROR"
        Write-Log "请手动安装 Python 3.11 x64 后重试" "ERROR"
    }
}
# ========== 阶段 2: 安装 Python 依赖 ==========
if ($PythonPath) {
    Write-Log "===== 阶段 2: Python 依赖 ====="
    
    # 确定 site-packages 路径
    $sitePackages = & $PythonPath -c "import site; print(site.getsitepackages()[0])" 2>&1
    if ($LASTEXITCODE -eq 0 -and $sitePackages) {
        $sitePackages = $sitePackages.Trim()
        Write-Log "site-packages: $sitePackages" "INFO"
    }
    
    # 检查关键依赖是否已安装
    $requiredPackages = @("pydantic", "faster_whisper", "ctranslate2", "onnxruntime", "av", "numpy")
    $allInstalled = $true
    foreach ($pkg in $requiredPackages) {
        $check = & $PythonPath -c "import $pkg; print('ok')" 2>&1
        if ($LASTEXITCODE -ne 0) {
            $allInstalled = $false
            Write-Log "依赖未安装: $pkg" "WARN"
        }
    }
    
    if (-not $allInstalled) {
        Write-Log "正在安装 Python 依赖..."
        $reqFile = Join-Path $ProjectRoot "requirements-lock.txt"
        if (Test-Path $reqFile) {
            # 使用 requirements-lock.txt
            $installResult = & $PythonPath -m pip install -r $reqFile --no-warn-script-location 2>&1
            if ($LASTEXITCODE -eq 0) {
                Write-Log "Python 依赖安装完成" "SUCCESS"
            } else {
                Write-Log "依赖安装失败，尝试逐个安装..." "WARN"
                # 逐个安装关键包
                $packages = @(
                    "pydantic>=2.0.0",
                    "faster-whisper>=1.0.0",
                    "ctranslate2>=4.0.0",
                    "onnxruntime>=1.15.0",
                    "av>=18.0.0",
                    "numpy>=1.24.0",
                    "zhconv>=1.4.3",
                    "PyYAML>=6.0",
                    "tqdm>=4.60.0",
                    "tokenizers>=0.15.0",
                    "huggingface_hub>=0.20.0"
                )
                foreach ($pkg in $packages) {
                    Write-Log "安装: $pkg"
                    & $PythonPath -m pip install $pkg --no-warn-script-location 2>&1 | Out-Null
                }
                Write-Log "Python 依赖安装完成（逐个安装）" "SUCCESS"
            }
        } else {
            Write-Log "requirements-lock.txt 不存在，直接安装关键包" "WARN"
            & $PythonPath -m pip install pydantic faster-whisper ctranslate2 onnxruntime av numpy zhconv PyYAML tqdm tokenizers huggingface_hub --no-warn-script-location 2>&1 | Out-Null
            Write-Log "Python 依赖安装完成" "SUCCESS"
        }
        
        # 验证
        $verifyOk = $true
        foreach ($pkg in $requiredPackages) {
            $check = & $PythonPath -c "import $pkg; print('ok')" 2>&1
            if ($LASTEXITCODE -ne 0) {
                Write-Log "依赖验证失败: $pkg" "ERROR"
                $verifyOk = $false
            }
        }
        if ($verifyOk) {
            Write-Log "所有 Python 依赖验证通过" "SUCCESS"
        }
    } else {
        Write-Log "所有 Python 依赖已安装，跳过" "SKIP"
    }
}
# ========== 阶段 3: 检查 Node.js ==========
Write-Log "===== 阶段 3: Node.js ====="
$NodePath = $null
$NodeVersion = $null
# 1. 检查项目内置 Node.js
$BuiltinNode = Join-Path $ProjectRoot "runtime\node\node.exe"
if (Test-Path $BuiltinNode) {
    try {
        $result = & $BuiltinNode --version 2>&1
        if ($LASTEXITCODE -eq 0 -and $result -match "v(\d+)") {
            $major = [int]$Matches[1]
            if ($major -ge 18) {
                $NodePath = $BuiltinNode
                $NodeVersion = $result.Trim()
                Write-Log "使用项目内置 Node.js: $NodePath ($NodeVersion)" "SUCCESS"
            }
        }
    } catch {
        Write-Log "项目内置 Node.js 不可用: $_" "WARN"
    }
}
# 2. 检查系统 Node.js
if (-not $NodePath) {
    $sysNode = Get-SystemNode
    if ($sysNode) {
        $NodePath = $sysNode.Path
        $NodeVersion = $sysNode.Version
        Write-Log "使用系统 Node.js: $NodePath ($NodeVersion)" "SUCCESS"
    }
}
# 3. 下载 Node.js
if (-not $NodePath) {
    Write-Log "未找到兼容的 Node.js，需要下载便携版" "WARN"
    $nodeUrl = "https://nodejs.org/dist/v22.14.0/node-v22.14.0-win-x64.zip"
    $nodeZip = Join-Path $ProjectRoot "runtime\node.zip"
    $nodeDir = Join-Path $ProjectRoot "runtime\node"
    
    $result = Invoke-DownloadWithResume -Url $nodeUrl -OutputPath $nodeZip -TimeoutSeconds 300
    if ($result.Success) {
        Write-Log "下载完成，正在解压..."
        try {
            $null = New-Item -ItemType Directory -Force -Path $nodeDir
            Expand-Archive -Path $nodeZip -DestinationPath $nodeDir -Force
            Remove-Item $nodeZip -Force -ErrorAction SilentlyContinue
            
            # node-v22.14.0-win-x64 目录下还有一层
            $nestedDir = Get-ChildItem -Path $nodeDir -Directory | Select-Object -First 1
            if ($nestedDir) {
                $nestedNode = Join-Path $nestedDir.FullName "node.exe"
                if (Test-Path $nestedNode) {
                    # 把内容移到上层
                    Get-ChildItem -Path $nestedDir.FullName | Move-Item -Destination $nodeDir -Force
                    Remove-Item $nestedDir.FullName -Force -Recurse -ErrorAction SilentlyContinue
                }
            }
            
            $BuiltinNode = Join-Path $nodeDir "node.exe"
            if (Test-Path $BuiltinNode) {
                $result = & $BuiltinNode --version 2>&1
                if ($LASTEXITCODE -eq 0) {
                    $NodePath = $BuiltinNode
                    $NodeVersion = $result.Trim()
                    Write-Log "Node.js 便携版已安装: $NodePath ($NodeVersion)" "SUCCESS"
                }
            }
        } catch {
            Write-Log "Node.js 安装失败: $_" "ERROR"
            Remove-Item $nodeZip -Force -ErrorAction SilentlyContinue
        }
    } else {
        Write-Log "Node.js 下载失败: $($result.Error)" "ERROR"
        Write-Log "请手动安装 Node.js 18+ 后重试" "ERROR"
    }
}
# ========== 阶段 4: 检查 FFmpeg ==========
Write-Log "===== 阶段 4: FFmpeg ====="
$FfmpegPath = $null
$FfprobePath = $null
# 1. 检查项目内置 FFmpeg
$BuiltinFfmpeg = Join-Path $ProjectRoot "runtime\ffmpeg\bin\ffmpeg.exe"
$BuiltinFfprobe = Join-Path $ProjectRoot "runtime\ffmpeg\bin\ffprobe.exe"
if (Test-Path $BuiltinFfmpeg -and (Test-Path $BuiltinFfprobe)) {
    try {
        $result = & $BuiltinFfmpeg -version 2>&1
        if ($LASTEXITCODE -eq 0 -and $result -match "ffmpeg version") {
            $FfmpegPath = $BuiltinFfmpeg
            $FfprobePath = $BuiltinFfprobe
            Write-Log "使用项目内置 FFmpeg: $FfmpegPath" "SUCCESS"
        }
    } catch {
        Write-Log "项目内置 FFmpeg 不可用: $_" "WARN"
    }
}
# 2. 检查系统 FFmpeg
if (-not $FfmpegPath) {
    $sysFfmpeg = Get-SystemFFmpeg
    $sysFfprobe = Get-SystemFFprobe
    if ($sysFfmpeg -and $sysFfprobe) {
        $FfmpegPath = $sysFfmpeg.Path
        $FfprobePath = $sysFfprobe.Path
        Write-Log "使用系统 FFmpeg: $FfmpegPath" "SUCCESS"
        Write-Log "使用系统 FFprobe: $FfprobePath" "SUCCESS"
    }
}
# 3. 下载 FFmpeg
if (-not $FfmpegPath) {
    Write-Log "未找到 FFmpeg，需要下载便携版" "WARN"
    $ffmpegUrl = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
    $ffmpegZip = Join-Path $ProjectRoot "runtime\ffmpeg.zip"
    $ffmpegDir = Join-Path $ProjectRoot "runtime\ffmpeg"
    
    $result = Invoke-DownloadWithResume -Url $ffmpegUrl -OutputPath $ffmpegZip -TimeoutSeconds 300
    if ($result.Success) {
        Write-Log "下载完成，正在解压..."
        try {
            $null = New-Item -ItemType Directory -Force -Path $ffmpegDir
            Expand-Archive -Path $ffmpegZip -DestinationPath $ffmpegDir -Force
            Remove-Item $ffmpegZip -Force -ErrorAction SilentlyContinue
            
            # ffmpeg-release-essentials 目录下还有一层
            $nestedDir = Get-ChildItem -Path $ffmpegDir -Directory | Select-Object -First 1
            if ($nestedDir) {
                $nestedFfmpeg = Join-Path $nestedDir.FullName "bin\ffmpeg.exe"
                $nestedFfprobe = Join-Path $nestedDir.FullName "bin\ffprobe.exe"
                if (Test-Path $nestedFfmpeg) {
                    # 创建 bin 目录并移动
                    $binDir = Join-Path $ffmpegDir "bin"
                    $null = New-Item -ItemType Directory -Force -Path $binDir
                    Move-Item -Path $nestedFfmpeg -Destination $binDir -Force
                    Move-Item -Path $nestedFfprobe -Destination $binDir -Force
                    # 复制许可证
                    $licenseFiles = Get-ChildItem -Path $nestedDir.FullName -Filter "*.txt" -ErrorAction SilentlyContinue
                    foreach ($lf in $licenseFiles) {
                        Copy-Item -Path $lf.FullName -Destination $ffmpegDir -Force
                    }
                    Remove-Item $nestedDir.FullName -Force -Recurse -ErrorAction SilentlyContinue
                }
            }
            
            $BuiltinFfmpeg = Join-Path $ffmpegDir "bin\ffmpeg.exe"
            $BuiltinFfprobe = Join-Path $ffmpegDir "bin\ffprobe.exe"
            if (Test-Path $BuiltinFfmpeg -and (Test-Path $BuiltinFfprobe)) {
                $result = & $BuiltinFfmpeg -version 2>&1
                if ($LASTEXITCODE -eq 0) {
                    $FfmpegPath = $BuiltinFfmpeg
                    $FfprobePath = $BuiltinFfprobe
                    Write-Log "FFmpeg 便携版已安装" "SUCCESS"
                }
            }
        } catch {
            Write-Log "FFmpeg 安装失败: $_" "ERROR"
            Remove-Item $ffmpegZip -Force -ErrorAction SilentlyContinue
        }
    } else {
        Write-Log "FFmpeg 下载失败: $($result.Error)" "ERROR"
        Write-Log "请手动安装 FFmpeg 后重试" "ERROR"
    }
}
# ========== 阶段 5: 检查 Whisper 模型 ==========
Write-Log "===== 阶段 5: Whisper 模型 ====="
$ModelDir = Join-Path $ProjectRoot "models\faster-whisper-base"
$ModelReady = $false
if (Test-Path $ModelDir) {
    $modelOk = Test-WhisperModel -ModelDir $ModelDir
    if ($modelOk) {
        Write-Log "Whisper base 模型已存在" "SUCCESS"
        $ModelReady = $true
    } else {
        Write-Log "模型文件不完整，需要重新下载" "WARN"
    }
} else {
    Write-Log "模型目录不存在，需要下载" "WARN"
}
if (-not $ModelReady) {
    Write-Log "正在下载 Whisper base 模型..."
    $null = New-Item -ItemType Directory -Force -Path $ModelDir
    
    $modelFiles = @(
        "model.bin",
        "config.json",
        "tokenizer.json",
        "vocabulary.json",
        "preprocessor_config.json"
    )
    
    $allSuccess = $true
    foreach ($file in $modelFiles) {
        $result = Invoke-DownloadHuggingFaceFile -RepoId "Systran/faster-whisper-base" -FileName $file -OutputDir $ModelDir -TimeoutSeconds 600
        if (-not $result.Success) {
            $allSuccess = $false
            Write-Log "下载失败: $file" "ERROR"
        }
    }
    
    if ($allSuccess) {
        $ModelReady = $true
        Write-Log "Whisper base 模型下载完成" "SUCCESS"
        
        # 验证模型能否加载
        if ($PythonPath -and $ModelReady) {
            Write-Log "正在验证模型加载..."
            $verifyScript = @"
import sys
sys.path.insert(0, r'$((Join-Path $ProjectRoot "runtime\python\Lib\site-packages").Replace('\', '\\'))')
try:
    from faster_whisper import WhisperModel
    model = WhisperModel(r'$($ModelDir.Replace('\', '\\'))', device='cpu', compute_type='int8')
    print('MODEL_LOAD_OK')
except Exception as e:
    print(f'MODEL_LOAD_FAIL: {e}')
"@
            $verifyResult = & $PythonPath -c $verifyScript 2>&1
            if ($verifyResult -match "MODEL_LOAD_OK") {
                Write-Log "Whisper 模型加载验证通过" "SUCCESS"
            } else {
                Write-Log "Whisper 模型加载验证失败: $verifyResult" "WARN"
            }
        }
    } else {
        Write-Log "部分模型文件下载失败，请检查网络后重试" "ERROR"
        Write-Log "缺少的模型文件可能导致语音识别功能不可用" "ERROR"
    }
}
# ========== 阶段 6: 写入完成标志 ==========
$allReady = ($PythonPath -ne $null) -and ($NodePath -ne $null) -and ($FfmpegPath -ne $null) -and ($FfprobePath -ne $null)
if ($allReady) {
    Set-Content -Path $ReadyFlag -Value $ReadyVersion -Encoding UTF8 -NoNewline
    Write-Log "===== 引导完成 =====" "SUCCESS"
    Write-Log "Python: $PythonPath ($PythonVersion)" "SUCCESS"
    Write-Log "Node.js: $NodePath ($NodeVersion)" "SUCCESS"
    Write-Log "FFmpeg: $FfmpegPath" "SUCCESS"
    Write-Log "FFprobe: $FfprobePath" "SUCCESS"
    Write-Log "Whisper 模型: $(if($ModelReady){'就绪'}else{'缺失'})" $(if($ModelReady){"SUCCESS"}else{"ERROR"})
    
    $EndTime = Get-Date
    $Duration = $EndTime - $StartTime
    Write-Log "总耗时: $($Duration.TotalSeconds.ToString('F1')) 秒"
    
    # 输出环境变量信息（供启动脚本使用）
    Write-Host "BOOTSTRAP_READY=true"
    Write-Host "PYTHON_PATH=$PythonPath"
    Write-Host "NODE_PATH=$NodePath"
    Write-Host "FFMPEG_PATH=$FfmpegPath"
    Write-Host "FFPROBE_PATH=$FfprobePath"
    Write-Host "MODEL_DIR=$ModelDir"
    Write-Host "PROJECT_ROOT=$ProjectRoot"
    
    exit 0
} else {
    Write-Log "===== 引导未完成 =====" "ERROR"
    if (-not $PythonPath) { Write-Log "  - Python: 缺失" "ERROR" }
    if (-not $NodePath) { Write-Log "  - Node.js: 缺失" "ERROR" }
    if (-not $FfmpegPath) { Write-Log "  - FFmpeg: 缺失" "ERROR" }
    if (-not $FfprobePath) { Write-Log "  - FFprobe: 缺失" "ERROR" }
    Write-Log "请检查网络连接后重试，或手动安装缺失组件" "ERROR"
    exit 1
}