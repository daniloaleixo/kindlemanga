# kindlemanga Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One command, `kindlemanga get "punpun" 51-147`, that downloads manga chapters with the mangal fork and converts them for e-readers with the KCC fork, shipped as a Docker image for friends on macOS and Linux.

**Architecture:** Three small mangal-fork changes (chapter `number` in inline JSON, an exact index-list chapter selector, per-chapter error lines) land first. Then a new repo, `daniloaleixo/kindlemanga`, holds a Python CLI that drives `mangal inline` and `kcc-c2e.py` as subprocesses, a `linux/amd64` Docker image building both forks at pinned commits, and a shell launcher that runs the image.

**Tech Stack:** Go 1.18 (mangal fork, GoConvey tests). Python ≥3.11 standard library only for kindlemanga (`argparse`, `tomllib`, `subprocess`, `json`, `pathlib`), pytest for tests. Docker multi-stage build. POSIX sh launcher.

**Spec:** `docs/superpowers/specs/2026-12-06-kindlemanga-design.md` (in the mangal fork until the kindlemanga repo exists; Task 5 moves spec and plan there).

## Global Constraints

- mangal fork: must build and test on Go 1.18 with `GOFLAGS=-mod=readonly` (no new Go dependencies); `go test -race ./...` passes; Conventional Commits (`feat:` for the three changes).
- mangal fork work happens on a branch, not `main`, and merges via PR to `daniloaleixo/mangal`.
- kindlemanga uses the forks `github.com/daniloaleixo/mangal` and `github.com/daniloaleixo/kcc`, each pinned to a commit SHA in the Dockerfile.
- kindlegen is never committed to the repo or baked into the image. The user supplies it in `~/.config/kindlemanga/kindlegen/kindlegen`; it is mounted at `/opt/kcc/kindlegen/kindlegen`.
- Image platform: `linux/amd64` only (M-series Macs run it under qemu emulation; decided).
- Defaults, verbatim from spec: `source = "Mangapill"`, `device = "K810"`, `format = "MOBI"`, `manga = true`, `batch = 10`.
- Allowed formats: `MOBI`, `EPUB`, `CBZ`, `KFX`, `PDF`. No AZW3, no Calibre in the image.
- `format = "MOBI"` with no working kindlegen: stop before downloading anything, with a message saying where to get kindlegen and how to switch format. Never silently fall back.
- Output layout: downloads in `./<Manga_Name>/`, converted files in `./<Manga_Name>/kindle/` for MOBI/KFX, otherwise `./<Manga_Name>/<format lowercased>/`.
- Config dir: `~/.config/kindlemanga/` (`config.toml`, `sources/`, `kindlegen/`).
- Chapter-number rules: ranges include decimal chapters; a duplicate number takes the first listed and says so; unnumbered chapters only via `all`; a requested number the source lacks prints a warning and the run continues.
- Licenses: keep mangal's MIT and KCC's ISC notices in the kindlemanga repo (`THIRD_PARTY_LICENSES`).

## Review Focus

1. **Search finds nothing**: `kindlemanga get "zzzz" 1` must print "No manga found for "zzzz" on Mangapill" and exit 1, not crash on an empty JSON result. Test in Task 7.
2. **Range runs past the end**: `140-200` on a 147-chapter manga downloads 140–147 and prints one warning summarising the missing numbers (`148–200 not found`), not 53 separate lines. Test in Task 5.
3. **Interrupted conversion leaves a half-written ebook**: a re-run must not skip a truncated `.mobi`. KCC writes to a temp dir and the file is moved into place only after KCC exits 0. Test in Task 6.
4. **Query with spaces or quotes through the launcher**: `kindlemanga get "oyasumi punpun" 1` must reach the container as one argument. Test in Task 8.
5. **Linux host gets root-owned files, or mangal can't write its config**: the container runs as the host UID/GID with `HOME=/tmp/kindlemanga-home` so mangal's `where.*()` directory creation succeeds. Verified in Task 8.

---

### Task 1: Spike: kindlegen inside the amd64 image (throwaway)

Settles the spec's first risk before anything is built on it. Lives in `spike/` of a scratch dir, not committed.

**Files:**
- Create: `<scratch>/spike/Dockerfile` (`FROM --platform=linux/amd64 python:3.13-slim-bullseye`, nothing else)

- [ ] **Step 1: Linux check.** On Danilo's Linux machine: `docker run --rm --platform linux/amd64 -v ~/.local/bin/kindlegen:/kg:ro <spike image> /kg` → expected: kindlegen's banner `Amazon kindlegen(Linux) V2.9`.
- [ ] **Step 2: Real conversion timing on Linux.** Copy `Oyasumi_Punpun/[0046]_Chapter_46.pdf` (smallest) into the container with KCC installed per KCC's own Dockerfile; run `kcc-c2e.py -p K810 -m -q -f MOBI`; record wall time and confirm a `.mobi` is produced.
- [ ] **Step 3: M-series Mac check (needs a friend).** Same as Step 1 on Docker Desktop for Apple Silicon. If it fails with `exec format error`, retry after Docker Desktop → Settings → General → turn **off** "Use Rosetta for x86_64/amd64 emulation" (forces qemu, which runs i386). Record which setting works and the Step 2 timing.
- [ ] **Step 4: Gate.** If kindlegen runs on the Mac under some setting: write the setting and timing into the spec's Risks section and continue. If it runs under none: stop and bring it back to Danilo before Task 8.

Tasks 2–7 do not depend on Step 3 and may proceed while waiting for a friend.

---

### Task 2: mangal: `number` field on chapters in inline JSON

Repo: mangal fork, branch `feat/inline-for-kindlemanga`.

**Files:**
- Create: `source/chapter_number.go`
- Create: `source/chapter_number_test.go`
- Modify: `source/chapter.go` (the `Chapter` struct)
- Modify: `inline/json.go` (`prepareManga`)

**Interfaces:**
- Produces: `func ParseChapterNumber(name string) *float64` in package `source`; field `Chapter.Number *float64` with tag `json:"number" jsonschema:"description=Chapter number parsed from its name, null when it has none"`. Every chapter in `mangal inline -j` output carries `number`.

- [ ] **Step 1: Write the failing test** `TestParseChapterNumber` (GoConvey, table-driven):

```go
cases := map[string]*float64{
    "Chapter 51":              ptr(51),
    "Chapter 51 - The Sea":    ptr(51),
    "Chapter 51.5":            ptr(51.5),
    "Vol.3 Ch.12":             ptr(12),
    "Vol. 3 Chapter 12: Rain": ptr(12),
    "Episode 7":               ptr(7),
    "147":                     ptr(147),
    "Oneshot":                 nil,
    "Extra":                   nil,
    "Vol.3":                   nil,
}
```

- [ ] **Step 2: Run** `go test ./source -run TestParseChapterNumber -v` → FAIL, `undefined: ParseChapterNumber`.
- [ ] **Step 3: Implement.** First match of `(?i)\b(?:chapter|ch\.?|episode|ep\.?)\s*(\d+(?:\.\d+)?)`; if none, the whole trimmed name matching `^\d+(?:\.\d+)?$`; otherwise `nil`. A volume number alone never counts.
- [ ] **Step 4: Run** the test → PASS.
- [ ] **Step 5: Populate in inline.** In `prepareManga`, after `manga.Chapters = chapters`, set `c.Number = source.ParseChapterNumber(c.Name)` for each chapter. Add `TestPrepareMangaSetsNumber` in `inline/json_test.go` using a stub `source.Source` whose `ChaptersOf` returns `Chapter 1`, `Oneshot`; assert the marshalled JSON contains `"number":1` and `"number":null`.
- [ ] **Step 6: Run** `go test -race ./...` → PASS; `go run . inline schema` output includes `number`.
- [ ] **Step 7: Commit** `feat(inline): add parsed chapter number to json output`.

---

### Task 3: mangal: exact index-list chapter selector

**Files:**
- Modify: `inline/options.go` (`ParseChaptersFilter`)
- Create: `inline/options_test.go`
- Modify: `cmd/inline.go:62-68` (help text)

**Interfaces:**
- Produces: `-c` accepts `50,52,60-69`: comma-separated 0-based list positions and inclusive ranges. Returns chapters in ascending position order, duplicates removed. A position ≥ `len(chapters)` returns error `chapter index 200 out of range (0-146)`. Existing selectors (`first`, `last`, `all`, `N`, `N-M`, `@sub@`) behave exactly as before.

- [ ] **Step 1: Write failing tests** `TestParseChaptersFilterList` over 10 chapters named `c0`..`c9`:
  - `"1,3,5-7"` → names `c1 c3 c5 c6 c7`
  - `"7,1,1-2"` → `c1 c2 c7`
  - `"2,12"` → error containing `out of range (0-9)`
  - `"1,"` and `",1"` and `"1,a"` → parse error from `ParseChaptersFilter`
  - regression: `"2-4"` → `c2 c3 c4`; `"all"` → 10 chapters; `"@c9@"` → `c9`
- [ ] **Step 2: Run** `go test ./inline -run TestParseChaptersFilterList -v` → FAIL.
- [ ] **Step 3: Implement.** Extend the regex with a list alternative `\d+(-\d+)?(,\d+(-\d+)?)+`; when the description contains `,`, take a separate code path that parses each part, validates bounds, collects into a set, and returns sorted. Leave the existing branches untouched.
- [ ] **Step 4: Run** → PASS; `go test -race ./...` → PASS.
- [ ] **Step 5: Update help** in `cmd/inline.go`: `  [a],[b]-[c],... - select chapters by a list of indexes and ranges`.
- [ ] **Step 6: Commit** `feat(inline): accept a list of chapter indexes and ranges`.

---

### Task 4: mangal: per-chapter error lines in inline download

**Files:**
- Modify: `inline/options.go` (`Options`), `inline/inline.go` (download loop)
- Create: `inline/inline_test.go`

**Interfaces:**
- Produces: `Options.Err io.Writer` (defaults to `os.Stderr`). On each failed chapter download, one line on `Err`:
  `{"event":"chapter_error","position":50,"name":"Chapter 51","error":"..."}` (JSON, newline-terminated), where `position` is the chapter's 0-based position in the unfiltered chapter list. The loop continues (unless `downloader.stop_on_error` is set, which keeps returning immediately). After the loop, `Run` returns `fmt.Errorf("%d of %d chapters failed", failed, total)` if any failed; `cmd/inline.go`'s `handleErr` then exits 1. Successful chapters still print their path on `Out` as today (existing files included).

- [ ] **Step 1: Write failing test** `TestRunReportsChapterErrors`: in-memory FS (`filesystem.SetMemMapFs()`), stub source with 3 chapters whose `PagesOf` fails for position 1. Run with `Download: true`, `ChaptersFilter` = `all`. Assert: `Out` has 2 lines; `Err` has exactly one line that unmarshals to `{event: "chapter_error", position: 1, name: <name>}`; returned error message is `1 of 3 chapters failed`.
- [ ] **Step 2: Run** `go test ./inline -run TestRunReportsChapterErrors -v` → FAIL.
- [ ] **Step 3: Implement.** Record each chapter's position before applying `ChaptersFilter` (map from `*source.Chapter` to int), then use it in the error line.
- [ ] **Step 4: Run** → PASS; `go test -race ./...` → PASS.
- [ ] **Step 5: Manual check** on a real source: `go run . inline -S Mangapill -q punpun -m first -c 0,1 -d` downloads 2 chapters into a temp `MANGAL_DOWNLOADER_PATH`; re-running prints the same 2 paths without re-downloading.
- [ ] **Step 6: Commit** `feat(inline): report failed chapters and exit non-zero`; push the branch and open a PR to `daniloaleixo/mangal`. Note the merge commit SHA once merged; Task 8 pins it.

---

### Task 5: kindlemanga repo, config, and chapter selection

New repo `daniloaleixo/kindlemanga` at `~/Documents/danilo/kindlemanga`.

**Files:**
- Create: `pyproject.toml` (package `kindlemanga`, `requires-python = ">=3.11"`, console script `kindlemanga = "kindlemanga.cli:main"`, pytest as dev dep), `.gitignore`, `LICENSE` (MIT), `THIRD_PARTY_LICENSES` (mangal MIT + KCC ISC text)
- Create: `kindlemanga/__init__.py`, `kindlemanga/config.py`, `kindlemanga/chapters.py`
- Create: `tests/test_config.py`, `tests/test_chapters.py`
- Move: spec and this plan from the mangal fork into `docs/superpowers/specs/` and `docs/superpowers/plans/` (delete them from the mangal fork in a `docs:` commit there).

**Interfaces:**
- Produces, in `kindlemanga/config.py`:
  `@dataclass(frozen=True) class Config: source: str = "Mangapill"; device: str = "K810"; format: str = "MOBI"; manga: bool = True; batch: int = 10`
  `def load_config(path: Path) -> Config` (missing file → defaults; unknown key or bad format → `ConfigError` naming the key)
  `FORMATS = ("MOBI", "EPUB", "CBZ", "KFX", "PDF")`
- Produces, in `kindlemanga/chapters.py`:
  `@dataclass(frozen=True) class ChapterInfo: position: int; name: str; number: float | None`
  `@dataclass(frozen=True) class Selection: chapters: list[ChapterInfo]; warnings: list[str]`
  `def parse_spec(spec: str) -> list[tuple[float, float]] | Literal["all"]` (raises `SpecError`)
  `def select(chapters: list[ChapterInfo], spec: str) -> Selection`

- [ ] **Step 1: Failing tests** in `tests/test_config.py`: no file → `Config()`; `format = "azw3"` → `ConfigError` mentioning `MOBI, EPUB, CBZ, KFX, PDF`; `format = "mobi"` accepted and normalised to `"MOBI"`; `colour = 1` → `ConfigError` mentioning `colour`.
- [ ] **Step 2: Failing tests** in `tests/test_chapters.py`, over a list built from names `Chapter 1`…`Chapter 147`, plus `Chapter 51.5` after 51, a second `Chapter 60` after the first, and `Oneshot` at the end:
  - `parse_spec` accepts `51-147`, `51-`, `12`, `all`, `1,3,5-7`; rejects `""`, `5-3`, `a`, `1,,2` with `SpecError`
  - `select(…, "51-60")` → positions of 51, 51.5, 52…60 (first `Chapter 60` only), warning contains `Chapter 60 is listed twice; using the first`
  - `select(…, "140-200")` → 140…147, exactly one warning `Chapters 148–200 not found`
  - `select(…, "all")` → every chapter including `Oneshot`
  - `select(…, "51-")` → 51 through 147, `Oneshot` excluded
  - `select(…, "999")` → empty chapters, warning `Chapter 999 not found`
- [ ] **Step 3: Run** `pytest -q` → FAIL.
- [ ] **Step 4: Implement** `config.py` and `chapters.py`. Missing-number warnings: for each requested range, the integer numbers in it that no chapter has, collapsed into runs (`148–200`). `51-` means `[51, inf)` and produces no missing-number warnings above the last chapter.
- [ ] **Step 5: Run** `pytest -q` → PASS.
- [ ] **Step 6: Commit** `feat: config loading and chapter-number selection`; push to new GitHub repo `daniloaleixo/kindlemanga` (confirm with Danilo before creating it).

---

### Task 6: kindlemanga: mangal and KCC wrappers

**Files:**
- Create: `kindlemanga/mangal.py`, `kindlemanga/kcc.py`
- Create: `tests/fakes/mangal` (executable Python script that replays fixture JSON and writes fake `.cbz` files), `tests/fakes/kcc-c2e.py`, `tests/fixtures/punpun.json` (trimmed real `mangal inline -j` output with `number` fields, 12 chapters)
- Create: `tests/test_mangal.py`, `tests/test_kcc.py`

**Interfaces:**
- Consumes: `ChapterInfo`, `Config` from Task 5.
- Produces, in `kindlemanga/mangal.py` (binary from env `KINDLEMANGA_MANGAL`, default `mangal`):
  `@dataclass class MangaHit: pick: int; name: str; source: str`
  `@dataclass class Manga: name: str; chapters: list[ChapterInfo]`
  `@dataclass class DownloadResult: paths: list[Path]; failed: list[tuple[int, str, str]]` (position, name, error)
  `def search(query: str, source: str) -> list[MangaHit]` → `mangal inline -S <source> -q <query> -j`
  `def resolve(query: str, source: str, pick: int) -> Manga` → `… -m <pick> -c all -j`
  `def download(query: str, source: str, pick: int, positions: list[int], dest: Path) -> DownloadResult` → `… -m <pick> -c <comma list> -d`, with env `MANGAL_DOWNLOADER_PATH=<dest>`, `MANGAL_FORMATS_USE=cbz`, `MANGAL_DOWNLOADER_CREATE_MANGA_DIR=true`; parses stdout paths and stderr `chapter_error` lines; a non-zero exit with at least one `chapter_error` line is partial success, not an exception, and other stderr lines are ignored in that case (mangal also prints a human line such as `✗ 1 of 3 chapters failed`); a non-zero exit with no `chapter_error` line raises `MangalError` with stderr.
- Produces, in `kindlemanga/kcc.py` (KCC dir from env `KINDLEMANGA_KCC_DIR`, default `/opt/kcc`):
  `def output_dir(manga_dir: Path, fmt: str) -> Path` (`kindle` for MOBI/KFX, else `fmt.lower()`)
  `def kindlegen_ok() -> bool` (runs `kindlegen` with no args, true when output contains `kindlegen`)
  `def convert(src: Path, outdir: Path, cfg: Config) -> Path | None` → returns existing output without running KCC if `outdir/<src.stem>.<ext>` exists; else runs `python kcc-c2e.py -p <device> [-m] -q -f <format> -o <tmpdir> <src>` with `cwd=KCC dir`, moves the single produced file into `outdir` only on exit 0; raises `ConvertError` with KCC's last 20 output lines otherwise.

- [ ] **Step 1: Failing tests** `test_mangal.py` (fake on PATH via `KINDLEMANGA_MANGAL`): `resolve` returns 12 `ChapterInfo` with numbers; `search` with the fake returning `{"result": []}` → `[]`; `download(…, [0, 1, 2])` where the fake fails position 1 (stderr: the `chapter_error` JSON line, then `✗ 1 of 3 chapters failed`, exit 1) → 2 paths, `failed == [(1, "Chapter 2", "boom")]`; the fake exiting 1 with garbage stderr → `MangalError`. Also assert the argv the fake recorded contains `-c 0,1,2`.
- [ ] **Step 2: Failing tests** `test_kcc.py`: output exists → KCC not invoked; fake KCC exits 1 after writing a partial file → `ConvertError` and nothing in `outdir` (Review Focus 3); success → file in `outdir`, temp dir gone; `cfg.manga=False` → argv lacks `-m`; `output_dir(…, "EPUB")` ends in `epub`.
- [ ] **Step 3: Run** `pytest -q` → FAIL.
- [ ] **Step 4: Implement** both modules.
- [ ] **Step 5: Run** `pytest -q` → PASS.
- [ ] **Step 6: Commit** `feat: wrappers for mangal inline and kcc-c2e`.

---

### Task 7: kindlemanga: CLI and pipeline

**Files:**
- Create: `kindlemanga/cli.py`, `kindlemanga/pipeline.py`
- Create: `tests/test_pipeline.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: everything from Tasks 5–6.
- Produces: `def main(argv: list[str] | None = None) -> int` in `cli.py` (argparse subcommands `get`, `search`, `chapters`, `doctor`, flags as in the spec: `--source`, `--pick`, `--device`, `--format`, `--batch`, `--no-manga`; flags override `config.toml` at `$KINDLEMANGA_CONFIG` defaulting to `~/.config/kindlemanga/config.toml`).
  `def run_get(query: str, spec: str, cfg: Config, pick: int | None, out: TextIO) -> int` in `pipeline.py`.

`run_get` behaviour, in order:
1. `cfg.format == "MOBI"` and not `kindlegen_ok()` → print the kindlegen message (where to get it: archive.org `kindlegen_linux_2.6_i386_v2_9.tar.gz`, put it in `~/.config/kindlemanga/kindlegen/`, or set `format = "EPUB"`), return 2. No network call made.
2. `search`; no hits → `No manga found for "<q>" on <source>`, return 1. More than one hit and `pick is None` → print numbered list with `--pick N` hint, return 2.
3. `resolve`, `select`; print warnings; nothing selected → return 1.
4. For each batch of `cfg.batch` chapters in order: `download`, then `convert` each returned path, printing `✓ Chapter 51` or `✗ Chapter 52: <error>` per chapter.
5. End: `Done: 95 converted, 2 failed` and the failed names; return 0 if none failed, else 1.

`search` prints `N  <name>  (<source>)`; `chapters` prints `number  name` per chapter; `doctor` checks mangal runs, KCC dir exists, `kindlegen_ok()`, config loads, and prints each as `ok`/`missing` with a fix hint, exit 1 if any required check fails (kindlegen required only for MOBI).

- [ ] **Step 1: Failing tests** `test_pipeline.py` with the fakes from Task 6 and `monkeypatch` on `kindlegen_ok`:
  - MOBI + no kindlegen → returns 2, fake mangal never invoked (assert its argv log is empty)
  - zero hits → returns 1, output contains `No manga found for "zzzz" on Mangapill` (Review Focus 1)
  - two hits, no pick → returns 2, output lists both and `--pick`
  - spec `1-12`, batch 5 → fake mangal called 3 times with `-c 0,1,2,3,4`, `-c 5,…,9`, `-c 10,11`; all conversions of batch 1 happen before the second download (assert via a shared call log)
  - one download failure + one convert failure → returns 1, summary names both
- [ ] **Step 2: Failing tests** `test_cli.py`: `--format epub` overrides config; `--no-manga` sets `manga=False`; unknown subcommand → exit 2.
- [ ] **Step 3: Run** `pytest -q` → FAIL.
- [ ] **Step 4: Implement** `pipeline.py` and `cli.py`.
- [ ] **Step 5: Run** `pytest -q` → PASS.
- [ ] **Step 6: Commit** `feat: get, search, chapters and doctor commands`.

---

### Task 8: Docker image, launcher, installer

**Files:**
- Create: `Dockerfile`, `.dockerignore`, `bin/kindlemanga`, `install.sh`
- Create: `tests/test_launcher.sh` (plain sh test)

**Interfaces:**
- Consumes: mangal SHA from Task 4 merge; KCC fork SHA `d2288fb` or later (`git -C ~/Documents/danilo/kcc rev-parse HEAD` after committing the pending `batch_convert.sh` change).
- Produces: image `ghcr.io/daniloaleixo/kindlemanga:<version>` and `:latest`, entrypoint `kindlemanga`; launcher `bin/kindlemanga`.

Dockerfile stages: (1) `golang:1.19` (release builds use 1.19 per mangal CLAUDE.md) clones the mangal fork at `ARG MANGAL_SHA`, `go build` with the same ldflags as `make build`; (2) KCC builder copied from KCC's Dockerfile pattern (numpy, PyMuPDF, `requirements-docker.txt`) with the KCC fork cloned at `ARG KCC_SHA` into `/opt/kcc`; (3) final `python:3.13-slim-bullseye` with `p7zip-full`, the venv, `/opt/kcc`, `/usr/local/bin/mangal`, kindlemanga installed with pip, symlink `/usr/local/bin/kindlegen → /opt/kcc/kindlegen/kindlegen`, `ENV KINDLEMANGA_KCC_DIR=/opt/kcc`, `WORKDIR /work`.

Launcher `bin/kindlemanga` (POSIX sh) runs:
`docker run --rm -it --platform linux/amd64 --user "$(id -u):$(id -g)" -e HOME=/tmp/kindlemanga-home -e KINDLEMANGA_CONFIG=/config/config.toml -e MANGAL_CONFIG_PATH=/tmp/kindlemanga-home/mangal -v "$PWD:/work" -v "$CFG:/config:ro" -v "$CFG/sources:<mangal sources dir inside HOME>:ro" -v "$CFG/kindlegen:/opt/kcc/kindlegen:ro" "$IMAGE" "$@"`
with `CFG=${XDG_CONFIG_HOME:-$HOME/.config}/kindlemanga`, `IMAGE=${KINDLEMANGA_IMAGE:-ghcr.io/daniloaleixo/kindlemanga:latest}`, and `-it` only when stdin is a TTY. Determine mangal's sources path inside the container by running `mangal where --sources` in the built image.

`install.sh`: copies `bin/kindlemanga` to `~/.local/bin/` (warn if not on PATH), creates `$CFG/{sources,kindlegen}`, writes a commented default `config.toml` only if absent, `docker pull` the image.

- [ ] **Step 1: Failing test** `tests/test_launcher.sh`: with `KINDLEMANGA_IMAGE` set and a fake `docker` first on PATH that prints its argv one per line, `bin/kindlemanga get "oyasumi punpun" 1` → the fake sees `oyasumi punpun` as a single argument after the image name (Review Focus 4), and sees `--user` with the current UID.
- [ ] **Step 2: Run** `sh tests/test_launcher.sh` → FAIL (no launcher).
- [ ] **Step 3: Implement** launcher, installer, Dockerfile.
- [ ] **Step 4: Run** `sh tests/test_launcher.sh` → PASS.
- [ ] **Step 5: Build** `docker build --platform linux/amd64 --build-arg MANGAL_SHA=… --build-arg KCC_SHA=… -t kindlemanga:dev .` → succeeds.
- [ ] **Step 6: End-to-end on Linux** in an empty temp dir with `KINDLEMANGA_IMAGE=kindlemanga:dev`: `kindlemanga doctor` → all `ok`; `kindlemanga get punpun 46` → `./Oyasumi_Punpun/kindle/[0046]_Chapter_46.mobi` exists, owned by the current user (Review Focus 5); re-run prints `✓` without re-downloading or re-converting (timestamps unchanged). Without kindlegen mounted, `get` exits 2 before any download.
- [ ] **Step 7: Commit** `feat: docker image, launcher and installer`.

---

### Task 9: README, CI, first release

**Files:**
- Create: `README.md`, `.github/workflows/ci.yml`, `.github/workflows/release.yml`

- [ ] **Step 1: README** for friends: what it does; requirements (Docker; macOS or Linux); install one-liner (`curl -fsSL https://raw.githubusercontent.com/daniloaleixo/kindlemanga/main/install.sh | sh`); getting kindlegen (Linux archive.org tarball into `~/.config/kindlemanga/kindlegen/`; the macOS Kindle Previewer binary does **not** work, use the Linux one); **Apple Silicon** section with the Docker Desktop setting and timing found in Task 1; usage examples (`get`, `search`, `chapters`, `--pick`, ranges incl. `51-` and `1,3,5-7`); config keys and allowed formats; copy to Kindle over USB (Send to Kindle strips Panel View); custom sources go in `~/.config/kindlemanga/sources/`.
- [ ] **Step 2: CI** `ci.yml` on push/PR: `pytest -q`, `sh tests/test_launcher.sh`, `docker build --platform linux/amd64`.
- [ ] **Step 3: Release** `release.yml` on tag `v*`: build and push `ghcr.io/daniloaleixo/kindlemanga:<tag>` and `:latest` for `linux/amd64`.
- [ ] **Step 4: Verify** CI green on the PR; after tagging `v0.1.0`, `docker pull ghcr.io/daniloaleixo/kindlemanga:v0.1.0` works on a clean machine and a friend completes install + `get` from the README alone.
- [ ] **Step 5: Commit** `docs: README for installing and using kindlemanga` and `build: CI and release workflows`.
