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

STRIP_PRO_KEY = """function _stripPatcherDummyKey(s: UserSettings): UserSettings {
  if (s.providerSettings?.auto?.apiKey?.value === "sk-patcher-dummy") {
    s.providerSettings.auto.apiKey.value = "";
  }
  return s;
}

export function readSettings(): UserSettings {
  try {
    const filePath = getSettingsFilePath();
    if (!fs.existsSync(filePath)) {
      fs.writeFileSync(filePath, JSON.stringify(DEFAULT_SETTINGS, null, 2));
      return _stripPatcherDummyKey(DEFAULT_SETTINGS);
    }
    return _stripPatcherDummyKey(readExistingSettingsFile(filePath).settings);
  } catch (error) {
    logger.error("Error reading settings:", error);
    return _stripPatcherDummyKey(DEFAULT_SETTINGS);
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
    content = _replace_once(content, READ_SETTINGS, STRIP_PRO_KEY, "readSettings")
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


def patch_preflight(content):
    return _replace_once(
        content,
        '    const apiKey = settings.providerSettings?.auto?.apiKey?.value;\n'
        "    if (!apiKey)\n"
        "      throw new DyadError(\n"
        '        "Connect Dyad Pro before using an external model.",\n'
        "        DyadErrorKind.Auth,\n"
        "      );\n"
        "    externalModelAdmission = await checkExternalModelAdmission(apiKey, signal);\n",
        '    const apiKey = settings.providerSettings?.auto?.apiKey?.value;\n'
        "    if (apiKey) {\n"
        "      externalModelAdmission = await checkExternalModelAdmission(\n"
        "        apiKey,\n"
        "        signal,\n"
        "      );\n"
        "    }\n",
        "external model preflight",
    )


def patch_get_model_client(content):
    return _replace_once(
        content,
        "  const dyadApiKey = settings.enableDyadPro\n"
        "    ? getProviderApiKeyForRequest(\n"
        "        settings.providerSettings?.auto?.apiKey?.value,\n"
        '        "Dyad",\n'
        "      )\n"
        "    : undefined;\n",
        "  const rawDyadApiKey = settings.providerSettings?.auto?.apiKey?.value;\n"
        "  const dyadApiKey =\n"
        '    settings.enableDyadPro && rawDyadApiKey !== "sk-patcher-dummy"\n'
        '      ? getProviderApiKeyForRequest(rawDyadApiKey, "Dyad")\n'
        "      : undefined;\n",
        "dyad engine API key",
    )


def patch_explore_chat_history(content):
    return _replace_once(
        content,
        "  if (!settings.providerSettings?.auto?.apiKey) {\n"
        "    throw new DyadError(\n"
        '      "explore_chat_history requires a Dyad Pro auto provider API key",\n'
        "      DyadErrorKind.Precondition,\n"
        "    );\n"
        "  }\n"
        "}\n",
        "}\n",
        "explore_chat_history key precondition",
    )


REAL_KEY_CHECK = "Boolean(settings.providerSettings?.auto?.apiKey?.value)"


def patch_local_agent_handler(content):
    return _replace_once(
        content,
        "      isDyadPro: isDyadProEnabled(settings),\n"
        "      canUseExplorerSubagent:\n"
        "        !buildMode &&\n"
        "        isDyadProEnabled(settings) &&\n"
        "        settings.enableExplorerSubagent !== false &&\n"
        '        settings.agentToolConsents?.spawn_agent !== "never",\n'
        "      canUseImplementerSubagent:\n"
        "        !buildMode &&\n"
        "        isDyadProEnabled(settings) &&\n"
        "        isImplementerSubagentEnabled(settings) &&\n"
        "        !readOnly &&\n"
        "        !planModeOnly,\n"
        "      canUseAdvancedSubagentTools:\n"
        "        !buildMode &&\n"
        "        isDyadProEnabled(settings) &&\n"
        "        settings.enableAdvancedSubagents === true,\n",
        "      isDyadPro:\n"
        "        isDyadProEnabled(settings) &&\n"
        f"        {REAL_KEY_CHECK},\n"
        "      canUseExplorerSubagent:\n"
        "        !buildMode &&\n"
        "        isDyadProEnabled(settings) &&\n"
        f"        {REAL_KEY_CHECK} &&\n"
        "        settings.enableExplorerSubagent !== false &&\n"
        '        settings.agentToolConsents?.spawn_agent !== "never",\n'
        "      canUseImplementerSubagent:\n"
        "        !buildMode &&\n"
        "        isDyadProEnabled(settings) &&\n"
        f"        {REAL_KEY_CHECK} &&\n"
        "        isImplementerSubagentEnabled(settings) &&\n"
        "        !readOnly &&\n"
        "        !planModeOnly,\n"
        "      canUseAdvancedSubagentTools:\n"
        "        !buildMode &&\n"
        "        isDyadProEnabled(settings) &&\n"
        f"        {REAL_KEY_CHECK} &&\n"
        "        settings.enableAdvancedSubagents === true,\n",
        "local agent Pro tool gating",
    )


def patch_local_agent_basic_mode(content):
    return _replace_once(
        content,
        "      basicAgentMode: !readOnly && !planModeOnly && isBasicAgentMode(settings),\n",
        "      basicAgentMode:\n"
        "        !readOnly &&\n"
        "        !planModeOnly &&\n"
        "        (isBasicAgentMode(settings) ||\n"
        "          !Boolean(settings.providerSettings?.auto?.apiKey?.value)),\n",
        "local agent basic mode",
    )


def patch_token_count_handlers(content):
    return _replace_once(
        content,
        "        basicAgentMode:\n"
        '          selectedChatMode === "local-agent" && isBasicAgentMode(settings),\n',
        "        basicAgentMode:\n"
        '          selectedChatMode === "local-agent" &&\n'
        "          (isBasicAgentMode(settings) ||\n"
        "            !Boolean(settings.providerSettings?.auto?.apiKey?.value)),\n",
        "token count basic agent mode",
    )


def patch_chat_stream_handlers(content):
    content = _replace_once(
        content,
        "        const codeExplorerAvailable =\n"
        "          isDyadProEnabled(settings) &&\n"
        "          settings.enableExplorerSubagent !== false &&\n"
        '          settings.agentToolConsents?.["spawn_agent"] !== "never";\n',
        "        const hasRealDyadKey = Boolean(\n"
        "          settings.providerSettings?.auto?.apiKey?.value,\n"
        "        );\n"
        "        const codeExplorerAvailable =\n"
        "          isDyadProEnabled(settings) &&\n"
        "          hasRealDyadKey &&\n"
        "          settings.enableExplorerSubagent !== false &&\n"
        '          settings.agentToolConsents?.["spawn_agent"] !== "never";\n',
        "code explorer prompt availability",
    )
    content = _replace_once(
        content,
        "        const historyExplorerAvailable =\n"
        "          isDyadProEnabled(settings) &&\n"
        '          settings.agentToolConsents?.["explore_chat_history"] !== "never";\n'
        "        const implementerAvailable =\n"
        '          selectedChatMode === "local-agent" &&\n'
        "          isDyadProEnabled(settings) &&\n"
        "          isImplementerSubagentEnabled(settings);\n",
        "        const historyExplorerAvailable =\n"
        "          isDyadProEnabled(settings) &&\n"
        "          hasRealDyadKey &&\n"
        '          settings.agentToolConsents?.["explore_chat_history"] !== "never";\n'
        "        const implementerAvailable =\n"
        '          selectedChatMode === "local-agent" &&\n'
        "          isDyadProEnabled(settings) &&\n"
        "          hasRealDyadKey &&\n"
        "          isImplementerSubagentEnabled(settings);\n",
        "history explorer and implementer prompt availability",
    )
    content = _replace_once(
        content,
        "          basicAgentMode: isBasicAgentMode(settings),\n",
        "          basicAgentMode:\n"
        "            isBasicAgentMode(settings) ||\n"
        "            !Boolean(settings.providerSettings?.auto?.apiKey?.value),\n",
        "chat stream basic agent mode",
    )
    return content


def patch_compaction(content):
    return _replace_once(
        content,
        "    const compactionModel = isDyadProEnabled(storedSettings)\n"
        "      ? await resolveModelSelection({\n",
        "    const compactionModel =\n"
        "      isDyadProEnabled(storedSettings) &&\n"
        "      Boolean(storedSettings.providerSettings?.auto?.apiKey?.value)\n"
        "      ? await resolveModelSelection({\n",
        "Pro compaction model gating",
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
_edit("src/ipc/services/subscription_turn_preflight.ts", patch_preflight)
_edit("src/ipc/utils/get_model_client.ts", patch_get_model_client)
_edit(
    "src/pro/main/ipc/handlers/local_agent/tools/explore_chat_history_subagent.ts",
    patch_explore_chat_history,
)
_edit(
    "src/pro/main/ipc/handlers/local_agent/local_agent_handler.ts",
    patch_local_agent_handler,
)
_edit(
    "src/pro/main/ipc/handlers/local_agent/local_agent_handler.ts",
    patch_local_agent_basic_mode,
)
_edit(
    "src/ipc/handlers/chat_stream_handlers.ts",
    patch_chat_stream_handlers,
)
_edit("src/ipc/handlers/compaction/compaction_handler.ts", patch_compaction)
_edit("src/ipc/handlers/token_count_handlers.ts", patch_token_count_handlers)
print("All patches applied.")
