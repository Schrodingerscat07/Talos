param(
    [string]$Profile='configs/bob_home.json',
    [string]$Machine='local/machine.json',
    [string]$Instance='default',
    [ValidateRange(1024,65535)][int]$Port=8765,
    [switch]$Headless,
    [switch]$Offscreen,
    [string]$MotorMap,
    [string]$FaceMap,
    [switch]$MotorSenses,
    [switch]$ReachTarget,
    [switch]$ShiftReachTarget
)
$ErrorActionPreference='Stop'
$taskRoot=Split-Path -Parent $PSScriptRoot
Push-Location $taskRoot
try {
    $taskArguments=@('-m','erl.manage','launch','--profile',$Profile,'--machine',$Machine,'--instance',$Instance,'--port',[string]$Port)
    if($Headless){$taskArguments+='--headless'}
    if($Offscreen){$taskArguments+='--offscreen'}
    if($MotorMap){$taskArguments+=@('--motor-map',$MotorMap)}
    if($FaceMap){$taskArguments+=@('--face-map',$FaceMap)}
    if($MotorSenses){$taskArguments+='--motor-senses'}
    if($ReachTarget){$taskArguments+='--reach-target'}
    if($ShiftReachTarget){$taskArguments+='--shift-reach-target'}
    & python @taskArguments
    if($LASTEXITCODE -ne 0){throw 'Instance launch failed'}
} finally {Pop-Location}
