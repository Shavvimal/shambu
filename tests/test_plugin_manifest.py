"""The plugin manifests and the package must agree on the version; the marketplace entries carry none. The same
skills load in Claude Code, Codex and Antigravity, so the skill text holds no syntax that only one host expands."""

import importlib.util
import json
import re
from pathlib import Path

import shambu

ROOT = Path(__file__).resolve().parents[1]


def test_plugin_version_matches_package():
    manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    assert manifest["name"] == "shambu"
    assert manifest["version"] == shambu.__version__


def test_marketplace_entries_have_no_version():
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    assert market["name"] == "shambu"
    for entry in market["plugins"]:
        assert "version" not in entry
        assert entry["source"] == "./"


def test_skills_exist():
    for name in ("shambu", "setup", "designing-for-print"):
        assert (ROOT / "skills" / name / "SKILL.md").is_file()


PORTABLE_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"


def _json(*parts: str) -> dict:
    return json.loads(ROOT.joinpath(*parts).read_text(encoding="utf-8"))


def test_portable_manifest_matches_package():
    """`plugin.json` at the root is what Codex and Antigravity read. It carries the same version and the same
    description as the Claude Code manifest."""
    root = _json("plugin.json")
    assert root["name"] == "shambu"
    assert root["version"] == shambu.__version__
    assert root["$schema"] == PORTABLE_SCHEMA
    assert root["description"] == _json(".claude-plugin", "plugin.json")["description"]


def _sync_script():
    spec = importlib.util.spec_from_file_location("sync_plugin_manifest", ROOT / "scripts" / "sync_plugin_manifest.py")
    assert spec is not None and spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    return script


def test_codex_manifest_is_the_projection_of_the_portable_one():
    """`.codex-plugin/plugin.json` is written by `scripts/sync_plugin_manifest.py` and never by hand: an edit to
    the root manifest without a run of the script fails here. The file is compared as text, as `--check` does."""
    root = _json("plugin.json")
    expected = {key: root[key] for key in ("name", "version", "description")}
    expected.update(skills="./skills/", **root["extensions"]["com.openai"])
    script = _sync_script()
    assert script.projection(root) == expected
    assert (ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8") == json.dumps(expected, indent=2) + "\n"
    assert script.main(["--check"]) == 0


def test_sync_check_fails_on_a_missing_or_stale_codex_manifest(tmp_path, monkeypatch):
    script = _sync_script()
    target = tmp_path / ".codex-plugin" / "plugin.json"
    monkeypatch.setattr(script, "PROJECTION", target)
    assert script.main(["--check"]) == 1
    assert not target.exists(), "--check writes nothing"
    assert script.main([]) == 0
    assert json.loads(target.read_text(encoding="utf-8"))["version"] == shambu.__version__
    assert script.main(["--check"]) == 0
    target.write_text(target.read_text(encoding="utf-8").replace(shambu.__version__, "0.0.0"), encoding="utf-8")
    assert script.main(["--check"]) == 1


def test_codex_marketplace_lists_this_repository():
    market = _json(".agents", "plugins", "marketplace.json")
    assert market["name"] == "shambu"
    [entry] = market["plugins"]
    assert entry["name"] == "shambu"
    assert entry["source"] == {"source": "local", "path": "./"}
    assert entry["policy"] == {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}
    assert "version" not in entry


def test_onboarding_skill_resolves_inside_the_package():
    value = _json("plugin.json")["extensions"]["com.openai"]["onboardingSkill"]
    assert value == "./skills/setup/SKILL.md"
    assert (ROOT / value).is_file()


def test_only_the_user_starts_setup_in_claude_code_and_codex():
    """setup installs software. Claude Code reads `disable-model-invocation` from the frontmatter; Codex reads
    `allow_implicit_invocation` from `agents/openai.yaml`. Every other skill states its Codex policy too. Nothing
    here covers Antigravity: there the guard is the sentence in the setup skill and its description."""
    skills = ROOT / "skills"
    assert "\ndisable-model-invocation: true\n" in (skills / "setup" / "SKILL.md").read_text()
    assert (skills / "setup" / "agents" / "openai.yaml").read_text() == "policy:\n  allow_implicit_invocation: false\n"
    others = sorted(p.parent.name for p in skills.glob("*/SKILL.md") if p.parent.name != "setup")
    assert others == ["designing-for-print", "shambu"]
    for name in others:
        assert (skills / name / "agents" / "openai.yaml").read_text() == "policy:\n  allow_implicit_invocation: true\n"
        assert "disable-model-invocation" not in (skills / name / "SKILL.md").read_text()


# Text that Claude Code replaces before the model reads a skill. Codex and Antigravity give the model the text as
# written, so a skill that relies on one of these reads as a broken sentence or a path that does not exist there.
HOST_ONLY_SYNTAX = {
    "$ARGUMENTS": re.compile(r"\$ARGUMENTS"),
    "a positional argument ($0, $1)": re.compile(r"\$\d\b"),
    "a path variable of Claude Code": re.compile(r"CLAUDE_(?:SKILL_DIR|PLUGIN_ROOT)"),
    "a ! command fence": re.compile(r"^```!", re.M),
    "an inline ! command": re.compile(r"!`"),
    "when_to_use": re.compile(r"^when_to_use:", re.M),
}


def test_skill_text_holds_no_syntax_that_one_host_expands():
    """Every Markdown file below `skills/`: the references are read by the same three hosts."""
    files = sorted((ROOT / "skills").rglob("*.md"))
    assert len(files) > len(list((ROOT / "skills").glob("*/SKILL.md")))
    found = {str(path.relative_to(ROOT)): [name for name, rx in HOST_ONLY_SYNTAX.items() if rx.search(path.read_text())] for path in files}
    assert {path: names for path, names in found.items() if names} == {}


def test_no_second_skill_file_below_a_skill():
    """Codex CLI 0.180.0 reads every SKILL.md below `skills/`, six folders deep, as a skill of its own, and skips only
    a folder whose name starts with a dot. A stored copy of another skill (an upstream source, an eval fixture) below
    `skills/<name>/` would load as a live skill there, so it must sit below a dot-folder or outside `skills/`."""
    skills = ROOT / "skills"
    extra = []
    for path in skills.rglob("SKILL.md"):
        folders = path.relative_to(skills).parts[:-1]
        if len(folders) != 1 and not any(part.startswith(".") for part in folders):
            extra.append(str(path.relative_to(ROOT)))
    assert extra == []


# `agy plugin validate` (agy 1.5.32) reports "the body is N bytes; only the first 24000 are loaded" for a longer
# skill, so Antigravity would drop the end of the text, where the reference table is. The body is the text after the
# frontmatter.
ANTIGRAVITY_BODY_LIMIT = 24_000


def test_each_skill_body_fits_what_antigravity_loads():
    for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
        raw = skill.read_bytes()
        body = raw[raw.index(b"\n---\n", 4) + 5 :].lstrip(b"\n")
        where = skill.relative_to(ROOT)
        assert len(body) <= ANTIGRAVITY_BODY_LIMIT, f"{where}: the body is {len(body)} bytes; move detail to a reference"


VERSION_LITERALS = (
    re.compile(r"--expect-version (\d+\.\d+\.\d+)"),  # the shambu skill's doctor line, the setup skill's checks
    re.compile(r"shambu@v(\d+\.\d+\.\d+)"),  # the setup skill's install tag
    re.compile(r"must print:\s+shambu (\d+\.\d+\.\d+)"),  # the line can wrap after the colon
    re.compile(r"skill expects (\d+\.\d+\.\d+)"),  # the doctor MISMATCH line the setup skill quotes
)


def test_skill_version_literals_match_package():
    """Each skill text names the CLI version it was written for; the release bump must move every literal with
    `__version__` (a 0.2.0 skill once drove a 0.2.1 CLI and a 0.3.0 checkout in one session)."""
    skill = (ROOT / "skills" / "shambu" / "SKILL.md").read_text()
    setup = (ROOT / "skills" / "setup" / "SKILL.md").read_text()
    readme = (ROOT / "README.md").read_text()
    cad = (ROOT / "skills" / "designing-for-print" / "SKILL.md").read_text()
    topology = (ROOT / "skills" / "designing-for-print" / "references" / "topology.md").read_text()
    assert VERSION_LITERALS[1].findall(topology), "the topology reference must install a tagged version"
    assert VERSION_LITERALS[2].findall(cad), "the designing-for-print skill must name the CLI version"
    assert VERSION_LITERALS[0].findall(skill), "the shambu skill must run doctor with --expect-version"
    assert VERSION_LITERALS[1].findall(setup), "the setup skill must install a tagged version"
    assert VERSION_LITERALS[1].findall(readme), "the README must install a tagged version"
    assert 'shambu"' not in readme and 'shambu" shambu' not in readme, "an untagged git install line in the README"
    found = {v for text in (skill, setup, readme, cad, topology) for rx in VERSION_LITERALS for v in rx.findall(text)}
    assert found == {shambu.__version__}


def test_the_cad_skill_names_every_incomplete_code():
    """The skill once said `cad.incomplete.*` means a missing input, so an agent re-exported in a loop on
    `no_volume` and `wall_unmeasured`, which a model fix clears. Every code the gate emits is named in SKILL.md
    and in the gates reference."""
    src = "\n".join(p.read_text() for p in (ROOT / "src" / "shambu" / "cad").rglob("*.py"))
    emitted = set(re.findall(r"cad\.incomplete\.([a-z_]+)", src)) | set(re.findall(r'_incomplete\(\s*"([a-z_]+)"', src))
    skill_dir = ROOT / "skills" / "designing-for-print"
    skill = (skill_dir / "SKILL.md").read_text()
    gates = (skill_dir / "references" / "gates.md").read_text()
    assert emitted and {c for c in emitted if f"cad.incomplete.{c}" not in gates} == set()
    assert {c for c in emitted if c not in skill} == set()
