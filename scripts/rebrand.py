#!/usr/bin/env python3
"""Rebrand a vaultwarden/vw_web_builds checkout for vwcf.

Generates all SVG, PNG, and ICO brand assets from resources/vwcf-logo.svg
and updates the Vaultwarden UI branding strings to vwcf.
"""

from __future__ import annotations

import io
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

import resvg_py
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
LOGO_SVG = REPO_ROOT / "resources" / "vwcf-logo.svg"


def load_glyph_paths() -> list[str]:
    root = ET.fromstring(LOGO_SVG.read_text(encoding="utf-8"))
    ns = {"svg": "http://www.w3.org/2000/svg"}
    paths = [el.attrib["d"] for el in root.findall(".//svg:path", ns)]
    if not paths:
        raise RuntimeError(f"No <path> elements found in {LOGO_SVG}")
    return paths


def make_square_svg(
    paths: list[str],
    *,
    fill: str | None = None,
    css_class: str | None = None,
    bg: str | None = None,
    title: str | None = "vwcf",
    viewbox: str = "70 70 140 140",
    size: int | None = None,
) -> str:
    attrs = [f'viewBox="{viewbox}"', 'xmlns="http://www.w3.org/2000/svg"']
    if size is not None:
        attrs.extend([f'width="{size}"', f'height="{size}"'])
    g_attrs = []
    if css_class:
        g_attrs.append(f'class="{css_class}"')
    if fill:
        g_attrs.append(f'fill="{fill}"')
    g_open = f"<g {' '.join(g_attrs)}>" if g_attrs else "<g>"
    parts = [f"<svg {' '.join(attrs)}>"]
    if title:
        parts.append(f"  <title>{title}</title>")
    if bg:
        vx, vy, vw, vh = viewbox.split()
        parts.append(f'  <rect x="{vx}" y="{vy}" width="{vw}" height="{vh}" fill="{bg}"/>')
    parts.append(f"  {g_open}")
    for d in paths:
        parts.append(f'    <path d="{d}"/>')
    parts.append("  </g>")
    parts.append("</svg>\n")
    return "\n".join(parts)


def make_wide_svg(
    paths: list[str],
    *,
    width: int,
    height: int,
    align: str,
    fill: str | None = None,
    css_class: str | None = None,
    title: str | None = "vwcf",
) -> str:
    # Tight glyph square is 140x140 centered at (140, 140) in the source 280x280 box.
    scale = height / 140.0
    cx = (width / 2.0) if align == "center" else (height / 2.0)
    cy = height / 2.0
    transform = f"translate({cx:.2f}, {cy:.2f}) scale({scale:.4f}) translate(-140, -140)"
    g_attrs = [f'transform="{transform}"']
    if css_class:
        g_attrs.append(f'class="{css_class}"')
    if fill:
        g_attrs.append(f'fill="{fill}"')
    parts = [f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">']
    if title:
        parts.append(f"  <title>{title}</title>")
    parts.append(f"  <g {' '.join(g_attrs)}>")
    for d in paths:
        parts.append(f'    <path d="{d}"/>')
    parts.append("  </g>")
    parts.append("</svg>\n")
    return "\n".join(parts)


def render_png(svg: str, width: int, height: int) -> bytes:
    return resvg_py.svg_to_bytes(svg, width=width, height=height)


def write_ico(svg: str, dest: Path) -> None:
    sizes = [16, 32, 48]
    base = Image.open(io.BytesIO(render_png(svg, 256, 256))).convert("RGBA")
    base.save(dest, format="ICO", sizes=[(s, s) for s in sizes])


def replace_exact(path: Path, replacements: list[tuple[str, str]]) -> None:
    if not path.exists():
        raise FileNotFoundError(f"Expected upstream file missing: {path}")
    text = path.read_text(encoding="utf-8")
    for old, new in replacements:
        if old not in text:
            raise RuntimeError(f"Expected pattern not found in {path}:\n{old}")
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")


def rebrand_images(vault: Path, paths: list[str]) -> None:
    web_src = vault / "apps" / "web" / "src"
    images = web_src / "images"
    icons = images / "icons"

    # Raster icons on solid white square (clean on both light and dark browser/OS surfaces)
    icon_light_bg_svg = make_square_svg(paths, fill="#111111", bg="#ffffff", title=None)
    write_ico(icon_light_bg_svg, web_src / "favicon.ico")

    for rel, size in [
        (icons / "favicon-16x16.png", 16),
        (icons / "favicon-32x32.png", 32),
        (icons / "mstile-150x150.png", 150),
        (icons / "apple-touch-icon.png", 180),
        (icons / "android-chrome-192x192.png", 192),
        (icons / "android-chrome-512x512.png", 512),
    ]:
        rel.parent.mkdir(parents=True, exist_ok=True)
        rel.write_bytes(render_png(icon_light_bg_svg, size, size))

    # Safari pinned tab mask icon (pure black on transparent)
    (icons / "safari-pinned-tab.svg").write_text(
        make_square_svg(paths, fill="#000000", title="vwcf"),
        encoding="utf-8",
    )

    # Transparent monochrome square icons
    icon_dark_svg = make_square_svg(paths, fill="#111111", title="vwcf")
    icon_white_svg = make_square_svg(paths, fill="#ffffff", title="vwcf")
    (images / "icon-dark.png").write_bytes(render_png(icon_dark_svg, 128, 128))
    (images / "icon-white.png").write_bytes(render_png(icon_white_svg, 128, 128))
    (images / "icon-white.svg").write_text(icon_white_svg, encoding="utf-8")

    # Wide logo assets (used by loading splash & legacy views)
    logo_dark_svg = make_wide_svg(paths, width=290, height=60, align="left", fill="#111111")
    logo_white_svg = make_wide_svg(paths, width=290, height=60, align="left", fill="#ffffff")
    (images / "logo.svg").write_text(logo_dark_svg, encoding="utf-8")
    (images / "logo-white.svg").write_text(logo_white_svg, encoding="utf-8")
    (images / "logo-dark@2x.png").write_bytes(render_png(logo_dark_svg, 580, 120))
    (images / "logo-white@2x.png").write_bytes(render_png(logo_white_svg, 580, 120))

    # Inline Angular SVG components in libs/assets/src/svg/svgs/
    svgs_dir = vault / "libs" / "assets" / "src" / "svg" / "svgs"

    shield_svg = make_wide_svg(paths, width=60, height=60, align="center", css_class="tw-fill-fg-nav")
    (svgs_dir / "shield.ts").write_text(
        f'import {{ svg }} from "../svg";\n\nconst BitwardenShield = svg`\n{shield_svg}`;\n\nexport {{ BitwardenShield }};\n',
        encoding="utf-8",
    )

    login_svg = make_wide_svg(paths, width=290, height=60, align="center", css_class="tw-fill-marketing-logo")
    (svgs_dir / "bitwarden-logo.icon.ts").write_text(
        f'import {{ svg }} from "../svg";\n\nexport const BitwardenLogo = svg`\n{login_svg}`;\n',
        encoding="utf-8",
    )

    nav_svg = make_wide_svg(paths, width=800, height=200, align="left", css_class="tw-fill-fg-nav")
    (svgs_dir / "password-manager.ts").write_text(
        f'import {{ svg }} from "../svg";\n\nconst PasswordManagerLogo = svg`\n{nav_svg}`;\n\nexport default PasswordManagerLogo;\n',
        encoding="utf-8",
    )
    (svgs_dir / "admin-console.ts").write_text(
        f'import {{ svg }} from "../svg";\n\nconst AdminConsoleLogo = svg`\n{nav_svg}`;\n\nexport default AdminConsoleLogo;\n',
        encoding="utf-8",
    )


def rebrand_strings(vault: Path) -> None:
    replace_exact(
        vault / "apps/web/src/index.html",
        [
            ("<title page-title>Vaultwarden Web</title>", "<title page-title>vwcf Web</title>"),
            ('alt="Vaultwarden"', 'alt="vwcf"'),
            ('<meta name="theme-color" content="#175DDC" />', '<meta name="theme-color" content="#111111" />'),
        ],
    )
    replace_exact(
        vault / "apps/web/src/app/app.component.html",
        [('alt="Vaultwarden"', 'alt="vwcf"')],
    )
    replace_exact(
        vault / "apps/web/src/manifest.json",
        [('"name": "Vaultwarden Web"', '"name": "vwcf Web"')],
    )
    replace_exact(
        vault / "apps/web/src/app/core/router.service.ts",
        [('let title = "Vaultwarden Web";', 'let title = "vwcf Web";')],
    )
    replace_exact(
        vault / "apps/web/src/app/auth/settings/two-factor/two-factor-setup-authenticator.component.ts",
        [
            ('"otpauth://totp/Vaultwarden:"', '"otpauth://totp/vwcf:"'),
            ('"&issuer=Vaultwarden"', '"&issuer=vwcf"'),
        ],
    )
    replace_exact(
        vault / "apps/web/src/app/layouts/header/account-menu.component.html",
        [("https://github.com/dani-garcia/vaultwarden", "https://github.com/vwcf/vwcf")],
    )

    disclaimer = (
        "A modified version of the Bitwarden&reg; Web Vault for vwcf (a port of Vaultwarden to "
        "Cloudflare Workers).<br />\n"
        "    vwcf is not associated with Bitwarden&reg;, Vaultwarden, or Cloudflare."
    )
    for rel in [
        "apps/web/src/app/layouts/frontend-layout.component.html",
        "libs/components/src/anon-layout/anon-layout.component.html",
    ]:
        p = vault / rel
        text = p.read_text(encoding="utf-8")
        if "Vaultwarden Web" not in text:
            raise RuntimeError(f"Expected 'Vaultwarden Web' in {p}")
        text = text.replace("Vaultwarden Web", "vwcf Web")
        new_text, count = re.subn(
            r'(<div bitTypography="helper" id="vw-disclaimer">).*?(</div>)',
            lambda m: f"{m.group(1)}\n    {disclaimer}\n  {m.group(2)}",
            text,
            flags=re.S,
        )
        if count != 1:
            raise RuntimeError(f"Expected exactly 1 #vw-disclaimer block in {p}, found {count}")
        p.write_text(new_text, encoding="utf-8")


def main() -> None:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <web-vault-dir>", file=sys.stderr)
        sys.exit(2)
    vault = Path(sys.argv[1]).resolve()
    paths = load_glyph_paths()
    rebrand_images(vault, paths)
    rebrand_strings(vault)
    print(f"Rebranded {vault} for vwcf.")


if __name__ == "__main__":
    main()
