# ✨ ADA Features & Capability Matrix

The **Antigravity AI Desktop Agent (ADA)** provides a complete suite of autonomous desktop capabilities designed specifically for modern Windows 10 and 11 environments.

---

## 🚀 Core Features Overview

| Feature | Description | Primary Engine |
|---|---|---|
| **Zero-Vision OS Control** | Operates apps, controls buttons, and types text using native Windows accessibility trees instead of screenshots or OCR. | Windows UI Automation (`IUIAutomation`), Win32 APIs |
| **3D Robot Companion** | Interactive, customizable 3D anime robot avatar floating seamlessly on your desktop. | Three.js WebGL, PySide6 Frameless Overlay |
| **Bilingual Voice Engine** | Real-time voice interaction with seamless script detection for English and Hindi. | Kokoro v1.0 ONNX, Edge-TTS, SAPI5 |
| **Global Push-to-Talk** | Instant system-wide voice activation via `Ctrl+0` without opening or focusing a window. | Low-Level Win32 Keyboard Hook (`WH_KEYBOARD_LL`) |
| **Instant Hide & Silence** | Hit `Ctrl+Q` to immediately hide the avatar and stop all audio playback. | Win32 Hotkey Hook |
| **Emergency Kill-Switch** | Hit `Esc` at any time to abort running commands, stop synthesized speech, and freeze inputs. | Global Key Interceptor |
| **One-Shot Task Routing** | Fast-path routing executes common requests (e.g. WhatsApp, Spotify, volume, app launch) in a single turn. | Intent Classifier & High-Level Skills Registry |
| **Multi-Step ReAct Agent** | Chains multi-action plans across diverse desktop applications with error recovery and retries. | ReAct Orchestrator & Tool Registry |
| **Local OpenAI API Server** | Built-in local HTTP endpoint (`http://127.0.0.1:8000/v1`) compatible with standard OpenAI SDKs. | FastAPI / Uvicorn |
| **Encrypted Credential Store** | Stores OAuth and cloud API credentials in the native Windows Credential Manager using DPAPI. | `advapi32.dll` (Win32 CredMan) |
| **Destructive Command Guard** | Regex-based security engine that blocks hazardous shell commands before execution. | `src/core/security.py` |
| **Web Download Portal** | Modern responsive React landing page showcasing live 3D robot demo and binary downloads. | React 18, Tailwind CSS |

---

## 🔍 Detailed Feature Walkthrough

### 1. Zero-Vision Native OS Automation

Rather than capturing 4K desktop screenshots and asking a vision-language model to estimate $(x, y)$ coordinates:
- **Instantaneous Discovery**: Scans running windows and inspects the accessibility hierarchy in milliseconds.
- **Direct Element Invocations**: Triggers button clicks via UI Automation's `InvokePattern`, completely eliminating mouse cursor jumping or resolution mismatch.
- **Deterministic Text Entry**: Injects text into fields using `ValuePattern.SetValue()`, supporting complex Unicode characters without keyboard layout issues.
- **Deep Fallbacks**: If an application lacks standard accessibility markers, ADA seamlessly falls back to focused Win32 `SendInput` simulation.

---

### 2. 3D Robot Avatar Companion

- **Floating Glassmorphic Presentation**: Borderless, translucent PySide6 window stays docked or wanders naturally across your workspace.
- **Dynamic Gaze Following**: Head and eyes dynamically orient toward your cursor in real time.
- **Real-Time Lip-Sync**: Synthesized audio streams chunk-by-chunk through a Web Audio RMS analyzer, translating audio energy into fluid mouth morph animations.
- **Custom Themes**: Includes customizable armor designs (Iron Man red & gold, Spider-Man red & blue, and minimalist cybernetic styles).

---

### 3. Bilingual Voice Assistant (English & Hindi)

- **Push-to-Talk**: Hold down `Ctrl + 0` anywhere in Windows; speak your query, and release to execute.
- **Hands-Free Tap**: Tap `Ctrl + 0` once to enter conversational mode. ADA automatically senses when you finish speaking.
- **Low-Latency Neural Speech (Kokoro ONNX)**: Runs locally on CPU/DirectML using an optimized 88MB INT8 ONNX model, generating warm, natural speech in under 100 milliseconds.
- **Dual Script STT**: Automatically distinguishes between Hindi and English prompts:
  - *Hindi*: "नमस्ते, आज का मौसम कैसा है?"
  - *English*: "Open Notepad and prepare a summary of my latest downloads."

---

### 4. Built-in Automation Skills

ADA includes pre-built deterministic skills for instant execution:
- **WhatsApp Automation**: Search for contacts and dispatch messages without manual UI clicking.
- **Media Controls**: Play, pause, skip tracks, and adjust master audio volume.
- **YouTube Playback**: Search and launch video playback in your default web browser.
- **Application Lifecycle**: Instant discovery and launch of Windows apps via Start Menu and Registry `App Paths`.
- **System Diagnostics**: Instant queries for CPU load, memory utilization, battery level, and disk space.

---

### 5. Local OpenAI-Compatible REST Server

Run external scripts, IDE plugins, or testing tools directly against ADA:
```bash
curl http://127.0.0.1:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gemini-3.8-flash-low",
    "messages": [{"role": "user", "content": "Open calculator and compute 45 * 82"}]
  }'
```
Compatible with official `openai` Python and Node.js SDK libraries.

---

### 6. Security & Safe Desktop Operation

- **DPAPI Protection**: API keys and auth tokens are encrypted with machine-bound Windows DPAPI keys.
- **Safety Filters**: Blocks dangerous disk partitioning, system directory deletions, and registry modifications.
- **Prompt Injection Defense**: Text extracted from third-party applications is sanitized and tagged as untrusted data.

