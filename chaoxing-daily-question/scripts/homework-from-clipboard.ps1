param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('inspect','prepare','submit')][string]$Operation,
    [string]$Answers,
    [switch]$ReplaceDraft
)

$ErrorActionPreference = 'Stop'
$requestHeaders = Get-Clipboard -Raw
$requestLine = [regex]::Match($requestHeaders, '\AGET (/mooc-ans/mooc2/work/dowork\?[^\s]+) HTTP/\d(?:\.\d)?\r?$', 'Multiline')
$hostLine = [regex]::Match($requestHeaders, '(?mi)^Host:[ \t]*mooc1\.chaoxing\.com[ \t]*\r?$')
$cookieLine = [regex]::Match($requestHeaders, '(?mi)^Cookie:[ \t]*([^\r\n]+)')
$agentLine = [regex]::Match($requestHeaders, '(?mi)^User-Agent:[ \t]*([^\r\n]+)')
if (!$requestLine.Success -or !$hostLine.Success -or !$cookieLine.Success) {
    throw 'Copy the request headers of the mooc1.chaoxing.com homework GET in Edge first.'
}

$saved = @{
    CX_HOMEWORK_URL = $env:CX_HOMEWORK_URL
    CX_HOMEWORK_COOKIE = $env:CX_HOMEWORK_COOKIE
    CX_HOMEWORK_USER_AGENT = $env:CX_HOMEWORK_USER_AGENT
    PYTHONUTF8 = $env:PYTHONUTF8
}
try {
    $env:CX_HOMEWORK_URL = 'https://mooc1.chaoxing.com' + $requestLine.Groups[1].Value
    $env:CX_HOMEWORK_COOKIE = $cookieLine.Groups[1].Value.Trim()
    if ($agentLine.Success) { $env:CX_HOMEWORK_USER_AGENT = $agentLine.Groups[1].Value.Trim() }
    $env:PYTHONUTF8 = '1'
    $arguments = @($Operation)
    if ($Answers) { $arguments += @('--answers', $Answers) }
    if ($ReplaceDraft) { $arguments += '--replace-draft' }
    & python (Join-Path $PSScriptRoot 'homework.py') @arguments
    $exitCode = $LASTEXITCODE
} finally {
    foreach ($name in $saved.Keys) {
        [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process')
    }
}
exit $exitCode
