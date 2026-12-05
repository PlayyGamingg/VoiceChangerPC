# Tự tải và cài VB-CABLE từ trang chính thức của VB-Audio (chạy khi cài đặt).
# Windows bắt buộc hiện 1 hộp thoại bảo mật của driver: người dùng bấm "Install Driver".
$ErrorActionPreference = "Stop"

# Đã cài rồi thì bỏ qua
if (Get-CimInstance Win32_SoundDevice -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "CABLE" }) {
    Write-Host "VB-CABLE da duoc cai."; exit 0
}

$url  = "https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack43.zip"
$sha  = "66FD0A4D9F4896FF41632B7E3D53892C085C4561F53E8AE8D0F0BC10EEDD1CDD"
$zip  = Join-Path $env:TEMP "VBCABLE_Driver_Pack43.zip"
$dir  = Join-Path $env:TEMP "VBCABLE_Driver_Pack43"

Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $sha) { throw "Sai checksum VB-CABLE, dung cai." }

if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }
Expand-Archive -Path $zip -DestinationPath $dir -Force

# Chạy bộ cài chính thức (cần quyền admin, installer này đã chạy với quyền admin)
Start-Process -FilePath (Join-Path $dir "VBCABLE_Setup_x64.exe") -Wait
Write-Host "Xong. Neu duoc yeu cau, hay khoi dong lai may."
exit 0
