---
name: spec
description: Spec-driven development wizard. Creates or updates a spec for the current feature before implementation. Surfaces spec/code drift. Triggers before any implementation work.
user-invocable: true
allowed-tools: Read, Write, Edit, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:spec

The Lord never codes without a spec. Specs describe behaviour, not implementation. Run this before writing a single line of code for a new feature.

## EXECUTE NOW

Run this immediately on invocation.

---

## Step 1: Find Spec Directory

```bash
# Determine which spec dir to use
if [ -d "decrees" ]; then
  SPEC_DIR="decrees"
elif [ -d "specs" ]; then
  SPEC_DIR="specs"
else
  SPEC_DIR="specs"
  mkdir -p specs
  echo "Created specs/ directory"
fi
echo "SPEC_DIR=$SPEC_DIR"
ls "$SPEC_DIR"/*.md 2>/dev/null || echo "No specs yet"
```

---

## Step 2: Determine Mode

Ask the user (or infer from context):

> What are you working on?

Based on the answer, determine mode:

| Situation | Mode |
|-----------|------|
| Feature or task with no existing spec | **Create** — write a new spec |
| Feature with an existing spec | **Review** — read and surface any drift |
| Spec exists but implementation may have drifted | **Drift check** — compare spec claims to code |

---

## Step 3a: Create Mode — Write Spec

Ask these questions to build the spec:

1. **What is this feature called?** (used as filename and title)
2. **What problem does it solve?** (Purpose section)
3. **What should it do?** (Behaviour section — ask for 2-5 concrete claims)
4. **What files will implement this?** (Mapping section — can be filled in later)

Write the spec to `$SPEC_DIR/<feature-name>.md`:

```markdown
---
description: <one-line description of what this spec defines>
created: YYYY-MM-DD
status: active
---

# spec: <feature name>

## Purpose

<What problem this solves and why it's being built>

## Behaviour

- <claim 1: what the system should do>
- <claim 2: what the system should do>
- <claim 3: what the system should do>

## Mapping

(Populated as implementation proceeds)

- `<file>` — implements <behaviour>
```

Output:
```
--=={ codelord:spec }==--

  Spec created: SPEC_DIR/<feature-name>.md
  Claims: N behaviours defined

  Now implement against the spec.
  If implementation diverges from a claim, update the spec first.
```

---

## Step 3b: Review Mode — Read Spec

Read the relevant spec file. Summarize:
- What the spec claims
- What has been implemented so far (check Mapping section)
- Whether any claims appear unimplemented

Output:
```
--=={ codelord:spec — review }==--

  Spec: SPEC_DIR/<feature-name>.md
  Claims: N
  Mapped: M files in Mapping section

  [If drift detected:]
  Potential drift:
    - Claim "X" has no mapping entry
    - Claim "Y" mapping points to file that doesn't exist
```

---

## Step 3c: Drift Check Mode

Compare spec claims against current code:

1. Read the spec's Behaviour section — extract each claim
2. Read the spec's Mapping section — note which files implement which claims
3. For each mapped file: check it exists and contains the relevant implementation
4. Flag any claims with no mapping, or mappings to non-existent files

Output:
```
--=={ codelord:spec — drift }==--

  Spec: SPEC_DIR/<feature-name>.md
  Claims checked: N

  Clean: M claims fully mapped
  Drift detected: K claims

    Claim: "<claim text>"
    Status: no mapping | mapped file missing | implementation unclear
    Action: update Mapping section | implement claim | clarify with user
```

If no drift:
```
  No drift detected. Spec and implementation are aligned.
```

---

## Spec Rules (enforced always)

- Specs describe behaviour, not implementation — "the system does X" not "function Y calls Z"
- If a spec claim and implementation disagree, surface it — never silently drift
- Update the spec BEFORE updating code when the design changes
- Mapping section is the live record of what implements what — keep it current

---

## Spec Lifecycle

```
/codelord:spec            → create spec
implement against spec    → fill in Mapping as you go
/codelord:spec (drift)    → check alignment
spec needs update         → update spec first, then code
feature complete          → archive spec or mark status: done
```
