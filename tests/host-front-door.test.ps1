[CmdletBinding()]
param([string]$PluginRoot)

$ErrorActionPreference = 'Stop'
if (-not $PluginRoot) { $PluginRoot = Split-Path -Parent $PSScriptRoot }
$PluginRoot = [System.IO.Path]::GetFullPath($PluginRoot).TrimEnd([char]92, [char]47)
$managerScript = Join-Path $PluginRoot 'scripts\manage-host-front-door.ps1'
$testRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('tavernweave-host-front-door-' + [guid]::NewGuid().ToString('N'))

function Assert-True([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function Read-Receipt([string]$JsonText) {
    return ($JsonText | ConvertFrom-Json).receipt
}

try {
    New-Item -ItemType Directory -Path $testRoot -Force | Out-Null
    $codexTarget = Join-Path $testRoot 'codex\AGENTS.md'

    $missingReceipt = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Check -TargetInstructionFile $codexTarget -Json)
    Assert-True ($missingReceipt.statusBefore -eq 'missing-file') 'A missing Codex global file was not diagnosed.'

    & $managerScript -PluginRoot $PluginRoot -Host Codex -Action Preview -TargetInstructionFile $codexTarget | Out-Null
    Assert-True (-not (Test-Path -LiteralPath $codexTarget)) 'Preview unexpectedly wrote the Codex global file.'

    New-Item -ItemType Directory -Path (Split-Path -Parent $codexTarget) -Force | Out-Null
    $unicodeRule = -join ([char[]]@(0x4FDD, 0x7559, 0x8FD9, 0x6761, 0x4E2D, 0x6587, 0x89C4, 0x5219, 0x3002))
    $original = "# user global rules`r`n`r`n- $unicodeRule`r`n"
    [System.IO.File]::WriteAllText($codexTarget, $original, [System.Text.UTF8Encoding]::new($true))
    $installReceipt = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Install -TargetInstructionFile $codexTarget -Confirm:$false -Json)
    Assert-True ($installReceipt.statusAfter -eq 'current') 'The installed Codex front door was not current.'
    Assert-True ($installReceipt.changed -eq $true) 'The first install did not report a change.'
    Assert-True (Test-Path -LiteralPath $installReceipt.backupPath -PathType Leaf) 'The first install did not retain a backup.'
    $installedText = Get-Content -LiteralPath $codexTarget -Raw -Encoding UTF8
    Assert-True ($installedText.Contains("- $unicodeRule")) 'The installer discarded existing Chinese instructions.'
    Assert-True ($installedText.Contains('soul-killer-portable')) 'The managed block omitted the Soul Killer route.'
    Assert-True ($installedText.Contains('orchestrate-project-blueprint')) 'The managed block omitted the brainstorm route.'
    Assert-True ($installedText.Contains('reflect-on-vibe-code-growth')) 'The managed block omitted the mirror-growth route.'
    Assert-True ($installedText.Contains('soul-ensemble-portable')) 'The managed block omitted the Soul ensemble route.'
    Assert-True ($installedText.Contains('runtimePersistentBlueprintBudget = 0')) 'The managed block omitted the persistent-blueprint execution guard.'
    Assert-True ($installedText.Contains('<!-- tw-install-language:zh-CN -->')) 'A fresh front door must use the Chinese template.'
    $localized = Get-Content -LiteralPath (Join-Path $PluginRoot 'locales/zh-CN/host-adapters/tavernweave-front-door.md') -Raw -Encoding UTF8
    $guard = ($localized -split "[`r`n]+" | Where-Object { $_ -match 'runtimePersistentBlueprintBudget' } | Select-Object -First 1)
    Assert-True ($guard -and $installedText.Contains($guard)) 'The localized front door omitted its complete refinement guard.'
    Assert-True ($installedText.Contains('rewrite-natural-prose')) 'The managed block omitted prose refinement.'
    Assert-True ($installedText.Contains('full-scan/architecture')) 'The managed block omitted full architecture review.'
    Assert-True (-not $installedText.Contains('tavernweave-rewrite-policy:begin')) 'Installing the front door must not enable persistent rewriting.'
    $installedBytes = [System.IO.File]::ReadAllBytes($codexTarget)
    Assert-True ($installedBytes[0] -eq 0xEF -and $installedBytes[1] -eq 0xBB -and $installedBytes[2] -eq 0xBF) 'The installer did not preserve the UTF-8 BOM.'

    $secondReceipt = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Install -TargetInstructionFile $codexTarget -Confirm:$false -Json)
    Assert-True ($secondReceipt.statusBefore -eq 'current' -and $secondReceipt.changed -eq $false) 'A repeated install was not idempotent.'
    Assert-True (-not $secondReceipt.backupPath) 'An idempotent install created an unnecessary backup.'

    $guidanceManager = Join-Path $PluginRoot 'skills\consult-tavernweave-library\scripts\manage-guidance-preference.mjs'
    $selectedLevel = -join ([char[]]@(0x8001, 0x624B))
    $preferenceArgs = @('--host', 'codex', '--scope-root', (Split-Path -Parent $codexTarget), '--target', $codexTarget)
    $preferencePreview = (& node $guidanceManager @preferenceArgs --action preview --level $selectedLevel | Out-String) | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) { throw 'Preference preview failed.' }
    $preferenceSet = (& node $guidanceManager @preferenceArgs --action set --level $selectedLevel --approved --expected-token $preferencePreview.previewToken --backup-dir (Join-Path $testRoot 'preference-backups') | Out-String) | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) { throw 'Preference selection failed.' }
    Assert-True ($preferenceSet.level -ceq $selectedLevel) 'The selected level was not saved.'
    $installedText = Get-Content -LiteralPath $codexTarget -Raw -Encoding UTF8
    $outdatedText = $installedText.Replace("begin version=$($installReceipt.adapterVersion)", 'begin version=1.4.0')
    if ($installReceipt.adapterVersion -eq '1.4.0') { $outdatedText = $installedText.Replace('begin version=1.4.0', 'begin version=1.0.0') }
    [System.IO.File]::WriteAllText($codexTarget, $outdatedText, [System.Text.UTF8Encoding]::new($true))
    $outdatedReceipt = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Check -TargetInstructionFile $codexTarget -Json)
    Assert-True ($outdatedReceipt.statusBefore -eq 'outdated') 'An outdated marker version was not diagnosed.'
    $beforeWhatIf = [System.IO.File]::ReadAllBytes($codexTarget)
    $whatIfReceipt = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Install -TargetInstructionFile $codexTarget -WhatIf -Json)
    Assert-True (-not $whatIfReceipt.changed -and $whatIfReceipt.wouldChange) 'WhatIf claimed an actual write.'
    Assert-True ([Convert]::ToBase64String([System.IO.File]::ReadAllBytes($codexTarget)) -ceq [Convert]::ToBase64String($beforeWhatIf)) 'WhatIf changed file bytes.'
    $upgradeReceipt = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Install -TargetInstructionFile $codexTarget -Confirm:$false -Json)
    Assert-True ($upgradeReceipt.statusAfter -eq 'current') 'The outdated block did not upgrade to current.'
    Assert-True ($upgradeReceipt.guidanceLevel -ceq $selectedLevel) 'Upgrade reset the user-selected level.'
    Assert-True ($upgradeReceipt.hostLoading -eq 'not-verified') 'File verification claimed host loading.'

    $removeReceipt = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Remove -TargetInstructionFile $codexTarget -Confirm:$false -Json)
    Assert-True ($removeReceipt.statusAfter -eq 'missing-block') 'Removal did not remove only the managed block.'
    $removedText = Get-Content -LiteralPath $codexTarget -Raw -Encoding UTF8
    Assert-True ($removedText.Contains("- $unicodeRule")) 'Removal discarded the user-owned global instructions.'
    Assert-True (-not $removedText.Contains('tavernweave-host-front-door:begin')) 'Removal left the managed begin marker behind.'
    Assert-True ($removedText.Contains('TW_GUIDANCE_LEVEL=' + $selectedLevel)) 'Removing the front door deleted user preferences.'

    $languageTarget = Join-Path $testRoot 'language-client/AGENTS.md'
    $languageSkills = Join-Path $testRoot 'language-project/.agents/skills'
    New-Item -ItemType Directory -Path $languageSkills -Force | Out-Null
    $languageRecord = Join-Path (Split-Path -Parent $languageSkills) '.tavernweave-language.json'
    foreach ($code in @('zh-CN', 'en')) {
        [IO.File]::WriteAllText($languageRecord, ('{"schemaVersion":1,"version":"' + $installReceipt.adapterVersion + '","language":"' + $code + '"}'))
        $preview = ((& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Preview -SkillRoot $languageSkills -TargetInstructionFile $languageTarget -Json) | Out-String) | ConvertFrom-Json
        Assert-True ($preview.receipt.language -ceq $code) 'Skill installation language was not used for the preview.'
        Assert-True ($preview.proposedManagedBlock.Contains("<!-- tw-install-language:$code -->")) 'Localized preview omitted its language.'
        $set = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Install -SkillRoot $languageSkills -TargetInstructionFile $languageTarget -Confirm:$false -Json)
        Assert-True ($set.statusAfter -eq 'current') 'Localized front door install failed.'
        $again = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Check -TargetInstructionFile $languageTarget -Json)
        Assert-True ($again.language -ceq $code -and $again.statusAfter -eq 'current') 'Front door forgot its installed language.'
    }
    $switchPreview = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Preview -Language zh-CN -TargetInstructionFile $languageTarget -Json)
    Assert-True ($switchPreview.wouldChange -and -not $switchPreview.changed) 'Switching languages in preview wrote to disk.'
    $nearbyFile = Join-Path (Split-Path -Parent $languageRecord) 'CLAUDE.md'
    $nearby = ((& $managerScript -PluginRoot $PluginRoot -Host Claude -Action Preview -TargetInstructionFile $nearbyFile -Json) | Out-String) | ConvertFrom-Json
    Assert-True ($nearby.receipt.language -ceq 'en') 'Claude preview ignored the language record beside its instruction file.'

    $overrideDirectory = Join-Path $testRoot 'override-client'
    New-Item -ItemType Directory -Path $overrideDirectory -Force | Out-Null
    $overrideTarget = Join-Path $overrideDirectory 'AGENTS.override.md'
    [System.IO.File]::WriteAllText($overrideTarget, 'existing override rules', [System.Text.UTF8Encoding]::new($false))
    $shadowedFailed = $false
    try { & $managerScript -PluginRoot $PluginRoot -Host Codex -Action Install -TargetInstructionFile (Join-Path $overrideDirectory 'AGENTS.md') -Confirm:$false | Out-Null } catch { $shadowedFailed = $true }
    Assert-True $shadowedFailed 'A shadowed global rule target was accepted.'
    $overrideReceipt = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Install -TargetInstructionFile $overrideTarget -Confirm:$false -Json)
    Assert-True ($overrideReceipt.statusAfter -eq 'current') 'The effective override target was rejected.'

    $previousCodexHome = $env:CODEX_HOME
    $previousClaudeConfig = $env:CLAUDE_CONFIG_DIR
    try {
        $env:CODEX_HOME = Join-Path $testRoot 'configured-codex'
        New-Item -ItemType Directory -Path $env:CODEX_HOME -Force | Out-Null
        [System.IO.File]::WriteAllText((Join-Path $env:CODEX_HOME 'AGENTS.override.md'), '', [System.Text.UTF8Encoding]::new($false))
        $emptyOverride = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Check -Json)
        Assert-True ($emptyOverride.targetInstructionFile -eq (Join-Path $env:CODEX_HOME 'AGENTS.md')) 'An empty override did not fall back to AGENTS.md.'
        [System.IO.File]::WriteAllText((Join-Path $env:CODEX_HOME 'AGENTS.override.md'), 'active rules', [System.Text.UTF8Encoding]::new($false))
        $configuredOverride = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Codex -Action Check -Json)
        Assert-True ($configuredOverride.targetInstructionFile -eq (Join-Path $env:CODEX_HOME 'AGENTS.override.md')) 'Configured Codex override discovery failed.'
        $env:CLAUDE_CONFIG_DIR = Join-Path $testRoot 'configured-claude'
        $configuredClaude = Read-Receipt (& $managerScript -PluginRoot $PluginRoot -Host Claude -Action Check -Json)
        Assert-True ($configuredClaude.targetInstructionFile -eq (Join-Path $env:CLAUDE_CONFIG_DIR 'CLAUDE.md')) 'Configured Claude directory discovery failed.'
        Assert-True (-not (Test-Path -LiteralPath $env:CLAUDE_CONFIG_DIR)) 'Read-only discovery created the configured directory.'
    } finally {
        $env:CODEX_HOME = $previousCodexHome
        $env:CLAUDE_CONFIG_DIR = $previousClaudeConfig
    }

    $badMarkerTarget = Join-Path $testRoot 'bad\AGENTS.md'
    New-Item -ItemType Directory -Path (Split-Path -Parent $badMarkerTarget) -Force | Out-Null
    [System.IO.File]::WriteAllText($badMarkerTarget, '<!-- tavernweave-host-front-door:begin version=0.0.0 -->', [System.Text.UTF8Encoding]::new($false))
    $badInstallFailed = $false
    try {
        & $managerScript -PluginRoot $PluginRoot -Host Codex -Action Install -TargetInstructionFile $badMarkerTarget -Confirm:$false | Out-Null
    } catch {
        $badInstallFailed = $true
    }
    Assert-True $badInstallFailed 'The manager modified an instruction file with invalid markers.'

    $wrongNameFailed = $false
    try {
        & $managerScript -PluginRoot $PluginRoot -Host Claude -Action Check -TargetInstructionFile (Join-Path $testRoot 'claude\AGENTS.md') | Out-Null
    } catch {
        $wrongNameFailed = $true
    }
    Assert-True $wrongNameFailed 'The Claude adapter accepted a non-CLAUDE.md target.'

    $junctionSource = Join-Path $testRoot 'junction-source'
    $junctionPath = Join-Path $testRoot 'linked-codex'
    New-Item -ItemType Directory -Path $junctionSource -Force | Out-Null
    New-Item -ItemType Junction -Path $junctionPath -Target $junctionSource | Out-Null
    $linkedPathFailed = $false
    try {
        & $managerScript -PluginRoot $PluginRoot -Host Codex -Action Install -TargetInstructionFile (Join-Path $junctionPath 'AGENTS.md') -Confirm:$false | Out-Null
    } catch {
        $linkedPathFailed = $true
    }
    Assert-True $linkedPathFailed 'The manager accepted a path through a linked directory.'

    $global:LASTEXITCODE = 0
    Write-Output 'Host Front Door tests passed: missing/preview/install/idempotence/upgrade/remove/UTF-8/invalid-marker/wrong-host/linked-path plus guidance preservation/effective override/WhatIf/loading evidence passed.'
} finally {
    $tempRoot = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath()).TrimEnd([char]92, [char]47)
    $resolvedTestRoot = [System.IO.Path]::GetFullPath($testRoot).TrimEnd([char]92, [char]47)
    $tempPrefix = $tempRoot + [System.IO.Path]::DirectorySeparatorChar
    if ($resolvedTestRoot.StartsWith($tempPrefix, [System.StringComparison]::OrdinalIgnoreCase) -and
        $resolvedTestRoot -match '[\\/]tavernweave-host-front-door-[0-9a-f]{32}$' -and
        (Test-Path -LiteralPath $resolvedTestRoot)) {
        Remove-Item -LiteralPath $resolvedTestRoot -Recurse -Force
    }
}
