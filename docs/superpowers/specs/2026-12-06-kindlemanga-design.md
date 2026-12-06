# kindlemanga: download manga and convert it for e-readers in one command

Status: draft for approval.

## Intent

Danilo downloads manga with his mangal fork and converts it for his Kindle with KCC,
gluing the two together by hand: run `mangal inline` with 0-based chapter indexes, wait,
then point `batch_convert.sh` at the folder. He wants to hand this workflow to a few
friends so they can do the same without assembling the toolchain themselves.

## Users

- A handful of friends, comfortable in a terminal.
- All on macOS or Linux. No Windows.
- E-readers not confirmed; assume Kindle, keep the device configurable.

## Goals

- One command from title + chapter range to e-reader files:
  `kindlemanga get "punpun" 51-147`.
- Real chapter numbers on the command line, not mangal's 0-based list indexes.
- Ranges are processed in order and in batches, so the first chapters are readable
  before the whole range finishes (e.g. 51-60 converted before 61 starts downloading).
- Re-running the same command resumes: chapters already downloaded are not
  re-downloaded, chapters already converted are not re-converted.
- Default output matches what Danilo uses today: Kindle 10th gen (KCC profile `K810`),
  manga right-to-left, MOBI built through kindlegen so Panel View's 4-panel zoom works.
- Install is: have Docker, run one install line, drop kindlegen in a folder (optional).

## Non-goals

- GUI or web UI.
- Windows support.
- Delivering files to the device (USB copy stays manual; Send to Kindle strips Panel View
  and is not a supported path).
- Replacing mangal's TUI or KCC's GUI; those stay available in their own repos.

## Anti-goals

- Shipping kindlegen in the repo or image. It is Amazon's proprietary, discontinued
  binary; users supply their own copy.
- Forking or rewriting mangal's or KCC's logic inside kindlemanga. Fixes go into the forks
  (the mangal fork changes this project needs are listed under "mangal fork changes").
- Silently producing worse output: if the user asked for MOBI and kindlegen is missing,
  say so clearly.

## Constraints

- mangal fork (`github.com/daniloaleixo/mangal`, Go) carries real fixes over upstream:
  declarative TOML sources, Mangadex chapter pagination, `.lua`/`.toml` collision
  handling. Upstream mangal is unmaintained. kindlemanga must use the fork.
- KCC fork (`github.com/daniloaleixo/kcc`, Python) is upstream 11.0.1 + `batch_convert.sh`
  + CLAUDE.md, no converter changes. Use the fork anyway so a future fix is a version
  bump.
- Licenses: mangal MIT, KCC ISC. Combining is fine; keep both notices.
- kindlegen: the Linux build is a 32-bit i386 static binary
  (archive.org `kindlegen_linux_2.6_i386_v2_9.tar.gz`). macOS users can also get one from
  Amazon's Kindle Previewer app, but that is a macOS binary and will not run in a Linux
  container. Running the i386 Linux binary inside Docker on Apple Silicon is unverified
  (see Risks).
- Kindles accept MOBI/AZW3 over USB, not EPUB.
- KCC's `kcc-c2e.py` must run from the KCC repo root (imports `kcc.py`).
- Upstream KCC's Dockerfile already expects kindlegen to be mounted at
  `/opt/kcc/kindlegen/kindlegen` rather than bundled; follow that pattern.

## Approaches considered

**A. Thin orchestrator repo that runs both tools (chosen).** New repo with a small Python
CLI. It calls `mangal inline -j` to resolve the manga and chapter list, maps chapter
numbers to indexes, has mangal download batch by batch, and runs `kcc-c2e` per file.
A Docker image builds mangal and KCC from the forks at pinned commits. Least new code,
fork fixes flow in by bumping a pin, upstream KCC stays easy to merge. Cost: limited to
what mangal's CLI exposes (progress is parsed from text or inferred from files).

**B. Go program importing mangal as a library, calling KCC.** Finer control over download
progress and retries, but mangal relies on global viper config and the `filesystem`
singleton, so the fork would need restructuring first, and KCC still needs Python in the
image. Rejected: much more work for nicer progress output.

**C. Merge into one Python codebase.** Rewrite the downloader in Python. Rejected: loses
mangal's sources and the fork's TOML source support.

Danilo picked A.

## Design

### Repo layout (new repo, e.g. `daniloaleixo/kindlemanga`)

- `kindlemanga/` Python package: the CLI and orchestration.
- `Dockerfile`: multi-stage. Stage 1 builds mangal from the fork at a pinned commit with
  Go. Stage 2 installs KCC from the fork at a pinned commit with its runtime deps
  (PyMuPDF, Pillow, numpy, 7z etc., following KCC's own Dockerfile). Final stage holds
  both plus the kindlemanga package.
- `bin/kindlemanga`: POSIX shell launcher users put on PATH. Runs the image with the
  current directory, the config dir and the kindlegen dir mounted, runs as the host
  user's UID/GID so output files are not root-owned, and forwards arguments.
- `install.sh`: puts the launcher on PATH, creates the config dir, pulls the image.
- README for friends: install, getting kindlegen, first run, copying to Kindle.

### Command

```
kindlemanga get <query> <chapters> [--source Mangapill] [--pick N] [--device K810]
                                [--format MOBI] [--batch 10] [--no-manga]
kindlemanga search <query> [--source ...]      # list matches with their chapter counts
kindlemanga chapters <query> [--pick N]        # list chapter numbers and names
kindlemanga doctor                             # checks image, kindlegen, config
```

- `<chapters>`: `51-147`, `51-`, `12`, `all`, or comma lists (`1,3,5-7`). Numbers are
  matched against the chapter's number as the source names it ("Chapter 51"), not its
  list position. Danilo's case: Mangapill lists Oyasumi Punpun as 147 chapters named
  "Chapter 1".."Chapter 147", so 51-147 maps to indexes 50-146.
- Chapter-number rules (my call, see "Calls made" below). The number comes from the new
  `number` field in mangal's JSON (see "mangal fork changes"):
  - Decimal chapters inside a range are included (`51-60` includes 51.5).
  - Same number listed more than once (Mangadex: one entry per scanlation group): take
    the first one listed, and say so in the output.
  - Chapters with no number (Oneshot, Extra) are only reached by `all`.
  - A requested number the source doesn't have prints a warning; the run continues.
- Multiple search hits: print the list and require `--pick` rather than guessing.
- Output: `./<Manga_Name>/` holds downloaded chapters, `./<Manga_Name>/kindle/` (or
  `/<format>/`) holds converted files, using mangal's existing `[0051]_Chapter_51` naming.

### Pipeline

1. Resolve: `mangal inline -S <source> -q <query> -m <pick> -c all -j` → manga name and
   chapter list with numbers. Build the number → index map. Resolve once per run.
2. Split the requested chapters into batches (default 10).
3. For each batch in order: download with `mangal inline ... -c <index list> -d` using
   the new exact-list selector (mangal already skips existing downloads unless
   `redownload_existing` is set), then
   convert each downloaded file with `kcc-c2e` (skipping ones whose output exists).
   Print one line per chapter as it finishes.
4. A failed chapter (download or convert) is reported and skipped; the run continues
   and exits non-zero with a summary of failures at the end. Download failures come from
   mangal's new per-chapter error lines, not from guessing at missing files.

### mangal fork changes (in scope, done first)

Agreed with Danilo: this project changes `daniloaleixo/mangal`, through normal PRs on the
fork, before kindlemanga's pipeline is built on it.

1. **Chapter number in inline JSON.** Add a `number` field (float, null when the name
   has none) to each chapter in `mangal inline -j` output, parsed from the chapter name in
   Go, so every source is handled in one place. Update `mangal inline schema`.
2. **Exact index-list selector.** `-c` accepts a comma list of indexes and ranges
   (`50,52,60-69`), so one `mangal inline` call downloads any set of chapters. Existing
   selectors keep working.
3. **Per-chapter error output.** When a chapter fails in inline download mode, print a
   machine-readable line (chapter index, name, error) to stderr and continue, without
   needing `downloader.stop_on_error`. Exit code is non-zero if any chapter failed.

Each change gets tests in the fork (GoConvey, per its CLAUDE.md) and a `feat:` commit.
kindlemanga pins the fork commit that contains all three.

### Config

TOML at `~/.config/kindlemanga/config.toml` (mounted into the container), e.g.:

```toml
source = "Mangapill"
device = "K810"     # any KCC profile: K11, KPW5, KO (Kobo), ...
format = "MOBI"     # KCC's own formats: MOBI | EPUB | CBZ | KFX | PDF (no AZW3, see below)
manga = true        # right-to-left
batch = 10
```

Custom mangal sources (`.lua`/`.toml`) live in `~/.config/kindlemanga/sources/` and are
mounted where mangal looks for them.

### kindlegen

- User places the Linux `kindlegen` binary in `~/.config/kindlemanga/kindlegen/`; the
  launcher mounts it to KCC's expected path.
- `format = "MOBI"` and no kindlegen → stop before downloading with a message saying where
  to get it and how to switch format. Do not silently fall back.
- `kindlemanga doctor` reports whether kindlegen runs inside the container.

## Risks to settle early (spike first)

1. **kindlegen on Apple Silicon.** Some friends have M-series Macs. Decision (Danilo):
   one `linux/amd64` image for everyone, run under full emulation (qemu) on M-series
   Macs; slower conversion is accepted. Rosetta cannot run 32-bit code, so the README
   tells M-series users which Docker Desktop setting makes the i386 binary run under
   qemu, and `kindlemanga doctor` checks it. Spike this first: confirm the i386 kindlegen
   runs in the amd64 image on an M-series Mac and measure one chapter's conversion time.
   If it cannot be made to run at all, stop and bring that back to Danilo before going on.
   A native arm64 image is not needed.
2. **mangal download target.** Confirm `mangal inline -d` respects a configured
   downloads path and the format setting (`MANGAL_DOWNLOADER_PATH`,
   `MANGAL_FORMATS_USE`) when run in the container, and that it skips existing files.

## Calls made (not discussed; check these)

- **No AZW3.** KCC can't produce AZW3; `batch_convert.sh` gets it through Calibre, which
  adds hundreds of MB to the image and still loses Panel View. Formats are KCC's own.
- **Chapter-number rules** as listed under Command.

## Left to the builder

- Python CLI framework and packaging details.
- Intermediate download format. Builder's call, with a preference for CBZ over PDF:
  it keeps original images and skips a PDF decode in KCC. Verify KCC output quality is
  unchanged.
- How progress is shown (per-chapter lines are enough).
- Image registry (GHCR is the obvious choice) and CI to build it.
- Tests: unit tests for chapter-range parsing and number→index mapping; an integration
  smoke test against one short chapter.
