# Windows PowerShell 5.1, System.Speech. Read only local text, create new WAVs.
param(
    [Parameter(Mandatory)][string]$Timeline,
    [string]$Voice,
    [switch]$Cartoon,
    [hashtable]$ExtraRoles = @{}
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voices = $speaker.GetInstalledVoices() | Where-Object {
    $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'zh-CN'
} | ForEach-Object { $_.VoiceInfo.Name }
if (!$Voice) { $Voice = @($voices)[0] }
if (!$Voice -or $Voice -notin $voices) { throw "Install a zh-CN desktop voice. Available: $voices" }
$speaker.SelectVoice($Voice)
$dir = Split-Path -Parent (Resolve-Path -LiteralPath $Timeline).Path
$shots = Get-Content -LiteralPath $Timeline -Encoding UTF8 -Raw | ConvertFrom-Json
# Rate and pitch in semitones. Keep one setting per character across shots.
$roles = @{ '噜噜' = @(0,-3); '噜妹' = @(0,2); '嘟嘟' = @(1,1); '草地牛' = @(-1,-5) }
foreach ($name in $ExtraRoles.Keys) { $roles[$name] = $ExtraRoles[$name] }
if ($Cartoon) { $roles['噜噜'] = @(1,4) }
try {
    foreach ($shot in $shots) {
        if ($shot.id -cnotmatch '^S[0-9]+-[0-9]+$') { throw "Invalid shot id" }
        $i = 0
        foreach ($line in $shot.lines) {
            $i++
            $output = Join-Path $dir ('{0}-{1:D2}.wav' -f $shot.id, $i)
            if (Test-Path -LiteralPath $output) { throw "Use a new version folder: $output" }
            if (!$roles.ContainsKey($line.role)) { throw "Add role to the voice map: $($line.role)" }
            $rate, $pitch = $roles[$line.role]
            if ([string]::IsNullOrWhiteSpace($line.text)) { throw "Missing dialogue text" }
            $speaker.Rate = $rate
            $temp = [IO.Path]::GetTempFileName()
            try {
                $speaker.SetOutputToWaveFile($temp)
                $speaker.Speak([string]$line.text)
                $speaker.SetOutputToNull()
                $ratio = [Math]::Pow(2, $pitch / 12)
                $hz = [int](48000 * $ratio)
                $tempo = (1 / $ratio).ToString('F6', [Globalization.CultureInfo]::InvariantCulture)
                & ffmpeg -nostdin -v error -n -i $temp -af "aresample=48000,asetrate=$hz,aresample=48000,atempo=$tempo" -ac 1 -c:a pcm_s16le $output
                if ($LASTEXITCODE) { throw "Failed to convert $output" }
                Write-Output "$output $Voice $rate $pitch"
            } finally {
                $speaker.SetOutputToNull()
                Remove-Item -LiteralPath $temp
            }
        }
    }
} finally {
    $speaker.Dispose()
}
