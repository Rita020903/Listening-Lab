# Listening Lab

**[Live demo](https://rita020903.github.io/Listening-Lab/?lang=en)** · [60-second tour](https://rita020903.github.io/Listening-Lab/?lang=en&tour=1) · [中文](README.zh-CN.md) · [Portfolio](https://rita020903.github.io/Rita020903/) · [Download source](https://github.com/Rita020903/Listening-Lab/archive/refs/heads/main.zip)

Direct a textbook dialogue in your browser. Extract a script, cast the voices and listen to the conversation line by line. Export a full recording, individual speaker tracks and timed subtitles.

**Why did Leo answer himself?** In a local Qwen2.5-1.5B test, Mia’s line went to Leo. All four turns were present, but the three voices became two. The recordings differed by just 11 ms. Across 24 simulated pages, Qwen selected 61 of 73 intended turns. I used the studio’s speech engine to render both sets of scripts. All 22 model recordings passed the file checks, yet just four matched every line and role.

[Compare the two tracks](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=en#H05) · [Find a missing exchange](https://rita020903.github.io/Listening-Lab/docs/study.html?lang=en&result=missed#O06) · [Study and reproduction](docs/model-evaluation.md)

[**Fix L04 and generate both takes**](https://rita020903.github.io/Listening-Lab/?lang=en&case=H05) · [Editor evaluation](docs/product-evaluation.md) · [Reproduce offline](evaluate_product.py)

**What should wait for an editor?** On 36 synthetic pages, the revised import rules reduced incorrectly cleared scripts from 5 to 0. Four errors were repaired automatically. Two more pages needed review, including one previously correct script. Run `python3 -B evaluate_product.py` to inspect this trade-off separately from Qwen.

[![Five numbered lines on Mia and Leo’s tracks for At the library, with the script and voice controls below.](docs/screenshots/demo-en.jpg)](https://rita020903.github.io/Listening-Lab/?lang=en)

**Try it with *At the library*.** Choose **Play all** to hear Mia and Leo in Harbor 7. Select a numbered clip to replay one line. Switch to **Meadow 7** to hear how the same title leads to a different conversation.

> The demo runs Python and SQLite in your browser using Pyodide. Reloading resets the sample workspace. Preview voices and export WAV, subtitles or ZIP in this tab. The first synthesis loads [meSpeak 2.0.2](https://www.npmjs.com/package/mespeak/v/2.0.2) (GPL) and English voices from jsDelivr. Text stays in the browser. The local app supports system voices and a persistent library.

[Input layouts](docs/extraction.md) · [Speech setup](docs/voices.md) · [HTTP example](docs/api.md)

## Would you hear the birds?

In **Import**, load **Monologue review sample** and choose **Preview extraction**. A previous rule skipped “Listen to the birds.” as a direction. Now the editor holds the recording for review. Choose **Import lessons → Review and complete → Restore as speech**. Check the three lines, confirm and save the script. Generate audio and check that the second caption contains the restored sentence. Revise one line and generate again to compare both recordings.

[Eight focused checks](tests/test_boundaries.py) cover narration, repeated lines, classroom directions and questions. Run `python3 -m unittest tests.test_boundaries -v`. [Pipeline checks](tests/test_pipeline.py) verify that earlier subtitles keep their original wording. The rules cover marked English text and still need an editor for ambiguous speech.

## My starting point

I used Coze to build a workflow that took material from multiple textbook editions as input. The original configuration is unavailable, including how it handled audio. For this independent rebuild, I designed the extraction rules, speaker assignments and speech generation around a question an editor can answer before pressing play. Which lines should students actually hear?

## How the editor evolved

**Keep both lessons.** I used the [first prototype](examples/prototype/) to try a case where titles collide. Switch editions above the speaker tracks in **Voice studio** and choose **View source**. Harbor 7 has Mia and Leo arranging to meet after class. Meadow 7 has Jo and Pat discussing a bird guide. Both survive because the app compares edition, unit, title and script. The repeated copy of *The wrong platform* is skipped. See the [extraction tests](tests/test_extract.py).

**Give editors a chance to intervene.** A page can contain a track number, instructions and questions without a single spoken line. In **Quality checks**, *The missing notebook* waits for an editor to supply and confirm a script. Generating speech from the worksheet would read the exercise aloud.

**Make a recording traceable.** I expanded the prototype into an editor with a render queue. Each job keeps the script revision and voice settings used to produce it. Editors can check a single speaker against the script, make an edit and compare the next take with the previous one. [Pipeline tests](tests/test_pipeline.py) check that later edits leave earlier jobs intact.

All lessons are fictional. Choose **EN** or **中文** to switch languages in place. English opens by default. Detailed reference guides are in Chinese.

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

1. In **Voice studio**, switch between the two editions of *At the library*. Use **View source** to compare the original text with the extracted script. The numbered columns show speaking order. The recording gets its timing from the generated audio.
2. Use **Lessons** or **Find lessons** to open *The last ferry*. Preview the narrator, Nora and Finn. Set their voices, target rates (100–210 words per minute) and a pause (0–5,000 ms). Choose **Generate audio** or **Save and generate**.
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

The app assigns text to voices using speaker labels and generates new speech. It cannot isolate speakers from an existing recording. Review pronunciation and teaching suitability by ear.

[MIT License](LICENSE)

## Earlier examples

- [Early browser-based listening exercise](examples/prototype/)

[Build and deploy the browser demo](demo/README.md)
