# shambu

[![ci](https://github.com/Shavvimal/shambu/actions/workflows/ci.yml/badge.svg)](https://github.com/Shavvimal/shambu/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/release/Shavvimal/shambu?sort=semver)](https://github.com/Shavvimal/shambu/releases)
[![license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![python](https://img.shields.io/badge/python-3.11%2B-blue)

**Why this exists.** Bambu Studio is a one-plate-at-a-time tool: you arrange, pick a profile, slice, read the
estimate, and try again. Every variant costs a human a few minutes, so nobody explores more than a handful. shambu
turns that loop into a command an agent can run many times over, in parallel: the same parts in six orientations,
by object and by layer, with and without a prime tower, on one plate or two, each slice read back as grams and
minutes (`shambu sweep` does exactly this). Because it ships as a Claude Code skill, several agents can prepare
several plates at once, each with its own placement and reach checks, and iterate on the result in a way a person
in the GUI cannot. Studio stays the place where you look at the plate and press Print; the search for the best plate
happens before that, at machine speed, with every rule the slicer enforces checked first.

STLs in, a checked Bambu Studio project out. `shambu` drives Bambu Studio's own command line to turn a short
JSON spec into a `.3mf` project (or a sliced `.gcode.3mf` with time and filament estimates) with the parts placed,
the process settings applied, the right filament on each part and the plate type set. It also inspects and
patches existing projects, and reads a Bambu Lab printer's status over the LAN (read-only). It ships as a CLI and
as a Claude Code plugin, so an agent can prepare plates while you keep the Print button.

Built by reverse engineering Bambu Studio 02.08.02.61: its source at tag `v02.08.02.61`, the shipped macOS binary,
its crash reports and real project files. The findings live in [`skills/shambu/references/`](skills/shambu/references/)
and every rule the code enforces cites one. See [`DISCLAIMER.md`](DISCLAIMER.md).

## How it works

```
spec.json  ->  check  ->  build  ->  patch  ->  verify  ->  report.md (+ project.3mf)
   presets flattened   STLs measured   Studio CLI export   bed/colours/map   re-read + --info
   (inherits+include)  parts packed    (0.3 s, or 1 s      pauses, names     estimates when
                       limits checked   with --slice)                        sliced
```

- **Presets** are resolved from Bambu Studio's own profile files, including the `include` templates the CLI
  itself ignores (otherwise a project gets the generic start G-code instead of the printer's).
- **Placement** is computed, never left to the slicer's arrange: parts are packed on their mesh outlines (never
  rotated) or put at the min corner the spec gives, then checked against the bed, both nozzles' reach and height,
  TPU on the main nozzle, each neighbour's support spread and the prime tower. The slice is the final clash test.
- **Export** runs the Studio binary headless with the flags that are known to work, in a private data and AppKit
  home so it can never hang on a hidden "reopen windows?" alert.
- **Patch** fixes what the CLI leaves wrong in the 3MF (bed type per plate, all filament colours, the nozzle map
  with its extruder variant, object names, pauses and colour changes).
- **Verify** re-reads the file, compares it with the spec, and loads it through Studio's `--info`.
- **Report** is the hand-back: placements with numbers, checks, patches, estimates, the user's next steps.

## Requirements

- macOS with [Bambu Studio](https://bambulab.com/en/download/studio) installed (02.08.x tested; the CLI lives in the app bundle).
  `shambu cad` and `shambu topo` never run Studio.
- [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer (uv fetches one if needed). CI tests 3.11, 3.12 and 3.13.
- The base install needs only `paho-mqtt`. The CAD gates and the topology map need an optional extra (below).
- For the plugin: [Claude Code](https://code.claude.com/), Codex CLI or Antigravity (`agy`). The skills were written
  and tested on real prints in Claude Code. In Codex and Antigravity the install and the skill list are checked
  (Installation says on which versions); a full build has not been run there yet.
- A Bambu Lab printer for the status commands (tested on an X2D, in LAN-only and in cloud mode; the printer must be
  on the same LAN). shambu needs its LAN access code once: `shambu printer login` stores a profile and the code, or
  select the printer once in Bambu Studio's Device tab so Studio stores the code, as before.

## Installation

As a Claude Code plugin:

```
/plugin marketplace add Shavvimal/shambu
/plugin install shambu@shambu
/reload-plugins
/shambu:setup
```

To update later: `/plugin marketplace update shambu` (it updates the installed plugin and reloads when the panel
closes), then `/shambu:setup update`.

`/shambu:setup` installs the CLI (`uv tool install "shambu @ git+https://github.com/Shavvimal/shambu@v0.10.0"`) and runs
`shambu doctor`. From then on, ask Claude to "make a plate from these STLs with PETG functional settings" and the
`/shambu` skill does the rest.

As a Codex plugin (checked on Codex CLI 0.180.0 on 2026-12-30, from a checkout of this repository):

```
codex plugin marketplace add Shavvimal/shambu --ref main
codex plugin add shambu@shambu
```

Restart Codex, pick **shambu:setup** in `/skills` or the `$` picker and run it. Setup is never started by the
model. Three things differ from Claude Code:

- Codex gives the model the name and the path of each skill, not its description. Name the skill in the request
  (`$shambu:shambu make a plate from these STLs`), or add one line for each skill to `AGENTS.md` in the Codex home
  that says when to use it.
- Codex does not read `allowed-tools`. Its sandbox and approval policy decide which command runs without a prompt.
- To update: `codex plugin marketplace upgrade shambu`, then `codex plugin add shambu@shambu`, restart Codex, and
  run the setup skill with `update`.

As an Antigravity plugin (checked on `agy` 1.5.32 on 2026-12-30):

```
agy plugin install https://github.com/Shavvimal/shambu
```

Antigravity lists the skills as `shambu`, `setup` and `designing-for-print`, with no plugin name. Run `setup`
first. To update, run the install line again, then run `setup` with `update`. Not checked: what Antigravity does
when a second plugin also has a skill named `setup`.

In every host, `designing-for-print` also needs the ClassCAD MCP server and its skill connected in that host.

CLI only:

```
uv tool install "shambu @ git+https://github.com/Shavvimal/shambu@v0.10.0"
shambu doctor --expect-version 0.10.0
# or without installing:
uvx --from "git+https://github.com/Shavvimal/shambu@v0.10.0" shambu doctor --expect-version 0.10.0
```

Optional extras. Each is imported only when a command needs it. Without it, that command exits 3 and prints the
install line; the rest of shambu runs as before.

| Extra | Adds | Needed by |
|---|---|---|
| `geom` | numpy, scipy, manifold3d | `shambu cad clearance`, `cad sweep`, `cad diff --surface`, a `cad gate` with a clearance or sweep rule |
| `topo` | numpy, scipy | `shambu topo voxelise`, `solve`, `validate` |
| `topo-trace` | `topo` + shapely | `shambu topo trace` |
| `topo-mesh` | `topo` + scikit-image | `shambu topo solve --mesh smooth` (`--mesh auto` uses it when installed, else cell faces) |

```
uv tool install --force 'shambu[geom] @ git+https://github.com/Shavvimal/shambu@v0.10.0'
uv tool install --force 'shambu[geom,topo-trace,topo-mesh] @ git+https://github.com/Shavvimal/shambu@v0.10.0'   # all of them
```

## Usage

**1. Build a project from STLs.** Write a spec, check it, build it.

```
shambu spec                      # prints the spec shape
shambu recipes                   # named settings bundles: petg-functional, tree-supports, tall-outer-brim, ...
shambu presets list process --printer "Bambu Lab X2D 0.4 nozzle"   # Studio's presets; also resolve, keys
shambu info part.stl             # Studio's --info: bounding box, facet count, manifold (exit 1 if not)
shambu check  plate.json         # resolve presets, measure STLs, place parts, check limits
shambu build  plate.json         # + export with Studio's CLI, patch, verify, write the report
shambu build  plate.json --slice # also slice headless: <name>.gcode.3mf with time and filament estimates
```

A spec names the printer preset, a process preset with recipes and overrides, the filaments (`"loaded"` takes the
spool in that nozzle) and the plates with their parts (a file with filament, count, recipes, settings, height
ranges, and an optional `at`: the min corner of its box on the bed; or several files merged into one object). Each
`check` line names its kind: `FAIL body overlap`, `FAIL margin rule`, `WARN margin rule` (an estimated support
spread: the slice decides), `WARN brim` or `PLACEMENT NOT DONE`. `--probe-supports` measures each supported part's
spread with a cached solo slice. A two-filament plate gets a prime tower that `"wipe_tower": "auto"` sizes and
places. `build --slice` is the final test: Studio's exit -101 names the two objects that clash. `build` writes
`<outdir>/<name>.3mf`, `<name>.report.md`, `<name>.log` and the CLI inputs under `<outdir>/shambu/`.

**2. Find the best orientation and print sequence.** Score orientations without slicing, then let the slicer judge.

```
shambu orient bracket.stl                       # bed contact, support shadow, height per candidate face
shambu printability bracket.stl --lay-on-face=0,0,-1 --printer "Bambu Lab X2D 0.4 nozzle"   # before shambu build
shambu sweep plate.json --orientations bracket --by-object   # slices each variant: time, grams, support, waste, swaps
shambu sweep plate.json --orientations bracket --write-spec plate-best.json   # writes the fastest variant as a spec
shambu rotate part.stl -o out --lay-on-face 0,0,1          # write a turned copy; shambu split a.stl -o out
```

`printability` is a pre-flight on the mesh in that pose, with no slicer: overhang regions with their location,
bridges and their span, sampled wall and slab thickness, tip-over, brim need and bed fit. Each finding has a code, a
severity, its evidence (measured, observed, external or heuristic) and a fix; there is no overall score, and every run
lists what it did not check. `shambu inspect` and `shambu verify` also check a file's integrity (G-code MD5, layer
markers, time prediction, thumbnails, bed id, slice warnings, flush matrix shape) as WARN or INFO lines.

A part takes `"lay_on_face": [nx, ny, nz]` and `"rotate": [x, y, z]`; a plate takes `"print_sequence": "by object"`
(one object after another: on a two-filament plate that drops the prime tower and the per-layer nozzle changes,
40 min instead of 1 h 24 on the measured plate). The sweep writes each variant to `<outdir>/sweep/<name>/`.
`--write-spec OUT.json` writes the fastest variant that passed (or `--pick NAME`) as a full spec with the original
`outdir` and a `_sweep` key that records the variant and its Studio estimate; build that file.

**3. Inspect, patch, edit or re-slice an existing project.**

```
shambu inspect project.3mf                           # process <base> (+N overrides: ...), filaments, objects
shambu verify project.3mf --against plate.json       # a GUI save against its spec: exit 0 no FAIL, 1 any FAIL or a bad spec, 3 the file does not read
shambu patch project.3mf --process-set wall_loops=4 --process-set sparse_infill_density=25%   # process keys, override list kept
shambu patch project.3mf --process-unset wall_loops  # back to the base preset's value
shambu patch project.3mf --bed-type "Textured PEI Plate" --colours "#1A1A1A,#F0F0F0" --map 1,2 \
    --set "carrier_1:enable_support=1" --pause 1:10.2 --rename-plate "1:carrier D.6" --print-sequence "1:by object"
shambu patch project.3mf --replace-mesh housing=housing-v2.stl --dry-run   # swap a mesh, keep name, settings, place
shambu patch project.3mf --add-filament "Bambu PLA Matte @BBL X2D 0.4 nozzle:#FCECD6@2"
shambu patch project.3mf --move housing=40,30        # the object's min corner, plate-local mm
shambu patch project.3mf --tower 172,150@1          # the prime tower's min corner on plate 1
shambu slice project.3mf [--no-check]                                    # headless slice of a saved project
```

`patch` changes the project in place (or to `-o`) and declares every entry it touches. The edit verbs check what
they change: `--replace-mesh` refuses a size change, a shared or painted mesh; `--add-filament` appends a slot and
verifies it with a slice (a preset with no colour takes the next unused default colour, with a warning); `--move`
and `--tower` report the same pair rule as `check`. `shambu slice --no-check` adds an unchecked pass only after a
-101 or a warning -100, as the GUI would, and the report lists what it skipped. `shambu studio -- ARGS` is the
logged last resort for anything else.

**Opening a project in Studio.** `shambu open project.3mf` (or `build --open`) hands the project to the GUI for the
final pass. The process combo shows the base preset, for example `0.20mm Standard @BBL X2D`, with every spec and
recipe value in place. Studio marks it `(modified)` only when an override differs from the base, so check the
values in the process tab, not the suffix: shambu names the base preset in the project and lists the
overrides in `different_settings_to_system`, the list Studio keeps on open. The spec's `process.name` is a label for
the report, not the GUI's preset name. The plate opens unsliced: Studio never loads the embedded G-code of a project
with objects. Press Slice plate. The GUI estimate must match the report within a minute and a gram. If it does not,
save the project in Studio under a new name (File > Save project as), run `shambu verify <saved>.3mf --against
plate.json` and read its FAIL lines: the export on disk does not change with what Studio holds in memory. Do not
Print until verify exits 0. If a FAIL is a change you want, put it in the spec and rebuild. Print only when the GUI
estimate matched, or verify on the saved copy exited 0. When Studio is already running, `open` prints "WARN: Bambu
Studio was already running: check that the front window shows <file name>": where the project opens depends on
Studio's `single_instance` setting (`GUI_App.cpp:7711-7722`).

**4. Gate a CAD export before it reaches a plate.** Design in ClassCAD with `/shambu:designing-for-print`, then let
`shambu cad` judge the exported files. It reads files only and never starts or drives a CAD program.

| Verb | What it does |
|---|---|
| `cad stamp PART.stl --part NAME` | Writes the provenance record `PART.cad.json`: hashes of the inputs, the STL and the STEP, and the volume the CAD session reported. The one verb that writes, and never the STL. |
| `cad check PART.stl` | One closed solid, volume and size against the record or `--expect-volume` and `--expect-size`; refuses a stale export. `--promote DEST.stl` copies a pass to a new file. |
| `cad features PART.stl` | The hole and boss inventory read from the mesh: axis, diameter, depth. |
| `cad fit PART.stl` | Gauges holes against a fit: ISO 273 clearance holes M2 to M8, or your own inserts and press fits (`--fits`). |
| `cad clearance --spec cad.json` | Overlap and margin between placed parts, in a pose from the spec (geom extra). |
| `cad sweep --spec cad.json` | Moves a part along its insertion or rotation path and reports the first contact (geom extra). |
| `cad diff OLD NEW` | What changed between two revisions (below). |
| `cad gate cad.json` | Every rule in the spec (`shambu.cad/1`); `--only` and `--skip` pick rules. |

Every result lists its findings by code, severity and evidence, lists what it did not check, and ends with one gate
word: `stale`, `fail`, `incomplete` or `pass`. A pass means no blocking finding in the rules that ran. Exit codes:
0 pass, 1 fail, incomplete or stale (or an invalid spec), 2 usage, 3 environment (a file that does not read, a
record or `--promote` target that cannot be written, the geom extra missing). `--json` prints one
`shambu.cad.result/1` document.

```
shambu cad stamp out/.candidate/bracket.stl --part bracket --rev B --cad-volume 12840
shambu cad check out/.candidate/bracket.stl --promote out/bracket@B.stl
shambu cad gate cad.json
```

Change management between revisions. `shambu cad diff bracket@A.stl bracket@B.stl` compares volume, size, centre of
mass, section areas along each axis and the hole inventory, and names each feature `same`, `resized`, `moved`,
`gone` or `new`. A changed section is reported as a band ("changed between z 18.0 and 24.0"). With
`--plate plate.json` it names the plates that hold the part, which you must reslice, and says whether
`shambu patch --replace-mesh` applies. With `--spec cad.json --part NAME` a changed feature that carries a fit gets
`diff.coupon`: print a coupon of that fit before the part. With `--expect expect.json` a change you did not list is
`diff.unexpected` (FAIL), and a listed change that did not happen is `diff.expected_missing` (FAIL).
`--surface` adds the surface deviation (geom extra).

**5. Map where a part carries load.** `shambu topo` runs a SIMP density optimisation on a voxel grid of the STL,
with supports, passive regions, weighted load cases and self-weight from a spec (`shambu.topo/1`). `check` validates
the spec on the base install, `validate` runs the Michell cantilever, and `trace` turns a map into window polygons
for plate-like walls. It is a map, not a proof: every `solve`, `validate` and `trace` result carries
`topo.map_not_proof` and a not-checked list (no stress, buckling, fatigue or layer strength). A domain over 30000
cells is refused with a memory estimate; `--max-cells` raises the cap. Exit codes: 0 ok (WARN and INFO allowed),
1 a spec error, a FAIL finding or a failed validation, 2 usage, 3 environment (a missing extra, a file that does not
read or write, a singular model). The reference is `skills/designing-for-print/references/topology.md`.

```
shambu topo check topo.json
shambu topo solve topo.json --out topo/bracket@B --volfrac 0.5   # run.json, density_v50.npy, regions.md, iso_v50.stl
shambu topo trace topo/bracket@B/run.json --faces faces.json --rules conservative
```

**6. Read the printer (read-only) and measure prints.**

```
shambu printer login --ip <printer-ip> --serial <serial> --mode lan   # prompts for the LAN access code (not shown)
shambu printer login --printer x2d --ip <new-ip>     # a known profile: a new code or a new address
shambu printer login --from-studio --name x2d        # the serial and the code of Studio's selected printer
shambu printer list                                  # the profiles: name, masked serial, IP, mode, last verified
shambu printer filaments [--printer x2d]             # the spool in each nozzle and slot, with the preset it resolves to
shambu printer status [--ip <printer-ip>]
shambu printer watch --every 300          # until the printer leaves RUNNING/PAUSE
shambu printer watch --wait-for-start --log print.jsonl --gcode3mf plate.gcode.3mf   # log one print
shambu calibrate --log print.jsonl --add  # store it; `calibrate --show` prints the fit per printer and material
```

`login` reads the printer once with the code and stores the profile and the code only when that read succeeds.
`--access-code-stdin` or `--access-code-file FILE` give the code without a prompt; on any other command they give it
for that run only. Profiles live in `printers.json` and codes in `credentials.json` (mode 0600) in shambu's config
dir: `$SHAMBU_CONFIG_DIR`, else `$XDG_CONFIG_HOME/shambu`, else `~/.config/shambu`. A command that reads the printer
takes the code from a one-shot flag, then from the stored code of the profile (`--printer NAME`, else the default
profile), then from Bambu Studio's config. Both printer modes use the same local read; the mode only says where a new
code comes from when the printer refuses the old one (the touchscreen in LAN-only mode, Studio in cloud mode).
`shambu printer forget --printer NAME` removes a profile and its code (`--keep-code` keeps the code); when the
forgotten profile was the default, the first remaining profile becomes the default.

A read through a profile goes to the IP the profile stores and does not search; `login` always stores the IP it read
from. The subnet pass (the default-route /24 after the ARP table) runs in `printer discover` (always), in `login`
when it has no IP (`--from-studio` without `--ip`), and on a profile read only when the profile has no IP. When the
printer's address changes (a new DHCP lease), a profile read fails with `cannot connect ... The profile x2d expected
this address (last login ...); run: shambu printer login --printer x2d --ip <new ip>, or shambu printer discover`.
Run `shambu printer discover`, then `shambu printer login --printer x2d --ip <ip>` to record the new address.

Every time in a report is "Studio estimate", Studio's own prediction. The watch log stamps each poll and never
holds the IP or the serial. A report adds the measured range of stored prints, and a calibrated time only when
three qualifying prints of that printer model and material agree.

`check` and `build` read the same report before resolving a spec: a filament written as `{"preset": "loaded"}` takes
the spool in that nozzle with its colour, and a pinned preset that is not loaded fails the check (exit 1) unless
`--allow-filament-mismatch`. With the printer unreachable the report starts with a WARNING and the GUI's last-used
presets stand in.

Add `--json` to any command for machine-readable output (`printer watch --json` prints one document per poll).
Exit codes: 0 ok, 1 a check or verification failed or a patch was refused, 2 usage, 3 environment (binary, config, printer, a file that cannot be written), 130 interrupted.

## Safety

- The printer code subscribes to the status topic and publishes exactly one `pushall` request. It never starts,
  pauses, stops or changes a print and never uploads a file. Pull requests that add printer control are not merged.
- The LAN access code comes from a one-shot flag, the credentials file (mode 0600) or Bambu Studio's configuration.
  It is never printed, logged or passed on a command line, and it is sent only over TLS verified against Bambu's
  certificate authority (`--insecure` is an explicit opt-out). `login --insecure` stores that choice on the profile,
  and every later read through the profile skips the check; a `login --printer NAME` refresh without `--insecure`
  clears it.
- Projects are handed back for the user to open, check and print. The tool never presses Print.

## Rules the code encodes (so nobody has to remember them)

- The CLI never resolves `inherits` or `include`; a half-resolved machine preset gives a project with a generic
  577-character start G-code. `PresetResolver` merges both (the X2D template is 14848 characters).
- Any action flag makes the run headless; no action opens the GUI. `CliCommand.args()` refuses that.
- Bool flags take no separate value (`--min-save 1` makes `1` an input file). The builder writes `--flag=0|1`.
  `--min-save` strips all meshes; `--orient 1` overwrites object settings; `--pipe` does nothing on macOS.
- `--export-3mf` wants a bare name plus an existing `--outputdir`. The CLI defaults the bed to Cool Plate (which the
  X2D does not support) and writes one colour and one map entry for two filaments. The pipeline patches the 3MF.
- Headless slicing crashes without a colour per filament, without `layer_height` in every height range, and with
  the default prime tower (it sits off the bed). The pipeline sets all three; a plate slices in about one second.
- After any Studio crash, macOS shows a modal alert inside the CLI process that blocks it for ever (the fabled
  "five-minute export"). Every call runs with `CFFIXED_USER_HOME` pointed at a private empty directory.
- Assemble-list `pos_*` are translations added to the STL's own coordinates for the first copy; copies 2..n are
  cloned from the translated first copy, so their `pos` is relative to it. `pos_x`, `pos_y`, `pos_z` must have the
  same length (an indexing bug). A merged part loses its height ranges (use `assembled_params`).
- Extruder 2 (right, Bowden) reaches only x >= 20.5 mm and z <= 256 mm. Anything on filament 2, including a height
  range or a sub-part, must sit inside that. A filament moved to nozzle 2 also needs `filament_extruder_variant`.
- `layer_config_ranges.xml` keys objects by build order, not id. Thumbnails are optional.
- Print by object (Studio `sequential_print_clearance_valid`): objects need a 59.8 mm hull gap on the X2D (3.8 mm
  when all are under 4 mm tall), print in object-list order, and an object over 32.8 mm must not be followed by one
  in its Y band (33 mm); nothing but the last may pass 133 mm. Studio drops the prime tower itself. The layout
  packs in print order with a 60 mm gap and closes the row after a tall object.
- The CLI's `--rotate*` flags turn every object; a per-part orientation is baked into an STL copy instead.
- X2D speed keys are six-slot per-nozzle arrays; no recipe writes a scalar into them.
- `support_filament` 0 ("default") lets Studio print a part's support with whichever filament is loaded. On a
  two-filament plate that put a filament-1 part's support base on the right nozzle at x < 20.5 (exit -102). The
  planner pins `support_filament` and `support_interface_filament` to the part's own filament when they are unset.
- Tree support spreads past a part's box and does not avoid a neighbour: 20.9 mm on one side of a 218 mm housing,
  15.6 mm under a 170 mm bracket. The checker estimates `min(26, max(8, 0.22 x height))` per side (normal support
  5 mm), keeps the larger of two facing spreads plus 1 mm between parts, and leaves the verdict to the slice
  (exit -101); `--probe-supports` measures it.
- An unsliced CLI export writes `extruder_nozzle_stats: []`, and a later CLI slice of it exits -100 "No valid
  nozzle found". Every export gets the repaired key, and verify refuses a file without it.
- A mesh whose whole bbox is under 1 mm is in metres (URDF exports); Studio fails it with -100. `check` refuses it,
  and `shambu rotate --scale 1000` writes a mm copy.
- A printability or integrity finding carries a code, a severity, an evidence level (`measured`, `observed`,
  `external`, `heuristic`) and usually a fix. Only a measured finding can FAIL: the `Finding` constructor refuses
  anything else. Every run lists what it did not check, and there is no overall score.
- File integrity findings (`inspect`, `verify`) are WARN or INFO, never FAIL, and never change the exit code.
- `shambu cad` and `shambu topo` never start a CAD program or talk to a printer. They never change an input file:
  `cad stamp` writes only its record, `cad check --promote` writes only a new file, and `topo solve` writes only
  under `--out`.
- A CAD gate never passes on something it could not measure. A missing mesh, a selector with no match or a volume cap
  on a pair with no volume is `cad.incomplete.*`, so the gate word is `incomplete`, not `pass`. A pass covers only
  the rules that ran, and the text never says "ready" or "OK to print".

## Repository layout

| Path | What |
|---|---|
| `src/shambu/` | The package: `presets` (chain of profile sources, flattening), `studio` (binary adapter, `CliCommand` builder), `assemble` (assemble-list model and validation), `layout` (placer and limit rules), `mesh` (STL read/write, orientation scoring), `threemf` + `patches` (3MF read/patch commands, G-code feature usage), `spec` (typed spec, builder), `recipes`, `build` (template-method pipeline), `sweep` (variant builds and the comparison table), `report`, `printer` (discovery, MQTT reader, decoder), `conf` (Studio's config, the config dir), `profiles` (printer profiles), `vault` (the credentials file), `loaded` (spec filaments against the printer's spools), `probe` (support spread by solo slice), `tower` (prime tower), `edits` + `runs` (mesh, move and filament edits with their Studio runs), `verify` (a GUI save against its spec), `calibrate` (estimates against measured prints), `findings` (the finding model), `printability` + `meshgeom` (mesh pre-flight, pure-Python geometry), `integrity` (file integrity checks), `facade`, `cli` |
| `src/shambu/cad/` | `shambu cad`: provenance records, solid and size checks, features and fits, clearance and sweep verdicts, revision diff, the gate report. Pure Python; Booleans and distances in `cad/geom/` (geom extra) |
| `src/shambu/topo/` | `shambu topo`: spec, voxel grid, finite elements, density optimisation, region report, window tracing. `spec.py` and `result.py` are stdlib; the rest needs the topo extras |
| `tests/` | Offline pytest suite with fakes for the binary, the profile tree and the MQTT transport |
| `skills/shambu/` | The shambu skill and the reverse-engineering references |
| `skills/setup/` | `/shambu:setup`: installs the CLI, runs `shambu doctor` |
| `skills/designing-for-print/` | `/shambu:designing-for-print`: designs parts in ClassCAD and gates each export with `shambu cad`; references for gates, print intent, revisions and topology |
| `docs/` | Specs and post-mortems (`docs/specs/`, `docs/errors/`) |
| `.claude-plugin/` | Claude Code plugin manifest and single-plugin marketplace |
| `plugin.json` | The portable plugin manifest that Codex and Antigravity read. The source for `.codex-plugin/` |
| `.codex-plugin/` | The manifest Codex CLI reads. Generated by `scripts/sync_plugin_manifest.py`, never edited by hand |
| `.agents/plugins/` | The Codex marketplace (this repository lists itself) |
| `skills/*/agents/openai.yaml` | The Codex policy of each skill: only `setup` is explicit-only |
| `scripts/` | `sync_plugin_manifest.py`: writes the Codex manifest, or checks it with `--check` |
| `REVIEW-RUBRIC.md` | The checklist pull requests are reviewed against |
| `DISCLAIMER.md` | Responsible use, reverse engineering, third-party licences |

## Developing

```
make install     # uv sync --group dev
make check       # ruff, mypy, pytest
claude plugin validate --strict .
python3 scripts/sync_plugin_manifest.py   # after a change to plugin.json: writes .codex-plugin/plugin.json
agy plugin validate .            # optional: how Antigravity reads the plugin (needs agy)
claude --plugin-dir .            # try the skills from this checkout
uv tool install --reinstall .    # development only: a snapshot that does not follow the plugin; users install the tag (/shambu:setup)
```

Before a release, run the real-CAD loop in `data/README.md` (the folder is gitignored; copy your own STLs in).
Bump `__version__` in `src/shambu/__init__.py` and `version` in `.claude-plugin/plugin.json` and `plugin.json`
together, then run `python3 scripts/sync_plugin_manifest.py`, whenever anything under `src/`, `skills/`,
`.claude-plugin/`, `.codex-plugin/`, `.agents/plugins/` or `plugin.json` changes; CI enforces the bump, a test
enforces that the four versions match, and the release workflow tags `v<version>` on `main`.

## Licence

MIT. shambu contains no Bambu Studio code; it drives a locally installed copy under Bambu Lab's own terms and is not
affiliated with Bambu Lab. See `DISCLAIMER.md`.
