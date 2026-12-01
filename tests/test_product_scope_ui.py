"""Product-scope UI contract: the default surface stays conversation-first."""
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "src" / "mia" / "assistant.html"


def test_advanced_navigation_is_collapsed_by_default_and_preserves_routes():
    source = SOURCE.read_text(encoding="utf-8")
    assert '<details class="advanced-disclosure advanced-nav">' in source
    for route in ("/identity", "/companion", "/owner-auth", "/", "/code-graph", "/knowledge-graph"):
        assert f'href="{route}"' in source
    assert 'id="toggleTasks"' in source


def test_memory_and_inbox_controls_are_available_but_not_in_the_primary_surface():
    source = SOURCE.read_text(encoding="utf-8")
    assert '<details class="advanced-disclosure sidebar-advanced">' in source
    assert '<details class="advanced-disclosure header-advanced">' in source
    for element_id in ("memoryRecords", "manageMemory", "purgePreview", "ntfToggle", "lifeInboxToggle"):
        assert f'id="{element_id}"' in source


def test_voice_and_message_power_controls_are_collapsed_without_removing_functionality():
    source = SOURCE.read_text(encoding="utf-8")
    assert '<details class="advanced-disclosure voice-advanced">' in source
    assert '<details class="advanced-disclosure message-options">' in source
    for element_id in ("voiceMode", "voiceLanguage", "voiceEngine", "offlineWakeStart", "offlineWakeStop", "voiceMicBadge", "offlineWakeBadge", "voiceMute", "voiceInterrupt", "mic", "taskType", "useTools", "speakReplies", "voiceChoice"):
        assert f'id="{element_id}"' in source
    advanced_voice = source.index('<details class="advanced-disclosure voice-advanced">')
    for always_visible_id in ("voiceMicBadge", "offlineWakeBadge", "voiceMute", "voiceInterrupt", "offlineWakeStop"):
        assert source.index(f'id="{always_visible_id}"') < advanced_voice


def test_first_run_local_ai_setup_uses_existing_gateway_and_never_enables_paid_inference():
    source = SOURCE.read_text(encoding="utf-8")
    for element_id in ("localSetup", "localSetupStatus", "checkOllama", "localModelPicker", "localModelSelect", "activateLocalModel"):
        assert f'id="{element_id}"' in source
    assert "https://ollama.com/download/windows" in source
    assert "'/api/gateway/models/refresh'" in source
    assert "'/api/gateway/overview'" in source
    assert "'/api/gateway/models/ollama/'" in source
    welcome_start = source.index('<div class="welcome" id="welcome">')
    welcome_end = source.index('</p></div>', welcome_start)
    setup_start = source.index('<section class="local-setup" id="localSetup"')
    assert setup_start > welcome_end
    assert "preference:10" in source
    assert "MIA_ALLOW_PAID" not in source


def test_gemini_free_tier_setup_is_optional_and_keeps_key_out_of_files():
    source = (SOURCE.parent / "gateway" / "dashboard.html").read_text(encoding="utf-8")
    assert "https://aistudio.google.com/app/apikey" in source
    assert "/api/gateway/providers/gemini/configure" in source
    assert "password" in source
    assert "credential manager" in source
    assert 'id="gemini-free-confirm"' in source
    assert "Paid inference remains off" in source
