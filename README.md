# Listening Lab

**[Try the live demo](https://rita020903.github.io/Listening-Lab/)** · [中文](README.zh-CN.md) · [Download source](https://github.com/Rita020903/Listening-Lab/archive/refs/heads/main.zip)

Compare *At the library* in Harbor 7 and Meadow 7, then open *The missing notebook* to complete a script before assigning voices.

> The demo runs Python and SQLite in your browser using Pyodide. Reloading resets the sample workspace. Preview voices and export WAV, subtitles or ZIP in this tab. The first synthesis loads [meSpeak 2.0.2](https://www.npmjs.com/package/mespeak/v/2.0.2) (GPL) and English voices from jsDelivr. Text stays in the browser. The local app supports system voices and a persistent library.

[Input layouts](docs/extraction.md) · [Speech setup](docs/voices.md) · [HTTP example](docs/api.md)

Two textbooks both contain *At the library*. One dialogue is about meeting after class, the other about borrowing a guide. This local editing tool keeps both, filters out classroom instructions and questions, and lets you assign each speaker a voice before generating English listening exercises. All lessons are fictional. Choose **EN** or **中文** to switch languages in place. English opens by default. Detailed reference guides are in Chinese.

## Run locally

Use Python 3.10+ with SQLite support. Start in the folder containing `run.py`.

```sh
python3 run.py
```

On Windows, use `py -3 run.py`. Open [the local studio](http://127.0.0.1:8791/) and leave the terminal running. Press Ctrl+C to stop it. One process serves the UI and API. No account, cloud key, JavaScript build, or external database is required.

For **local preview and audio export**, install at least one English voice supported by the host.

- macOS uses `say` and `afconvert` with installed English system voices.
- Windows uses Windows PowerShell and voices visible to System.Speech.
- Linux uses `espeak-ng` or `espeak` with English support. On Debian or Ubuntu, try `sudo apt install espeak-ng`.

You can import and edit without voices. Restart after adding voices. The server assigns missing voices to existing lessons and records a new revision when assignments change. Check the new choices before rendering.

## A five-minute walkthrough

1. In **Voice studio**, search for *At the library*. Select the Harbor 7 and Meadow 7 versions. Use **View source** to compare source and cleaned lines.
2. Open *The last ferry*. Preview the narrator, Nora and Finn. Set their voices, target rates (100–210 words per minute) and a pause (0–5,000 ms). Choose **Generate audio** or **Save and generate**.
3. In **Audio queue**, open **Play recording**. Switch from full lesson to one speaker. Clicking a line seeks to its start on the selected track. **Download all ZIP** includes the full WAV, per-line clips, speaker tracks, SRT subtitles and a JSON manifest. WAV output is 22,050 Hz mono 16-bit PCM.
4. In **Quality checks**, find *The missing notebook*. Track 02 has a question but no transcript. Choose **Review and complete**, then **Use sample script**, review, confirm and save. The job queue preserves previous renders even after edits.
5. In **Import**, preview the new lesson template. Only two spoken lines should survive. Import, preview again and confirm the duplicate is skipped. Edit one line and reimport to test a conflicting transcript.

The three sample books start with nine sections, one duplicate, seven ready lessons containing 30 lines, and one incomplete lesson. Batch export accepts up to 25 saved lessons. It skips unresolved drafts and tasks already running.

## Your own texts

Paste a transcript or load a UTF-8 TXT or DOCX file up to 3 MiB. Optionally install `pypdf` with `python3 -m pip install pypdf` and restart for unencrypted text-based PDFs of up to 60 pages. Scanned pages require separate OCR. The parser expects section markers.

```text
Unit 7 | The art room
[Listening]
Mia: Can we use the art room at noon?
Leo: The room will open at half past twelve.
[Questions]
1. When will the room open?
```

Supply an edition name and one line per utterance. Use `[Monologue]` for an unlabelled narration. Each import allows up to 120,000 characters and 100 listening sections. Each lesson supports 60 lines, 10 speakers, 450 characters per line and 6,000 spoken characters in total.

## Development and scope

```sh
python3 -m unittest discover -v
python3 run.py --port 8792 --data .listening-empty --empty
```

Tests simulate the speech engine and exercise the parser, HTTP API, SQLite queue, audio assembly, downloads and timing. See the [API guide](docs/api.md) for a live render example.

The loopback server stores source sections, edits, jobs and exports under `.listening/` by default. Use a separate directory for each running instance. `--empty` skips seeding on first launch only. Keep private workspaces out of version control. Only process material you have permission to use and check the terms for your selected voices before distributing recordings.

This independent reconstruction uses explicit text rules and speaker labels. The original workflow configuration was unavailable. The app generates speech from text and does not separate voices in an existing recording. Review pronunciation and teaching suitability by ear.

[MIT License](LICENSE)

## Earlier examples

- [Early browser-based listening exercise](examples/prototype/)

[Build and deploy the browser demo](demo/README.md)
