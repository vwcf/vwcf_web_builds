<p align="center">
  <img src="resources/vwcf-logo.svg" alt="vwcf" width="140" height="140" />
</p>

# vwcf_web_builds

Rebranded Bitwarden web vault builds for [vwcf](https://github.com/vwcf/vwcf), based on [vaultwarden/vw_web_builds](https://github.com/vaultwarden/vw_web_builds).

Each GitHub Release publishes `vwcf_web_<tag>.tar.gz` and `sha256sums.txt` from the matching `vaultwarden/vw_web_builds` tag, replacing the branding assets and strings with `vwcf`'s monochrome logo and metadata.

## How it builds

1. Checks out `vaultwarden/vw_web_builds` at the requested tag (e.g. `v2026.10.1`).
2. Runs `uv run --no-project --with resvg-py --with pillow python scripts/rebrand.py web-vault` to generate all SVG/PNG/ICO assets from `resources/vwcf-logo.svg` and update UI strings.
3. Builds `apps/web` with `npm run dist:oss:selfhost`, writes `vw-version.json`, and packages `vwcf_web_<tag>.tar.gz`.

## License

Licensed under the [GNU General Public License v3.0](LICENSE.txt), matching Bitwarden's web vault and `dani-garcia/bw_web_builds`.
