# Registers a daily Windows scheduled task at 09:00. Remove: Unregister-ScheduledTask AirStreamDaily
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$action = New-ScheduledTaskAction -Execute "$root\.venv\Scripts\python.exe" -Argument "-m airstream run" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Daily -At 9:00AM
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries
Register-ScheduledTask -TaskName "AirStreamDaily" -Action $action -Trigger $trigger -Settings $settings -Force
