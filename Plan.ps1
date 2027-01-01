[CmdletBinding(DefaultParameterSetName='Plan')]
param(
    [Parameter(ParameterSetName='Plan')][string]$Profile,
    [Parameter(ParameterSetName='Plan')][string]$Compare,
    [Parameter(ParameterSetName='List')][switch]$ListProfiles,
    [ValidateSet('Text','Json')][string]$Format='Text',
    [string]$Root,
    [Parameter(ParameterSetName='Plan')][switch]$FromStdin,
    [Parameter(ParameterSetName='Plan')][switch]$Session,
    [Parameter(ParameterSetName='Plan')][switch]$Workspace
)
$ErrorActionPreference = 'Stop'
if (!$Root) { $Root = $PSScriptRoot }
$Root = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Root)
if ([Console]::IsOutputRedirected) { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) }
Import-Module "$PSScriptRoot/planner/Planner.psm1" -Force
if ($Workspace -and $Session) {
    # One line per request and response. EOF ends this editor-owned process.
    while ($null -ne ($line = [Console]::In.ReadLine())) {
        $result = Get-WorkspacePlans -Root $Root -Json $line
        [Console]::Out.WriteLine((ConvertTo-Json -InputObject $result -Depth 40 -Compress))
        $result = $line = $null
    }
    exit 0
}
if ($Workspace) {
    Get-WorkspacePlans -Root $Root -Json ([Console]::In.ReadToEnd()) | ConvertTo-Json -Depth 40 -Compress
    exit 0
}
$draft = $null
if ($FromStdin) { $draft = [Console]::In.ReadToEnd() }
$plan = Get-SetupPlan -Root ([IO.Path]::GetFullPath($Root)) -Profile $Profile -Compare $Compare -ListProfiles:$ListProfiles -Draft $draft
if ($Format -eq 'Json') {
    $plan | ConvertTo-Json -Depth 32 -Compress
} elseif ($plan.profiles) {
    $plan.profiles
} else {
    if ($plan.profile) {
        "DESIRED ONLY - $($plan.profile)  (v$($plan.version))"
        'Application | method | install choice -> selected | startup choice -> login'
        foreach ($a in $plan.applications) {
            "$($a.id) | $($a.method) $($a.package) | $($a.install -replace '^Inherit$','Default') -> $($a.selected) | $($a.startup -replace '^Inherit$','Default') -> $($a.login)"
        }
        "Explicit exclusions (no removal): $($plan.excluded -join ', ')"
        "Removal review only: $($plan.removalReview -join ', ')"
        "Overrides (other settings use Default): $($plan.overrides -join ', ')"
        $plan.machine | ConvertTo-Json -Depth 10
        $plan.settings | ConvertTo-Json -Depth 10
        "Future administrator: $($plan.futureAdministrator -join ', ')"
        "Possible restart: $($plan.possibleRestart -join ', ')"
        if ($Compare) {
            "Changes to $Compare"
            $plan.differences | ForEach-Object { $_ | ConvertTo-Json -Depth 10 -Compress }
        }
    }
    foreach ($key in 'errors','warnings','unresolved') {
        "$key ($($plan[$key].Count))"
        foreach ($msg in $plan[$key]) { "  $msg" }
    }
}
if ($plan.errors.Count) { exit 2 }
exit 0
