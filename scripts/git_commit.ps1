# Write commit message from args and commit without trailers.
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$MessageLines)
$path = Join-Path $env:TEMP "nav_commit_msg.txt"
$MessageLines -join "`n" | Set-Content -Path $path -Encoding UTF8
git commit -F $path
Remove-Item $path
$body = git log -1 --format=%B
if ($body -match 'Co-authored-by') {
    git commit --amend -F $path 2>$null
    git commit --amend -m ($MessageLines[0]) -m ($MessageLines[1..($MessageLines.Length-1)] -join "`n")
}