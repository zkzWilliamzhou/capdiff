---
name: agent-skills-format
description: Validate or create Agent Skills folders. A skill is a self-contained folder containing SKILL.md with YAML frontmatter requiring exactly two fields, name (lowercase, hyphenated) and description (what it does and when to use it). Use when writing or reviewing a SKILL.md file.
---

# Agent Skills format

Local reconstruction of the format documented by `anthropics/skills`. Not a
verbatim copy. Upstream: https://github.com/anthropics/skills (Apache-2.0).

## Format

A skill is a folder. It contains `SKILL.md`, optionally scripts and resources.
The frontmatter requires two fields:

```yaml
---
name: my-skill-name
description: A clear description of what this skill does and when to use it
---
```

- `name`: unique identifier, lowercase, hyphens for spaces.
- `description`: complete enough that an agent can decide whether to load the
  skill without reading the body.

## Rules

1. Skills load dynamically when the task matches the description.
2. The body is instructions, not documentation for humans. Write imperatives.
3. Keep scripts and reference files in the same folder; paths are relative to
   the skill directory.
4. Prefer one responsibility per skill. Compose skills rather than growing one.
5. Do not put executable side effects in frontmatter.

## Checklist

- [ ] Frontmatter parses as YAML and has exactly `name` and `description`.
- [ ] `name` matches the folder name convention.
- [ ] `description` says both what and when.
- [ ] Body is actionable and bounded.
- [ ] Relative paths are resolved against the skill directory.
