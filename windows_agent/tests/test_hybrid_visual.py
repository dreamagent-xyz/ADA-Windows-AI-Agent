"""Comprehensive integration and unit tests for:
1. Hindi/Hinglish-to-English translation & entity preservation
2. Strictly English response enforcement (text and TTS)
3. DPI-aware visual screen capture (full desktop, window, crop)
4. Local Windows OCR text recognition & coordinate mapping
5. Intelligent hybrid control (Native UIA with automatic visual OCR fallback)
6. Mouse simulation (clicks, double-clicks, drag-and-drop)
"""

import os
import pytest
from PIL import Image, ImageDraw

from src.core.translator import CommandTranslator
from src.os_control.visual_engine import VisualEngine
from src.os_control.tools import ToolRegistry
from src.voice.tts import TextToSpeechEngine


# ---------------- 1. Hindi/Hinglish to English Processing ---------------- #

def test_hindi_devanagari_translation():
    inputs = [
        ("मैं चाहता हूं कि तुम मेरे लिए वीएलसी मीडिया प्लेयर को ओपन करो", "VLC media player"),
        ("आई वांट यू टू ओपन वीएलसी मीडिया प्लेयर एप", "VLC media player"),
        ("आई वांट यू टू ओपन व्हाट्सएप एंड सर्च फॉर घर ग ह ए आर इन इंग्लिश देन सेंड मैसेज हेलो", "WhatsApp"),
        ("कृपया कैलकुलेटर चालू करो", "Calculator"),
        ("नोटपैड खोल दो", "Notepad"),
        ("गूगल क्रोम में सर्च करो", "Google Chrome"),
        ("स्क्रीनशॉट लो", "Screenshot"),
    ]
    for inp, expected_entity in inputs:
        res = CommandTranslator.translate_to_english(inp)
        assert res.detected_language == "hi"
        assert res.is_translated is True
        assert expected_entity.lower() in res.translated_text.lower()
        # Verify first character is capitalized
        assert res.translated_text[0].isupper()


def test_hinglish_translation():
    inputs = [
        ("vlc media player open kar do", "Vlc media player"),
        ("calculator chalu karo", "Calculator"),
        ("notepad me hello type karo", "notepad"),
        ("screenshot le lo", "screenshot"),
        ("settings band kar do", "close"),
    ]
    for inp, expected_token in inputs:
        res = CommandTranslator.translate_to_english(inp)
        assert res.detected_language == "hinglish"
        assert res.is_translated is True
        assert expected_token.lower() in res.translated_text.lower()


def test_english_passthrough():
    english_cmd = "Please launch VLC media player and maximize the window."
    res = CommandTranslator.translate_to_english(english_cmd)
    assert res.detected_language == "en"
    assert res.is_translated is False
    assert res.translated_text == english_cmd


# ---------------- 2. English-Only Response Enforcement ---------------- #

def test_english_only_response_guard():
    # If model ever outputs Devanagari, it must be converted to English
    hindi_output = "मैंने आपके लिए VLC मीडिया प्लेयर खोल दिया है।"
    guarded = CommandTranslator.ensure_english_response(hindi_output)
    assert CommandTranslator.is_devanagari(guarded) is False
    assert "application" in guarded.lower() or "vlc" in guarded.lower() or "completed" in guarded.lower()

    # English outputs remain untouched
    english_output = "I have successfully launched VLC Media Player for you."
    assert CommandTranslator.ensure_english_response(english_output) == english_output

    # TTS strictly selects English voice
    tts = TextToSpeechEngine()
    assert tts.detect_voice(hindi_output) == tts.voice_en


# ---------------- 3. Screenshot Capture & DPI Awareness ---------------- #

def test_visual_screenshot_capture():
    visual = VisualEngine()
    data = visual.capture_screenshot_data()
    assert data["success"] is True
    assert data["width"] > 0
    assert data["height"] > 0
    assert data["base64_length"] > 0
    assert os.path.exists(data["file_path"])
    # Cleanup temp test file
    try:
        os.remove(data["file_path"])
    except OSError:
        pass


def test_visual_screenshot_crop():
    visual = VisualEngine()
    # Capture a 100x100 bounding box
    img = visual.capture_screen(bounding_box=(0, 0, 100, 100))
    assert img.size == (100, 100)


# ---------------- 4. Native Windows OCR & Coordinate Finding ---------------- #

def test_ocr_and_visual_search_on_synthetic_image():
    visual = VisualEngine()
    synthetic = Image.new("RGB", (500, 200), color="white")
    draw = ImageDraw.Draw(synthetic)
    draw.text((40, 50), "Settings and Preferences", fill="black")
    draw.text((40, 120), "VLC Media Player", fill="black")

    words = visual.ocr_screen(img=synthetic)
    assert len(words) >= 4

    # Search for single word
    matches = visual.find_text_on_screen("Preferences", img=synthetic)
    assert len(matches) > 0
    assert matches[0]["center_x"] > 0
    assert matches[0]["center_y"] > 0

    # Search for multi-word phrase
    vlc_matches = visual.find_text_on_screen("VLC Media Player", img=synthetic)
    assert len(vlc_matches) > 0
    assert "vlc" in vlc_matches[0]["matched_text"].lower()


# ---------------- 5. Intelligent Hybrid Control & Tools ---------------- #

def test_tool_registry_visual_and_hybrid_tools():
    tools = ToolRegistry()
    schemas = {s["function"]["name"]: s["function"] for s in tools.get_openai_tools()}

    # Check that all required visual & hybrid tools are registered
    expected_tools = [
        "hybrid_click",
        "capture_screenshot",
        "find_element_visually",
        "click_coordinates",
        "mouse_double_click",
        "mouse_drag_and_drop",
    ]
    for tool_name in expected_tools:
        assert tool_name in schemas, f"Missing registered tool: {tool_name}"

    # Test capture_screenshot via ToolRegistry
    res = tools.execute_tool("capture_screenshot", {})
    assert res["success"] is True
    assert res["result"]["width"] > 0

    # Test hybrid_click fallback when element is absent
    fail_res = tools.execute_tool("hybrid_click", {"query": "NonExistentRandomWidget_XYZ123"})
    assert fail_res["success"] is True  # Tool executed successfully
    assert fail_res["result"]["success"] is False  # Element not found
    assert "could not be interacted with" in fail_res["result"]["error"]


# ---------------- 6. Mouse Visual Simulation ---------------- #

def test_mouse_drag_and_coordinates():
    visual = VisualEngine()
    # Click coordinates (safe screen corner)
    click_res = visual.click_coordinates(50, 50, button="left")
    assert click_res["success"] is True

    # Mouse drag simulation (short distance)
    drag_ok = visual.mouse_drag(50, 50, 60, 60, duration=0.05, steps=3)
    assert drag_ok is True


# ---------------- 7. End-to-End Multi-Step Workflow ---------------- #

def test_end_to_end_hindi_workflow_execution():
    from src.core.agent import DesktopAgent
    from unittest.mock import MagicMock

    # Mock client to simulate AI model response
    mock_client = MagicMock()
    mock_client.stream_generate_content.return_value = [
        {
            "response": {
                "candidates": [{
                    "content": {
                        "parts": [
                            {"text": "I have launched VLC Media Player for you."}
                        ]
                    }
                }]
            }
        }
    ]

    agent = DesktopAgent(client=mock_client)
    user_hindi_speech = "मैं चाहता हूं कि तुम मेरे लिए वीएलसी मीडिया प्लेयर को ओपन करो"

    # Execute instruction through agent
    result = agent.execute_instruction(user_hindi_speech, voice_response=False)

    # Validate output is strictly English
    assert CommandTranslator.is_devanagari(result) is False
    assert "VLC Media Player" in result
    assert "I have launched" in result


# ---------------- 8. Google Account Connect & Auth ---------------- #

def test_google_auth_token_manager():
    from src.ai.token_manager import TokenManager
    tm = TokenManager(auto_refresh_loop=False)
    # Check that TokenManager correctly reads current or potential state
    assert hasattr(tm, "start_browser_login")
    assert hasattr(tm, "logout")

