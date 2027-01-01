# The keys are both stable IDs and schema references. Only the installed
# planner's metadata is trusted. -Root can never select code or a catalog.
function Add-SchemaPaths($Node, $Prefix, $Map) {
    foreach ($p in $Node.psobject.Properties) {
        if ($p.Name -eq 'version') { continue }
        $id = $Prefix + $p.Name
        if ($p.Value -is [pscustomobject]) { Add-SchemaPaths $p.Value "$id." $Map }
        else { $Map[$id] = $p.Value }
    }
}

function Assert-Rule($Id, $Rule) {
    if ($Rule -isnot [string]) { throw "$Id invalid data type" }
    if ($Rule -cin 'bool','true','false','text','drives','hours','path','list','empty','volume','folders',
        'segment','letter','sandbox','nullable','unc','cidrs','reference','accounts','computer') { return }
    if ($Rule -cmatch '^(\d+)\.\.(\d+)$') {
        if ([long]$Matches[1] -gt [long]$Matches[2] -or [long]$Matches[2] -gt [int]::MaxValue) {
            throw "$Id invalid numeric range"
        }
        return
    }
    if ($Rule -cmatch '^=[A-Za-z0-9][A-Za-z0-9 ._-]*$') { return }
    if (!$Rule.Contains('|')) { throw "$Id invalid data type" }
    $seen = @{}
    foreach ($token in $Rule.Split('|')) {
        if ($token -cnotmatch '^[A-Za-z0-9][A-Za-z0-9 ._-]*$' -or $token.Trim() -cne $token -or $seen[$token]) {
            throw "$Id invalid enumeration"
        }
        $seen[$token] = $true
    }
}

function Visit-Dependency($Id, $Entries, $State) {
    if ($State[$Id] -eq 1) { throw "$Id circular dependency" }
    if ($State[$Id] -eq 2) { return }
    $State[$Id] = 1
    $item = $Entries.$Id
    foreach ($dep in $item.requires) { Visit-Dependency $dep $Entries $State }
    if ($item.appliesWhen) { Visit-Dependency $item.appliesWhen $Entries $State }
    $State[$Id] = 2
}

function Assert-Catalog($Book, $Types, $HelpRoot) {
    if ($Book -isnot [pscustomobject] -or !(Test-Number $Book.version 1 1) -or
        $Book.pages -isnot [pscustomobject] -or $Book.settings -isnot [pscustomobject]) { throw 'Invalid catalog version or structure' }
    if ((ConvertTo-Json -InputObject $Book -Depth 20 -Compress) -match '\$[({]|[;<>`]|(?i)\b(?:powershell|cmd|pwsh)(?:\.exe)?\s+-') {
        # Find the offending declaration for the diagnostic. No expression evaluation.
        foreach ($p in @($Book.pages.psobject.Properties) + @($Book.settings.psobject.Properties)) {
            if ((ConvertTo-Json -InputObject $p.Value -Depth 12 -Compress) -match '\$[({]|[;<>`]|(?i)\b(?:powershell|cmd|pwsh)(?:\.exe)?\s+-') {
                throw "$($p.Name) unsafe catalog text"
            }
        }
        throw "Unsafe catalog property"
    }
    foreach ($key in $Book.psobject.Properties.Name) {
        if ($key -cnotin 'version','pages','settings') { throw "Unknown catalog property $key" }
    }
    $rules = @{}
    foreach ($key in 'windows','network','media','maintenance','volume','site') {
        Add-SchemaPaths $Types.$key "$key." $rules
    }
    foreach ($p in $Types.profile.psobject.Properties) {
        if ($p.Name -notin 'version','add','exclude','name','loginOverrides') { $rules["machine.$($p.Name)"] = $p.Value }
    }
    $help = @{}
    foreach ($group in 'pages','windows','networking','storage','media','maintenance') {
        $file = Read-Document "$HelpRoot/$group.json"
        foreach ($p in $file.psobject.Properties) {
            if (!(Test-Text $p.Value.short) -or !(Test-Text $p.Value.title)) { throw "$($p.Name) incomplete help" }
            $help["$group/$($p.Name)"] = 1
        }
    }
    $special = 'applications','private','review','git','readiness'
    $pages = @{}
    $shortcuts = @{}
    foreach ($p in $Book.pages.psobject.Properties) {
        $id = $p.Name
        if ($id -cnotmatch '^[a-z][a-z0-9-]*$' -or !$help["pages/$id"]) { throw "$id invalid page or missing help" }
        $help.Remove("pages/$id")
        Assert-Shape $p.Value ([pscustomobject]@{title='text';category='text';shortcut='?1..9'}) "pages.$id"
        $shortcut = $p.Value.shortcut
        if ($shortcut) {
            if ($shortcuts[$shortcut]) { throw "$id duplicate page shortcut" }
            $shortcuts[$shortcut] = 1
        }
        $pages[$id] = $id -in $special
    }
    foreach ($id in $special) { if (!$pages[$id]) { throw "$id missing editor page" } }
    $shape = [pscustomobject]@{
        page='text';section='text';order='0..2147483647';units='?text';scope='?machine|user|unknown'
        storage='?shared|computer|private';inherit='?bool';inventory='?bool'
        requires='?list';conflicts='?list';appliesWhen='?text'
        support='?Unknown|Supported|Unsupported|Conditional|Not applicable'
        editions='?list';hardware='?list';minBuild='?1..2147483647';maxBuild='?1..2147483647'
        administrator='?required|review|none|unknown';restart='?required|possible|none|unknown'
        signOut='?required|possible|none|unknown';risk='?low|medium|high|unknown'
        reversibility='?yes|no|limited|unknown';recovery='?text'
        audit='?bool';drift='?ignore|report|review';deployment='?missing|planned|implemented'
        verification='?missing|planned|implemented'
    }
    $entries = $Book.settings
    $ids = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($p in $entries.psobject.Properties) { $null = $ids.Add($p.Name) }
    $pageIds = @($Book.pages.psobject.Properties.Name)
    foreach ($p in $entries.psobject.Properties) {
        $id = $p.Name
        $s = $p.Value
        $rule = $rules[$id]
        if (!$rule -or $id -cnotmatch '^[a-zA-Z]\w*(\.[a-zA-Z]\w*)+$') { throw "$id unknown schema path" }
        Assert-Rule $id $rule
        Assert-Shape $s $shape $id $true
        foreach ($key in 'page','section','order') {
            if (!$s.psobject.Properties[$key]) { throw "$id.$key required" }
        }
        $prefix = $id.Split('.')[0]
        $group = $prefix
        if ($prefix -in 'machine','network','site') { $group = 'networking' }
        if ($prefix -eq 'volume' -or $id -eq 'machine.storage') { $group = 'storage' }
        if (!$help["$group/$id"]) { throw "$id missing help in $group" }
        $help.Remove("$group/$id")
        if ($s.page -cnotin $pageIds -or ($s.page -in $special -and $s.page -ne 'private') -or
            (($prefix -eq 'site') -ne ($s.page -eq 'private'))) { throw "$id invalid page reference" }
        $pages[$s.page] = $true
        $storage = if ($prefix -eq 'site') { 'private' } elseif ($prefix -in 'machine','volume') { 'computer' } else { 'shared' }
        if (($s.storage -and $s.storage -ne $storage) -or (!$s.storage -and $storage -ne 'shared')) { throw "$id invalid storage" }
        $canOverride = $storage -eq 'shared' -and $rule -notin 'true','false','empty' -and !$rule.StartsWith('=')
        if (($s.inherit -ne $false) -ne $canOverride) { throw "$id invalid inheritance" }
        if ($s.inventory -and ($rule -ne 'text' -or $storage -ne 'shared')) { throw "$id invalid inventory reference" }
        if (($s.minBuild -and $s.maxBuild -and $s.minBuild -gt $s.maxBuild) -or
            ($null -ne $s.editions -and !$s.editions.Count) -or ($null -ne $s.hardware -and !$s.hardware.Count) -or
            (($s.editions -or $s.minBuild -or $s.maxBuild -or $s.hardware) -and $s.support -cne 'Supported')) {
            throw "$id conflicting compatibility restrictions"
        }
        foreach ($dep in @($s.requires) + @($s.conflicts) + @($s.appliesWhen)) {
            if ($null -eq $dep) { continue }
            if (!$ids.Contains($dep) -or $dep -eq $id -or $rules[$dep] -ne 'bool' -or $dep.StartsWith('site.') -or
                ($storage -eq 'shared' -and $dep.StartsWith('machine.'))) { throw "$id invalid dependency $dep" }
            if (($dep -in $s.conflicts -or $id -in $entries.$dep.conflicts) -and
                ($dep -in $s.requires -or $dep -eq $s.appliesWhen)) { throw "$id conflicting dependency $dep" }
        }
        if (($s.requires -or $s.conflicts) -and ($rule -ne 'bool' -or $storage -eq 'private')) {
            throw "$id requires Boolean public dependency endpoints"
        }
    }
    foreach ($key in $rules.Keys) { if (!$ids.Contains($key)) { throw "$key missing catalog entry" } }
    foreach ($key in $pages.Keys) { if (!$pages[$key]) { throw "$key empty page" } }
    foreach ($key in $help.Keys) { throw "$key orphan documentation" }
    $visited = @{}
    foreach ($id in $ids) { Visit-Dependency $id $entries $visited }
}

function Get-Compatibility($Item, $Target) {
    if (!$Item.support) { return 'Unknown' }
    if ($Item.support -ne 'Supported') { return $Item.support }
    $unknown = $false
    if ($Item.editions) {
        if (!$Target.edition) { $unknown = $true }
        elseif ($Target.edition -cnotin $Item.editions) { return 'Unsupported' }
    }
    if ($Item.minBuild -or $Item.maxBuild) {
        if (!$Target.build) { $unknown = $true }
        elseif ($Target.build -lt $Item.minBuild -or ($Item.maxBuild -and $Target.build -gt $Item.maxBuild)) { return 'Unsupported' }
    }
    if ($Item.hardware) {
        if ($null -eq $Target.hardware) { $unknown = $true }
        else { foreach ($feature in $Item.hardware) { if ($feature -cnotin $Target.hardware) { return 'Unsupported' } } }
    }
    if ($unknown) { return 'Conditional' }
    'Supported'
}

function Get-Assessment($Entries, $Settings, $Pc, $Paths, $Target, $Selected, $Problems) {
    if ($null -ne $Target) {
        Assert-Shape $Target ([pscustomobject]@{edition='?text';build='?1..2147483647';hardware='?list'}) 'target'
    }
    $values = @{}
    foreach ($p in $Entries.psobject.Properties) {
        $id = $p.Name
        if ($p.Value.storage -eq 'private') { continue }
        $value = $Settings
        foreach ($part in $id.Split('.')) {
            if ($part -eq 'machine') { $value = $Pc }
            elseif ($part -eq 'volume') { $value = $Pc.storage }
            else { $value = $value.$part }
        }
        $values[$id] = $value
    }
    $report = [ordered]@{}
    foreach ($p in $Entries.psobject.Properties) {
        $id = $p.Name
        $s = $p.Value
        $source = if ($s.storage -eq 'private') { 'Private' } elseif ($s.storage -eq 'computer') { 'Computer' }
                  elseif ($id -cin $Paths) { 'Override' } elseif ($Pc.name -eq 'Default') { 'Shared' } else { 'Default' }
        $support = if (($s.appliesWhen -and !$values[$s.appliesWhen]) -or
            ($s.storage -eq 'computer' -and $Pc.name -eq 'Default') -or ($id.StartsWith('volume.') -and !$Pc.storage)) {
            'Not applicable'
        } elseif ($s.support) { Get-Compatibility $s $Target } else { 'Unknown' }
        $report[$id] = [ordered]@{source=$source;compatibility=$support}
        if ($s.inventory -and $values[$id] -cnotin $Selected) { $Problems.Add("$id must reference a selected app") }
        if ($values[$id] -eq $true) {
            foreach ($dep in $s.requires) { if (!$values[$dep]) { $Problems.Add("$id requires $dep") } }
            foreach ($dep in $s.conflicts) { if ($values[$dep]) { $Problems.Add("$id conflicts with $dep") } }
        }
    }
    $report
}
