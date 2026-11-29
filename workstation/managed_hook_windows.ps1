param(
    [Parameter(Mandatory)][ValidateSet('Check', 'Prepare', 'Elevate')][string]$Action,
    [Parameter(Mandatory)][string]$Python
)
$ErrorActionPreference = 'Stop'
$admins = 'S-1-5-32-544'
$system = 'S-1-5-18'
$installer = 'S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464'
$trusted = @($admins, $system, $installer)
$sidType = [System.Security.Principal.SecurityIdentifier]
$common = [Environment]::GetFolderPath('CommonApplicationData')
$vendor = Join-Path $common 'OpenAI'
$codex = Join-Path $vendor 'Codex'

function Confirm-ProtectedPath([string]$Path, [bool]$Ancestor = $false) {
    $item = Get-Item -Force -LiteralPath $Path
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "Managed hook path is a reparse point: $Path"
    }
    $acl = Get-Acl -LiteralPath $Path
    if ($acl.GetOwner($sidType).Value -notin $trusted) {
        throw "An administrator-owned path is required: $Path"
    }
    $writes = [Security.AccessControl.FileSystemRights]'Delete,DeleteSubdirectoriesAndFiles,ChangePermissions,TakeOwnership'
    if (-not $Ancestor) { $writes = $writes -bor [Security.AccessControl.FileSystemRights]::Write }
    foreach ($rule in $acl.GetAccessRules($true, $true, $sidType)) {
        if ($rule.PropagationFlags -band [Security.AccessControl.PropagationFlags]::InheritOnly) { continue }
        if ($rule.AccessControlType -eq 'Allow' -and $rule.IdentityReference.Value -notin $trusted -and
            (($rule.FileSystemRights -band $writes) -or ([int]$rule.FileSystemRights -band 0x50000000))) {
            throw "Managed hook path grants write access to $($rule.IdentityReference): $Path"
        }
    }
}

function New-ProtectedDirectory([string]$Path) {
    $acl = New-Object Security.AccessControl.DirectorySecurity
    $acl.SetAccessRuleProtection($true, $false)
    $acl.SetOwner([Security.Principal.SecurityIdentifier]::new($admins))
    foreach ($sid in @($admins, $system, 'S-1-5-32-545')) {
        $rights = if ($sid -eq 'S-1-5-32-545') { 'ReadAndExecute' } else { 'FullControl' }
        $rule = [Security.AccessControl.FileSystemAccessRule]::new(
            [Security.Principal.SecurityIdentifier]::new($sid), $rights, 'ContainerInherit,ObjectInherit', 'None', 'Allow')
        $acl.AddAccessRule($rule)
    }
    [void][IO.Directory]::CreateDirectory($Path, $acl)
}

Confirm-ProtectedPath $Python
$dir = [IO.Directory]::GetParent($Python)
Confirm-ProtectedPath $dir.FullName
while ($dir.Parent) {
    $dir = $dir.Parent
    Confirm-ProtectedPath $dir.FullName $true
}
foreach ($path in @($vendor, $codex)) {
    if ($Action -eq 'Prepare' -and -not [IO.Directory]::Exists($path)) { New-ProtectedDirectory $path }
    if (Test-Path -LiteralPath $path) { Confirm-ProtectedPath $path ($path -eq $vendor) }
}
foreach ($file in @('hooks.json', 'scaffold-check-git-staging.py')) {
    $path = Join-Path $codex $file
    if (Test-Path -LiteralPath $path) { Confirm-ProtectedPath $path }
}

if ($Action -eq 'Elevate') {
    $script = Join-Path $PSScriptRoot 'managed_hook.py'
    $process = Start-Process -FilePath $Python -ArgumentList ('-I -S -B "' + $script + '"') -Verb RunAs -Wait -PassThru -WindowStyle Hidden
    exit $process.ExitCode
}
