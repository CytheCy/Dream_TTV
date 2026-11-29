import argparse
import os
from pathlib import Path
import sys

from .direction import DEFAULT_STYLE
from .provider import Connection, GenerationError
from .storyboard import Options, generate
from .text import parse_document


def main():
    parser = argparse.ArgumentParser(description="Turn prose into context-aware illustration prompts.")
    parser.add_argument("source", type=Path, nargs="?", help="UTF-8 prose (.txt or .md)")
    parser.add_argument("--cli", action="store_true", help="Generate without opening the desktop app")
    parser.add_argument("--sentences", action="store_true", help="Print the sentence map without AI or Qt")
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--provider", choices=["openai", "ollama", "compatible"], default="openai")
    parser.add_argument("--model", help="Model name on the selected service")
    parser.add_argument("--endpoint", help="API base URL (include /v1 for OpenAI-compatible services)")
    parser.add_argument("--style", default=DEFAULT_STYLE, help="Art direction repeated in every prompt")
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--fresh", action="store_true", help="Ignore saved progress")
    parser.add_argument("--force", action="store_true", help="Allow replacement of the output Markdown")
    args = parser.parse_args()
    if not args.cli and not args.sentences:
        from .gui import launch
        return launch(args.source)
    if not args.source:
        parser.error("a source file is required for --cli or --sentences")
    try:
        source = args.source.read_text(encoding="utf-8-sig")
        if args.sentences:
            for sentence in parse_document(source):
                print(f"{sentence.id:03d} [{sentence.section}] {sentence.text}")
            return 0
        output = (args.output or args.source.with_suffix(".prompts.md")).expanduser().resolve()
        if output == args.source.resolve():
            parser.error("output must differ from source")
        if output.exists() and not args.force:
            parser.error("output exists; choose another file or use --force")
        if args.provider != "openai" and not args.model:
            parser.error("--model is required for Ollama and compatible services")
        endpoint = args.endpoint or ("http://localhost:11434" if args.provider == "ollama" else "https://api.openai.com/v1")
        key = "" if args.provider == "ollama" else os.environ.get("OPENAI_API_KEY", "")
        connection = Connection(args.provider, args.model or "gpt-5.1", endpoint, key)
        generate(source, output, connection, Options(args.style, args.batch_size),
                 progress=lambda message, done, total: print(f"[{done}/{total}] {message}", flush=True), resume=not args.fresh)
        print(output)
        return 0
    except (OSError, UnicodeError, GenerationError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped. Completed batches are saved; rerun to resume.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
