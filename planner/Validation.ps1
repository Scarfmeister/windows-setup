# Check JSON grammar and duplicate keys before ConvertFrom-Json can collapse them.
function Read-Data([string]$Json) {
    $tokens = [regex]::Matches($Json, '"(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[\da-fA-F]{4}))*"|true|false|null|-?(?:0|[1-9][0-9]*)|[^ \r\n\t]')
    $stack = New-Object System.Collections.Stack
    $expect = 'value'
    foreach ($token in $tokens) {
        $s = $token.Value
        if ($s -eq '}' -or $s -eq ']') {
            if (!$stack.Count -or $stack.Peek().end -ne $s -or $expect -notin 'first','next') { throw 'Invalid JSON closing delimiter' }
            $null = $stack.Pop()
            $expect = 'next'
        } elseif ($expect -eq 'next') {
            if ($s -ne ',' -or !$stack.Count) { throw 'Expected comma' }
            if ($stack.Peek().end -eq '}') { $expect = 'key' } else { $expect = 'value' }
        } elseif ($expect -eq 'colon') {
            if ($s -ne ':') { throw 'Expected colon' }
            $expect = 'value'
        } elseif ($expect -eq 'key' -or ($expect -eq 'first' -and $stack.Peek().end -eq '}')) {
            if ($s[0] -ne '"' -or $s.Length -lt 3) { throw 'Invalid JSON key' }
            if ($s.Contains('\')) { $s = ConvertFrom-Json -InputObject $s }
            else { $s = $s.Substring(1, $s.Length - 2) }
            if ($stack.Peek().keys.ContainsKey($s)) { throw "Duplicate key $s" }
            $stack.Peek().keys[$s] = 1
            $expect = 'colon'
        } elseif ($s -in '{','[') {
            if ($stack.Count -ge 24) { throw 'Excessive nesting' }
            $end = if ($s -eq '{') { '}' } else { ']' }
            $stack.Push(@{end=$end; keys=@{}})
            $expect = 'first'
        } elseif ($s -cmatch '^(?:".*"|true|false|null|-?[0-9]+)$') {
            $expect = 'next'
        } else { throw 'Expected a JSON value (numbers must be integers)' }
    }
    if ($stack.Count -or $expect -ne 'next' -or $Json.TrimStart()[0] -ne '{') { throw 'Expected complete JSON object' }
    $options = @{}
    if ($PSVersionTable.PSVersion -ge [version]'7.5') { $options.DateKind = 'String' }
    ConvertFrom-Json -InputObject $Json @options
}

function Read-Document($Path) {
    Read-Data ([IO.File]::ReadAllText($Path, [Text.UTF8Encoding]::new($false,$true)))
}

function Test-Text($Value) {
    $Value -is [string] -and $Value.Trim().Length -gt 0 -and $Value -notmatch '[\x00-\x1f]'
}

function Test-Number($Value, $Min, $Max) {
    ($Value -is [int] -or $Value -is [long]) -and $Value -ge $Min -and $Value -le $Max
}

function Assert-Shape($Value, $Rule, $Path, [bool]$Partial=$false) {
    if ($Rule -is [string] -and $Rule -eq 'bool' -and $Value -is [bool]) { return }
    if ($Rule -is [pscustomobject]) {
        if ($Value -isnot [pscustomobject]) { throw "$Path requires an object" }
        $known = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
        foreach ($field in $Rule.psobject.Properties) { $null = $known.Add($field.Name) }
        foreach ($prop in $Value.psobject.Properties) {
            $key = $prop.Name
            if (!$known.Contains($key) -or ($Partial -and $key -eq 'version')) {
                throw "$Path.$key unknown property"
            }
            Assert-Shape $prop.Value $Rule.$key "$Path.$key" $Partial
        }
        if (!$Partial) {
            foreach ($field in $Rule.psobject.Properties) {
                if (!$Value.psobject.Properties[$field.Name]) {
                    if ($field.Value -is [string] -and $field.Value.StartsWith('?')) { continue }
                    throw "$Path.$($field.Name) required"
                }
            }
        }
        return
    }
    $r = $Rule.TrimStart('?')
    $v = $Value
    $ok = switch ($r) {
        'bool' { $v -is [bool] }
        'true' { $v -is [bool] -and $v }
        'false' { $v -is [bool] -and !$v }
        'version' { Test-Number $v 1 2 }
        'v1' { Test-Number $v 1 1 }
        'text' { Test-Text $v }
        'description' { $v -is [string] -and $v.Trim().Length -gt 0 -and $v -notmatch '[\x00-\x08\x0b\x0c\x0e-\x1f]' }
        'website' { (Test-Text $v) -and $v -match '^https://[a-z0-9.-]+(/[^\s?#]*)?$' }
        'reference' { (Test-Text $v) -and $v -cmatch '^ref:[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$' }
        'nullable' { $null -eq $v -or (Test-Text $v) }
        'unc' { $null -eq $v -or ((Test-Text $v) -and $v -match '^\\\\[\w.-]+\\[^\\/:*?"<>|]+(\\[^\\/:*?"<>|]+)*$' -and $v -notmatch '\\\.\.?(\\|$)') }
        'computer' { (Test-Text $v) -and $v -cmatch '^(?![0-9]+$)[A-Za-z0-9](?:[A-Za-z0-9-]{0,13}[A-Za-z0-9])?$' -and $v -notmatch '^(default|con|aux|nul|prn|com\d|lpt\d)$' }
        'letter' { $v -is [string] -and $v -cmatch '^[A-BD-Z]$' }
        'segment' { (Test-Text $v) -and $v -notmatch '[\\/:*?"<>|]|[. ]$' }
        'path' { (Test-Text $v) -and $v -match '^[a-z]:\\[^\\/:*?"<>|]+(\\[^\\/:*?"<>|]+)*$' -and $v -notmatch '\\\.\.?(\\|$)' }
        'hours' { $v -is [array] -and $v.Count -eq 2 -and (Test-Number $v[0] 0 23) -and (Test-Number $v[1] 0 23) -and $v[0] -ne $v[1] }
        'volume' {
            if ($null -ne $v) { Assert-Shape $v $schema.volume $Path }
            $true
        }
        { $_ -in 'inventory','drives','logins' } {
            if ($v -isnot [pscustomobject]) { throw "$Path requires a map" }
            $targets = @()
            foreach ($entry in $v.psobject.Properties) {
                $p = "$Path.$($entry.Name)"
                Assert-Shape $entry.Name text $p
                if ($r -eq 'inventory') {
                    if ($entry.Name -notmatch '^[\p{L}\p{N}][\p{L}\p{N} ._+#()-]{0,95}$' -or $entry.Name.Trim() -cne $entry.Name) {
                        throw 'Invalid application ID'
                    }
                    Assert-Shape $entry.Value $schema.app $p
                }
                if ($r -eq 'logins') { Assert-Shape $entry.Value bool $p }
                if ($r -eq 'drives') {
                    Assert-Shape $entry.Name letter $p
                    Assert-Shape $entry.Value 'backupUNC|commandUNC|nasUNC' $p
                    if ($entry.Value -in $targets) { throw "$p duplicate drive target" }
                    $targets += $entry.Value
                }
            }
            $r -ne 'inventory' -or @($v.psobject.Properties).Count -gt 0
        }
        { $_ -in 'list','empty','folders','accounts','sandbox','cidrs' } {
            if ($v -isnot [array]) { throw "$Path requires an array" }
            $seen = @{}
            foreach ($item in $v) {
                if (!(Test-Text $item) -or $seen.ContainsKey($item.Trim())) { throw "$Path invalid or duplicate item" }
                $seen[$item.Trim()] = 1
                if ($r -eq 'folders') { Assert-Shape $item segment $Path }
                if ($r -eq 'sandbox' -and ($item -notmatch '^[a-z0-9_-]+$' -or ![IO.File]::Exists("$Root/sandbox/$item.wsb"))) { throw "$Path missing Sandbox file" }
                if ($r -eq 'accounts' -and $item.Trim() -match '[*?\[\]]|(^|\\)(everyone|anonymous logon|authenticated users|guests|s-1-1-0)$') { throw "$Path wildcard account" }
                if ($r -eq 'cidrs') {
                    $ip,$prefix = $item.Split('/')
                    $address = $null
                    if ($item -notmatch '^[\da-f:.]+/[1-9]\d{0,2}$' -or ![ipaddress]::TryParse($ip,[ref]$address) -or
                        [int]$prefix -gt (8*$address.GetAddressBytes().Length)) { throw "$Path invalid network scope" }
                    $bits = [int]$prefix
                    $bytes = $address.GetAddressBytes()
                    if ($bytes.Length -eq 4) {
                        $private = ($bytes[0] -eq 10 -and $bits -ge 8) -or
                            ($bytes[0] -eq 172 -and $bytes[1] -in (16..31) -and $bits -ge 12) -or
                            ($bytes[0] -eq 192 -and $bytes[1] -eq 168 -and $bits -ge 16)
                        if (!$private -or $address.ToString() -ne $ip) { throw "$Path expected a private IPv4 scope" }
                    } elseif (($bytes[0] -band 254) -ne 252 -or $bits -lt 7) { throw "$Path expected a unique local IPv6 scope" }
                }
            }
            $r -ne 'empty' -or !$v.Count
        }
        default {
            if ($r -match '^(\d+)\.\.(\d+)$') { Test-Number $v ([int]$Matches[1]) ([int]$Matches[2]) }
            else { $v -is [string] -and $v -cin $r.TrimStart('=').Split('|') }
        }
    }
    if (!$ok) { throw "$Path invalid (expected $r)" }
}
