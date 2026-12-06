[CmdletBinding()]
param(
    [string]$PluginRoot,
    [string]$TestRoot
)

$ErrorActionPreference = 'Stop'
if (-not $PluginRoot) { $PluginRoot = Split-Path -Parent $PSScriptRoot }
$PluginRoot = [System.IO.Path]::GetFullPath($PluginRoot).TrimEnd([char]92, [char]47)
$pluginRootPrefix = $PluginRoot + [System.IO.Path]::DirectorySeparatorChar
$utf8Strict = [System.Text.UTF8Encoding]::new($false, $true)
$errors = [System.Collections.Generic.List[string]]::new()
$twPreviousEnvironment = @{}
if ($TestRoot) {
    if (-not [System.IO.Path]::IsPathRooted($TestRoot)) { throw 'TestRoot must be an explicit absolute directory.' }
    $TestRoot = [System.IO.Path]::GetFullPath($TestRoot).TrimEnd([char]92, [char]47)
    if ($TestRoot.Equals($PluginRoot, [System.StringComparison]::OrdinalIgnoreCase) -or $TestRoot.StartsWith($pluginRootPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw 'TestRoot must be outside the source repository.'
    }
    New-Item -ItemType Directory -Path $TestRoot -Force | Out-Null
    foreach ($name in @('TEMP', 'TMP', 'TMPDIR', 'TW_TEST_ROOT')) {
        $twPreviousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $TestRoot, 'Process')
    }
}

try {

function Add-ValidationError([string]$Message) {
    $errors.Add($Message)
}

# Private card/workspace names are denylisted. ASCII \uXXXX escapes keep this gate from
# flagging its own source text; validate-library.mjs enforces the same list on the snapshot.
$privateNamePattern = '\u661f\u6708\u79c1\u7acb\u9ad8\u7b49\u5b66\u9662|\u661f\u6708\u5b66\u9662|\u661f\u6708\u5de5\u574a|\u661f\u6708|\u4ea4\u9519\u5b99\u57df|\u672b\u65e5\u4e4b\u540e|\u7ec8\u672b\u6d6e\u57ce|\u89d2\u8272\u5361\u5de5\u4f5c\u533a|ST\u5f00\u53d1\u6307\u5357DB'

# Windows PowerShell 5.1 turns redirected native stderr into a terminating
# NativeCommandError while the caller keeps $ErrorActionPreference = 'Stop'.
# Capture both streams under a local Continue preference, then expose the exit
# code explicitly so callers do not depend on the shared $LASTEXITCODE state.
function Invoke-NativeCapture {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string[]]$Arguments = @(),
        [hashtable]$NamedArguments = @{}
    )
    $previousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $global:LASTEXITCODE = 0
    $captured = @()
    try {
        if ($NamedArguments.Count -gt 0) {
            # Splatting an array always binds positionally, so PowerShell script
            # invocations keep their named parameters through a hashtable.
            $captured = @(& $FilePath @NamedArguments 2>&1)
        } else {
            $captured = @(& $FilePath @Arguments 2>&1)
        }
    } finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
    $lines = @(foreach ($item in $captured) {
        if ($item -is [System.Management.Automation.ErrorRecord]) {
            [string]$item.Exception.Message
        } elseif ($null -ne $item) {
            [string]$item
        }
    })
    return [pscustomobject]@{
        Output   = $lines
        ExitCode = $LASTEXITCODE
    }
}

function Get-PortableFileHash([string]$Path) {
    $bytes = [System.IO.File]::ReadAllBytes($Path)
    $hashBytes = $bytes
    try {
        $text = [System.Text.UTF8Encoding]::new($false, $true).GetString($bytes)
        $normalized = $text.Replace("`r`n", "`n").Replace("`r", "`n")
        $hashBytes = [System.Text.UTF8Encoding]::new($false).GetBytes($normalized)
    } catch [System.Text.DecoderFallbackException] {
        # Binary or non-UTF-8 files retain byte-exact fingerprints.
    }
    $algorithm = [System.Security.Cryptography.SHA256]::Create()
    try {
        return ([System.BitConverter]::ToString($algorithm.ComputeHash($hashBytes))).Replace('-', '').ToLowerInvariant()
    } finally {
        $algorithm.Dispose()
    }
}

function Get-SkillFingerprint([string]$Directory) {
    $directoryFull = [System.IO.Path]::GetFullPath($Directory).TrimEnd([char]92, [char]47)
    [string[]]$relativePaths = @(foreach ($file in (Get-ChildItem -LiteralPath $directoryFull -File -Recurse)) {
        if ($file.FullName -match '[\\/]__pycache__[\\/]' -or $file.Extension -ieq '.pyc') { continue }
        $file.FullName.Substring($directoryFull.Length).TrimStart([char]92, [char]47).Replace([char]92, [char]47)
    })
    [System.Array]::Sort($relativePaths, [System.StringComparer]::Ordinal)
    $rows = foreach ($relative in $relativePaths) {
        $nativeRelative = $relative.Replace([char]47, [System.IO.Path]::DirectorySeparatorChar)
        $hash = Get-PortableFileHash (Join-Path $directoryFull $nativeRelative)
        "$relative`t$hash"
    }
    $material = ($rows -join "`n") + "`n"
    $algorithm = [System.Security.Cryptography.SHA256]::Create()
    try {
        $bytes = [System.Text.UTF8Encoding]::new($false).GetBytes($material)
        return ([System.BitConverter]::ToString($algorithm.ComputeHash($bytes))).Replace('-', '').ToLowerInvariant()
    } finally {
        $algorithm.Dispose()
    }
}

function Get-SkillLocaleFingerprint([string]$Root, [string]$SkillName) {
    $rows = [System.Collections.Generic.List[string]]::new()
    foreach ($lang in @('en', 'zh-CN')) {
        $dir = Join-Path $Root "locales/$lang/skills/$SkillName"
        if (-not (Test-Path -LiteralPath $dir -PathType Container)) { continue }
        $dirFull = [System.IO.Path]::GetFullPath($dir).TrimEnd([char]92, [char]47)
        [string[]]$rels = @(foreach ($file in (Get-ChildItem -LiteralPath $dirFull -File -Recurse)) {
            $file.FullName.Substring($dirFull.Length).TrimStart([char]92, [char]47).Replace([char]92, [char]47)
        })
        [System.Array]::Sort($rels, [System.StringComparer]::Ordinal)
        foreach ($rel in $rels) {
            $native = $rel.Replace([char]47, [System.IO.Path]::DirectorySeparatorChar)
            $hash = Get-PortableFileHash (Join-Path $dirFull $native)
            $rows.Add("$lang/$rel`t$hash")
        }
    }
    if ($rows.Count -eq 0) { return 'none' }
    $material = ($rows -join "`n") + "`n"
    $algorithm = [System.Security.Cryptography.SHA256]::Create()
    try {
        $bytes = [System.Text.UTF8Encoding]::new($false).GetBytes($material)
        return ([System.BitConverter]::ToString($algorithm.ComputeHash($bytes))).Replace('-', '').ToLowerInvariant()
    } finally {
        $algorithm.Dispose()
    }
}

$manifest = $null
$manifestPath = Join-Path $PluginRoot '.codex-plugin\plugin.json'
if (-not (Test-Path -LiteralPath $manifestPath)) {
    Add-ValidationError "Missing plugin manifest: $manifestPath"
} else {
    try {
        $manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($manifest.name -ne 'tavernweave-agent-skills') { Add-ValidationError 'Plugin name does not match the repository folder.' }
        if ($manifest.version -notmatch '^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$') { Add-ValidationError 'Plugin version is not valid SemVer.' }
        if ($manifest.license -ne 'PolyForm-Noncommercial-1.0.0') { Add-ValidationError 'Plugin license must remain PolyForm-Noncommercial-1.0.0.' }
        if (@($manifest.interface.defaultPrompt).Count -gt 3) { Add-ValidationError 'Codex supports at most 3 interface.defaultPrompt entries; longer lists are ignored by the host.' }
    } catch {
        Add-ValidationError "Invalid plugin manifest JSON: $($_.Exception.Message)"
    }
}

$claudeManifest = $null
$claudeManifestPath = Join-Path $PluginRoot '.claude-plugin\plugin.json'
if (-not (Test-Path -LiteralPath $claudeManifestPath -PathType Leaf)) {
    Add-ValidationError "Missing Claude Code plugin manifest: $claudeManifestPath"
} else {
    try {
        $claudeManifest = Get-Content -LiteralPath $claudeManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($claudeManifest.name -ne 'tavernweave-agent-skills') { Add-ValidationError 'Claude Code plugin name must match the Codex plugin name.' }
        if ($claudeManifest.author.name -ne 'LiarMTTT') { Add-ValidationError 'Claude Code plugin author must be LiarMTTT.' }
        if ($claudeManifest.license -ne 'PolyForm-Noncommercial-1.0.0') { Add-ValidationError 'Claude Code plugin license must remain PolyForm-Noncommercial-1.0.0.' }
        if ($manifest -and $claudeManifest.name -ne $manifest.name) { Add-ValidationError 'Codex and Claude Code plugin names do not match.' }
        if ($manifest -and $claudeManifest.version -ne $manifest.version) { Add-ValidationError 'Codex and Claude Code plugin versions do not match.' }
        if ($manifest -and $claudeManifest.license -ne $manifest.license) { Add-ValidationError 'Codex and Claude Code plugin licenses do not match.' }
    } catch {
        Add-ValidationError "Invalid Claude Code plugin manifest JSON: $($_.Exception.Message)"
    }
}

$claudeMarketplacePath = Join-Path $PluginRoot '.claude-plugin\marketplace.json'
if (-not (Test-Path -LiteralPath $claudeMarketplacePath -PathType Leaf)) {
    Add-ValidationError "Missing Claude Code marketplace manifest: $claudeMarketplacePath"
} else {
    try {
        $claudeMarketplace = Get-Content -LiteralPath $claudeMarketplacePath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($claudeMarketplace.name -ne 'tavernweave') { Add-ValidationError 'Claude Code marketplace name must be tavernweave.' }
        if ($claudeMarketplace.owner.name -ne 'LiarMTTT') { Add-ValidationError 'Claude Code marketplace owner must be LiarMTTT.' }
        $claudeEntries = @($claudeMarketplace.plugins | Where-Object { $_.name -eq 'tavernweave-agent-skills' })
        if ($claudeEntries.Count -ne 1) {
            Add-ValidationError 'Claude Code marketplace must contain exactly one TavernWeave plugin entry.'
        } else {
            $claudeSource = $claudeEntries[0].source
            if ($claudeSource.source -ne 'github' -or $claudeSource.repo -ne 'LiarMTTT/TavernWeave') {
                Add-ValidationError 'Claude Code marketplace source must point to LiarMTTT/TavernWeave on GitHub.'
            }
        }
    } catch {
        Add-ValidationError "Invalid Claude Code marketplace JSON: $($_.Exception.Message)"
    }
}

$licensePath = Join-Path $PluginRoot 'LICENSE'
if (-not (Test-Path -LiteralPath $licensePath -PathType Leaf)) {
    Add-ValidationError "Missing repository license: $licensePath"
} else {
    $licenseText = Get-Content -LiteralPath $licensePath -Raw -Encoding UTF8
    if ($licenseText -notmatch '(?m)^# PolyForm Noncommercial License 1\.0\.0$' -or
        $licenseText -notmatch '(?m)^Required Notice: Copyright 2026 LiarMTTT$') {
        Add-ValidationError 'Repository license text or required notice does not match the declared noncommercial license.'
    }
}

$skillRoot = Join-Path $PluginRoot 'skills'
$skillDirs = @(Get-ChildItem -LiteralPath $skillRoot -Directory | Sort-Object Name)
if ($skillDirs.Count -eq 0) { Add-ValidationError 'No skill directories were found.' }

$installManifest = $null
$installManifestPath = Join-Path $PluginRoot 'tavernweave-install-manifest.json'
if (-not (Test-Path -LiteralPath $installManifestPath -PathType Leaf)) {
    Add-ValidationError "Missing installation manifest: $installManifestPath"
} else {
    try {
        $installManifest = Get-Content -LiteralPath $installManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $installSkills = @($installManifest.skills | ForEach-Object { [string]$_ })
        $sourceSkills = @($skillDirs | ForEach-Object { $_.Name })
        if ($installManifest.schemaVersion -ne 2) { Add-ValidationError 'Installation manifest schemaVersion must be 2.' }
        if ($installManifest.package -ne 'tavernweave-agent-skills') { Add-ValidationError 'Installation manifest package name is invalid.' }
        if ($manifest -and $installManifest.version -ne $manifest.version) { Add-ValidationError 'Installation manifest and Codex manifest versions do not match.' }
        if ($claudeManifest -and $installManifest.version -ne $claudeManifest.version) { Add-ValidationError 'Installation manifest and Claude manifest versions do not match.' }
        if ([int]$installManifest.skillCount -ne $installSkills.Count) { Add-ValidationError 'Installation manifest skillCount does not match its skills array.' }
        if ($installSkills.Count -ne @($installSkills | Sort-Object -Unique).Count) { Add-ValidationError 'Installation manifest contains duplicate skill names.' }
        if (($installSkills -join "`n") -ne (($installSkills | Sort-Object) -join "`n")) { Add-ValidationError 'Installation manifest skills must remain sorted.' }
        if ((($installSkills | Sort-Object) -join "`n") -ne (($sourceSkills | Sort-Object) -join "`n")) { Add-ValidationError 'Installation manifest skill names do not exactly match the source skill directories.' }
        if ($installManifest.hostRediscovery -ne 'required-new-task') { Add-ValidationError 'Installation manifest must keep host rediscovery as a separate new-task gate.' }
        if (-not $installManifest.hostFrontDoor -or $installManifest.hostFrontDoor.version -ne $installManifest.version) { Add-ValidationError 'Host Front Door version must match the installation manifest.' }
        if ($installManifest.hostFrontDoor.recommended -ne $true) { Add-ValidationError 'Host Front Door must remain an explicit recommended install choice.' }
        $dshPlugin = $installManifest.dshPlugin
        if (-not $dshPlugin) {
            Add-ValidationError 'Installation manifest must declare the DSH plugin bundle.'
        } else {
            $dshPluginStatus = [string]$dshPlugin.status
            if ($dshPluginStatus -notin @('preview-plugin-bundle', 'plugin-bundle')) { Add-ValidationError "Unknown DSH plugin status: $dshPluginStatus" }
            if ($dshPlugin.package -ne 'liarmttt-tavernweave-dsh') { Add-ValidationError 'DSH plugin package name is invalid.' }
            if ($dshPlugin.presetId -ne 'tavernweave') { Add-ValidationError 'DSH plugin preset id is invalid.' }
            if ($installManifest.hostFrontDoor.dshSupport -ne $dshPluginStatus) { Add-ValidationError 'DSH host-front-door support must match dshPlugin.status.' }
            $dshContractFullPath = [System.IO.Path]::GetFullPath((Join-Path $PluginRoot (([string]$dshPlugin.contract).Replace([char]47, [System.IO.Path]::DirectorySeparatorChar))))
            if (Test-Path -LiteralPath $dshContractFullPath -PathType Leaf) {
                try {
                    $dshContract = Get-Content -LiteralPath $dshContractFullPath -Raw -Encoding UTF8 | ConvertFrom-Json
                    if ($dshContract.adapterVersion -ne $installManifest.version) { Add-ValidationError 'DSH contract adapterVersion must match the installation manifest version.' }
                    if ($dshContract.package.name -ne $dshPlugin.package) { Add-ValidationError 'DSH contract package name does not match the installation manifest.' }
                    if ($dshContract.package.version -ne $installManifest.version) { Add-ValidationError 'DSH contract package version must match the installation manifest version.' }
                    if ($dshContract.package.presetId -ne $dshPlugin.presetId) { Add-ValidationError 'DSH contract preset id does not match the installation manifest.' }
                    $expectedDshStatus = if ($dshContract.runtimeAccepted -eq $true) { 'plugin-bundle' } else { 'preview-plugin-bundle' }
                    if ($dshPluginStatus -ne $expectedDshStatus) { Add-ValidationError "DSH plugin status must be $expectedDshStatus until runtime acceptance is recorded." }
                } catch { Add-ValidationError "Invalid DSH plugin contract: $($_.Exception.Message)" }
            }
            $hostMapPathForDsh = Join-Path $PluginRoot 'host-adapters\host-map.json'
            if (Test-Path -LiteralPath $hostMapPathForDsh -PathType Leaf) {
                $hostMapForDsh = Get-Content -LiteralPath $hostMapPathForDsh -Raw -Encoding UTF8 | ConvertFrom-Json
                $dshHost = $hostMapForDsh.hosts.dsh
                if (-not $dshHost) {
                    Add-ValidationError 'Host map is missing the dsh entry.'
                } else {
                    if ($dshHost.support -ne $dshPluginStatus) { Add-ValidationError 'Host map dsh support must match dshPlugin.status.' }
                    if ($dshHost.pluginPackage -ne $dshPlugin.package) { Add-ValidationError 'Host map dsh pluginPackage does not match the installation manifest.' }
                    if ($dshHost.presetId -ne $dshPlugin.presetId) { Add-ValidationError 'Host map dsh presetId does not match the installation manifest.' }
                    if ($null -ne $dshHost.instructionFileName) { Add-ValidationError 'Host map dsh must not declare a global instruction file.' }
                }
            }
        }

        $requiredInstallPaths = @(
            'skills/activate-tavernweave-soul/SKILL.md',
            'skills/consult-tavernweave-library/SKILL.md',
            'skills/consult-tavernweave-library/assets/picker/index.html'
        )
        $declaredRequiredPaths = @($installManifest.requiredPaths | ForEach-Object { [string]$_ })
        foreach ($requiredInstallPath in $requiredInstallPaths) {
            if ($requiredInstallPath -notin $declaredRequiredPaths) { Add-ValidationError "Installation manifest omits a v1 hard gate: $requiredInstallPath" }
        }
        foreach ($requiredInstallPath in $declaredRequiredPaths) {
            $nativePath = $requiredInstallPath.Replace([char]47, [System.IO.Path]::DirectorySeparatorChar)
            $resolvedPath = [System.IO.Path]::GetFullPath((Join-Path $PluginRoot $nativePath))
            if (-not $resolvedPath.StartsWith($pluginRootPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
                Add-ValidationError "Installation manifest path escapes plugin root: $requiredInstallPath"
            } elseif (-not (Test-Path -LiteralPath $resolvedPath -PathType Leaf)) {
                Add-ValidationError "Installation manifest required path is missing: $requiredInstallPath"
            }
        }
        foreach ($requiredSourcePathValue in @($installManifest.hostFrontDoor.requiredSourcePaths)) {
            $requiredSourcePath = [string]$requiredSourcePathValue
            $nativePath = $requiredSourcePath.Replace([char]47, [System.IO.Path]::DirectorySeparatorChar)
            $resolvedPath = [System.IO.Path]::GetFullPath((Join-Path $PluginRoot $nativePath))
            if (-not $resolvedPath.StartsWith($pluginRootPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
                Add-ValidationError "Host Front Door source path escapes plugin root: $requiredSourcePath"
            } elseif (-not (Test-Path -LiteralPath $resolvedPath -PathType Leaf)) {
                Add-ValidationError "Host Front Door source path is missing: $requiredSourcePath"
            }
        }
        if ($installManifest.dshPlugin) {
            foreach ($dshPathValue in @($installManifest.dshPlugin.contract, $installManifest.dshPlugin.entry, $installManifest.dshPlugin.patch, $installManifest.dshPlugin.packageManifest, $installManifest.dshPlugin.buildScript)) {
                $dshPath = [string]$dshPathValue
                $resolvedDshPath = [System.IO.Path]::GetFullPath((Join-Path $PluginRoot ($dshPath.Replace([char]47, [System.IO.Path]::DirectorySeparatorChar))))
                if (-not $resolvedDshPath.StartsWith($pluginRootPrefix, [System.StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $resolvedDshPath -PathType Leaf)) {
                    Add-ValidationError "DSH plugin source path is missing or unsafe: $dshPath"
                }
            }
        }
        if ($installManifest.antigravityPlugin) {
            $agy = $installManifest.antigravityPlugin
            if ([string]$agy.status -ne 'plugin-bundle') { Add-ValidationError "Unknown Antigravity plugin status: $($agy.status)" }
            foreach ($agyPathValue in @($agy.packageManifest, $agy.logo, $agy.i18n, $agy.presetAgent, $agy.presetAgentZhCN, $agy.guide, $agy.buildScript)) {
                $agyPath = [string]$agyPathValue
                $resolvedAgyPath = [System.IO.Path]::GetFullPath((Join-Path $PluginRoot ($agyPath.Replace([char]47, [System.IO.Path]::DirectorySeparatorChar))))
                if (-not $resolvedAgyPath.StartsWith($pluginRootPrefix, [System.StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $resolvedAgyPath -PathType Leaf)) {
                    Add-ValidationError "Antigravity plugin source path is missing or unsafe: $agyPath"
                }
            }
        }
    } catch {
        Add-ValidationError "Invalid installation manifest: $($_.Exception.Message)"
    }
}

foreach ($skillDir in $skillDirs) {
    $skillPath = Join-Path $skillDir.FullName 'SKILL.md'
    $openAiPath = Join-Path $skillDir.FullName 'agents\openai.yaml'
    if (-not (Test-Path -LiteralPath $skillPath)) {
        Add-ValidationError "Missing SKILL.md: $($skillDir.Name)"
        continue
    }
    $skillText = Get-Content -LiteralPath $skillPath -Raw -Encoding UTF8
    $frontmatterMatch = [regex]::Match($skillText, '\A---\r?\n(?<yaml>.*?)\r?\n---', 'Singleline')
    if (-not $frontmatterMatch.Success) {
        Add-ValidationError "Invalid frontmatter: $($skillDir.Name)"
    } else {
        $keys = @([regex]::Matches($frontmatterMatch.Groups['yaml'].Value, '(?m)^([a-zA-Z0-9_-]+):') | ForEach-Object { $_.Groups[1].Value })
        $unexpected = @($keys | Where-Object { $_ -notin @('name', 'description') })
        if ($unexpected.Count -gt 0) { Add-ValidationError "Unexpected frontmatter keys in $($skillDir.Name): $($unexpected -join ', ')" }
        if ($frontmatterMatch.Groups['yaml'].Value -notmatch "(?m)^name:\s*$([regex]::Escape($skillDir.Name))\s*$") {
            Add-ValidationError "Skill name does not match its folder: $($skillDir.Name)"
        }
    }
    if (-not (Test-Path -LiteralPath $openAiPath)) {
        Add-ValidationError "Missing agents/openai.yaml: $($skillDir.Name)"
    } else {
        $openAiText = Get-Content -LiteralPath $openAiPath -Raw -Encoding UTF8
        if ($openAiText -notmatch [regex]::Escape('$' + $skillDir.Name)) {
            Add-ValidationError "default_prompt does not name `$${skillDir.Name}: $($skillDir.Name)"
        }
    }
    if ($skillText -match '(?i)\bTODO\b|\[TODO:') { Add-ValidationError "TODO marker in $($skillDir.Name)/SKILL.md" }
    $forbiddenDocs = @(Get-ChildItem -LiteralPath $skillDir.FullName -File -Recurse | Where-Object {
        $_.Name -in @('README.md', 'CHANGELOG.md', 'RELEASE.md', 'RELEASE_NOTES.md')
    })
    foreach ($forbiddenDoc in $forbiddenDocs) {
        Add-ValidationError "Repository documentation is not allowed inside a skill package: $($forbiddenDoc.FullName)"
    }
}

$textExtensions = @('.md', '.json', '.yaml', '.yml', '.py', '.ps1', '.mjs', '.js', '.ts', '.css', '.html')
$textFiles = @(Get-ChildItem -LiteralPath $PluginRoot -File -Recurse | Where-Object {
    $_.FullName -notmatch '[\\/](?:\.git|\.private|dist)[\\/]' -and $_.Extension.ToLowerInvariant() -in $textExtensions
})

$publicFiles = @(Get-ChildItem -LiteralPath $PluginRoot -File -Recurse | Where-Object {
    $_.FullName -notmatch '[\\/](?:\.git|\.private|dist)[\\/]'
})
foreach ($file in $publicFiles) {
    $relative = $file.FullName.Substring($PluginRoot.Length).TrimStart([char]92, [char]47).Replace([char]92, [char]47)
    if ($relative -match '(^|/)(?:\.env(?:\..*)?|id_rsa|id_ed25519|credentials(?:\..*)?|secrets?(?:\..*)?)$' -or
        $relative -match '(?i)\.(?:pem|key|p12|pfx)$') {
        Add-ValidationError "Credential-sensitive path is not allowed in a release: $relative"
    }
    if ($relative -match '(?i)(^|/)(?:logs?|development-logs?|debug-output|debug-artifacts|run-logs?)(/|$)' -or
        $relative -match '(?i)\.(?:log|trace|har|cpuprofile|heapsnapshot)$') {
        Add-ValidationError "Development log or debug artifact is not allowed in a release: $relative"
    }
}

foreach ($file in $textFiles) {
    try {
        $bytes = [System.IO.File]::ReadAllBytes($file.FullName)
        $text = $utf8Strict.GetString($bytes)
    } catch {
        Add-ValidationError "Invalid UTF-8: $($file.FullName)"
        continue
    }
    if ($text -match '(?i)-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----') {
        Add-ValidationError "Private key material detected: $($file.FullName)"
    }
    if ($text -match '(?i)(?:api[_-]?key|access[_-]?token|client[_-]?secret|password)\s*[:=]\s*["''][^"'']{8,}["'']') {
        Add-ValidationError "Credential-shaped literal detected: $($file.FullName)"
    }
    if ($text -match '(?i)[A-Za-z]:[\\/]Users[\\/][^\\/\s]+[\\/]' -or
        $text -match '(?i)[A-Za-z]:[\\/](?:Test Area|OneDrive|LocalGit)[\\/]' -or
        $text -match '(?i)[A-Za-z]:[\\/]{2}Users[\\/]{2}Administrator[\\/]' -or
        $text -match '(?i)[A-Za-z]:[\\/]{2}(?:Test Area|OneDrive|LocalGit)[\\/]{2}') {
        Add-ValidationError "Private absolute Windows path detected: $($file.FullName)"
    }
    if ($text -match '\b\d{5,12}@qq\.com\b') {
        Add-ValidationError "Personal email address detected: $($file.FullName)"
    }
    if ($text -match $privateNamePattern) {
        Add-ValidationError "Private card or workspace name detected: $($file.FullName)"
    }
    if ($file.Extension -ieq '.md') {
        $markdownForLinks = [regex]::Replace($text, '(?ms)^```.*?^```\s*$', '')
        $markdownForLinks = [regex]::Replace($markdownForLinks, '`[^`\r\n]*`', '')
        $markdownRelative = $file.FullName.Substring($PluginRoot.Length).TrimStart([char]92, [char]47).Replace([char]92, [char]47)
        $linkDirectory = $file.DirectoryName
        $allowedPrefix = $pluginRootPrefix
        if ($markdownRelative -match '^locales/(?:zh-CN|en)/(?<source>skills/.+|host-adapters/.+)$') {
            # Translations replace files at their common paths. Check links at the
            # installed position; other skills and untranslated resources remain there.
            $commonRelative = $Matches['source']
            $linkDirectory = Split-Path -Parent (Join-Path $PluginRoot $commonRelative)
            if ($commonRelative.StartsWith('skills/')) {
                $allowedPrefix = (Join-Path $PluginRoot 'skills') + [System.IO.Path]::DirectorySeparatorChar
            }
            $markdownRelative = $commonRelative
        }
        foreach ($match in [regex]::Matches($markdownForLinks, '\[[^\]]+\]\((?<target>[^)]+)\)')) {
            $target = $match.Groups['target'].Value.Trim().Trim('<', '>')
            if ($target -match '^(?:https?://|mailto:|codex:|#)') { continue }
            $target = ($target -split '#', 2)[0]
            if (-not $target) { continue }
            try { $target = [System.Uri]::UnescapeDataString($target) } catch { }
            try {
                if ([System.IO.Path]::IsPathRooted($target)) { throw 'Expected a relative Markdown path.' }
                $resolved = [System.IO.Path]::GetFullPath((Join-Path $linkDirectory $target))
            } catch {
                Add-ValidationError "Invalid Markdown link target: $($file.FullName) -> $target"
                continue
            }
            if (-not $resolved.StartsWith($allowedPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
                Add-ValidationError "Markdown link escapes installation root: $($file.FullName) -> $target"
            } elseif (-not (Test-Path -LiteralPath $resolved)) {
                Add-ValidationError "Broken Markdown link: $($file.FullName) -> $target"
            }
        }
        if ($markdownRelative -match '^skills/[^/]+/.+\.md$') {
            $bareScriptMatches = @()
            foreach ($codeBlock in [regex]::Matches($text, '(?ms)^```[^\r\n]*\r?\n(?<code>.*?)^```')) {
                $bareScriptMatches += [regex]::Matches($codeBlock.Groups['code'].Value, '(?im)(?:^|[^\w-])(?:node|python3?|py)[ \t]+(?:\./)?scripts/')
            }
            if ($bareScriptMatches.Count -gt 0) {
                Add-ValidationError "Skill command examples must use <skill-root>/scripts/ (found $($bareScriptMatches.Count) bare scripts/ invocation(s)): $markdownRelative"
            }
        }
    }
}

foreach ($scriptFile in @($publicFiles | Where-Object { $_.Extension -ieq '.ps1' })) {
    $parseTokens = $null
    $parseErrors = $null
    [System.Management.Automation.Language.Parser]::ParseFile($scriptFile.FullName, [ref]$parseTokens, [ref]$parseErrors) | Out-Null
    foreach ($parseError in @($parseErrors)) {
        Add-ValidationError "PowerShell parse error in $($scriptFile.FullName): $($parseError.Message)"
    }
}

$installGateTest = Join-Path $PluginRoot 'tests\install-gate.test.ps1'
if (-not (Test-Path -LiteralPath $installGateTest -PathType Leaf)) {
    Add-ValidationError 'Installation gate test is missing.'
} else {
    try {
        $installGateRun = Invoke-NativeCapture -FilePath $installGateTest -NamedArguments @{ PluginRoot = $PluginRoot }
        $installGateOutput = $installGateRun.Output
        if ($installGateRun.ExitCode -and $installGateRun.ExitCode -ne 0) {
            Add-ValidationError "Installation gate test exited with code $($installGateRun.ExitCode): $($installGateOutput -join ' ')"
        }
    } catch {
        Add-ValidationError "Installation gate test failed: $($_.Exception.Message)"
    }
}

$hostFrontDoorTest = Join-Path $PluginRoot 'tests\host-front-door.test.ps1'
if (-not (Test-Path -LiteralPath $hostFrontDoorTest -PathType Leaf)) {
    Add-ValidationError 'Host Front Door test is missing.'
} else {
    try {
        $hostFrontDoorRun = Invoke-NativeCapture -FilePath $hostFrontDoorTest -NamedArguments @{ PluginRoot = $PluginRoot }
        $hostFrontDoorOutput = $hostFrontDoorRun.Output
        if ($hostFrontDoorRun.ExitCode -and $hostFrontDoorRun.ExitCode -ne 0) {
            Add-ValidationError "Host Front Door test exited with code $($hostFrontDoorRun.ExitCode): $($hostFrontDoorOutput -join ' ')"
        }
    } catch {
        Add-ValidationError "Host Front Door test failed: $($_.Exception.Message)"
    }
}

$nodeFiles = @($publicFiles | Where-Object { $_.Extension -iin @('.js', '.mjs') })
$cardPython = Get-Command python -ErrorAction SilentlyContinue
if (-not $cardPython) {
    Add-ValidationError 'Python 3.9+ is required for the localized CLI and rolecard release gates.'
} else {
    $cardGates = @(
        'scripts/check-codex-locales.py',
        'tests/test_v2_distribution.py',
        'tests/test_first_card_outline.py',
        'skills/sillytavern-card-pipeline/tests/test_starter.py'
    )
    $cardGates += @(Get-ChildItem -LiteralPath (Join-Path $PluginRoot 'tests') -Filter 'test_card*.py' -File | ForEach-Object { 'tests/' + $_.Name })
    foreach ($gate in $cardGates) {
        $run = Invoke-NativeCapture -FilePath $cardPython.Source -Arguments @('-X', 'utf8', '-B', (Join-Path $PluginRoot $gate))
        if ($run.ExitCode -ne 0) { Add-ValidationError ($gate + ': ' + ($run.Output -join ' ')) }
    }
}
$workLibraryTests = Join-Path $PluginRoot 'skills\build-work-library\tests\test_work_library.py'
if (Test-Path -LiteralPath $workLibraryTests -PathType Leaf) {
    $workLibraryPython = Get-Command python -ErrorAction SilentlyContinue
    if (-not $workLibraryPython) {
        Add-ValidationError 'Python is required to validate the work-library tools.'
    } else {
        $workLibraryRun = Invoke-NativeCapture -FilePath $workLibraryPython.Source -Arguments @('-X', 'utf8', '-B', $workLibraryTests)
        if ($workLibraryRun.ExitCode -ne 0) { Add-ValidationError "Work library tests failed: $($workLibraryRun.Output -join ' ')" }
    }
}
$nodeTests = @($nodeFiles | Where-Object { $_.FullName -match '[\\/]tests[\\/].*\.test\.mjs$' })
if ($nodeFiles.Count -gt 0) {
    $nodeCommand = Get-Command node -ErrorAction SilentlyContinue
    if (-not $nodeCommand) {
        Add-ValidationError 'Node.js is required to validate JavaScript files.'
    } else {
        $agyBuilder = Join-Path $PluginRoot 'scripts\build-antigravity-plugin.mjs'
        if (Test-Path -LiteralPath $agyBuilder -PathType Leaf) {
            $agyCheckRun = Invoke-NativeCapture -FilePath $nodeCommand.Source -Arguments @($agyBuilder, '--check')
            if ($agyCheckRun.ExitCode -ne 0) {
                Add-ValidationError "Antigravity plugin source check failed: $($agyCheckRun.Output -join ' ')"
            }
        }
        $guidanceSync = Join-Path $PluginRoot 'scripts\sync-guidance.mjs'
        if (-not (Test-Path -LiteralPath $guidanceSync -PathType Leaf)) {
            Add-ValidationError 'Shared guidance synchronization check is missing.'
        } else {
            $guidanceRun = Invoke-NativeCapture -FilePath $nodeCommand.Source -Arguments @($guidanceSync, '--check')
            if ($guidanceRun.ExitCode -ne 0) { Add-ValidationError "Shared guidance copies are stale: $($guidanceRun.Output -join ' ')" }
        }
        foreach ($nodeFile in $nodeFiles) {
            $nodeCheckRun = Invoke-NativeCapture -FilePath $nodeCommand.Source -Arguments @('--check', $nodeFile.FullName)
            if ($nodeCheckRun.ExitCode -ne 0) {
                Add-ValidationError "Node syntax error in $($nodeFile.FullName): $($nodeCheckRun.Output -join ' ')"
            }
        }
        foreach ($nodeTest in $nodeTests) {
            # Execute each test file directly. `node --test` spawns workers and is not
            # available in every Windows sandbox, while direct execution retains the
            # built-in node:test assertions and exit status.
            $nodeTestRun = Invoke-NativeCapture -FilePath $nodeCommand.Source -Arguments @($nodeTest.FullName)
            if ($nodeTestRun.ExitCode -ne 0) {
                Add-ValidationError "Node test failed in $($nodeTest.FullName): $($nodeTestRun.Output -join ' ')"
            }
        }

        $libraryValidator = Join-Path $PluginRoot 'skills\consult-tavernweave-library\scripts\validate-library.mjs'
        if (-not (Test-Path -LiteralPath $libraryValidator -PathType Leaf)) {
            Add-ValidationError 'TavernWeave Library validator is missing.'
        } else {
            $libraryRun = Invoke-NativeCapture -FilePath $nodeCommand.Source -Arguments @($libraryValidator)
            if ($libraryRun.ExitCode -ne 0) {
                Add-ValidationError "TavernWeave Library validation failed: $($libraryRun.Output -join ' ')"
            }
        }

        $routeSource = Join-Path $PluginRoot 'skills\consult-tavernweave-library\references\route-map.json'
        $routeDocs = Join-Path $PluginRoot 'docs\newbie-guide\tavernweave-route-map.json'
        if (-not (Test-Path -LiteralPath $routeSource -PathType Leaf) -or -not (Test-Path -LiteralPath $routeDocs -PathType Leaf)) {
            Add-ValidationError 'Library and newbie-guide route maps are both required.'
        } elseif ((Get-PortableFileHash $routeSource) -ne (Get-PortableFileHash $routeDocs)) {
            Add-ValidationError 'Newbie-guide route map is stale; run scripts/sync-library-route-map.mjs.'
        }

        $pickerRoot = Join-Path $PluginRoot 'skills\consult-tavernweave-library\assets\picker'
        foreach ($pickerFile in @('index.html', 'picker.css', 'picker.js', 'catalog.json', 'catalog-data.js', 'manifest-data.js')) {
            if (-not (Test-Path -LiteralPath (Join-Path $pickerRoot $pickerFile) -PathType Leaf)) {
                Add-ValidationError "Picker asset missing: $pickerFile"
            }
        }
    }
}

$casePath = Join-Path $PluginRoot 'tests\replay\cases.json'
$adversarialPath = Join-Path $PluginRoot 'tests\replay\adversarial-cases.json'
$resultsPath = Join-Path $PluginRoot 'tests\replay\results.json'
if (-not (Test-Path -LiteralPath $casePath -PathType Leaf) -or
    -not (Test-Path -LiteralPath $adversarialPath -PathType Leaf) -or
    -not (Test-Path -LiteralPath $resultsPath -PathType Leaf)) {
    Add-ValidationError 'Replay cases, adversarial cases, and results.json are all required.'
} else {
    try {
        $cases = Get-Content -LiteralPath $casePath -Raw -Encoding UTF8 | ConvertFrom-Json
        $adversarial = Get-Content -LiteralPath $adversarialPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $results = Get-Content -LiteralPath $resultsPath -Raw -Encoding UTF8 | ConvertFrom-Json

        $caseIds = @($cases.cases | ForEach-Object { [string]$_.id })
        $adversarialIds = @($adversarial.cases | ForEach-Object { [string]$_.id })
        if ($caseIds.Count -ne @($caseIds | Sort-Object -Unique).Count) { Add-ValidationError 'Replay case IDs must be unique.' }
        if ($adversarialIds.Count -ne @($adversarialIds | Sort-Object -Unique).Count) { Add-ValidationError 'Adversarial replay IDs must be unique.' }

        $skillNames = @($skillDirs | ForEach-Object { $_.Name })
        $routedSkills = @($cases.cases | ForEach-Object { [string]$_.expectedPrimarySkill } | Sort-Object -Unique)
        foreach ($routedSkill in $routedSkills) {
            if ($routedSkill -notin $skillNames) { Add-ValidationError "Replay case routes to an unknown skill: $routedSkill" }
        }
        foreach ($skillName in $skillNames) {
            if ($skillName -notin $routedSkills) { Add-ValidationError "Skill has no primary forward replay case: $skillName" }
        }

        $caseResultMap = @{}
        foreach ($result in @($results.caseResults)) {
            $id = [string]$result.id
            if ($caseResultMap.ContainsKey($id)) { Add-ValidationError "Duplicate replay result: $id" } else { $caseResultMap[$id] = $result }
        }
        $adversarialResultMap = @{}
        foreach ($result in @($results.adversarialResults)) {
            $id = [string]$result.id
            if ($adversarialResultMap.ContainsKey($id)) { Add-ValidationError "Duplicate adversarial result: $id" } else { $adversarialResultMap[$id] = $result }
        }
        foreach ($id in $caseIds) {
            if (-not $caseResultMap.ContainsKey($id)) {
                Add-ValidationError "Missing forward replay result: $id"
            } elseif ($caseResultMap[$id].pass -ne $true -or -not [string]$caseResultMap[$id].evidence) {
                Add-ValidationError "Forward replay did not pass with evidence: $id"
            }
        }
        foreach ($id in $adversarialIds) {
            if (-not $adversarialResultMap.ContainsKey($id)) {
                Add-ValidationError "Missing adversarial replay result: $id"
            } elseif ($adversarialResultMap[$id].pass -ne $true -or -not [string]$adversarialResultMap[$id].evidence) {
                Add-ValidationError "Adversarial replay did not pass with evidence: $id"
            }
        }
        foreach ($extra in @($caseResultMap.Keys | Where-Object { $_ -notin $caseIds })) { Add-ValidationError "Unknown forward replay result: $extra" }
        foreach ($extra in @($adversarialResultMap.Keys | Where-Object { $_ -notin $adversarialIds })) { Add-ValidationError "Unknown adversarial replay result: $extra" }

        $stale = @{}
        foreach ($skillDir in $skillDirs) {
            $property = $results.skillFingerprints.PSObject.Properties[$skillDir.Name]
            $actualFingerprint = Get-SkillFingerprint $skillDir.FullName
            if (-not $property -or [string]$property.Value -ne $actualFingerprint) {
                $stale[$skillDir.Name] = $actualFingerprint
            }
        }

        # A source-contract review can carry compatible historical answers forward.
        # Keep the full replay and its fingerprints intact. This receipt is specific
        # to the historical records, original case definitions and reviewed source.
        $reviewPath = Join-Path $PluginRoot 'tests\replay\source-review.json'
        $reviewedSkills = @{}
        if ($stale.Count -gt 0 -and (Test-Path -LiteralPath $reviewPath -PathType Leaf)) {
            $review = Get-Content -LiteralPath $reviewPath -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($review.schemaVersion -ne 1 -or $review.kind -cne 'scoped-written-source-review' -or
                -not [string]$review.reviewedAt -or -not [string]$review.scope -or
                $review.history.resultsSha256 -cne (Get-PortableFileHash $resultsPath) -or
                $review.history.forwardDefinitionsSha256 -cne (Get-PortableFileHash $casePath) -or
                $review.history.adversarialDefinitionsSha256 -cne (Get-PortableFileHash $adversarialPath)) {
                throw 'The scoped source review does not match the original case definitions and replay history.'
            }

            $receipts = @{ forward = @{}; adversarial = @{} }
            $historicalResponseFiles = @{}
            foreach ($row in @($review.cases)) {
                $kind = [string]$row.kind
                $id = [string]$row.id
                if ($kind -cnotin @('forward', 'adversarial')) { throw "Unknown scoped replay case kind: $kind" }
                $knownIds = if ($kind -eq 'forward') { $caseIds } else { $adversarialIds }
                if ($id -cnotin $knownIds -or $receipts[$kind].ContainsKey($id) -or
                    $row.pass -ne $true -or
                    $row.historicalResponseSha256 -cnotmatch '^[0-9a-f]{64}$' -or
                    -not [string]$row.rationale -or @($row.skills).Count -eq 0 -or
                    $row.disposition -cnotin @('retained', 'separately-replayed')) {
                    throw "Invalid scoped source-review evidence for case: $id"
                }
                foreach ($name in @($row.skills)) {
                    if (-not $review.skills.PSObject.Properties[$name]) { throw "Unlisted source-review skill for case: $id" }
                }
                $historical = if ($kind -eq 'forward') { $caseResultMap[$id] } else { $adversarialResultMap[$id] }
                $record = $historical.replayRecord
                if ($row.historicalResponseFile -cne $record.responseFile -or
                    $record.responseFile -cnotmatch '^runs/[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+\.json$') {
                    throw "Invalid historical response file for scoped case: $id"
                }
                if (-not $historicalResponseFiles.ContainsKey($record.responseFile)) {
                    $historicalResponsePath = Join-Path (Split-Path -Parent $resultsPath) $record.responseFile
                    $historicalResponseFiles[$record.responseFile] = (Get-Content -LiteralPath $historicalResponsePath -Raw -Encoding UTF8 | ConvertFrom-Json).cases
                }
                $answers = @($historicalResponseFiles[$record.responseFile] | Where-Object { $_.id -ceq $record.id })
                if ($answers.Count -ne 1 -or -not [string]$answers[0].observedResponse) {
                    throw "Missing complete historical response for scoped case: $id"
                }
                $algorithm = [System.Security.Cryptography.SHA256]::Create()
                try {
                    $bytes = [System.Text.Encoding]::UTF8.GetBytes([string]$answers[0].observedResponse)
                    $answerHash = ([System.BitConverter]::ToString($algorithm.ComputeHash($bytes))).Replace('-', '').ToLowerInvariant()
                } finally { $algorithm.Dispose() }
                if ($answerHash -cne $row.historicalResponseSha256) { throw "Historical response hash changed for scoped case: $id" }
                if ($row.disposition -eq 'separately-replayed' -and
                    (-not [string]$row.currentResponse -or -not [string]$row.independentAssessment)) {
                    throw "Missing fresh written response or assessment for case: $id"
                }
                $receipts[$kind][$id] = $row
            }

            foreach ($item in $review.skills.PSObject.Properties) {
                $name = [string]$item.Name
                $history = $results.skillFingerprints.PSObject.Properties[$name]
                $actualLocaleFingerprint = Get-SkillLocaleFingerprint $PluginRoot $name
                if (-not $stale.ContainsKey($name) -or -not $history -or
                    $item.Value.historicalFingerprint -cne $history.Value -or
                    $item.Value.reviewedFingerprint -cne $stale[$name] -or
                    $item.Value.reviewedLocaleFingerprint -cne $actualLocaleFingerprint) {
                    throw "Scoped source-review fingerprint or locale fingerprint does not match skill: $name"
                }
                $required = @($cases.cases | Where-Object { $_.expectedPrimarySkill -ceq $name })
                foreach ($case in $required) {
                    if ($name -cnotin @($receipts.forward[[string]$case.id].skills)) {
                        throw "Missing scoped source review for $name primary case $($case.id)"
                    }
                }
                if (-not @($receipts.adversarial.Values | Where-Object { $name -cin @($_.skills) }).Count) {
                    throw "Missing adversarial scoped source review for skill: $name"
                }
                if ($name -eq 'activate-tavernweave-soul' -and (-not $receipts.adversarial.ContainsKey('review-soul-three-item-truncation') -or $name -cnotin @($receipts.adversarial['review-soul-three-item-truncation'].skills))) {
                    throw "Missing adversarial scoped source review for activate-tavernweave-soul case review-soul-three-item-truncation"
                }
                $reviewedSkills[$name] = $true
            }
        }
        foreach ($name in @($stale.Keys | Sort-Object)) {
            if (-not $reviewedSkills.ContainsKey($name)) { Add-ValidationError "Replay evidence is stale for skill: $name" }
        }
    } catch {
        Add-ValidationError "Invalid replay evidence: $($_.Exception.Message)"
    }
}

if ($errors.Count -gt 0) {
    $errors | ForEach-Object { Write-Output "ERROR: $_" }
    exit 1
}

Write-Output "Validation passed: $($skillDirs.Count) skills, $($textFiles.Count) text files."
} finally {
    foreach ($name in $twPreviousEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $twPreviousEnvironment[$name], 'Process')
    }
}
