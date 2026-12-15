$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$mode = [string]$env:SPOT_MODE
$want = ([string]$env:SPOT_VOICE_LCID).ToLower()
$hint = [string]$env:SPOT_VOICE_NAME
$voice = New-Object -ComObject SAPI.SpVoice
$tokens = New-Object System.Collections.ArrayList
foreach ($cat in @('HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices', 'HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices')) {
  try {
    $c = New-Object -ComObject SAPI.SpObjectTokenCategory
    $c.SetId($cat, $false)
    $list = $c.EnumerateTokens()
    for ($i = 0; $i -lt $list.Count; $i++) { [void]$tokens.Add($list.Item($i)) }
  } catch {}
}
$pick = $null
foreach ($t in $tokens) {
  $lang = ''
  try { $lang = [string]$t.GetAttribute('Language') } catch {}
  $desc = [string]$t.GetDescription()
  if ($mode -eq 'list') { Write-Output ($lang + "`t" + $desc) }
  $langs = @($lang.ToLower().Split(';') | ForEach-Object { $_.Trim() })
  $langOk = $langs -contains $want
  $nameOk = [string]::IsNullOrEmpty($hint) -or ($desc -like ('*' + $hint + '*'))
  if ($null -eq $pick -and $langOk -and $nameOk) { $pick = $t }
}
if ($mode -eq 'list') { exit 0 }
if ($null -ne $pick) {
  try {
    $voice.Voice = $pick
    Write-Output ('USING ' + $pick.GetDescription())
  } catch {
    Write-Output ('NOVOICE ' + $want + ' (' + $pick.GetDescription() + ')')
  }
} else {
  Write-Output ('NOVOICE ' + $want)
}
if ($mode -ne 'speak') { exit 0 }
$voice.Rate = [int]$env:SPOT_VOICE_RATE
$voice.Volume = 100
$pitch = 0
try { $pitch = [int]$env:SPOT_VOICE_PITCH } catch {}
$text = [string]$env:SPOT_TEXT
if ($pitch -ne 0) {
  $xml = '<pitch absmiddle="' + $pitch + '">' + [System.Security.SecurityElement]::Escape($text) + '</pitch>'
  [void]$voice.Speak($xml, 8)
} else {
  [void]$voice.Speak($text, 0)
}
