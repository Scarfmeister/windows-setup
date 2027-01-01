$repo = Split-Path $PSScriptRoot
Import-Module "$repo/planner/Planner.psm1" -Force
$module = Get-Module Planner
Describe 'Declarative settings catalog' {
    It 'rejects invalid references, cycles, restrictions, metadata and executable syntax' {
        & $module {
            function Test-Invalid($Change, $Expected) {
                $copy = Read-Document "$PSScriptRoot/../planner/catalog.json"
                $item = $copy.settings.'windows.longPaths'
                & $Change
                $reason = ''
                try { Assert-Catalog $copy $schema "$PSScriptRoot/../resources/help/en-US" }
                catch { $reason = $_.Exception.Message }
                $reason | Should Match $Expected
            }
            Test-Invalid { $copy.version = 2 } 'version'
            Test-Invalid { $item.page = 'missing' } 'invalid page'
            Test-Invalid { $item.psobject.Properties.Remove('order') } 'order required'
            Test-Invalid { $item | Add-Member NoteProperty storage private } 'invalid storage'
            Test-Invalid { $item | Add-Member NoteProperty inherit $false } 'inheritance'
            Test-Invalid { $item | Add-Member NoteProperty requires @('windows.typo') } 'invalid dependency'
            Test-Invalid { $item | Add-Member NoteProperty requires @('windows.fastStartup')
                $copy.settings.'windows.fastStartup' | Add-Member NoteProperty requires @('windows.longPaths') } 'circular'
            Test-Invalid { $item | Add-Member NoteProperty requires @('windows.fastStartup')
                $item | Add-Member NoteProperty conflicts @('windows.fastStartup') } 'conflicting dependency'
            Test-Invalid { $item | Add-Member NoteProperty minBuild 12
                $item | Add-Member NoteProperty maxBuild 2 } 'compatibility'
            Test-Invalid { $item | Add-Member NoteProperty script 'anything' } 'unknown property'
            Test-Invalid { $item.section = '$(example)' } 'unsafe'
            Test-Invalid { $copy.settings | Add-Member NoteProperty 'windows.typo' $item } 'schema path'
            Test-Invalid { $copy.settings.psobject.Properties.Remove('windows.longPaths') } 'missing catalog'
            function Test-Reason($Action, $Expected) {
                $reason = ''
                try { $null = & $Action } catch { $reason = $_.Exception.Message }
                $reason | Should Match $Expected
            }
            Test-Reason { Read-Data '{"a":1,"A":2}' } 'Duplicate key'
            Test-Reason { Assert-Rule 'fixture' '2..1' } 'range'
            Test-Reason { Assert-Rule 'fixture' 'x|x' } 'enumeration'
            Test-Reason { Assert-Rule 'fixture' 'invalid' } 'data type'
        }
    }
    It 'uses only supplied synthetic targets and keeps implementation status separate' {
        & $module {
            $item = [pscustomobject]@{support='Supported';editions=@('Lab');minBuild=5;maxBuild=7;hardware=@('Example');deployment='missing'}
            Get-Compatibility @{} $null | Should Be 'Unknown'
            Get-Compatibility $item $null | Should Be 'Conditional'
            Get-Compatibility $item @{edition='Lab';build=6;hardware=@('Example')} | Should Be 'Supported'
            Get-Compatibility $item @{edition='Other'} | Should Be 'Unsupported'
            Get-Compatibility $item @{build=8} | Should Be 'Unsupported'
            Get-Compatibility $item @{hardware=@()} | Should Be 'Unsupported'
            $entries = [pscustomobject]@{
                'windows.alpha'=@{requires=@('windows.beta');conflicts=@('windows.gamma')}
                'windows.beta'=@{}
                'windows.gamma'=@{appliesWhen='windows.beta'}
            }
            $problems = [Collections.Generic.List[string]]::new()
            $report = Get-Assessment $entries @{windows=@{alpha=$true;beta=$false;gamma=$true}} @{} @() $null @() $problems
            $problems.Count | Should Be 2
            $report['windows.gamma'].compatibility | Should Be 'Not applicable'
        }
    }
}
