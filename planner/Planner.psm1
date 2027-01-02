. "$PSScriptRoot/Validation.ps1"
. "$PSScriptRoot/Readiness.ps1"
. "$PSScriptRoot/Catalog.ps1"
. "$PSScriptRoot/Impact.ps1"
try {
    $schema = Read-Document "$PSScriptRoot/schema.json"
    $book = Read-Document "$PSScriptRoot/catalog.json"
    Assert-Catalog $book $schema "$PSScriptRoot/../resources/help/en-US"
} catch { $catalogError = "Settings catalog: $($_.Exception.Message)" }

function Copy-Branches($Source, $Overrides) {
    $copy = $Source.psobject.Copy()
    foreach ($field in $Overrides.psobject.Properties) {
        $key = $field.Name
        if ($field.Value -is [pscustomobject] -and $key -ne 'drives') {
            $copy.$key = Copy-Branches $Source.$key $field.Value
        }
    }
    $copy
}

function Merge-Settings($Target, $Source, $Prefix) {
    foreach ($field in $Source.psobject.Properties) {
        $k = $field.Name
        if ($field.Value -is [pscustomobject] -and $k -ne 'drives') {
            Merge-Settings $Target.$k $field.Value "$Prefix$k."
        } else {
            $Target.$k = $field.Value
            "$Prefix$k"
        }
    }
}

function Get-Names($Root) {
    $names = @([IO.Directory]::GetFiles("$Root/profiles",'*.json') | ForEach-Object { [IO.Path]::GetFileNameWithoutExtension($_) })
    [array]::Sort($names,[StringComparer]::OrdinalIgnoreCase)
    $last = ''
    foreach ($name in $names) {
        Assert-Shape $name computer 'profile.name'
        if ($last -eq $name) { throw "Duplicate profile $name" }
        $last = $name
        $name
    }
}

function Get-Choice($Flag) {
    if ($Flag) { 'Yes' } else { 'No' }
}

function Resolve-Plan($Root, $Profile, $Draft, $Request=$null) {
    $ErrorActionPreference = 'Stop'
    if ($catalogError) { throw $catalogError }
    $names = @(Get-Names $Root)
    if ($null -ne $Request.names) { $names = @($Request.names) }
    if ($Request.template) {
        $pc = [pscustomobject]@{name='Default';add=@();exclude=@();loginOverrides=[pscustomobject]@{}}
    } elseif ($null -ne $Request.pc) {
        $pc = $Request.pc
    } elseif ($null -ne $Draft) {
        $pc = Read-Data $Draft
    } else {
        if ($Profile -cnotin $names) { throw "Unknown profile '$Profile'" }
        $pc = Read-Document "$Root/profiles/$Profile.json"
        if ($pc.name -cne $Profile) { throw "profile.name must match $Profile" }
    }
    $settings = [pscustomobject]@{}
    $types = [pscustomobject]@{}
    foreach ($key in 'windows','network','maintenance','media') {
        $value = $Request.shared.$key
        if ($null -eq $value) { $value = Read-Document "$Root/config/$key.json" }
        Assert-Shape $value $schema.$key $key
        $settings | Add-Member NoteProperty $key $value
        $types | Add-Member NoteProperty $key $schema.$key
    }
    $common = $settings
    $paths = @()
    if ($Request.template) { $pc | Add-Member NoteProperty version 1 }
    elseif ($pc.version -eq 2) {
        Assert-Shape $pc.settings $types settings $true
        # Preserve the original shared document for masked impact comparisons.
        # Clone only the object branches that may receive overrides.
        $settings = Copy-Branches $common $pc.settings
        $paths = @(Merge-Settings $settings $pc.settings '')
        # Validate the envelope separately from sparse settings.
        $base = $pc.psobject.Copy()
        $base.psobject.Properties.Remove('settings')
        Assert-Shape $base $schema.profile profile
    } else { Assert-Shape $pc $schema.profile profile }
    $catalog = $Request.shared.applications
    if ($null -eq $catalog) { $catalog = Read-Document "$Root/config/applications.json" }
    Assert-Shape $catalog $schema.applications applications
    $apps = $catalog.apps
    $ids = @($apps.psobject.Properties.Name)
    $errors = @()
    $warnings = @()
    $missing = @()
    $groups = [ordered]@{}
    $packages = @{}
    $windows = $settings.windows
    $net = $settings.network
    $maint = $settings.maintenance
    $refs = $pc.add + $pc.exclude + @($pc.loginOverrides.psobject.Properties | ForEach-Object Name) + $catalog.explicitUninstall
    foreach ($id in $refs) {
        if ($id -cnotin $ids) { $errors += "applications unknown ID '$id'" }
    }
    $selected = @()
    foreach ($id in $ids) {
        if ($id -in $pc.add -and $id -in $pc.exclude) { $errors += "applications $id both added and excluded" }
        if (($apps.$id.core -or $id -in $pc.add) -and $id -notin $pc.exclude) { $selected += $id }
    }
    $rows = foreach ($id in $ids) {
        $a = $apps.$id
        $install = $id -in $selected
        $override = $null -ne $pc.loginOverrides.psobject.Properties[$id]
        $supported = $a.startupSupported -isnot [bool] -or $a.startupSupported
        $login = if ($override) { $pc.loginOverrides.$id } else { $a.login }
        $issues = @()
        if ($override -and !$install) { $issues += 'Reset startup for unselected app' }
        if (!$supported -and ($override -or $a.login)) { $issues += 'Unsupported startup' }
        if ($install -and $id -in $catalog.explicitUninstall) { $issues += 'Selected and marked for removal review' }
        foreach ($dep in $a.requires) {
            if ($dep -cnotin $ids -or $dep -eq $id -or ($install -and $dep -notin $selected)) { $issues += "Requires $dep" }
        }
        if (!$install -and $a.settings -eq 'windows.powerToys.enabled' -and $windows.powerToys.enabled.Count) { $issues += 'Clear windows.powerToys.enabled or select app' }
        if ($a.package) {
            if ($packages.ContainsKey($a.package)) { $issues += "Package also used by $($packages[$a.package])" }
            $packages[$a.package] = $id
        }
        foreach ($issue in $issues) { $errors += "applications $id - $issue" }
        if ($install -and $a.function) {
            if (!$groups.Contains($a.function)) { $groups[$a.function] = @() }
            $groups[$a.function] += $id
        }
        $choice = if ($id -in $pc.add) { 'Yes' } elseif ($id -in $pc.exclude) { 'No' } else { 'Inherit' }
        $startup = if ($override) { Get-Choice $login } else { 'Inherit' }
        [ordered]@{
            id=$id; displayName=$(if ($a.displayName) { $a.displayName } else { $id })
            category=$(if ($a.category) { $a.category } else { 'Other' }); website=$a.website
            description=$a.description; method=$a.method; package=$a.package
            install=$choice; selected=$install; startup=$startup; login=($install -and $supported -and $login)
            supported=$supported; core=$a.core; defaultLogin=$a.login; update=$a.update
            function=$a.function; issues=$issues; missingPackage=($a.method -eq 'winget' -and !$a.package)
        }
    }
    $overlaps = foreach ($group in $groups.Keys) {
        if ($groups[$group].Count -gt 1) { "$group - $($groups[$group] -join ', ')" }
    }
    # Retain legacy overlap output for CLI consumers without flagging shared categories.
    $unknownPackages = @($rows | Where-Object { $_.selected -and $_.missingPackage } | ForEach-Object { $_.id })
    if ($unknownPackages.Count) { $warnings += "Missing WinGet IDs - $($unknownPackages -join ', ')" }
    if ($catalog.explicitUninstall.Count) { $warnings += 'Explicit uninstall requests require separate review' }
    $problems = [Collections.Generic.List[string]]::new()
    $assessment = Get-Assessment $book.settings $settings $pc $paths $Request.target $selected $problems
    $errors += $problems.ToArray()
    foreach ($item in $maint.backup.include) {
        if ($item -in $maint.backup.exclude) { $errors += "maintenance.backup includes and excludes $item" }
    }
    foreach ($item in $common.windows.protect) {
        if ($item -notin $windows.protect -or $item -in ($windows.disable + $windows.removeAfterReview)) { $errors += "windows.protect preserve $item" }
    }
    if ($Request.template) {
        return [ordered]@{kind='Shared template';assessment=$assessment;settings=$settings;applications=@($rows);overrides=@()
            overlaps=@($overlaps);errors=$errors;warnings=$warnings;unresolved=@();machine=@{}}
    }
    if ($net.share.owner -cnotin ($names + $pc.name)) { $errors += 'network.share.owner missing profile' }
    if ($net.share.owner -cne $common.network.share.owner) {
        $errors += 'network.share.owner conflicts with shared owner. Coordinate ownership in the shared configuration.'
    }
    if ($pc.hostShare -ne ($net.share.owner -ceq $pc.name)) { $errors += 'hostShare must match network.share.owner' }
    if ($pc.hostShare -and (!$pc.storage -or $net.share.path[0].ToString() -ine $pc.storage.letter)) { $errors += 'network.share.path requires matching storage.letter' }
    if ($pc.storage -and $net.drives.psobject.Properties[$pc.storage.letter]) { $errors += 'storage.letter conflicts with network.drives' }

    $state = Get-SiteState $Root $pc.name $Request
    $site = $state.values
    $needs = @($maint.backup.destination, 'backupCredential')
    $targets = @{}
    foreach ($drive in $net.drives.psobject.Properties) {
        $ref = $drive.Value
        if ($pc.hostShare -and !$net.includeSelf -and $ref -eq 'commandUNC') { continue }
        $needs += $ref
        if (!$site.$ref) { $missing += "network.drives.$($drive.Name) needs $ref" }
        elseif ($targets.ContainsKey($site.$ref)) { $errors += "network.drives.$($drive.Name) ambiguous site target" }
        else { $targets[$site.$ref] = 1 }
    }
    if ($site.commandUNC -and $site.commandUNC -ine "\\$($net.share.owner)\$($net.share.name)") { $errors += 'network.share conflicts with site commandUNC' }
    $ref = $maint.backup.destination
    if (!$site.$ref) { $missing += "maintenance.backup.destination needs $ref" }
    if ($pc.storage) { $needs += "storageVolumeId" }
    if ($pc.storage -and !$site.storageVolumeId) { $missing += 'storage needs storageVolumeId' }
    $access = [ordered]@{sshServer='sshUsers';rdpHost='rdpUsers';hostShare='shareUsers'}
    foreach ($hostKey in $access.Keys) {
        $ref = $access[$hostKey]
        if ($pc.$hostKey) {
            $needs += @("trustedCidrs",$ref)
            if (!$site.trustedCidrs) { $missing += "$hostKey needs trustedCidrs" }
            if (!$site.$ref) { $missing += "$hostKey needs $ref" }
        }
    }
    if ($pc.sshServer -and $net.sshKeysOnly) { $warnings += 'sshServer test keys and alternate access before restricting authentication' }
    if ($windows.sandbox.enabled) { $warnings += 'windows.sandbox requires virtualization support and may require a restart' }
    if ($windows.powerToys.mouseWithoutBorders.service) { $warnings += 'windows.powerToys.mouseWithoutBorders.service requires administrator review independently of login' }
    if ($pc.storage -and $pc.name -ne $net.share.owner) { $warnings += 'storage verify site volume ID belongs to this computer' }
    $admin = @('windows.longPaths','windows.sandbox','windows.fullHyperV','windows.wsl','windows.fastStartup',
        'windows.services','maintenance.updates','network.sshClient','media.localRoot','machine installers')
    foreach ($role in 'hostShare','sshServer','rdpHost','storage') {
        if ($pc.$role) { $admin += "machine.$role" }
    }
    [ordered]@{
        assessment=$assessment
        readiness=(Get-Readiness $state $needs $errors $rows)
        kind='Desired configuration only'; profile=$pc.name; version=$pc.version
        selected=$selected; excluded=$pc.exclude; removalReview=$catalog.explicitUninstall
        applications=@($rows); overlaps=@($overlaps); settings=$settings; overrides=$paths
        machine=[ordered]@{hostShare=$pc.hostShare;sshServer=$pc.sshServer;rdpHost=$pc.rdpHost;storage=$pc.storage;localLlm=$pc.localLlm}
        futureAdministrator=$admin
        possibleRestart=@('windows.sandbox','windows.fullHyperV','windows.wsl','maintenance.updates','drivers and installers')
        errors=$errors; warnings=$warnings; unresolved=$missing
    }
}

function Get-Leaves($Value, $Prefix, $Map) {
    if ($Value -is [pscustomobject] -or $Value -is [Collections.IDictionary]) {
        if ($Value -is [Collections.IDictionary]) { $keys = $Value.Keys } else { $keys = @($Value.psobject.Properties | ForEach-Object Name) }
        foreach ($k in $keys) { Get-Leaves $Value.$k "$Prefix$k." $Map }
    } else { $Map[$Prefix.TrimEnd('.')] = $Value }
}

function Get-PlanMap($Plan) {
    $map = [ordered]@{}
    Get-Leaves $Plan.settings '' $map
    Get-Leaves $Plan.machine 'machine.' $map
    foreach ($row in $Plan.applications) {
        foreach ($k in 'selected','login','install','startup') { $map["applications.$($row.id).$k"] = $row.$k }
    }
    $map
}

function Get-SetupPlan {
    param([string]$Root, [string]$Profile, [string]$Compare, [switch]$ListProfiles, $Draft)
    $ErrorActionPreference = 'Stop'
    try {
        if ($ListProfiles) { return [ordered]@{profiles=@(Get-Names $Root);errors=@();warnings=@()} }
        $plan = Resolve-Plan $Root $Profile $Draft
        if ($Compare) {
            $other = Resolve-Plan $Root $Compare $null
            $left = Get-PlanMap $plan
            $right = Get-PlanMap $other
            $delta = foreach ($key in @($left.Keys) + @($right.Keys | Where-Object { !$left.Contains($_) })) {
                if ((ConvertTo-Json -InputObject $left[$key] -Compress) -cne (ConvertTo-Json -InputObject $right[$key] -Compress)) {
                    [ordered]@{path=$key;from=$left[$key];to=$right[$key]}
                }
            }
            $plan.compare = $Compare
            $plan.differences = @($delta)
            foreach ($k in 'errors','warnings','unresolved') {
                foreach ($msg in $other[$k]) { $plan[$k] += "$Compare - $msg" }
            }
        }
        $plan
    } catch { [ordered]@{errors=@($_.Exception.Message);warnings=@();unresolved=@()} }
}
# Batch editor requests are serialized from already decoded JSON objects.
# Each request gets its own settings tree because resolution merges in place.
function Get-WorkspacePlans {
    param($Root, $Json)
    $ErrorActionPreference = 'Stop'
    try {
        $batch = ConvertFrom-Json -InputObject $Json
        $previous = $null
        $old = $null
        $results = foreach ($r in $batch.requests) {
            try {
                $result = Resolve-Plan $Root '' $null $r
                if ($r.impactPrevious) {
                    $result.impact = @(Get-Impact $previous $result $old $r.shared)
                }
            } catch { $result = [ordered]@{errors=@($_.Exception.Message);warnings=@();unresolved=@()} }
            $previous = $result
            $old = $r.shared
            $result
        }
        [ordered]@{plans=@($results)}
    } catch { [ordered]@{errors=@('Invalid preview request')} }
}
Export-ModuleMember -Function Get-SetupPlan,Get-WorkspacePlans
