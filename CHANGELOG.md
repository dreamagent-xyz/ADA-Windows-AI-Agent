# 📜 Changelog

All notable changes to the **ADA (Antigravity AI Desktop Agent)** project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [2.1.0] - 2026-11-11

### 🚀 Added
- **3D Interactive Robot Avatar**: Three.js WebGL procedurally animated robot floating in a translucent, frameless PySide6 overlay with customizable themes (Iron Man & Spider-Man styles).
- **Real-Time Lip Sync**: RMS audio energy streaming from Kokoro PCM chunks directly into mouth morph targets.
- **Head & Cursor Tracking**: Gaze tracking that follows cursor movements across the desktop.
- **Global Hotkey Suite**:
  - `Ctrl + 0`: Hold for push-to-talk, tap for hands-free listening with silence detection.
  - `Ctrl + Q`: Instant hide hotkey that swallows repeat keys and silences audio.
  - `Esc`: Hardware-level emergency stop that halts worker loops and keyboard injection.
- **Offline Kokoro v1.0 ONNX TTS**: High-speed neural voice generation running on CPU/DirectML (~88MB INT8 model).
- **Local OpenAI-Compatible Server**: Embedded FastAPI server on `http://127.0.0.1:8000/v1` for external IDE and script integration.
- **High-Level Skills**: Built-in support for WhatsApp message dispatch, media play/pause, volume control, and YouTube launch.

### 🛡️ Security & Performance
- **Destructive Command Guard**: Regex engine blocking hazardous filesystem and disk partition commands.
- **Windows Credential Manager Integration**: Encrypted OAuth token storage with Windows DPAPI.
- **Sub-100ms Action Latency**: Zero screenshot/OCR overhead using native accessibility trees.

---

## [2.0.0] - 2026-10-15

### 🚀 Added
- **Zero-Vision Native UI Automation Engine**: Switched from screenshot/OCR models to Windows UI Automation (`IUIAutomation`) and Win32 APIs.
- **ReAct Agent Loop**: Autonomous multi-step task execution with retries, error recovery, and context reflection.
- **Bilingual STT Pipeline**: Seamless transcription supporting Hindi (`hi-IN`) and English (`en-IN` / `en-US`).
- **React Landing & Showcase Page**: Modern Tailwind CSS website featuring interactive 3D robot stage.
- **Chunked Installer Backend**: FastAPI server handling multi-part installer delivery and telemetry.

### 🔄 Changed
- Deprecated all screenshot capture and visual grounding loops.
- Replaced slow cloud TTS with Edge-TTS and offline SAPI5 fallbacks.

---

## [1.0.0] - 2026-08-01

### 🚀 Added
- Initial proof of concept desktop automation agent on Windows.
- Basic PowerShell command execution and app launching.
- Simple tray icon interface.

