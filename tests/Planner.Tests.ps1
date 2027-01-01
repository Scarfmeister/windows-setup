$repo = Split-Path $PSScriptRoot
Import-Module "$repo/planner/Planner.psm1" -Force

Describe 'Read-only planning' {
    $fixture = "$TestDrive/setup"
    New-Item -ItemType Directory $fixture | Out-Null
    foreach ($folder in 'profiles','config','sandbox') { Copy-Item "$repo/$folder" $fixture -Recurse }
    function Get-Snapshot {
        Get-ChildItem $fixture -Recurse -File | ForEach-Object { $_.FullName; (Get-FileHash $_.FullName).Hash }
    }
    function Get-DraftPlan {
        Get-SetupPlan -Root $fixture -Draft ($pc | ConvertTo-Json -Depth 20)
    }
    It 'resolves all inventories twice with no file writes or system actions' {
        $before = Get-Snapshot
        $counts = @{TheCommandScarf=39;TheDeskScarf=28;TheMobileScarf=25}
        foreach ($name in (Get-SetupPlan -Root $fixture -ListProfiles).profiles) {
            $p = Get-SetupPlan -Root $fixture -Profile $name
            $p.errors.Count | Should Be 0
            $p.selected.Count | Should Be $counts[$name]
            $p.unresolved.Count | Should BeGreaterThan 0
            $p.overlaps.Count | Should BeGreaterThan 0
            $again = Get-SetupPlan -Root $fixture -Profile $name
            ($p | ConvertTo-Json -Depth 30) | Should BeExactly ($again | ConvertTo-Json -Depth 30)
        }
        (Compare-Object $before (Get-Snapshot)) | Should BeNullOrEmpty
        foreach ($file in @(Get-ChildItem "$repo/planner/*.ps*1") + @(Get-Item "$repo/Plan.ps1")) {
            $code = Get-Content $file.FullName -Raw
            $code | Should Not Match '(?i)\b(Set-Service|Set-ItemProperty|New-Item|Start-Process|Set-Content|Register-ScheduledTask|Invoke-Expression|Restart-Computer|Set-Net\w+|WriteAll\w+)\b'
        }
    }
    It 'compares resolved values' {
        $p = Get-SetupPlan $fixture TheDeskScarf TheMobileScarf
        ($p.differences.path -contains 'applications.OBS Studio.selected') | Should Be $true
    }
    It 'migrates all v1 documents without changing intent' {
        foreach ($name in (Get-SetupPlan -Root $fixture -ListProfiles).profiles) {
            $pc = Get-Content "$fixture/profiles/$name.json" -Raw | ConvertFrom-Json
            $pc.version = 2
            $pc | Add-Member NoteProperty settings @{}
            $p = Get-DraftPlan
            $p.version = 1
            ($p | ConvertTo-Json -Depth 30) | Should BeExactly ((Get-SetupPlan $fixture $name) | ConvertTo-Json -Depth 30)
        }
    }
    It 'keeps false zero null and app intent separate' {
        $pc = Get-Content "$fixture/profiles/TheMobileScarf.json" -Raw | ConvertFrom-Json
        $pc.version = 2
        $pc | Add-Member NoteProperty settings @{windows=@{longPaths=$false};maintenance=@{updates=@{featureDeferralDays=0}}}
        $pc.add = @('Steam')
        $pc.exclude = @('Git')
        $pc.loginOverrides = @{Discord=$true}
        $p = Get-DraftPlan
        $p.errors.Count | Should Be 0
        $p.settings.windows.longPaths | Should Be $false
        $p.settings.maintenance.updates.featureDeferralDays | Should Be 0
        $p.machine.storage | Should BeNullOrEmpty
        $p.removalReview.Count | Should Be 0
        ($p.selected -contains 'Steam') | Should Be $true
        ($p.selected -contains 'Git') | Should Be $false
        ($p.applications | Where-Object { $_.id -eq 'Discord' }).login | Should Be $true
        $pc.exclude = @('Discord')
        $p = Get-DraftPlan
        $p.errors.Count | Should BeGreaterThan 0
        ($p.applications | Where-Object { $_.id -eq 'Discord' }).login | Should Be $false
    }
    It 'rejects invalid references, duplicates, conflicts and unknown properties' {
        foreach ($bad in @('["Steam","Steam"]','["Missing"]','["Steam",]','[false]')) {
            $draft = (Get-Content "$fixture/profiles/TheMobileScarf.json" -Raw).Replace('"add": []',('"add": '+$bad))
            (Get-SetupPlan -Root $fixture -Draft $draft).errors.Count | Should BeGreaterThan 0
        }
        (Get-SetupPlan -Root $fixture -Draft '{"id":1,"ID":2}').errors[0] | Should Match 'Duplicate'
        $pc = Get-Content "$fixture/profiles/TheCommandScarf.json" -Raw | ConvertFrom-Json
        $pc.storage.letter = 'B'
        (Get-DraftPlan).errors -join ' ' | Should Match 'conflicts'
        $pc | Add-Member NoteProperty bad 1
        (Get-DraftPlan).errors[0] | Should Match 'unknown'
    }
    It 'redacts site values and rejects wildcard access' {
        New-Item -ItemType Directory "$fixture/local" | Out-Null
        '{"backupUNC":"\\\\privatehost\\data"}' | Set-Content "$fixture/local/site.json" -Encoding UTF8
        $p = Get-SetupPlan $fixture TheDeskScarf
        $p.unresolved.Count | Should Be 2
        ($p | ConvertTo-Json -Depth 30) | Should Not Match 'privatehost'
        '{"trustedCidrs":["0.0.0.0/0"]}' | Set-Content "$fixture/local/site.json" -Encoding UTF8
        (Get-SetupPlan $fixture TheCommandScarf).errors.Count | Should BeGreaterThan 0
        '{"trustedCidrs":["192.168.1.0/24","fd00::/64"],"sshUsers":["fixture"],"rdpUsers":["fixture"],"shareUsers":["fixture"],"backupUNC":"\\\\store\\backup","nasUNC":"\\\\store\\data","commandUNC":"\\\\TheCommandScarf\\Shared","storageVolumeId":"fixture"}' | Set-Content "$fixture/local/site.json" -Encoding UTF8
        $p = Get-SetupPlan $fixture TheCommandScarf
        $p.errors.Count | Should Be 0
        $p.unresolved.Count | Should Be 0
        '{"sshUsers":["*"]}' | Set-Content "$fixture/local/site.json" -Encoding UTF8
        (Get-SetupPlan $fixture TheCommandScarf).errors.Count | Should BeGreaterThan 0
        '{}' | Set-Content "$fixture/local/site.json" -Encoding UTF8
    }
    It 'rejects repeated inventory keys including escaped forms and nested unknown keys' {
        (Get-SetupPlan -Root $fixture -Draft '{"id":1,"\u0069d":2}').errors[0] | Should Match 'Duplicate'
        $pc = Get-Content "$fixture/profiles/TheDeskScarf.json" -Raw | ConvertFrom-Json
        $pc.version = 2
        $pc | Add-Member NoteProperty settings @{windows=@{sandbox=@{unexpected=$true}}}
        (Get-DraftPlan).errors[0] | Should Match 'unexpected'
        $pc.settings = @{network=@{drives=@{B='nasUNC';N='nasUNC'}}}
        (Get-DraftPlan).errors[0] | Should Match 'duplicate drive'
        $file = "$fixture/config/applications.json"
        $raw = Get-Content $file -Raw
        try {
            $raw.Replace('"Discord":', '"Firefox":') | Set-Content $file -Encoding UTF8
            (Get-SetupPlan $fixture TheMobileScarf).errors[0] | Should Match 'Duplicate'
        } finally { $raw | Set-Content $file -Encoding UTF8 }
    }
    It 'reserves Default and supports legacy inventory and private prompts' {
        $pc = Get-Content "$fixture/profiles/TheDeskScarf.json" -Raw | ConvertFrom-Json
        $pc.name = 'Default'
        (Get-DraftPlan).errors.Count | Should BeGreaterThan 0
        $file = "$fixture/config/applications.json"
        $raw = Get-Content $file -Raw
        try {
            $apps = $raw | ConvertFrom-Json
            $apps.apps.Discord.psobject.Properties.Remove('category')
            $apps | ConvertTo-Json -Depth 20 | Set-Content $file -Encoding UTF8
            New-Item -ItemType Directory "$fixture/local/computers" -Force | Out-Null
            '{"backupCredential":"ref:privateAlias","prompt":["nasUNC"]}' | Set-Content "$fixture/local/computers/TheDeskScarf.json" -Encoding UTF8
            $p = Get-SetupPlan $fixture TheDeskScarf
            $p.errors.Count | Should Be 0
            ($p.applications | Where-Object { $_.id -eq 'Discord' }).category | Should Be Other
            ($p.readiness.items | Where-Object { $_.field -eq 'nasUNC' }).status | Should Be 'During installation'
            ($p | ConvertTo-Json -Depth 30) | Should Not Match 'privateAlias'
        } finally { $raw | Set-Content $file -Encoding UTF8 }
    }
    It 'emits parseable JSON with stable exit status' {
        $json = & "$repo/Plan.ps1" -Root $fixture -Profile TheDeskScarf -Format Json
        $LASTEXITCODE | Should Be 0
        ($json | ConvertFrom-Json).profile | Should Be TheDeskScarf
        $json = & "$repo/Plan.ps1" -Root $fixture -Profile Missing -Format Json
        $LASTEXITCODE | Should Be 2
        ($json | ConvertFrom-Json).errors[0] | Should Match 'Unknown profile'
    }
}
