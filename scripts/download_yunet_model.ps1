$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ModelDirectory = Join-Path $ProjectRoot "models"
$ModelPath = Join-Path $ModelDirectory "face_detection_yunet_2023mar.onnx"
$ModelUrl = "https://huggingface.co/opencv/face_detection_yunet/resolve/main/face_detection_yunet_2023mar.onnx"
$ExpectedSha256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"

New-Item -ItemType Directory -Force -Path $ModelDirectory | Out-Null
Write-Host "Dang tai model YuNet tu kho OpenCV tren Hugging Face..."
Invoke-WebRequest -Uri $ModelUrl -OutFile $ModelPath

$ActualSha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $ModelPath).Hash.ToLowerInvariant()
if ($ActualSha256 -ne $ExpectedSha256) {
    Remove-Item -LiteralPath $ModelPath -Force
    throw "SHA-256 khong khop. Model da tai bi xoa de tranh su dung file loi."
}

Write-Host "Da tai va xac minh model YuNet: $ModelPath" -ForegroundColor Green
Write-Host "SHA-256: $ActualSha256"

