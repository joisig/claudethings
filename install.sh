#!/bin/bash
#
# install.sh - Install Claude Code skills from claudethings
#
# Skills installed:
# - bear-notes: Read and search Bear notes
# - clipboard-markdown: Copy markdown to clipboard as plain text
# - clipboard-richtext: Copy markdown to clipboard as rich text (for Google Docs)
# - daylog: Reconstruct what I was doing on a given day or week
# - advreview: Adversarial review by Codex of the current code changes or plan
# - visualexplain: Draw a plan, a change or a subsystem as a pan-and-zoom HTML page
# - wtconsolidate: Consolidate finished worktree work on main (linked into bboo only)
# - projects: The project tracker in ~/p/projects (skill, tool and two hooks)
# - beeminder-cw: Enter daily CrankWheel hours into the Beeminder goal timeboxcrankwheel
# - characterize: Made-up copies of customer files, made on Bedrock in the EU
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_DIR="$HOME/.claude"
SETTINGS_FILE="$CLAUDE_DIR/settings.json"

echo "Installing claudethings skills for Claude Code..."

# ---------------------------------------------------------------------------
# 1. Make tools executable
# ---------------------------------------------------------------------------
echo "Making tools executable..."
chmod +x "$SCRIPT_DIR/bear_reader.py"
chmod +x "$SCRIPT_DIR/tools/md_to_clipboard.py"
chmod +x "$SCRIPT_DIR/tools/md_to_rtf.py"
chmod +x "$SCRIPT_DIR/tools/checkscreenshot.py"

# ---------------------------------------------------------------------------
# 2. Create skill directories and symlinks
# ---------------------------------------------------------------------------
echo "Linking skills..."

for skill in bear-notes clipboard-markdown clipboard-richtext checkscreenshot ship-branch; do
    skill_dir="$CLAUDE_DIR/skills/$skill"
    mkdir -p "$skill_dir"
    rm -f "$skill_dir/SKILL.md"
    ln -s "$SCRIPT_DIR/skills/$skill/SKILL.md" "$skill_dir/SKILL.md"
    echo "  $skill -> $skill_dir/SKILL.md"
done

# daylog, advreview, visualexplain, projects, mailtriage, beeminder-cw and characterize ship more than a SKILL.md (bin/, for
# daylog config.sh and reference/, for visualexplain the canvas shell), so the whole
# directory is linked rather than the single file.
chmod +x "$SCRIPT_DIR/skills/advreview/bin/advreview-listen"
for skill in daylog advreview visualexplain projects mailtriage beeminder-cw characterize; do
    chmod +x "$SCRIPT_DIR/skills/$skill/bin/$skill"
    skill_dir="$CLAUDE_DIR/skills/$skill"
    [ -L "$skill_dir" ] && rm -f "$skill_dir"
    if [ -e "$skill_dir" ]; then
        echo "  WARNING: $skill_dir exists and is not a symlink; leaving it alone"
    else
        ln -s "$SCRIPT_DIR/skills/$skill" "$skill_dir"
        echo "  $skill -> $skill_dir"
    fi
done

# wtconsolidate is linked per repository, not globally: for now only into the bboo
# main worktree. The link is kept out of that repo's git through info/exclude.
chmod +x "$SCRIPT_DIR/skills/wtconsolidate/bin/wtsurvey"
bboo_main="$HOME/q/bboo/main"
if [ -d "$bboo_main/.claude/skills" ]; then
    ln -sfn "$SCRIPT_DIR/skills/wtconsolidate" "$bboo_main/.claude/skills/wtconsolidate"
    grep -qxF '.claude/skills/wtconsolidate' "$bboo_main/.git/info/exclude" ||
        echo '.claude/skills/wtconsolidate' >> "$bboo_main/.git/info/exclude"
    echo "  wtconsolidate -> $bboo_main/.claude/skills/wtconsolidate"
fi

# The project tracker's repo. Created empty when missing; never touched when present.
projects_repo="$HOME/p/projects"
if [ ! -d "$projects_repo/.git" ]; then
    mkdir -p "$projects_repo"
    git -C "$projects_repo" init -q -b main
    git -C "$projects_repo" config user.name "Joi Sigurdsson"
    git -C "$projects_repo" config user.email joi@quarter.is
    echo "  Created $projects_repo (empty git repo; the projects skill bootstraps it)"
fi

# The global instructions file (~/.claude/CLAUDE.md) is kept in this repo and linked.
global_md="$CLAUDE_DIR/CLAUDE.md"
if [ -e "$global_md" ] && [ ! -L "$global_md" ]; then
    mv "$global_md" "$global_md.bak"
    echo "  Backed up the existing CLAUDE.md to CLAUDE.md.bak"
fi
ln -sfn "$SCRIPT_DIR/global/CLAUDE.md" "$global_md"
echo "  CLAUDE.md -> $global_md"

# The /commit command is kept in this repo and linked, in the same way.
commit_md="$CLAUDE_DIR/commands/commit.md"
mkdir -p "$CLAUDE_DIR/commands"
if [ -e "$commit_md" ] && [ ! -L "$commit_md" ]; then
    mv "$commit_md" "$commit_md.bak"
    echo "  Backed up the existing commands/commit.md to commit.md.bak"
fi
ln -sfn "$SCRIPT_DIR/commands/commit.md" "$commit_md"
echo "  commands/commit.md -> $commit_md"

# ---------------------------------------------------------------------------
# 3. Backup and update settings.json with permissions
# ---------------------------------------------------------------------------
echo "Updating Claude Code permissions..."

if [ -f "$SETTINGS_FILE" ]; then
    cp "$SETTINGS_FILE" "$SETTINGS_FILE.bak"
    echo "  Backed up settings.json to settings.json.bak"
fi

python3 << 'PYTHON_SCRIPT'
import json
import os

settings_file = os.path.expanduser("~/.claude/settings.json")
tools_dir = os.path.expanduser("~/p/claudethings/tools")
bear_reader = os.path.expanduser("~/p/claudethings/bear_reader.py")
daylog = os.path.expanduser("~/.claude/skills/daylog/bin/daylog")
advreview = os.path.expanduser("~/.claude/skills/advreview/bin/advreview")
wtsurvey = os.path.expanduser("~/p/claudethings/skills/wtconsolidate/bin/wtsurvey")
visualexplain = os.path.expanduser("~/.claude/skills/visualexplain/bin/visualexplain")
projects = os.path.expanduser("~/.claude/skills/projects/bin/projects")
characterize = os.path.expanduser("~/.claude/skills/characterize/bin/characterize")
beeminder_cw = os.path.expanduser("~/.claude/skills/beeminder-cw/bin/beeminder-cw")
# File rules need "~/" or "//" for paths outside the project; a single leading "/" is
# relative to the settings file.
projects_repo = "~/p/projects"

# Permissions to add
new_permissions = [
    # bear-notes
    # NB: Edit(path) rules cover every file-editing tool, Write included. A
    # Write(path) rule is not matched by file permission checks at all, and
    # Claude Code warns about it on every startup. Always use Edit(path) here.
    "Read(/tmp/bearnotes/**)",
    "Edit(/tmp/bearnotes/**)",
    "Bash(mkdir -p /tmp/bearnotes)",
    f"Bash(python {bear_reader}:*)",
    f"Bash({bear_reader}:*)",
    "Skill(bear-notes)",
    # clipboard-markdown
    f"Bash({tools_dir}/md_to_clipboard.py:*)",
    "Skill(clipboard-markdown)",
    # clipboard-richtext
    f"Bash({tools_dir}/md_to_rtf.py:*)",
    "Skill(clipboard-richtext)",
    # checkscreenshot
    f"Bash({tools_dir}/checkscreenshot.py:*)",
    "Skill(checkscreenshot)",
    # daylog (invoked through the ~/.claude symlink, as SKILL.md documents)
    f"Bash({daylog}:*)",
    "Skill(daylog)",
    # advreview (same: invoked through the ~/.claude symlink)
    f"Bash({advreview}:*)",
    "Skill(advreview)",
    # wtconsolidate (the survey tool is read-only; the skill is linked into bboo only)
    f"Bash({wtsurvey}:*)",
    "Skill(wtconsolidate)",
    # visualexplain (the helper only keeps the Mermaid cache in a tmp/ folder)
    f"Bash({visualexplain}:*)",
    "Skill(visualexplain)",
    # projects (the tool is the only thing that commits in ~/p/projects)
    f"Bash({projects}:*)",
    f"Read({projects_repo}/**)",
    f"Edit({projects_repo}/**)",
    "Skill(projects)",
    # beeminder-cw (reads the token from ~/.nonsensitive-env; writes only to the one goal)
    f"Bash({beeminder_cw}:*)",
    "Skill(beeminder-cw)",
    # characterize (only `new`: the other commands are for Joi, in a normal terminal)
    f"Bash({characterize} new:*)",
    "Skill(characterize)",
    # shared temp file
    "Edit(/tmp/clipboard_content.md)",
]

# Read existing settings
settings = {}
if os.path.exists(settings_file):
    try:
        with open(settings_file, 'r') as f:
            settings = json.load(f)
    except json.JSONDecodeError:
        print(f"Warning: Could not parse {settings_file}, starting fresh")
        settings = {}

# Ensure permissions structure exists
if "permissions" not in settings:
    settings["permissions"] = {}
if "allow" not in settings["permissions"]:
    settings["permissions"]["allow"] = []

# Add new permissions (avoid duplicates)
existing = set(settings["permissions"]["allow"])
for perm in new_permissions:
    if perm not in existing:
        settings["permissions"]["allow"].append(perm)
        print(f"  Added: {perm}")
    else:
        print(f"  Already exists: {perm}")

# Hooks for the projects skill (Stop: a rate-limited handoff reminder; SessionEnd:
# record sessions that ended without a handoff). Added once; to remove them, delete
# the entries or set PROJECTS_HOOKS=off.
hooks = settings.setdefault("hooks", {})
for event, arg in (("Stop", "stop"), ("SessionEnd", "session-end")):
    command = f"{projects} hook {arg}"
    entries = hooks.setdefault(event, [])
    if any(h.get("command") == command for e in entries for h in e.get("hooks", [])):
        print(f"  Hook already exists: {event}")
    else:
        entries.append({"hooks": [{"type": "command", "command": command}]})
        print(f"  Added hook: {event} -> {command}")

# Write updated settings
with open(settings_file, 'w') as f:
    json.dump(settings, f, indent=2)

print(f"Updated {settings_file}")
PYTHON_SCRIPT

# ---------------------------------------------------------------------------
# 4. Create working directories
# ---------------------------------------------------------------------------
echo "Creating working directories..."
mkdir -p /tmp/bearnotes

echo ""
echo "Installation complete!"
echo ""
echo "Skills installed:"
echo "  - bear-notes:          Read and search Bear notes"
echo "  - clipboard-markdown:  Copy markdown to clipboard as plain text"
echo "  - clipboard-richtext:  Copy markdown to clipboard as rich text"
echo "  - daylog:              Reconstruct a past working day or week"
echo "  - advreview:           Adversarial review by Codex (code changes or a plan)"
echo "  - visualexplain:       Draw a plan, a change or a subsystem as an HTML page"
echo "  - projects:            The project tracker in ~/p/projects (plus two hooks)"
echo ""
echo "Tools:"
echo "  - $SCRIPT_DIR/bear_reader.py"
echo "  - $SCRIPT_DIR/tools/md_to_clipboard.py"
echo "  - $SCRIPT_DIR/tools/md_to_rtf.py"
echo ""
echo "Try: 'Copy this to my clipboard' or 'Put this on clipboard as rich text for Google Docs'"
