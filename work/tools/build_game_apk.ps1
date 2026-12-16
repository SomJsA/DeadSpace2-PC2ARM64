param(
    [ValidateSet('internal', 'release')]
    [string]$Variant = 'internal'
)

$ErrorActionPreference = 'Continue'
$root = 'F:\DS2-Android-DSH'
$sdk = 'D:\AndroidSdkHLEIG'
$buildTools = Join-Path $sdk 'build-tools\35.0.0'
$androidJar = Join-Path $sdk 'platforms\android-35\android.jar'
$ndkRoot = Join-Path $sdk 'ndk\29.0.14206865'
$ndkBin = Join-Path $ndkRoot 'toolchains\llvm\prebuilt\windows-x86_64\bin'
$ndkSysroot = Join-Path $ndkRoot 'toolchains\llvm\prebuilt\windows-x86_64\sysroot'
$jdk = 'C:\Program Files\Microsoft\jdk-21.0.12.101-hotspot\bin'
$out = Join-Path $root 'work\build\android'
$keys = Join-Path $root 'work\keys'
$deliverables = Join-Path $root 'deliverables'
$evidence = Join-Path $root 'evidence'
$logPath = Join-Path $evidence ("build_android_r32_{0}.log" -f $Variant)

$env:JAVA_HOME = 'C:\Program Files\Microsoft\jdk-21.0.12.101-hotspot'
$env:PATH = "$jdk;$env:PATH"

New-Item -ItemType Directory -Force -Path $out, $keys, $deliverables, $evidence | Out-Null
$classes = Join-Path $out 'classes'
$dexDir = Join-Path $out 'dex'
$libDir = Join-Path $out 'lib\arm64-v8a'
Remove-Item -Recurse -Force $classes, $dexDir, $libDir -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $classes, $dexDir, $libDir | Out-Null
if (Test-Path $logPath) { Remove-Item $logPath }

function Step([string]$text) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $text
    Write-Host $line
    Add-Content -Path $logPath -Value $line -Encoding utf8
}

function Run([string]$exe, [string[]]$arguments) {
    $redacted = $arguments | ForEach-Object {
        if ($script:secret -and $_.Contains($script:secret)) { $_.Replace($script:secret, '***') } else { $_ }
    }
    $pretty = "$exe $($redacted -join ' ')"
    Step "RUN $pretty"
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $output = & $exe @arguments 2>&1
    $code = $LASTEXITCODE
    $ErrorActionPreference = $previous
    $output | Tee-Object -FilePath $logPath -Append | Out-Null
    if ($code -ne 0) {
        $output | Select-Object -Last 40 | ForEach-Object { Write-Output $_ }
        throw "command failed ($code): $pretty"
    }
    return $output
}

$versionName = if ($Variant -eq 'internal') { '0.2.12-internal' } else { '0.2.12' }
$versionCode = 14

Step "variant=$Variant versionName=$versionName"
Step "root=$root"

# --- 1. native ARM64 module ------------------------------------------------
$manifest = Join-Path $out 'AndroidManifest.xml'
$debuggable = if ($Variant -eq 'internal') { ' android:debuggable="true"' } else { '' }
$manifestText = (Get-Content (Join-Path $root 'work\android\AndroidManifest.xml.in') -Raw -Encoding utf8).
    Replace('@DEBUGGABLE@', $debuggable)
[System.IO.File]::WriteAllText($manifest, $manifestText, (New-Object System.Text.UTF8Encoding($false)))

$sources = @(
    'work\core\ds2_core.cpp',
    'work\core\ds2_hash.cpp',
    'work\core\ds2_validate.cpp',
    'work\aot\aot_runtime.cpp',
    'work\aot\recomp_state.cpp',
    'work\aot\recomp_core.cpp',
    'work\android\jni\ds2_jni.cpp'
) | ForEach-Object { Join-Path $root $_ }
$liftedSource = Join-Path $root 'work\build\aot\keyhash_body.c'

# Regenerate the lifted C from the real PC executable before compiling.
Step "lifting PC function 0x007423C0"
$liftOut = & python -B (Join-Path $root 'work\tools\lift_keyhash.py') 2>&1
$liftOut | Add-Content -Path $logPath -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw "lift_keyhash.py failed" }
Copy-Item (Join-Path $root 'work\build\aot\keyhash_lift.json') `
    (Join-Path $evidence 'aot_lift.json') -Force

$soPath = Join-Path $libDir 'libds2core.so'
$objDir = Join-Path $out 'obj'
New-Item -ItemType Directory -Force -Path $objDir | Out-Null
$liftedObj = Join-Path $objDir 'keyhash_body.o'
Run (Join-Path $ndkBin 'clang++.exe') @(
    '--target=aarch64-linux-android29',
    "--sysroot=$ndkSysroot",
    '-x', 'c', '-std=c11', '-O2', '-fPIC',
    '-Wall', '-Wextra', '-Wno-unused-variable', '-Wno-unused-label',
    "-I$root\work\aot",
    '-c', $liftedSource, '-o', $liftedObj)
$clangArgs = @(
    '--target=aarch64-linux-android29',
    "--sysroot=$ndkSysroot",
    '-std=c++17', '-O2', '-fPIC', '-shared',
    '-fno-exceptions', '-fno-rtti',
    '-static-libstdc++',
    '-Wall', '-Wextra', '-Wno-unused-parameter',
    '-Wl,-z,max-page-size=16384',
    '-Wl,-z,common-page-size=16384',
    '-Wl,--no-undefined',
    "-I$root\work\core",
    "-I$root\work\aot"
) + $sources + @($liftedObj, '-o', $soPath, '-llog')
Run (Join-Path $ndkBin 'clang++.exe') $clangArgs
$soSize = (Get-Item $soPath).Length
Step "native module built: $soPath ($soSize bytes)"

# The full port library from ext/android-port-build (lifted game + Win32 host + MojoShader).
$gameSo = Join-Path $root 'build\android\libds2.so'
if (-not (Test-Path $gameSo)) {
    throw "missing $gameSo; build it with ext/android-port-build/tools/build_android.py --shared"
}
Step "game library: $gameSo ($((Get-Item $gameSo).Length) bytes)"

# --- 2. java -> dex -------------------------------------------------------
$javaSources = Get-ChildItem (Join-Path $root 'work\android\java') -Recurse -Filter *.java |
    ForEach-Object { $_.FullName }
$argFile = Join-Path $out 'java-sources.txt'
[System.IO.File]::WriteAllLines($argFile, [string[]]$javaSources,
    (New-Object System.Text.UTF8Encoding($false)))
Run (Join-Path $jdk 'javac.exe') @(
    '-encoding', 'UTF-8', '--release', '8', '-Xlint:-options',
    '-classpath', $androidJar, '-d', $classes, "@$argFile")

$classFiles = Get-ChildItem $classes -Recurse -Filter *.class | ForEach-Object { $_.FullName }
Step "java classes: $($classFiles.Count)"
Run (Join-Path $buildTools 'd8.bat') (@(
    '--release', '--min-api', '29', '--lib', $androidJar,
    '--output', $dexDir) + $classFiles)
$dexPath = Join-Path $dexDir 'classes.dex'
Step "classes.dex: $((Get-Item $dexPath).Length) bytes"

# --- 3. link resources/manifest, then add code and native lib -------------
$baseApk = Join-Path $out 'base-unsigned.apk'
Run (Join-Path $buildTools 'aapt2.exe') @(
    'link', '-o', $baseApk, '-I', $androidJar,
    '--manifest', $manifest,
    '-A', (Join-Path $root 'work\android\assets'),
    '--min-sdk-version', '29', '--target-sdk-version', '35',
    '--version-code', "$versionCode", '--version-name', $versionName)

Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.IO.Compression
$zip = [System.IO.Compression.ZipFile]::Open($baseApk, 'Update')
[void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
    $zip, $dexPath, 'classes.dex', [System.IO.Compression.CompressionLevel]::Optimal)
[void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
    $zip, $soPath, 'lib/arm64-v8a/libds2core.so',
    [System.IO.Compression.CompressionLevel]::Optimal)
[void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
    $zip, $gameSo, 'lib/arm64-v8a/libds2.so',
    [System.IO.Compression.CompressionLevel]::Optimal)
$zip.Dispose()
Step "added classes.dex, lib/arm64-v8a/libds2core.so and lib/arm64-v8a/libds2.so"

$alignedApk = Join-Path $out 'aligned.apk'
Run (Join-Path $buildTools 'zipalign.exe') @('-f', '-p', '4', $baseApk, $alignedApk)

# --- 4. sign --------------------------------------------------------------
$keystore = Join-Path $keys 'ds2-internal.p12'
$passFile = Join-Path $keys 'keystore.pass'
if (-not (Test-Path $keystore)) {
    if (-not (Test-Path $passFile)) {
        $bytes = New-Object byte[] 18
        [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
        ([Convert]::ToBase64String($bytes)).Substring(0, 24) |
            Set-Content -Path $passFile -Encoding ascii -NoNewline
    }
    $storePass = Get-Content $passFile -Raw
    $script:secret = $storePass
    Run (Join-Path $jdk 'keytool.exe') @(
        '-genkeypair', '-keystore', $keystore, '-storetype', 'PKCS12',
        '-storepass', $storePass, '-keypass', $storePass, '-alias', 'ds2',
        '-keyalg', 'RSA', '-keysize', '2048', '-validity', '10000',
        '-dname', 'CN=DS2 Android Internal Candidate, OU=local, O=local, C=CN')
} else {
    $storePass = Get-Content $passFile -Raw
    $script:secret = $storePass
}
Step "keystore ready: $keystore"

$apkName = "DS2Game-arm64-$versionName.apk"
$apkPath = Join-Path $deliverables $apkName
if (Test-Path $apkPath) { Remove-Item $apkPath }
Run (Join-Path $buildTools 'apksigner.bat') @(
    'sign', '--ks', $keystore, '--ks-key-alias', 'ds2',
    '--ks-pass', "pass:$storePass", '--key-pass', "pass:$storePass",
    '--min-sdk-version', '29',
    '--v1-signing-enabled', 'true', '--v2-signing-enabled', 'true',
    '--v3-signing-enabled', 'true', '--v4-signing-enabled', 'false',
    '--out', $apkPath, $alignedApk)

# --- 5. verify ------------------------------------------------------------
$verify = Run (Join-Path $buildTools 'apksigner.bat') @(
    'verify', '--verbose', '--print-certs', $apkPath)
$verifyText = ($verify | Out-String)
Add-Content -Path $logPath -Value $verifyText -Encoding utf8
$verifyLegacy = Run (Join-Path $buildTools 'apksigner.bat') @(
    'verify', '--verbose', '--min-sdk-version', '21', $apkPath)
$verifyLegacyText = ($verifyLegacy | Out-String)
Add-Content -Path $logPath -Value $verifyLegacyText -Encoding utf8
$zipCheck = Run (Join-Path $buildTools 'zipalign.exe') @('-c', '-v', '4', $apkPath)
Add-Content -Path $logPath -Value ($zipCheck | Out-String) -Encoding utf8
$zipAlignOk = $true
$badging = Run (Join-Path $buildTools 'aapt2.exe') @('dump', 'badging', $apkPath)
Add-Content -Path $logPath -Value ($badging | Out-String) -Encoding utf8
$permissions = Run (Join-Path $buildTools 'aapt2.exe') @('dump', 'permissions', $apkPath)
Add-Content -Path $logPath -Value ($permissions | Out-String) -Encoding utf8

$check = Run 'python.exe' @('-B', (Join-Path $root 'tools/check_apk_data.py'), $apkPath)
$check | ForEach-Object { Step $_ }
$sha = (Get-FileHash -Algorithm SHA256 -Path $apkPath).Hash.ToLowerInvariant()
$size = (Get-Item $apkPath).Length
$entries = [System.IO.Compression.ZipFile]::OpenRead($apkPath).Entries |
    ForEach-Object { [PSCustomObject]@{ name = $_.FullName; size = $_.Length } }
$entries | Format-Table -AutoSize | Out-String | Add-Content -Path $logPath -Encoding utf8

$forbidden = $entries | Where-Object {
    $_.name -match '\.(exe|dat|vp6|bik|binka|p12|jks|keystore)$' -or
    $_.name -match 'deadspace2' -or $_.name -match 'keystore'
}

$summary = [ordered]@{
    variant = $Variant
    apk = $apkPath
    sha256 = $sha
    size_bytes = $size
    package = 'io.github.ds2port'
    version_name = $versionName
    version_code = $versionCode
    min_sdk = 29
    target_sdk = 35
    abi = 'arm64-v8a'
    native_lib_bytes = (Get-Item $gameSo).Length
    validation_lib_bytes = $soSize
    dex_bytes = (Get-Item $dexPath).Length
    signer_v1 = ($verifyLegacyText -match 'Verified using v1 scheme \(JAR signing\): true')
    signer_v2 = ($verifyLegacyText -match 'Verified using v2 scheme \(APK Signature Scheme v2\): true')
    signer_v3 = ($verifyText -match 'Verified using v3 scheme \(APK Signature Scheme v3\): true')
    zipalign_ok = $zipAlignOk
    permissions = @($permissions | ForEach-Object { $_.ToString().Trim() } | Where-Object { $_ })
    entry_count = $entries.Count
    entries = @($entries | ForEach-Object { $_.name })
    forbidden_entries = @($forbidden | ForEach-Object { $_.name })
    build_log = $logPath
}
$jsonPath = Join-Path $evidence ("build_android_r32_{0}.json" -f $Variant)
$summary | ConvertTo-Json -Depth 6 | Set-Content -Path $jsonPath -Encoding utf8

Step "APK: $apkPath"
Step "SHA-256: $sha"
Step "size: $size bytes"
Step "forbidden entries: $($forbidden.Count)"
Step "summary: $jsonPath"
if ($forbidden.Count -gt 0) { throw "APK contains forbidden entries" }
Write-Output 'BUILD OK'
exit 0
