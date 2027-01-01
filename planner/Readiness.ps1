# Local values are consumed here only. Return field names and states, never values.
function Get-SiteState($Root, $Name, $Request) {
    $values = @{}
    $sources = @{}
    $prompts = @{}
    $fields = @($schema.site.psobject.Properties.Name | Where-Object { $_ -ne 'prompt' })
    foreach ($scope in 'site','computer') {
        $file = if ($scope -eq 'site') { "$Root/local/site.json" } else { "$Root/local/computers/$Name.json" }
        try {
            if ($null -ne $Request.$scope) { $part = $Request.$scope }
            elseif ([IO.File]::Exists($file)) { $part = Read-Document $file }
            else { continue }
            Assert-Shape $part $schema.site site $true
            foreach ($field in $fields) {
                if ($part.psobject.Properties[$field]) {
                    $values[$field] = $part.$field
                    $sources[$field] = $scope
                    $prompts.Remove($field)
                }
            }
            foreach ($field in $part.prompt) {
                if ($field -cnotin $fields -or $part.psobject.Properties[$field]) { throw 'Invalid deferred field' }
                $values.Remove($field)
                $prompts[$field] = $true
                $sources[$field] = $scope
            }
        } catch { throw "Invalid private $scope configuration. Check fields, references, paths and scopes." }
    }
    @{values=$values; sources=$sources; prompts=$prompts}
}

function Get-Readiness($State, $Needs, $Errors, $Rows) {
    $items = @([ordered]@{field='profile';status='Configured';source='Computer profile'},
               [ordered]@{field='Observed Windows build';status='Automatic';source='Future deployment'})
    foreach ($field in $schema.site.psobject.Properties.Name) {
        if ($field -eq 'prompt') { continue }
        $required = $field -in $Needs
        $status = if ($State.prompts[$field]) { 'During installation' }
                  elseif ($State.values[$field]) { 'Saved locally' }
                  elseif ($required) { 'Missing required' } else { 'Missing optional' }
        $items += [ordered]@{field=$field;status=$status;source=$State.sources[$field];required=$required}
    }
    foreach ($row in $Rows) {
        if ($row.selected -and $row.missingPackage) {
            $items += [ordered]@{field=$row.id;status='Unresolved dependency';source='Application ID'}
        }
    }
    foreach ($issue in $Errors) {
        $items += [ordered]@{field=$issue;status='Invalid configuration';source='Validation'}
    }
    $blocked = @($items | Where-Object { $_.status -in 'Invalid configuration','Unresolved dependency','Missing required' })
    $interactive = @($items | Where-Object { $_.status -eq 'During installation' -and $_.required })
    $status = if ($blocked.Count) { 'Blocked by configuration problems' }
              elseif ($interactive.Count) { 'Ready with interactive installation steps' }
              else { 'Ready for unattended installation' }
    [ordered]@{status=$status;remaining=$blocked.Count + $interactive.Count;items=$items}
}
