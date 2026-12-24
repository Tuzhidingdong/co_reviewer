[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [string]$ReviewersDocx,

    [Parameter(Mandatory = $false)]
    [string]$InstructionsFile,

    [Parameter(Mandatory = $true)]
    [string]$ManuscriptDocx,

    [Parameter(Mandatory = $false)]
    [string]$SupportingInformationDocx,

    [Parameter(Mandatory = $false)]
    [string]$CoverLetterDocx,

    [Parameter(Mandatory = $false)]
    [string]$WorkspaceParent = (Join-Path $env:LOCALAPPDATA "Co_Reviewer\Rounds"),

    [Parameter(Mandatory = $false)]
    [string]$PythonExe = "python.exe"
)

$ErrorActionPreference = "Stop"

function Resolve-InputFile {
    param([string]$Path, [string]$Label)

    if ([string]::IsNullOrWhiteSpace($Path)) {
        return $null
    }
    $resolved = (Resolve-Path -LiteralPath $Path -ErrorAction Stop).Path
    if ([System.IO.Path]::GetExtension($resolved).ToLowerInvariant() -ne ".docx") {
        throw "$Label must be a .docx file: $resolved"
    }
    return $resolved
}

function Resolve-InstructionFile {
    param([string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path)) { return $null }
    $resolved = (Resolve-Path -LiteralPath $Path -ErrorAction Stop).Path
    $extension = [System.IO.Path]::GetExtension($resolved).ToLowerInvariant()
    if ($extension -notin @(".txt", ".md", ".docx")) {
        throw "InstructionsFile must be a .txt, .md or .docx file: $resolved"
    }
    return $resolved
}

function Get-Sha256 {
    param([string]$Path)
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Copy-VerifiedInput {
    param([string]$Source, [string]$Destination, [string]$Label)
    Copy-Item -LiteralPath $Source -Destination $Destination
    $originalSha = Get-Sha256 $Source
    $copySha = Get-Sha256 $Destination
    if ($originalSha -ne $copySha) {
        throw "The copied $Label file does not match its original SHA-256. Preserve this round workspace: $workspace"
    }
    return [pscustomobject]@{
        original_file = $Source
        original_sha256 = $originalSha
        file = $Destination
        sha256 = $copySha
    }
}

if ([string]::IsNullOrWhiteSpace($ReviewersDocx) -and [string]::IsNullOrWhiteSpace($InstructionsFile)) {
    throw "At least one of -ReviewersDocx or -InstructionsFile must be provided."
}

$reviewersSource = Resolve-InputFile -Path $ReviewersDocx -Label "Reviewers"
$instructionsSource = Resolve-InstructionFile -Path $InstructionsFile
$manuscriptSource = Resolve-InputFile -Path $ManuscriptDocx -Label "Manuscript"
$siSource = Resolve-InputFile -Path $SupportingInformationDocx -Label "Supporting Information"
$coverLetterSource = Resolve-InputFile -Path $CoverLetterDocx -Label "Cover Letter"

$sourceSet = @($reviewersSource, $instructionsSource, $manuscriptSource, $siSource, $coverLetterSource) |
    Where-Object { -not [string]::IsNullOrWhiteSpace($_) }
$duplicateSources = $sourceSet |
    ForEach-Object { $_.ToLowerInvariant() } |
    Group-Object |
    Where-Object { $_.Count -gt 1 }
if ($duplicateSources) {
    throw "Reviewers, Instructions, Manuscript, SI and Cover Letter must be distinct input files."
}

if (-not ($PythonExe -match '[\\/]' -and (Test-Path -LiteralPath $PythonExe -PathType Leaf))) {
    $pythonCommand = Get-Command $PythonExe -ErrorAction SilentlyContinue
    if (-not $pythonCommand) {
        throw "Python executable was not found: $PythonExe"
    }
    $pythonResolved = $pythonCommand.Source
}
else {
    $pythonResolved = (Resolve-Path -LiteralPath $PythonExe).Path
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$workspaceRoot = [System.IO.Path]::GetFullPath([Environment]::ExpandEnvironmentVariables($WorkspaceParent))
if (-not (Test-Path -LiteralPath $workspaceRoot)) {
    New-Item -ItemType Directory -Path $workspaceRoot -Force | Out-Null
}

$roundId = "round-" + (Get-Date -Format "yyyyMMdd-HHmmss") + "-" + ([Guid]::NewGuid().ToString("N").Substring(0, 8))
$workspace = Join-Path $workspaceRoot $roundId
if (Test-Path -LiteralPath $workspace) {
    throw "Refusing to reuse an existing review workspace: $workspace"
}
New-Item -ItemType Directory -Path $workspace | Out-Null

$inputDir = Join-Path $workspace "input"
$planDir = Join-Path $workspace "plan"
$reportsDir = Join-Path $workspace "reports"
$outputDir = Join-Path $workspace "output"
$runsDir = Join-Path $workspace "runs"
$cacheDir = Join-Path $workspace ".co-reviewer-cache"
foreach ($directory in @($inputDir, $planDir, $reportsDir, $outputDir, $runsDir, $cacheDir)) {
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
}

$sourceRows = @()
$reviewersCopy = $null
$manuscriptCopy = $null
$siCopy = $null
$coverLetterCopy = $null
$instructionsCopy = $null
$sourceInstruction = $null

if ($reviewersSource) {
    $reviewersCopy = Join-Path $inputDir "Reviewers.docx"
    $copied = Copy-VerifiedInput -Source $reviewersSource -Destination $reviewersCopy -Label "Reviewers DOCX"
    $sourceRows += [pscustomobject]@{
        role = "Reviewers"; original_file = $copied.original_file
        original_sha256 = $copied.original_sha256; file = $copied.file; sha256 = $copied.sha256
    }
}

$manuscriptCopy = Join-Path $inputDir "Manuscript.docx"
$manuscriptCopied = Copy-VerifiedInput -Source $manuscriptSource -Destination $manuscriptCopy -Label "Manuscript DOCX"
$sourceRows += [pscustomobject]@{
    role = "Manuscript"; original_file = $manuscriptCopied.original_file
    original_sha256 = $manuscriptCopied.original_sha256; file = $manuscriptCopied.file; sha256 = $manuscriptCopied.sha256
}

if ($siSource) {
    $siCopy = Join-Path $inputDir "SI.docx"
    $siCopied = Copy-VerifiedInput -Source $siSource -Destination $siCopy -Label "SI DOCX"
    $sourceRows += [pscustomobject]@{
        role = "SI"; original_file = $siCopied.original_file
        original_sha256 = $siCopied.original_sha256; file = $siCopied.file; sha256 = $siCopied.sha256
    }
}

if ($coverLetterSource) {
    $coverLetterCopy = Join-Path $inputDir "CoverLetter.docx"
    $coverLetterCopied = Copy-VerifiedInput -Source $coverLetterSource -Destination $coverLetterCopy -Label "Cover Letter DOCX"
    $sourceRows += [pscustomobject]@{
        role = "CoverLetter"; original_file = $coverLetterCopied.original_file
        original_sha256 = $coverLetterCopied.original_sha256; file = $coverLetterCopied.file; sha256 = $coverLetterCopied.sha256
    }
}

if ($instructionsSource) {
    $instructionExtension = [System.IO.Path]::GetExtension($instructionsSource).ToLowerInvariant()
    $instructionsCopy = Join-Path $inputDir ("Instructions" + $instructionExtension)
    $instructionsCopied = Copy-VerifiedInput -Source $instructionsSource -Destination $instructionsCopy -Label "Instructions"
    $sourceInstruction = [ordered]@{
        path = $instructionsCopied.original_file
        sha256 = $instructionsCopied.original_sha256
        file = $instructionsCopied.file
        file_sha256 = $instructionsCopied.sha256
    }
    $sourceRows += [pscustomobject]@{
        role = "Instructions"; original_file = $instructionsCopied.original_file
        original_sha256 = $instructionsCopied.original_sha256; file = $instructionsCopied.file; sha256 = $instructionsCopied.sha256
    }
}

$inventoryPath = Join-Path $reportsDir "workspace_inventory.json"
$digestPath = Join-Path $reportsDir "workspace_digest.md"
$auditJsonPath = Join-Path $reportsDir "review_audit_report.json"
$auditMarkdownPath = Join-Path $reportsDir "review_audit_report.md"
$decisionQueuePath = Join-Path $reportsDir "review_decision_queue.json"

$auditArgs = @(
    (Join-Path $repoRoot "scripts/co_reviewer_cli.py"),
    "audit",
    "--manuscript", $manuscriptCopy,
    "--out", $digestPath,
    "--json-out", $inventoryPath,
    "--audit-md-out", $auditMarkdownPath,
    "--audit-out", $auditJsonPath,
    "--decision-queue-out", $decisionQueuePath,
    "--cache-dir", $cacheDir
)
if ($reviewersCopy) { $auditArgs += @("--reviewers", $reviewersCopy) }
if ($siCopy) { $auditArgs += @("--si", $siCopy) }
if ($coverLetterCopy) { $auditArgs += @("--cover-letter", $coverLetterCopy) }
if ($instructionsCopy) { $auditArgs += @("--instructions", $instructionsCopy) }

Write-Host "[WORKSPACE] $workspace"
Write-Host "[AUDIT] Running one inventory/audit pass; original source files are not modified."
& $pythonResolved @auditArgs
if ($LASTEXITCODE -ne 0) {
    throw "Co_Reviewer audit failed with exit code $LASTEXITCODE. Preserve this workspace for diagnosis: $workspace"
}

# The semantic/format profile is built from the just-created inventory; it never reopens the DOCX.
$semanticProfilePath = Join-Path $reportsDir "document_semantic_format_profile.json"
$semanticAnnotationsPath = Join-Path $reportsDir "document_semantic_annotations.json"
Write-Host "[SEMANTIC PROFILE] Building body/reference style and occurrence archive from the existing inventory."
$profileArgs = @(
    (Join-Path $repoRoot "scripts/co_reviewer/semantic_profile.py"),
    "--inventory", $inventoryPath,
    "--out", $semanticProfilePath
)
& $pythonResolved @profileArgs
if ($LASTEXITCODE -ne 0) {
    throw "Semantic/format profile generation failed with exit code $LASTEXITCODE. Preserve this workspace: $workspace"
}
$semanticProfileSha = Get-Sha256 $semanticProfilePath
$inventoryShaAfterProfile = Get-Sha256 $inventoryPath

$revisionBaselineRows = @()
$baselineInputs = @([pscustomobject]@{ role = "Manuscript"; file = $manuscriptCopy })
if ($reviewersCopy) {
    $baselineInputs = @([pscustomobject]@{ role = "Reviewers"; file = $reviewersCopy }) + $baselineInputs
}
if ($siCopy) { $baselineInputs += [pscustomobject]@{ role = "SI"; file = $siCopy } }
if ($coverLetterCopy) { $baselineInputs += [pscustomobject]@{ role = "CoverLetter"; file = $coverLetterCopy } }
if ($instructionsCopy -and [System.IO.Path]::GetExtension($instructionsCopy).ToLowerInvariant() -eq ".docx") {
    $baselineInputs += [pscustomobject]@{ role = "Instructions"; file = $instructionsCopy }
}
foreach ($baselineInput in $baselineInputs) {
    $baselinePath = Join-Path $reportsDir ($baselineInput.role + "_revision_baseline.json")
    $baselineArgs = @((Join-Path $repoRoot "scripts/co_reviewer_cli.py"), "revision-baseline", "--docx", $baselineInput.file, "--out", $baselinePath)
    Write-Host "[REVISION BASELINE] Inventorying $($baselineInput.role) without model calls."
    & $pythonResolved @baselineArgs
    if ($LASTEXITCODE -ne 0) { throw "Historical revision baseline failed for $($baselineInput.role). Preserve this workspace: $workspace" }
    $baselineReport = Get-Content -LiteralPath $baselinePath -Raw -Encoding UTF8 | ConvertFrom-Json
    $revisionBaselineRows += [pscustomobject]@{
        role = $baselineInput.role
        source_file = $baselineInput.file
        source_sha256 = $baselineReport.source_sha256
        existing_revision_count = $baselineReport.existing_revision_count
        report = $baselinePath
        report_sha256 = (Get-Sha256 $baselinePath)
    }
}

$revisionBaselineHashes = [ordered]@{}
foreach ($baselineRow in $revisionBaselineRows) {
    $revisionBaselineHashes[$baselineRow.role] = $baselineRow.report_sha256
}

$roundMode = if ($reviewersCopy) { "reviewer_response" } else { "instruction_only" }
$manifest = [ordered]@{
    schema_version = "1.0"
    review_round_id = $roundId
    mode = $roundMode
    created_at = (Get-Date).ToUniversalTime().ToString("o")
    workspace = $workspace
    source_instruction = $sourceInstruction
    directories = [ordered]@{
        input = $inputDir
        plan = $planDir
        reports = $reportsDir
        output = $outputDir
        runs = $runsDir
        cache = $cacheDir
    }
    source_files = $sourceRows
    artifacts = [ordered]@{
        workspace_inventory = $inventoryPath
        workspace_digest = $digestPath
        review_audit_report = $auditJsonPath
        review_audit_markdown = $auditMarkdownPath
        decision_queue = $decisionQueuePath
        semantic_format_profile = $semanticProfilePath
        revision_baselines = $revisionBaselineRows
    }
    artifact_sha256 = [ordered]@{
        workspace_inventory = (Get-Sha256 $inventoryPath)
        workspace_digest = (Get-Sha256 $digestPath)
        review_audit_report = (Get-Sha256 $auditJsonPath)
        review_audit_markdown = (Get-Sha256 $auditMarkdownPath)
        decision_queue = (Get-Sha256 $decisionQueuePath)
        semantic_format_profile = $semanticProfileSha
        revision_baselines = $revisionBaselineHashes
    }
    revision_baselines = $revisionBaselineRows
    semantic_annotations_target = $semanticAnnotationsPath
    workflow_ledger = (Join-Path $planDir "workflow_ledger.json")
    execution_scope = (Join-Path $planDir "workflow_execution_scope.json")
    prepared_workflow_ledger = (Join-Path $planDir "workflow_ledger.prepared.json")
    revision_ledger = (Join-Path $planDir "revision_ledger.json")
}

$manifestPath = Join-Path $workspace "round_manifest.json"
$json = $manifest | ConvertTo-Json -Depth 10
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($manifestPath, $json + [Environment]::NewLine, $utf8NoBom)

Write-Host ""
Write-Host "[ROUND READY] $roundId"
Write-Host "[WORKSPACE] $workspace"
Write-Host "[INVENTORY] $inventoryPath"
Write-Host "[SEMANTIC PROFILE] $semanticProfilePath"
Write-Host "[SEMANTIC PROFILE SHA-256] $semanticProfileSha"
Write-Host "[SEMANTIC ANNOTATIONS TARGET] $semanticAnnotationsPath (create during the first manuscript analysis)"
Write-Host "[DECISION QUEUE] $decisionQueuePath"
Write-Host "[AUDIT REPORT] $auditJsonPath"
Write-Host "[REVISION BASELINES] $($revisionBaselineRows.Count) role(s); reports in $reportsDir"
Write-Host "[ROUND MANIFEST] $manifestPath"
Write-Host "[NEXT] Review the complete decision queue and create an author-approved revision_decision_plan.json under $planDir."
