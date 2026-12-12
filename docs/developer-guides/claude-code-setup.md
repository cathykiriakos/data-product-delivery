# Claude Code + GitHub + Databricks Integration Guide

**For: NiData Project**  
**Author: Cathy Kiriakos**  
**Created: January 2025**

---

## Overview

This guide establishes a streamlined development workflow that allows you to:

1. Work on NiData locally using Claude Code
2. Use feature branches with pull requests for clean version control
3. Auto-sync changes to Databricks when merging to `main`

```
┌─────────────────┐     git push      ┌─────────────────┐
│   Claude Code   │ ─────────────────▶│     GitHub      │
│  (Local Clone)  │                   │ cathykiriakos/  │
│                 │ ◀───────────────  │     NiData      │
└─────────────────┘     git pull      └────────┬────────┘
                                               │
                                               │ GitHub Action
                                               │ (on merge to main)
                                               ▼
                                      ┌─────────────────┐
                                      │   Databricks    │
                                      │   Git Folder    │
                                      │  (Auto-Refresh) │
                                      └─────────────────┘
```

---

## Table of Contents

1. [One-Time Setup](#1-one-time-setup)
   - [1.1 Create GitHub PAT with Workflow Scope](#11-create-github-pat-with-workflow-scope)
   - [1.2 Create Databricks PAT for Automation](#12-create-databricks-pat-for-automation)
   - [1.3 Install GitHub CLI](#13-install-github-cli)
   - [1.4 Clone NiData Repository Locally](#14-clone-nidata-repository-locally)
   - [1.5 Add GitHub Secrets](#15-add-github-secrets)
   - [1.6 Create GitHub Action for Auto-Sync](#16-create-github-action-for-auto-sync)
2. [Daily Workflow](#2-daily-workflow)
   - [2.1 Start a New Feature](#21-start-a-new-feature)
   - [2.2 Make Changes and Commit](#22-make-changes-and-commit)
   - [2.3 Push and Create Pull Request](#23-push-and-create-pull-request)
   - [2.4 Merge to Main](#24-merge-to-main)
3. [Quick Reference](#3-quick-reference)
4. [Troubleshooting](#4-troubleshooting)

---

## 1. One-Time Setup

### 1.1 Create GitHub PAT with Workflow Scope

Your existing PAT has `repo` scope, but you need `workflow` scope to create/edit GitHub Actions.

**Steps:**

1. Go to: https://github.com/settings/tokens
2. Click **"Generate new token"** → **"Generate new token (classic)"**
3. Configure the token:
   - **Note:** `NiData-ClaudeCode-Workflow`
   - **Expiration:** 90 days (or your preference)
   - **Scopes:** Check the following:
     - ✅ `repo` (Full control of private repositories)
     - ✅ `workflow` (Update GitHub Action workflows)
4. Click **"Generate token"**
5. **IMPORTANT:** Copy the token immediately (starts with `ghp_`). You won't see it again.

Save this token securely - you'll use it in Step 1.4.

---

### 1.2 Create Databricks PAT for Automation

This token allows the GitHub Action to trigger Databricks repo refresh.

**Steps:**

1. Go to: https://dbc-318dbaec-ec2c.cloud.databricks.com
2. Click your **profile icon** (top-right) → **Settings**
3. Select **Developer** → **Access tokens**
4. Click **"Manage"** → **"Generate new token"**
5. Configure:
   - **Comment:** `GitHub-Action-NiData-Sync`
   - **Lifetime:** 90 days (or your preference)
6. Click **"Generate"**
7. **IMPORTANT:** Copy the token immediately (starts with `dapi`). You won't see it again.

Save this token securely - you'll use it in Step 1.5.

---

### 1.3 Install GitHub CLI

The GitHub CLI (`gh`) enables creating pull requests directly from the terminal.

**For macOS:**
```bash
brew install gh
```

**For Windows (PowerShell as Admin):**
```powershell
winget install GitHub.cli
```

**For Linux (Debian/Ubuntu):**
```bash
curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg | sudo dd of=/usr/share/keyrings/githubcli-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" | sudo tee /etc/apt/sources.list.d/github-cli.list > /dev/null
sudo apt update
sudo apt install gh
```

**Authenticate GitHub CLI:**
```bash
gh auth login
```

Follow the prompts:
- **What account?** → GitHub.com
- **Preferred protocol?** → HTTPS
- **Authenticate Git?** → Yes
- **How to authenticate?** → Paste an authentication token
- **Paste your token:** → Enter the PAT from Step 1.1

Verify authentication:
```bash
gh auth status
```

---

### 1.4 Clone NiData Repository Locally

**Step 1: Create your projects directory**
```bash
mkdir -p ~/Documents/Projects
cd ~/Documents/Projects
```

**Step 2: Configure Git globally**
```bash
git config --global user.name "cathykiriakos"
git config --global user.email "cathy.a.kiriakos@gmail.com"
```

**Step 3: Clone the repository**
```bash
git clone https://github.com/cathykiriakos/NiData.git
cd NiData
```

When prompted for credentials:
- **Username:** `cathykiriakos`
- **Password:** Paste the PAT from Step 1.1 (NOT your GitHub password)

**Step 4: Cache credentials (so you don't re-enter every time)**

For macOS:
```bash
git config --global credential.helper osxkeychain
```

For Windows:
```bash
git config --global credential.helper wincred
```

For Linux:
```bash
git config --global credential.helper 'cache --timeout=86400'
```

**Step 5: Verify setup**
```bash
git remote -v
```

Expected output:
```
origin  https://github.com/cathykiriakos/NiData.git (fetch)
origin  https://github.com/cathykiriakos/NiData.git (push)
```

---

### 1.5 Add GitHub Secrets

Store your Databricks credentials securely in GitHub for the Action to use.

**Option A: Using GitHub CLI (Recommended)**
```bash
cd ~/Documents/Projects/NiData

# Add Databricks host
gh secret set DATABRICKS_HOST --body "https://dbc-318dbaec-ec2c.cloud.databricks.com"

# Add Databricks token (paste when prompted)
gh secret set DATABRICKS_TOKEN
```

**Option B: Using GitHub Web UI**

1. Go to: https://github.com/cathykiriakos/NiData/settings/secrets/actions
2. Click **"New repository secret"**
3. Add first secret:
   - **Name:** `DATABRICKS_HOST`
   - **Value:** `https://dbc-318dbaec-ec2c.cloud.databricks.com`
4. Add second secret:
   - **Name:** `DATABRICKS_TOKEN`
   - **Value:** (paste your Databricks PAT from Step 1.2)

---

### 1.6 Create GitHub Action for Auto-Sync

This Action automatically refreshes your Databricks Git Folder when you merge to `main`.

**Step 1: Create the workflow directory and file**
```bash
cd ~/Documents/Projects/NiData
mkdir -p .github/workflows
```

**Step 2: Create the workflow file**

Create `.github/workflows/sync-databricks.yml` with this content:

```yaml
name: Sync to Databricks

on:
  push:
    branches:
      - main

jobs:
  sync:
    runs-on: ubuntu-latest
    steps:
      - name: Trigger Databricks Repo Update
        run: |
          curl -X PATCH \
            "${{ secrets.DATABRICKS_HOST }}/api/2.0/repos/2634909905773433" \
            -H "Authorization: Bearer ${{ secrets.DATABRICKS_TOKEN }}" \
            -H "Content-Type: application/json" \
            -d '{"branch": "main"}'
          
      - name: Confirm Sync
        run: echo "✅ Databricks Git Folder synced to main branch"
```

**Step 3: Commit and push the workflow**
```bash
git add .github/workflows/sync-databricks.yml
git commit -m "Add GitHub Action for Databricks auto-sync"
git push origin main
```

**Step 4: Verify the Action**

1. Go to: https://github.com/cathykiriakos/NiData/actions
2. You should see the "Sync to Databricks" workflow
3. The first run will trigger automatically from your push

---

## 2. Daily Workflow

### 2.1 Start a New Feature

Always create a feature branch before making changes.

```bash
cd ~/Documents/Projects/NiData

# Make sure you're on main and up to date
git checkout main
git pull origin main

# Create and switch to a new feature branch
git checkout -b feature/your-feature-name
```

**Branch naming conventions:**
- `feature/` - New functionality (e.g., `feature/llm-endpoint-config`)
- `fix/` - Bug fixes (e.g., `fix/user-story-parsing`)
- `docs/` - Documentation updates (e.g., `docs/api-documentation`)
- `refactor/` - Code refactoring (e.g., `refactor/prompt-templates`)

---

### 2.2 Make Changes and Commit

Work on your changes, then commit frequently with clear messages.

```bash
# Check what files have changed
git status

# Stage specific files
git add path/to/file.py

# Or stage all changes
git add .

# Commit with a descriptive message
git commit -m "Add LLM endpoint configuration for multi-model support"
```

**Commit message best practices:**
- Start with a verb: Add, Update, Fix, Remove, Refactor
- Keep the first line under 50 characters
- Reference issue numbers if applicable: `Fix user story parsing (#12)`

---

### 2.3 Push and Create Pull Request

```bash
# Push your branch to GitHub
git push origin feature/your-feature-name

# Create a pull request using GitHub CLI
gh pr create --title "Add LLM endpoint configuration" --body "
## Summary
- Added configuration for multi-LLM deployment
- Supports OpenAI, Anthropic, and local endpoints

## Testing
- Tested with sample backlog items
- All unit tests passing
"
```

**Interactive PR creation (if you prefer prompts):**
```bash
gh pr create
```

**View your PR in browser:**
```bash
gh pr view --web
```

---

### 2.4 Merge to Main

Once your PR is reviewed and approved:

**Option A: Merge via GitHub CLI**
```bash
# Merge the PR (squash commits into one)
gh pr merge --squash --delete-branch
```

**Option B: Merge via GitHub Web UI**
1. Go to your PR on GitHub
2. Click **"Squash and merge"**
3. Delete the feature branch when prompted

**After merging:**
- The GitHub Action automatically syncs to Databricks
- Switch back to main locally:

```bash
git checkout main
git pull origin main
```

---

## 3. Quick Reference

### Essential Commands Cheat Sheet

```bash
# ─────────────────────────────────────────────
# NAVIGATION
# ─────────────────────────────────────────────
cd ~/Documents/Projects/NiData    # Go to project

# ─────────────────────────────────────────────
# BRANCH OPERATIONS
# ─────────────────────────────────────────────
git checkout main                 # Switch to main
git pull origin main              # Update main
git checkout -b feature/name      # Create new branch
git branch                        # List branches
git branch -d feature/name        # Delete local branch

# ─────────────────────────────────────────────
# DAILY WORKFLOW
# ─────────────────────────────────────────────
git status                        # See changes
git add .                         # Stage all changes
git commit -m "message"           # Commit
git push origin feature/name      # Push branch

# ─────────────────────────────────────────────
# PULL REQUESTS
# ─────────────────────────────────────────────
gh pr create                      # Create PR (interactive)
gh pr list                        # List open PRs
gh pr view --web                  # Open PR in browser
gh pr merge --squash              # Merge PR

# ─────────────────────────────────────────────
# USEFUL CHECKS
# ─────────────────────────────────────────────
git log --oneline -5              # Recent commits
gh run list                       # Check GitHub Actions
gh run view                       # View latest Action run
```

### Typical Session Flow

```bash
# Start of session
cd ~/Documents/Projects/NiData
git checkout main
git pull origin main
git checkout -b feature/new-thing

# ... make changes ...

# Save progress
git add .
git commit -m "Work in progress on new thing"
git push origin feature/new-thing

# Ready to merge
gh pr create --title "Add new thing"
gh pr merge --squash --delete-branch
git checkout main
git pull origin main
```

---

## 4. Troubleshooting

### Authentication Issues

**Problem:** `fatal: Authentication failed`

**Solution:**
```bash
# Clear cached credentials
git credential reject https://github.com

# Re-authenticate
gh auth login
```

### Merge Conflicts

**Problem:** Git says there are conflicts when pulling or merging

**Solution:**
```bash
# See which files have conflicts
git status

# Open conflicting files and look for:
# <<<<<<< HEAD
# (your changes)
# =======
# (incoming changes)
# >>>>>>> branch-name

# After manually resolving, mark as resolved:
git add path/to/resolved-file.py
git commit -m "Resolve merge conflicts"
```

### GitHub Action Failed

**Problem:** Databricks sync Action shows as failed

**Steps to diagnose:**
```bash
# View recent Action runs
gh run list

# View details of failed run
gh run view <run-id>

# Or check in browser
gh run view --web
```

**Common causes:**
- Databricks token expired → Generate new token, update secret
- Repo ID changed → Verify Repo ID in Databricks settings
- Network timeout → Re-run the Action

### Databricks Not Updating

**Problem:** Changes merged but Databricks still shows old code

**Manual refresh:**
1. Go to Databricks → Repos → NiData
2. Click the **refresh icon** or **Pull** button
3. Check the commit hash matches GitHub

---

## Configuration Reference

| Item | Value |
|------|-------|
| GitHub Repo | https://github.com/cathykiriakos/NiData |
| Local Clone | ~/Documents/Projects/NiData |
| Databricks Workspace | https://dbc-318dbaec-ec2c.cloud.databricks.com |
| Databricks Repo ID | 2634909905773433 |
| Git User | cathykiriakos |
| Git Email | cathy.a.kiriakos@gmail.com |

---

*Guide created for NiData development workflow. Update tokens every 90 days or per your security policy.*
