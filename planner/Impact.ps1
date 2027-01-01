# Only compare resolved public values. Neither raw request nor site data
# is serialized into the change report.
function Test-Different($Left, $Right) {
    if ($null -eq $Left -or $Left -is [string] -or $Left -is [ValueType]) {
        return ![object]::Equals($Left, $Right)
    }
    (ConvertTo-Json -InputObject $Left -Depth 24 -Compress) -cne (ConvertTo-Json -InputObject $Right -Depth 24 -Compress)
}

function Get-Impact($Before, $After, $Old, $New) {
    if (!$Before.settings -or !$After.settings) { return }
    foreach ($p in $book.settings.psobject.Properties) {
        $id = $p.Name
        if ($p.Value.storage -eq 'private' -or $id.StartsWith('volume.')) { continue }
        $a = $Before.settings
        $b = $After.settings
        $x = $Old
        $y = $New
        if ($id.StartsWith('machine.')) {
            $a = $Before.machine
            $b = $After.machine
            $x = $y = $null
            $parts = @($id.Split('.')[1])
        } else { $parts = $id.Split('.') }
        foreach ($key in $parts) {
            $a = $a.$key
            $b = $b.$key
            $x = $x.$key
            $y = $y.$key
        }
        $source = $After.assessment[$id].source
        if ($source -ne $Before.assessment[$id].source -or (Test-Different $a $b) -or
            ($Old -and $New -and (Test-Different $x $y)) -or
            $After.assessment[$id].compatibility -ne $Before.assessment[$id].compatibility) {
            [ordered]@{path=$id;previous=$a;proposed=$b;source=$source}
        }
    }
    $left = @{}
    $right = @{}
    foreach ($a in $Before.applications) { $left[$a.id] = $a }
    foreach ($b in $After.applications) { $right[$b.id] = $b }
    foreach ($id in (@($left.Keys) + @($right.Keys) | Sort-Object -Unique)) {
        $a = $left[$id]
        $b = $right[$id]
        foreach ($field in 'install','startup') {
            $value,$default = 'selected','core'
            if ($field -eq 'startup') { $value,$default = 'login','defaultLogin' }
            if ($a.$value -ne $b.$value -or $a.$default -ne $b.$default -or $a.$field -ne $b.$field) {
                $source = if (!$b -or $b.$field -eq 'Inherit') { 'Default' } else { 'Override' }
                if ($field -eq 'startup' -and $b -and !$b.selected) { $source += ' / not selected' }
                [ordered]@{path="$id / $field";previous=$a.$value;proposed=$b.$value;source=$source}
            }
        }
        if (!$Old -or !$New) { continue }
        $a = $Old.applications.apps.$id
        $b = $New.applications.apps.$id
        foreach ($key in $schema.app.psobject.Properties.Name) {
            if ($key -notin 'core','login' -and (Test-Different $a.$key $b.$key)) {
                [ordered]@{path="$id / $key";previous=$a.$key;proposed=$b.$key;source='Shared metadata'}
            }
        }
    }
}
