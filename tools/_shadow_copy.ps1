# Теневая копия файла куков Edge (требует админа, запускается через UAC один раз).
$ErrorActionPreference = "Stop"
$src = "C:\Users\DiRu\AppData\Local\Microsoft\Edge\User Data\Default\Network\Cookies"
$dst = "C:\Users\DiRu\AppData\Local\Temp\edge_cookies.bak"
$out = "C:\Users\DiRu\Desktop\trade-portable\logs\shadow.log"
"[shadow] start $(Get-Date -Format o)" | Out-File $out -Encoding utf8
$sc = (Get-CimInstance Win32_ShadowCopy) | Sort-Object InstallDate -Descending | Select-Object -First 1
if (-not $sc) {
    "[shadow] создаю тень" | Out-File $out -Append -Encoding utf8
    $res = (Get-WmiObject -List Win32_ShadowCopy).Create("C:\", "ClientAccessible")
    Start-Sleep -Seconds 2
    $sc = (Get-CimInstance Win32_ShadowCopy) | Sort-Object InstallDate -Descending | Select-Object -First 1
}
if ($sc) {
    $dev = $sc.DeviceObject.TrimEnd('\')
    $shadowPath = "$dev\Users\DiRu\AppData\Local\Microsoft\Edge\User Data\Default\Network\Cookies"
    "[shadow] device=$dev" | Out-File $out -Append -Encoding utf8
    Copy-Item -LiteralPath $shadowPath -Destination $dst -Force
    "[shadow] copied -> $dst ($((Get-Item $dst).Length) bytes)" | Out-File $out -Append -Encoding utf8
} else {
    "[shadow] shadow copy not created" | Out-File $out -Append -Encoding utf8
}
