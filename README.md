# Dream TTV

A native Qt desktop app for Fedora KDE that turns prose into a series of detailed text-to-image prompts for an explanatory animation. It writes Markdown for review; it does not generate images.

Open a UTF-8 `.txt` or `.md` file, check the sentence map, enter your OpenAI API key, and select **Generate prompts**. Each sentence gets a standalone illustration prompt, an explanation of its visual meaning, continuity notes, and an animation cue. All people are faceless, transparent silhouettes with simple outer outlines and no internal detail; poses convey emotion. This requirement is included in planning, shot generation and every exported prompt, including when using custom art direction. Prompts prohibit words, numbers, labels, logos, watermarks and readable screens. This is a prompt constraint, not a guarantee about a future image model's output.

## Run on Fedora KDE

Python 3.11 or newer is required. This workspace already has Python and PySide6 installed, so you can run:

```bash
./run.sh sample.txt
```

On another machine, install Python and Qt for Python in a virtual environment:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
./run.sh sample.txt
```

The app uses Qt Widgets, the desktop palette, native file dialogs, and your default Markdown viewer. It can run on KDE Wayland or X11. To add it to the application launcher:

```bash
python3 packaging/install-desktop.py
```

The launcher points at this checkout. To remove it, delete `~/.local/share/applications/io.dreamttv.DreamTTV.desktop` (or its equivalent under `XDG_DATA_HOME`).

## OpenAI setup

Use an OpenAI **API key**, with API billing and access to your chosen model. A ChatGPT subscription is separate from API access. Paste the key into the password field, or set `OPENAI_API_KEY` before launching. Keys are kept in process memory and never written to settings, Markdown, or checkpoints. The model is editable; the initial default is `gpt-5.1`. The OpenAI connection uses the Responses API with structured JSON output and `store: false`.

Generation sends the full document to the selected service once for planning and again for every batch. Usage is billed by that service. The default batch is four sentences; your sample needs one planning request and fifteen shot requests. A structurally invalid batch can cause one additional repair request. Transport failures stop the job without an automatic retry.

Connection and creative settings, excluding credentials, are saved in Qt's user settings. Local Ollama and OpenAI-compatible services with JSON schema support are also available. Enter the exact installed model name for Ollama. Use a sufficiently capable model with enough context for the full document and the planned output; the Ollama request uses a 32,768-token context window. A compatible service's base URL usually ends in `/v1`; Ollama's default is `http://localhost:11434`.

## How context becomes a storyboard

1. Split prose into numbered sentences, retaining paragraph and section context. Markdown headings guide interpretation and do not become shots. The sample contains **58 sentences**.
2. Ask the model to analyze the complete document: premise, narrative arc, hypothetical assumptions, recurring designs, palette, and visual conventions.
3. Generate small batches with the full source, complete sentence map, production bible and preceding two shots. Each prompt repeats the design information needed to work on its own in an image generator.
4. Check the returned sentence IDs, coverage, required fields and minimum detail. The creative instructions request 140–260 words per prompt; the structural validator rejects prompts shorter than 90 words. Semantic quality still needs human review.
5. Write the final `.md` file only after every sentence is covered. During generation, save `.partial.md` and `.checkpoint.json` beside the output after every validated batch. These contain story content and generated prompts, but no credentials.

Generate again with the same source, output, model, endpoint, style and batch size to resume without regenerating saved batches. Uncheck **Resume matching saved progress** to start over. Stopping waits for the active HTTP request to return or time out (up to 180 seconds); a valid returned batch is saved before stopping. A failed run preserves any existing final Markdown file. The checkpoint is retained after success for recovery.

The segmenter handles common English abbreviations, initials, decimals and quoted sentences without downloads. Ambiguous abbreviations or unusual formatting can need manual editing; inspect the sentence map before generating. Code blocks and Markdown headings are excluded. Unpunctuated prose paragraphs become a single shot. The current input limit is 100,000 characters; your model may impose a smaller token limit. Split long works into chapters if necessary.

## Command line

```bash
# Preview sentence coverage without an API call or GUI dependency.
./run.sh sample.txt --sentences

# Reads OPENAI_API_KEY from the environment.
./run.sh sample.txt --cli -o review.md

# Local model: replace YOUR_INSTALLED_MODEL with an exact Ollama model name.
./run.sh sample.txt --cli --provider ollama --model YOUR_INSTALLED_MODEL -o local-review.md
```

Use `--force` to replace an existing Markdown output, `--fresh` to ignore its checkpoint, and `--style` to change the art direction. Run `./run.sh --help` for all options. Credentials are deliberately not accepted as command-line arguments.

## Example and verification

`sample.prompts.md` is an authored example of the review format for all 58 sentences of `sample.txt`, prepared with the project. It is not the output of a live API test. New inputs are analyzed by your configured model rather than by a fixed prompt template.

```bash
python3 -m unittest discover -s tests -v
```

Tests cover sentence splitting, full-document context delivery, one-to-one coverage, missing or brief outputs, Markdown constraints, interruption and resume, credential exclusion, and the actual HTTP payloads against a local simulated server. Qt was also smoke-tested offscreen. Live provider generation needs your API key or local model.

API references: [OpenAI Responses](https://developers.openai.com/api/reference/resources/responses/methods/create), [GPT-5.1](https://developers.openai.com/api/docs/models/gpt-5.1), [Ollama chat](https://docs.ollama.com/api/chat), [Qt for Python](https://doc.qt.io/qtforpython-6/gettingstarted.html).
