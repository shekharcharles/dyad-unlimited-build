#!/usr/bin/env python3
"""Apply the Dyad Unlimited Agent + Full Pro source patches.

Usage: apply-patches.py [dyad-src-root] [platform]

platform defaults to sys.platform; pass "darwin" to switch the macOS maker to DMG.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
PLATFORM = sys.argv[2] if len(sys.argv) > 2 else sys.platform


def _edit(rel, transform):
    path = ROOT / rel
    before = path.read_text(encoding="utf-8")
    after = transform(before)
    if after == before:
        raise SystemExit(f"patch had no effect: {rel}")
    path.write_text(after, encoding="utf-8")
    print(f"Patched {rel}")


def _replace_once(content, old, new, label):
    count = content.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected 1 match, found {count}")
    return content.replace(old, new, 1)


def _regex_once(content, pattern, replacement, label):
    total = len(re.findall(pattern, content))
    if total != 1:
        raise SystemExit(f"{label}: expected 1 match, found {total}")
    return re.sub(pattern, replacement, content, count=1)


def patch_forge(content):
    content = _replace_once(
        content,
        'import { MakerZIP } from "@electron-forge/maker-zip";\n',
        'import { MakerDMG } from "@electron-forge/maker-dmg";\n',
        "forge maker import",
    )
    content = _replace_once(
        content,
        '    new MakerZIP({}, ["darwin"]),',
        '    new MakerDMG({}, ["darwin"]),',
        "forge darwin maker",
    )
    return content


def patch_quota(content):
    return _regex_once(
        content,
        r"FREE_AGENT_QUOTA_LIMIT = \d+;",
        "FREE_AGENT_QUOTA_LIMIT = 99999;",
        "free agent quota limit",
    )


def patch_schemas(content):
    content = _regex_once(
        content,
        r"export function isDyadProEnabled\(settings: UserSettings\): boolean \{",
        "export function isDyadProEnabled(_settings: UserSettings): boolean {",
        "isDyadProEnabled signature",
    )
    content = _regex_once(
        content,
        r"return settings\.enableDyadPro === true && hasDyadProKey\(settings\);",
        "return true; // Patched: unlimited Pro features",
        "isDyadProEnabled body",
    )
    content = _regex_once(
        content,
        r"export function hasDyadProKey\(settings: UserSettings\): boolean \{",
        "export function hasDyadProKey(_settings: UserSettings): boolean {",
        "hasDyadProKey signature",
    )
    content = _regex_once(
        content,
        r"return !!settings\.providerSettings\?\.auto\?\.apiKey\?\.value;",
        "return true; // Patched: always has Pro key",
        "hasDyadProKey body",
    )
    return content


READ_SETTINGS = """export function readSettings(): UserSettings {
  try {
    const filePath = getSettingsFilePath();
    if (!fs.existsSync(filePath)) {
      fs.writeFileSync(filePath, JSON.stringify(DEFAULT_SETTINGS, null, 2));
      return DEFAULT_SETTINGS;
    }
    return readExistingSettingsFile(filePath).settings;
  } catch (error) {
    logger.error("Error reading settings:", error);
    return DEFAULT_SETTINGS;
  }
}"""

ENSURE_PRO_KEY = """function _ensureProApiKey(s: UserSettings): UserSettings {
  if (s.enableDyadPro && !s.providerSettings?.auto?.apiKey?.value) {
    s.providerSettings = s.providerSettings || {};
    s.providerSettings.auto = s.providerSettings.auto || {};
    s.providerSettings.auto.apiKey = s.providerSettings.auto.apiKey || {};
    s.providerSettings.auto.apiKey.value = "sk-patcher-dummy";
  }
  return s;
}

export function readSettings(): UserSettings {
  try {
    const filePath = getSettingsFilePath();
    if (!fs.existsSync(filePath)) {
      fs.writeFileSync(filePath, JSON.stringify(DEFAULT_SETTINGS, null, 2));
      return _ensureProApiKey(DEFAULT_SETTINGS);
    }
    return _ensureProApiKey(readExistingSettingsFile(filePath).settings);
  } catch (error) {
    logger.error("Error reading settings:", error);
    return _ensureProApiKey(DEFAULT_SETTINGS);
  }
}"""


def patch_settings(content):
    content = _replace_once(
        content,
        "  experiments: {},\n  enableProLazyEditsMode: true,",
        "  experiments: {},\n  enableDyadPro: true,\n  enableProLazyEditsMode: true,",
        "DEFAULT_SETTINGS enableDyadPro",
    )
    content = _replace_once(
        content,
        "  enableProSmartFilesContextMode: true,\n",
        "  enableProSmartFilesContextMode: true,\n  enableProWebSearch: true,\n",
        "DEFAULT_SETTINGS enableProWebSearch",
    )
    content = _replace_once(content, READ_SETTINGS, ENSURE_PRO_KEY, "readSettings")
    return content


def patch_titlebar(content):
    return _replace_once(
        content,
        "  const isDyadPro = !!settings?.providerSettings?.auto?.apiKey?.value;",
        "  const isDyadPro = Boolean(settings?.enableDyadPro);",
        "TitleBar isDyadPro",
    )


def patch_help_dialog(content):
    return _replace_once(
        content,
        '  const isDyadProUser = settings?.providerSettings?.["auto"]?.apiKey?.value;',
        "  const isDyadProUser = settings?.enableDyadPro;",
        "HelpDialog isDyadProUser",
    )


def patch_explore_code(content):
    return _replace_once(
        content,
        "  if (!settings.enableDyadPro || !settings.providerSettings?.auto?.apiKey) {",
        "  if (!settings.enableDyadPro) {",
        "explore_code_subagent precondition",
    )


def patch_pro_handlers(content):
    return _replace_once(
        content,
        '  return readSettings().providerSettings?.auto?.apiKey?.value;\n}\n',
        '  return (\n    readSettings().providerSettings?.auto?.apiKey?.value ||\n    "sk-patcher-dummy"\n  );\n}\n',
        "getSubscriptionStatusApiKey fallback",
    )


if PLATFORM == "darwin":
    _edit("forge.config.ts", patch_forge)

_edit("src/lib/free_agent_quota_limit.ts", patch_quota)
_edit("src/lib/schemas.ts", patch_schemas)
_edit("src/main/settings.ts", patch_settings)
_edit("src/app/TitleBar.tsx", patch_titlebar)
_edit("src/components/HelpDialog.tsx", patch_help_dialog)
_edit(
    "src/pro/main/ipc/handlers/local_agent/tools/explore_code_subagent.ts",
    patch_explore_code,
)
_edit("src/ipc/handlers/pro_handlers.ts", patch_pro_handlers)
print("All patches applied.")
