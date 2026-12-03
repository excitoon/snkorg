#!/usr/bin/env python3

import argparse
import datetime
import os
import pathlib
import tempfile

import github_activity
import render


def write_svg(path: pathlib.Path, svg: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as file:
        temporary_path = pathlib.Path(file.name)
        try:
            file.write(svg)
            file.close()
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Draw a contribution snake for a GitHub organization.")
    parser.add_argument("organization", help="GitHub organization login")
    parser.add_argument("-o", "--output", type=pathlib.Path, default=pathlib.Path("snake.svg"), help="output SVG path")
    parser.add_argument("--theme", choices=("auto", "light", "dark"), default="auto", help="output palette")
    parser.add_argument("--output-dark", type=pathlib.Path, help="optional path for a separate dark SVG")
    args = parser.parse_args()

    end = datetime.datetime.now(datetime.timezone.utc).date()
    start = end - datetime.timedelta(days=364)
    try:
        if args.output_dark and args.output.resolve() == args.output_dark.resolve():
            parser.error("--output and --output-dark must use different paths")
        counts = github_activity.collect_activity(args.organization, start, end, os.environ.get("GITHUB_TOKEN"))
        write_svg(args.output, render.render_svg(args.organization, counts, start, end, theme=args.theme))
        if args.output_dark:
            write_svg(args.output_dark, render.render_svg(args.organization, counts, start, end, theme="dark"))
    except (github_activity.GitHubError, ValueError, OSError) as error:
        parser.exit(1, f"snkorg: {error}\n")


if __name__ == "__main__":
    main()
