# Installs Curlew for the current user on Windows 10 or 11:
#   irm https://usecurlew.com/install.ps1 | iex
#
# It downloads the latest release from GitHub, checks its SHA-256 sum, and writes
#   %LOCALAPPDATA%\Programs\Curlew   the program, which then is on your PATH
#   Curlew in the Start menu
# It never needs an administrator. $env:CURLEW_BIN changes the folder, $env:CURLEW_VERSION (like v0.4.0) picks a release.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'  # Drawing it slows Windows PowerShell's downloads down
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $work = Join-Path ([IO.Path]::GetTempPath()) "curlew-$([Guid]::NewGuid())"
    try {
        if (-not [Environment]::Is64BitOperatingSystem) { throw 'it needs a 64-bit Windows.' }
        $file = 'curlew-windows-x86_64.zip'
        $releases = 'https://github.com/n1crack/curlew/releases'
        $from = if ($env:CURLEW_FROM) { $env:CURLEW_FROM } elseif ($env:CURLEW_VERSION) { "$releases/download/$env:CURLEW_VERSION" } else { "$releases/latest/download" }
        $bin = if ($env:CURLEW_BIN) { $env:CURLEW_BIN } else { Join-Path $env:LOCALAPPDATA 'Programs\Curlew' }

        New-Item -ItemType Directory -Force $work, $bin | Out-Null
        Invoke-WebRequest -UseBasicParsing "$from/$file" -OutFile "$work\$file"
        Invoke-WebRequest -UseBasicParsing "$from/SHA256SUMS" -OutFile "$work\SHA256SUMS"
        $want = Get-Content "$work\SHA256SUMS" | ForEach-Object { $sum, $name = $_ -split '\s+\*?', 2; if ($name -eq $file) { $sum } }
        if (-not $want -or (Get-FileHash "$work\$file" -Algorithm SHA256).Hash -ne $want) { throw "the download doesn't match its SHA-256 sum." }
        Expand-Archive "$work\$file" $work
        $new = Join-Path $work 'curlew-windows-x86_64'
        $version = & "$new\curlew.exe" --version
        if (-not $version) { throw "the program doesn't start on this computer." }

        # One that runs now can be renamed, but not replaced
        foreach ($name in 'curlew.exe', 'curlew-window.exe') {
            $old = Join-Path $bin $name
            Get-ChildItem $bin -Filter "$name.*.old" | Remove-Item -Force -ErrorAction SilentlyContinue
            if (Test-Path $old) { Move-Item $old "$old.$([Guid]::NewGuid().ToString('N')).old" }
            Move-Item "$new\$name" $old
            Get-ChildItem $bin -Filter "$name.*.old" | Remove-Item -Force -ErrorAction SilentlyContinue
        }
        Copy-Item -Recurse -Force "$new\licenses", "$new\LICENSE" $bin

        if (-not $env:CURLEW_FROM -or $env:CURLEW_SHORTCUT) {
            $link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) 'Curlew.lnk'))
            $link.TargetPath = Join-Path $bin 'curlew-window.exe'
            $link.IconLocation = Join-Path $bin 'curlew.exe'
            $link.WorkingDirectory = $env:USERPROFILE
            $link.Description = 'A small, fast API client'
            $link.Save()

            # The user's own PATH, as it's written: %names% in it stay names
            $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
            $path = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
            if (($path -split ';' | ForEach-Object { [Environment]::ExpandEnvironmentVariables($_).TrimEnd('\') }) -notcontains $bin.TrimEnd('\')) {
                $key.SetValue('Path', (($path.TrimEnd(';'), $bin | Where-Object { $_ }) -join ';'), 'ExpandString')
                # Tells the other programs
                [Environment]::SetEnvironmentVariable('CURLEW_INSTALLED', $null, 'User')
                $env:Path += ";$bin"
            }
            $key.Close()
        }
        "Installed $version in $bin"
        'Open it from the Start menu, or type curlew in a new terminal'
    } catch {
        $why = "Curlew wasn't installed: $($_.Exception.Message)"
        # `exit` would close the window that someone pasted the command into
        if ([Environment]::GetCommandLineArgs() -contains '-NonInteractive') { [Console]::Error.WriteLine($why); exit 1 }
        Write-Host $why -ForegroundColor Red
    } finally {
        Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
    }
}
