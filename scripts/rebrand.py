#!/usr/bin/env python3
"""Rebrand a vaultwarden/vw_web_builds checkout for vwcf.

Generates all SVG, PNG, and ICO brand assets from resources/vwcf-logo.svg,
rebrands UI strings and locales from Bitwarden/Vaultwarden to vwcf, and
disables Bitwarden onboarding / getting-started interstitials and checklists.
"""

from __future__ import annotations

from collections.abc import Callable
import io
import json
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

import resvg_py
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
LOGO_SVG = REPO_ROOT / "resources" / "vwcf-logo.svg"
LOGO_WIDE_SVG = REPO_ROOT / "resources" / "vwcf-logo-wide.svg"

# Locale keys that intentionally name external Bitwarden client apps, browser
# extensions, CLI, Authenticator, Directory Connector, Fill Assist rules, or
# Bitwarden cloud license sync. All other locale keys mentioning Bitwarden are
# rebranded to vwcf.
KEEP_BITWARDEN_LOCALE_KEYS = {
    "aiCoachmarkHelpMembersDescription",
    "alreadyHaveSubscriptionSelfHostedMessage",
    "alreadyHaveSubscriptionSelfHostedMessageV2",
    "alreadyHaveSubscriptionSelfHostedMessageV3",
    "authenticatorAppDescV2",
    "autoConfirmExtension1",
    "autoConfirmExtensionOpened",
    "automaticBillingSyncDesc",
    "bitwardenExtensionInstalled",
    "bitwardenExtensionIsInstalled",
    "bwdc",
    "bwdcDesc",
    "doNotHaveExtension",
    "extensionPromptBody",
    "extensionPromptImageAlt",
    "externalIdDesc",
    "fillAssistRuleSourceDefaultDesc",
    "inactive2faReportDesc",
    "licenseAndBillingManagementDesc",
    "logBackInOthersToo",
    "loginWithDeviceEnabledNote",
    "membersAreAutomaticallyNotified",
    "membersWillReceiveSecurityTask",
    "openBitwardenExtension",
    "openExtensionFromToolbarPart1",
    "openedExtensionViewAtRiskPasswords",
    "openingExtension",
    "openingExtensionError",
    "sessionTimeoutSuppressedByConnectedDevice",
    "setupExtensionContentAlt",
    "setupExtensionPageDescription",
    "twoFactorU2fWarning",
    "twoFactorYubikeyWarning",
    "twoStepContinueToBitwardenUrlDesc",
    "twoStepContinueToBitwardenUrlTitle",
    "updateEncryptionKeyWarning",
    "userApiKeyDesc",
}


def load_glyph_paths(svg_path: Path) -> list[str]:
    root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
    ns = {"svg": "http://www.w3.org/2000/svg"}
    paths = [el.attrib["d"] for el in root.findall(".//svg:path", ns)]
    if not paths:
        raise RuntimeError(f"No <path> elements found in {svg_path}")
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
    src_box: tuple[float, float, float, float] = (36.0, 0.0, 204.0, 80.0),
) -> str:
    # Fit the source box (x, y, w, h) into the target width x height box preserving aspect ratio.
    sx, sy, sw, sh = src_box
    scale = min(width / sw, height / sh)
    rendered_w = sw * scale
    cx = (width / 2.0) if align == "center" else (rendered_w / 2.0)
    cy = height / 2.0
    src_cx = sx + sw / 2.0
    src_cy = sy + sh / 2.0
    transform = f"translate({cx:.2f}, {cy:.2f}) scale({scale:.4f}) translate({-src_cx:.2f}, {-src_cy:.2f})"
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
    path.write_text(text, encoding="utf-8", newline="\n")


def replace_regex(
    path: Path,
    pattern: str,
    replacement: str | Callable[[re.Match[str]], str],
    *,
    flags: int = 0,
) -> None:
    if not path.exists():
        raise FileNotFoundError(f"Expected upstream file missing: {path}")
    text = path.read_text(encoding="utf-8")
    new_text, count = re.subn(pattern, replacement, text, flags=flags)
    if count != 1:
        raise RuntimeError(f"Expected 1 match for pattern in {path}, found {count}:\n{pattern}")
    path.write_text(new_text, encoding="utf-8", newline="\n")


def rebrand_images(vault: Path, square_paths: list[str], wide_paths: list[str]) -> None:
    web_src = vault / "apps" / "web" / "src"
    images = web_src / "images"
    icons = images / "icons"

    # Raster icons on solid white square (clean on both light and dark browser/OS surfaces)
    icon_light_bg_svg = make_square_svg(square_paths, fill="#111111", bg="#ffffff", title=None)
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
        make_square_svg(square_paths, fill="#000000", title="vwcf"),
        encoding="utf-8",
        newline="\n",
    )

    # Transparent monochrome square icons
    icon_dark_svg = make_square_svg(square_paths, fill="#111111", title="vwcf")
    icon_white_svg = make_square_svg(square_paths, fill="#ffffff", title="vwcf")
    (images / "icon-dark.png").write_bytes(render_png(icon_dark_svg, 128, 128))
    (images / "icon-white.png").write_bytes(render_png(icon_white_svg, 128, 128))
    (images / "icon-white.svg").write_text(icon_white_svg, encoding="utf-8", newline="\n")

    bw_vertical = images / "integrations" / "bitwarden-vertical-blue.svg"
    if bw_vertical.exists():
        bw_vertical.write_text(icon_dark_svg, encoding="utf-8", newline="\n")

    # Wide horizontal wordmark assets (used by loading splash, login header & sidebar)
    logo_dark_svg = make_wide_svg(wide_paths, width=290, height=60, align="left", fill="#111111")
    logo_white_svg = make_wide_svg(wide_paths, width=290, height=60, align="left", fill="#ffffff")
    (images / "logo.svg").write_text(logo_dark_svg, encoding="utf-8", newline="\n")
    (images / "logo-white.svg").write_text(logo_white_svg, encoding="utf-8", newline="\n")
    (images / "logo-dark@2x.png").write_bytes(render_png(logo_dark_svg, 580, 120))
    (images / "logo-white@2x.png").write_bytes(render_png(logo_white_svg, 580, 120))

    # Inline Angular SVG components in libs/assets/src/svg/svgs/
    svgs_dir = vault / "libs" / "assets" / "src" / "svg" / "svgs"

    # Collapsed sidebar & compact icon slots keep the stacked 2x2 square VW / CF mark
    shield_svg = make_wide_svg(
        square_paths,
        width=60,
        height=60,
        align="center",
        css_class="tw-fill-fg-nav",
        src_box=(70.0, 70.0, 140.0, 140.0),
    )
    (svgs_dir / "shield.ts").write_text(
        f'import {{ svg }} from "../svg";\n\nconst BitwardenShield = svg`\n{shield_svg}`;\n\nexport {{ BitwardenShield }};\n',
        encoding="utf-8",
        newline="\n",
    )

    bw_icon_svg = make_square_svg(square_paths, css_class="tw-fill-text-main", size=20)
    (svgs_dir / "bitwarden-icon.ts").write_text(
        f'import {{ svg }} from "../svg";\n\nexport const BitwardenIcon = svg`\n{bw_icon_svg}`;\n',
        encoding="utf-8",
        newline="\n",
    )

    # Wide header & expanded sidebar slots use the horizontal V W C F wordmark
    login_svg = make_wide_svg(wide_paths, width=290, height=60, align="left", css_class="tw-fill-marketing-logo")
    (svgs_dir / "bitwarden-logo.icon.ts").write_text(
        f'import {{ svg }} from "../svg";\n\nexport const BitwardenLogo = svg`\n{login_svg}`;\n',
        encoding="utf-8",
        newline="\n",
    )
    (svgs_dir / "bitwarden-logo-beta.icon.ts").write_text(
        f'import {{ svg }} from "../svg";\n\nexport const BitwardenLogoBeta = svg`\n{login_svg}`;\n',
        encoding="utf-8",
        newline="\n",
    )

    side_nav_svg = make_wide_svg(
        wide_paths,
        width=153,
        height=24,
        align="left",
        css_class="tw-fill-fg-nav",
        src_box=(38.0, 12.0, 200.0, 56.0),
    )
    (svgs_dir / "side-nav-logo.ts").write_text(
        f'import {{ svg }} from "../svg";\n\nconst SideNavLogo = svg`\n{side_nav_svg}`;\n\nexport {{ SideNavLogo }};\n',
        encoding="utf-8",
        newline="\n",
    )
    (svgs_dir / "side-nav-logo-beta.ts").write_text(
        f'import {{ svg }} from "../svg";\n\nconst SideNavLogoBeta = svg`\n{side_nav_svg}`;\n\nexport {{ SideNavLogoBeta }};\n',
        encoding="utf-8",
        newline="\n",
    )

    nav_svg = make_wide_svg(wide_paths, width=800, height=200, align="left", css_class="tw-fill-fg-nav")
    for filename, export_name in [
        ("password-manager.ts", "PasswordManagerLogo"),
        ("admin-console.ts", "AdminConsoleLogo"),
        ("provider-portal.ts", "ProviderPortalLogo"),
        ("secrets-manager.ts", "SecretsManagerLogo"),
        ("business-unit-portal.ts", "BusinessUnitPortalLogo"),
    ]:
        (svgs_dir / filename).write_text(
            f'import {{ svg }} from "../svg";\n\nconst {export_name} = svg`\n{nav_svg}`;\n\nexport default {export_name};\n',
            encoding="utf-8",
            newline="\n",
        )

    secrets_manager_alt = svgs_dir / "secrets-manager-alt.ts"
    if secrets_manager_alt.exists():
        secrets_manager_alt.write_text(
            f'import {{ svg }} from "../svg";\n\nexport const SecretsManagerAlt = svg`\n{nav_svg}`;\n',
            encoding="utf-8",
            newline="\n",
        )


def rebrand_locales(vault: Path) -> None:
    locales_dir = vault / "apps" / "web" / "src" / "locales"
    locale_files = sorted(locales_dir.glob("*/messages.json"))
    if not locale_files:
        raise RuntimeError(f"No locale files found under {locales_dir}")

    for path in locale_files:
        data = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for key, entry in data.items():
            if key in KEEP_BITWARDEN_LOCALE_KEYS:
                continue
            msg = entry.get("message")
            if not isinstance(msg, str):
                continue
            updated = msg
            updated = updated.replace("user@bitwarden.com", "user@example.com")
            updated = updated.replace("bitwarden.company.com", "vwcf.company.com")
            updated = re.sub(r"(?<![A-Za-z0-9_])[Bb]itwarden(?![A-Za-z0-9_])", "vwcf", updated)
            if updated != msg:
                entry["message"] = updated
                changed = True
        if changed:
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def rebrand_strings(vault: Path) -> None:
    replace_exact(
        vault / "apps/web/src/index.html",
        [
            ("<title page-title>Vaultwarden Web</title>", "<title page-title>vwcf Web</title>"),
            ('alt="Vaultwarden"', 'alt="vwcf"'),
            ('<meta name="theme-color" content="#175DDC" />', '<meta name="theme-color" content="#111111" />'),
            ('color="#175DDC"', 'color="#111111"'),
        ],
    )
    replace_exact(
        vault / "apps/web/src/404.html",
        [
            ("<title>Page not found | Bitwarden Web vault</title>", "<title>Page not found | vwcf Web</title>"),
            ('color="#175DDC"', 'color="#111111"'),
            ('alt="Bitwarden"', 'alt="vwcf"'),
            ('href="https://bitwarden.com/help/"', 'href="https://github.com/vwcf/vwcf"'),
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
    replace_exact(
        vault / "apps/web/src/app/auth/verify-email-token.component.html",
        [('alt="Bitwarden"', 'alt="vwcf"')],
    )
    replace_exact(
        vault / "apps/web/src/app/auth/organization-invite/accept-org-direct-invite.component.html",
        [('alt="Bitwarden"', 'alt="vwcf"')],
    )

    connector_replacements = [
        (
            "apps/web/src/connectors/duo-redirect.html",
            [
                ("<title>Bitwarden Duo Redirect Connector</title>", "<title>vwcf Duo Redirect Connector</title>"),
                ('alt="Vaultwarden"', 'alt="vwcf"'),
            ],
        ),
        (
            "apps/web/src/connectors/redirect.html",
            [
                ("<title>Bitwarden Web vault</title>", "<title>vwcf Web</title>"),
                ('alt="Bitwarden"', 'alt="vwcf"'),
            ],
        ),
        (
            "apps/web/src/connectors/platform/proxy-cookie-redirect.html",
            [
                ("<title>Bitwarden Web vault</title>", "<title>vwcf Web</title>"),
                ('alt="Bitwarden"', 'alt="vwcf"'),
            ],
        ),
        (
            "apps/web/src/connectors/sso.html",
            [
                ("<title>Bitwarden</title>", "<title>vwcf</title>"),
                ('alt="Bitwarden"', 'alt="vwcf"'),
            ],
        ),
        (
            "apps/web/src/connectors/webauthn.html",
            [("<title>Bitwarden WebAuthn Connector</title>", "<title>vwcf WebAuthn Connector</title>")],
        ),
        (
            "apps/web/src/connectors/webauthn-fallback.html",
            [
                ("<title>Bitwarden WebAuthn Connector</title>", "<title>vwcf WebAuthn Connector</title>"),
                ('alt="Bitwarden"', 'alt="vwcf"'),
            ],
        ),
        (
            "apps/web/src/connectors/webauthn-mobile.html",
            [
                ("<title>Bitwarden WebAuthn Connector</title>", "<title>vwcf WebAuthn Connector</title>"),
                ('alt="Bitwarden"', 'alt="vwcf"'),
            ],
        ),
    ]
    for rel, pairs in connector_replacements:
        replace_exact(vault / rel, pairs)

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

    rebrand_locales(vault)


def rebrand_ui(vault: Path) -> None:
    # 1. Disable the in-vault "Get started with your vault" onboarding checklist.
    replace_exact(
        vault / "apps/web/src/app/vault/individual-vault/vault-onboarding/vault-onboarding.component.ts",
        [
            (
                "  async ngOnInit() {\n    await this.setOnboardingTasks();",
                "  async ngOnInit() {\n    // Onboarding checklist disabled in vwcf.\n    return;\n    await this.setOnboardingTasks();",
            )
        ],
    )

    # 2. Disable the post-signup redirect to #/setup-extension ("Getting started with Bitwarden").
    replace_exact(
        vault / "apps/web/src/app/vault/guards/setup-extension-redirect.guard.ts",
        [
            (
                "export const setupExtensionRedirectGuard: CanActivateFn = async () => {\n  const router = inject(Router);",
                "export const setupExtensionRedirectGuard: CanActivateFn = async () => {\n  return true;\n  const router = inject(Router);",
            )
        ],
    )
    replace_exact(
        vault / "apps/web/src/app/vault/components/setup-extension/setup-extension.component.ts",
        [
            (
                "  async ngOnInit() {\n",
                '  async ngOnInit() {\n    await this.router.navigate(["/vault"]);\n    return;\n',
            )
        ],
    )

    # 3. Disable Bitwarden welcome dialog, "new look" dialog, extension prompt, and upgrade upsell modals.
    replace_regex(
        vault / "apps/web/src/app/vault/services/web-vault-prompt.service.ts",
        r"    const serverSettings = await firstValueFrom\(this\.configService\.serverSettings\$\);\n"
        r"    if \(serverSettings\?\.suppressOnboardingInterstitials\) \{\n"
        r"(?:      [^\n]+\n)*?"
        r"      return;\n"
        r"    \}",
        "    // Onboarding interstitials (welcome dialog, tour, extension prompt, upgrade upsell) are disabled in vwcf.\n"
        "    return;",
    )

    # 4. Hide the Bitwarden product switcher button when only one product (Password Manager) is active.
    replace_regex(
        vault / "apps/web/src/app/layouts/product-switcher/product-switcher.component.html",
        r'<button\n((?:  [^\n]+\n)+?)  \*ngIf="products\$ \| async"\n></button>',
        lambda m: (
            '<ng-container *ngIf="products$ | async as products">\n'
            '  <button\n'
            '    *ngIf="products.bento.length > 1"\n'
            + "".join(f"  {line}\n" for line in m.group(1).splitlines())
            + '  ></button>\n'
            '</ng-container>'
        ),
    )

    # 5. Tighten default sidebar width and logo sizing to fit the V W C F wordmark cleanly.
    replace_exact(
        vault / "libs/components/src/navigation/side-nav-width.service.ts",
        [
            (
                "export const SIDE_NAV_WIDTH_BOUNDS = Object.freeze({\n"
                "  min: 15, // 240px\n"
                "  max: 37.5, // 600px\n"
                "  default: 18.5, // 296px\n"
                "});",
                "export const SIDE_NAV_WIDTH_BOUNDS = Object.freeze({\n"
                "  min: 12.5, // 200px\n"
                "  max: 37.5, // 600px\n"
                "  default: 14, // 224px\n"
                "});",
            )
        ],
    )
    replace_exact(
        vault / "libs/components/src/navigation/nav-logo.component.html",
        [
            (
                "tw-h-[73px] [&_svg]:tw-absolute [&_svg]:tw-inset-[.6875rem] [&_svg]:tw-w-[200px]",
                "tw-h-[60px] [&_svg]:tw-absolute [&_svg]:tw-inset-[.6875rem] [&_svg]:tw-w-[160px]",
            )
        ],
    )


def main() -> None:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <web-vault-dir>", file=sys.stderr)
        sys.exit(2)
    vault = Path(sys.argv[1]).resolve()
    square_paths = load_glyph_paths(LOGO_SVG)
    wide_paths = load_glyph_paths(LOGO_WIDE_SVG)
    rebrand_images(vault, square_paths, wide_paths)
    rebrand_strings(vault)
    rebrand_ui(vault)
    print(f"Rebranded {vault} for vwcf.")


if __name__ == "__main__":
    main()
