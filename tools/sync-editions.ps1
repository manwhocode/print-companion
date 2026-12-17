# Run in the main worktree. Merge shared changes into a clean managed worktree.
param([string]$Managed = (Join-Path $PSScriptRoot '../../companion-bespok3d'))
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
function Invoke-CompanionGit([string]$Folder,[string[]]$Arguments) {
    $result = & git -C $Folder @Arguments
    if ($LASTEXITCODE -ne 0) { throw 'Git check failed' }
    return $result
}
foreach ($entry in @(@($root, 'main'), @($Managed, 'bespok3d'))) {
    if ((Invoke-CompanionGit $entry[0] @('branch','--show-current')) -ne $entry[1]) {throw 'Unexpected branch'}
    if (Invoke-CompanionGit $entry[0] @('status','--porcelain')) {throw 'Save local edits before synchronizing'}
}
$base=Invoke-CompanionGit $Managed @('merge-base','main','bespok3d')
if ((Invoke-CompanionGit $root @('rev-parse','main')) -ne (Invoke-CompanionGit $Managed @('rev-parse','main'))) { throw 'Different main commit' }
if (Invoke-CompanionGit $Managed @('diff','--name-only',$base,'bespok3d','--','.',':(exclude)EDITION')) {throw 'Review independent module edits'}
if (Invoke-CompanionGit $Managed @('diff','--name-only',$base,'main','--','EDITION')) {throw 'Review channel changes'}
Invoke-CompanionGit $Managed @('merge','--no-edit','--no-ff','main')
if (Invoke-CompanionGit $Managed @('diff','--name-only','main','bespok3d','--','.',':(exclude)EDITION')) {throw 'Edition source mismatch'}
Write-Output 'Shared sources match. No publishing or printer access.'
