# snkorg

Generate a contribution snake from a GitHub organization's commits. The snake searches for activity squares and reaches them using up, down, left, and right moves on a rolling 365-day calendar. The animated SVG works as an image in a GitHub profile README.

## Run locally

Requires Python 3.10 or later. Run from this checkout.

```sh
python3 snkorg.py rageofmages -o snake.svg
```

The calendar uses GitHub commit search to count unique commits by UTC committer date across the default branches of public, non-fork repositories. It reads all result pages and splits ranges that exceed GitHub's per-query limit. The search index can lag behind recent pushes. For larger organizations, set `GITHUB_TOKEN` in the environment to use GitHub's authenticated API limits.

## GitHub Actions

```yaml
steps:
- uses: excitoon/snkorg@master
  with:
    organization: rageofmages
    output: snake.svg
```

The action writes the SVG into the workflow workspace. The default `theme: auto` follows the viewer's color scheme. Set `theme: light` or `theme: dark` to use a fixed palette. Add `output_dark: snake-dark.svg` to write a second SVG with a fixed dark palette from the same commit data. The CLI has corresponding `--theme` and `--output-dark` options.

Set the optional `github_token` input to a token that can read commits in the organization's public repositories if you need authenticated API limits.

Publish the SVG somewhere public and link it from the organization's `.github/profile/README.md`. This example uses the `output` branch of `rageofmages/.github`.

```markdown
![Rage of Mages contribution snake](https://raw.githubusercontent.com/rageofmages/.github/refs/heads/output/snake.svg)
```

## Credits

Inspired by the original GitHub contribution snake, [Platane/snk](https://github.com/Platane/snk).
