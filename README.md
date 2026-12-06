<div align="center">

# 📚 kindlemanga

### Download manga and read it on your Kindle — with one command.

Search a manga site, download the chapters you want, and get Kindle-ready files<br/>
with Panel View, right-to-left reading and the right size for your device.

<br/>

![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Platform](https://img.shields.io/badge/macOS%20%7C%20Linux-supported-555555?style=for-the-badge&logo=linux&logoColor=white)
![Kindle](https://img.shields.io/badge/Kindle-MOBI%20%7C%20EPUB%20%7C%20CBZ-FF9900?style=for-the-badge&logo=amazon&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-22C55E?style=for-the-badge)](LICENSE)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/daniloaleixo)

<br/>

**[How it works](#-how-it-works)** ·
**[Install](#-install)** ·
**[Usage](#-usage)** ·
**[Configuration](#%EF%B8%8F-configuration)** ·
**[Kindle](#-getting-files-onto-your-kindle)**

</div>

---

```sh
kindlemanga get "punpun" 51-147
```

That's it: chapters 51 to 147, downloaded and converted, ready to copy to your Kindle.

## ✨ At a glance

<table>
<tr>
<td align="center"><h2>1</h2>command from search<br/>to Kindle file</td>
<td align="center"><h2>~21 s</h2>per chapter<br/><sub>download + convert</sub></td>
<td align="center"><h2>~2 s</h2>to re-run when<br/>nothing is new</td>
<td align="center"><h2>5</h2>output formats<br/><sub>MOBI · EPUB · CBZ · KFX · PDF</sub></td>
</tr>
</table>

- 🔍 **Search and pick** — find a manga by name, list its chapters, choose by number.
- 🎯 **Flexible chapter ranges** — `51-147`, `51-`, `1,3,5-7` or `all`.
- 🖼️ **Panel View** — MOBI files built with kindlegen zoom panel by panel.
- ♻️ **Safe to re-run** — chapters already converted are skipped; interrupted downloads are detected.
- 🐳 **Nothing to set up** — everything runs in one Docker image. You install Docker and a small launcher.

---

## 🧩 How it works

```
 kindlemanga get "punpun" 51-147
        │
        ▼
 ┌──────────────┐   search + download    ┌───────────────┐   convert    ┌──────────────────┐
 │    mangal    │ ─────────────────────▶ │  .cbz files   │ ───────────▶ │       KCC        │ ──▶ kindle/*.mobi
 │ (manga site) │      in batches        │  per chapter  │              │ (+ kindlegen)    │
 └──────────────┘                        └───────────────┘              └──────────────────┘
```

kindlemanga glues together two great tools — [mangal](https://github.com/metafates/mangal)
for downloading and [KCC](https://github.com/ciromattia/kcc) for converting — and runs them
in batches (10 chapters at a time by default), so a long series shows progress and a failure
only costs you one batch.

---

## 📋 Requirements

- macOS or Linux
- [Docker](https://docs.docker.com/get-docker/) (Docker Desktop on macOS)
- The Linux `kindlegen` binary, only if you want MOBI output (see below)

---

## 📦 Install

```sh
curl -fsSL https://raw.githubusercontent.com/daniloaleixo/kindlemanga/main/install.sh | sh
```

This puts the `kindlemanga` launcher in `~/.local/bin`, creates
`~/.config/kindlemanga/`, and pulls the Docker image. If it warns that
`~/.local/bin` is not on your `PATH`, add it to your shell profile.

Check the installation any time with:

```sh
kindlemanga doctor
```

---

## 🔧 Get kindlegen (needed for MOBI)

MOBI is the default format and the only one that supports Panel View, so you
need Amazon's `kindlegen`. It is a discontinued, proprietary binary, so
kindlemanga does not ship it.

1. Download the Linux build from
   <https://archive.org/download/kindlegen2.9/kindlegen_linux_2.6_i386_v2_9.tar.gz>
2. Extract the `kindlegen` binary into `~/.config/kindlemanga/kindlegen/`, so
   the file is `~/.config/kindlemanga/kindlegen/kindlegen`:

   ```sh
   tar -xzf kindlegen_linux_2.6_i386_v2_9.tar.gz -C ~/.config/kindlemanga/kindlegen kindlegen
   ```

3. Run `kindlemanga doctor` and check that the `kindlegen` line says `ok`.

Use the **Linux** binary even on a Mac. kindlemanga runs it inside the Linux
container, so the macOS binary (from Kindle Previewer) does not work.

With format MOBI and no kindlegen, `get` stops before downloading anything and
tells you how to fix it.

If you would rather skip kindlegen, set `format = "EPUB"` (or `CBZ`, `PDF`) in
your config.

---

### 🍎 Apple Silicon (M1 and later)

Not yet tested on an M-series Mac. This is the setup that should work.

The image is `linux/amd64`, and the 32-bit `kindlegen` needs qemu emulation.
Rosetta cannot run 32-bit code. In Docker Desktop, open Settings, then General,
and turn **off** "Use Rosetta for x86_64/amd64 emulation on Apple Silicon".
Restart Docker Desktop, then run `kindlemanga doctor` to see whether `kindlegen`
runs. If it does not, please report it, or use `format = "EPUB"` meanwhile.

---

## 🚀 Usage

Run commands from the folder where you want the manga saved.

```sh
kindlemanga get "punpun" 51-147       # chapters 51 to 147
kindlemanga get "punpun" 51-          # chapter 51 to the last one
kindlemanga get "punpun" 1,3,5-7      # chapters 1, 3, 5, 6 and 7
kindlemanga get "punpun" all          # everything
kindlemanga search "punpun"           # list matching manga
kindlemanga chapters "punpun"         # list the chapters of a manga
```

When a search has several matches, `get` and `chapters` list them with a number
and ask you to choose one:

```sh
kindlemanga search "one piece"
kindlemanga get "one piece" 1-5 --pick 2
```

Options for `get`: `--source`, `--pick N`, `--device`, `--format`, `--batch N`,
`--no-manga` (left-to-right reading). `search` takes `--source`; `chapters`
takes `--source` and `--pick`.

Output goes into a folder named after the manga, inside the current directory.
MOBI (and KFX) files land in its `kindle/` subfolder; other formats land in a
subfolder named after the format (`epub/`, `cbz/`, `pdf/`). Chapters that are
already converted are skipped, so you can re-run the same command safely.

KFX output is an `.epub` file, not a finished Kindle file. It still needs
Kindle Previewer (or Calibre's KFX plugin) to turn it into KFX before it can go
on a Kindle.

---

## ⚙️ Configuration

Settings live in `~/.config/kindlemanga/config.toml` (the installer creates it
with every line commented out). Command-line flags override it.

| Key      | Default       | Meaning                                    |
| -------- | ------------- | ------------------------------------------ |
| `source` | `"Mangapill"` | Which site to download from                |
| `device` | `"K810"`      | KCC device profile                         |
| `format` | `"MOBI"`      | One of `MOBI`, `EPUB`, `CBZ`, `KFX`, `PDF` |
| `manga`  | `true`        | Right-to-left reading                      |
| `batch`  | `10`          | Chapters downloaded and converted per batch |

Unknown keys and invalid values are reported as errors.

### Custom sources

Drop your own source files (`.lua` or `.toml`) in `~/.config/kindlemanga/sources/` and select
one with `source = "..."` or `--source`.

---

## 📲 Getting files onto your Kindle

Copy the files from the `kindle/` folder to your Kindle over USB, into its
`documents` folder.

To get Panel View (double-tap to zoom panel by panel), use MOBI built with
kindlegen and copy it over USB. Send to Kindle re-converts the file and strips
Panel View.

---

## 🗺️ Roadmap

- [x] One-command download and convert
- [x] Chapter ranges, search and chapter listing
- [x] Docker image, launcher and installer
- [ ] Confirmed setup on Apple Silicon Macs
- [ ] Send finished files straight to a connected Kindle

---

## 🙏 Credits

Built on [mangal](https://github.com/metafates/mangal) and
[KCC](https://github.com/ciromattia/kcc). See `THIRD_PARTY_LICENSES`.

---

<div align="center">

### ☕ Support the project

kindlemanga is free and open source, and it will stay that way.<br/>
If it saved you an evening of converting files by hand, a coffee keeps it going.

<a href="https://buymeacoffee.com/daniloaleixo" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="50"/></a>

<sub>Released under the <a href="LICENSE">MIT License</a></sub><br/>
<sub>Built with 📚 and ☕ by <a href="https://github.com/daniloaleixo">@daniloaleixo</a></sub>

</div>
