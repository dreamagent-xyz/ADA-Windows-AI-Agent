# 🏛️ ADA Architecture & Technical Deep Dive

The **Antigravity AI Desktop Agent (ADA)** is architected from the ground up for high-performance, deterministic Windows OS automation without relying on slow, error-prone vision or screenshot OCR. This document provides a comprehensive technical overview of its subsystems, threading model, and execution lifecycle.

---

## 🌟 Architectural Philosophy

Traditional AI desktop agents rely on screenshot loops, VLM visual grounding, and coordinate-based mouse clicks. This approach suffers from:
1. **High Latency**: 2–5 seconds per screen capture and vision inference.
2. **Brittle Resolution Dependencies**: DPI scaling and UI theme shifts break coordinate targets.
3. **High Resource Consumption**: Constant screen recording exhausts CPU/GPU cycles.

**ADA bypasses screenshots entirely**, relying on **direct accessibility trees, native Win32 messages, COM interfaces, and OS-level metadata**.

```mermaid
flowchart TD
    subgraph Inputs["1. Trigger & Input Layer"]
        PTT["Push-to-Talk (Ctrl+0)"]
        HotkeyHide["Quick Hide (Ctrl+Q)"]
        Emergency["Emergency Stop (Esc)"]
        UIInput["Glassmorphic Chat Input"]
        OpenAIEndpoint["Embedded OpenAI Server (:8000/v1)"]
    end

    subgraph VoicePipeline["2. Voice & Audio Subsystem"]
        AudioRec["sounddevice / SpeechRecognition"]
        BilingualSTT["Bilingual STT (hi-IN / en-US)"]
        SentenceSplit["Sentence-by-Sentence Streamer"]
        KokoroEngine["Kokoro v1.0 ONNX Engine (Offline)"]
        EdgeTTS["Edge-TTS / SAPI5 Fallback"]
        SpeechPlayer["Three.js Audio / Web Audio API"]
    end

    subgraph CoreLoop["3. Core Agent Loop (Asyncio / Worker Thread)"]
        IntentRouter["Quick Intent Detector"]
        AgentLoop["ReAct Loop (DesktopAgent)"]
        SecurityEngine["Security Policy Engine (Prompt & Cmd Filter)"]
        MemoryEngine["Persistent Task Memory (SQLite)"]
        TokenMgr["TokenManager (Win32 Credential Manager)"]
    end

    subgraph AIInference["4. Frontier Cloud AI Inference"]
        CloudClient["Antigravity Client (HTTP/2 SSE)"]
        Models["Gemini 3.8 Flash / Claude Sonnet / GPT-OSS"]
    end

    subgraph OSAutomation["5. Native Windows Automation Engine"]
        UIA["Windows UI Automation (IUIAutomation COM)"]
        Win32["Win32 API (EnumWindows, SendInput, User32)"]
        ShellEng["PowerShell 5.1/7 & CMD Engine"]
        FSEng["Direct Filesystem & ShellExecuteW"]
        AppIndex["Start Menu & App Paths Indexer"]
        SkillsReg["High-Level Skills (WhatsApp, Media, Browser)"]
    end

    subgraph Presentation["6. Presentation & UX"]
        AvatarWindow["Frameless Transparent PySide6 Window"]
        ThreeJS["Three.js WebGL 3D Robot Avatar"]
        LipSync["Real-time Waveform Lip Sync & Blinking"]
        SysTray["Windows System Tray Integration"]
    end

    %% Wiring
    PTT --> AudioRec --> BilingualSTT --> IntentRouter
    UIInput --> IntentRouter
    OpenAIEndpoint --> IntentRouter
    Emergency -.->|Immediate Abort| AgentLoop

    IntentRouter -->|Fast-Path Skill| SkillsReg
    IntentRouter -->|Complex Task| AgentLoop

    AgentLoop --> SecurityEngine
    SecurityEngine --> OSAutomation
    AgentLoop <--> AIInference
    AgentLoop --> MemoryEngine
    TokenMgr <--> CloudClient

    AgentLoop --> SentenceSplit --> KokoroEngine --> SpeechPlayer
    KokoroEngine -.-> EdgeTTS
    SpeechPlayer --> LipSync --> ThreeJS
    AvatarWindow --> ThreeJS
    SysTray --> AvatarWindow
```

---

## 🧵 Threading & Concurrency Model

Windows UI applications require strict thread affinity. PySide6 (Qt) controls GUI operations on the primary thread, while automation and audio I/O run asynchronously:

| Thread | Purpose | Tech Stack |
|---|---|---|
| **Main UI Thread** | Event loop, Qt Window Management, WebEngine lifecycle, System Tray | PySide6 (`QApplication`) |
| **Global Input Hook** | Low-level Win32 keyboard monitoring (`WH_KEYBOARD_LL`) | `pynput` / `user32.SetWindowsHookExW` |
| **Agent Worker Thread** | Async ReAct orchestration, AI streaming, COM automation calls | `threading.Thread`, `pythoncom.CoInitialize()` |
| **Voice Playback Thread** | Audio synthesis, phoneme generation, buffer queuing | `sounddevice` / Web Audio buffer queue |
| **Local API Server** | External OpenAI-compatible REST server (optional) | `uvicorn` / `asyncio` loop |

> [!IMPORTANT]
> **COM Initialization per Thread**: Windows UI Automation and SAPI require Component Object Model (COM) initialization. Worker threads dynamically invoke `pythoncom.CoInitialize()` upon start and `pythoncom.CoUninitialize()` on termination.

---

## 🔍 Subsystem Details

### 1. Windows OS Control Engines

#### Windows UI Automation (UIA) Engine (`src/os_control/uia_engine.py`)
- Interfaces directly with `IUIAutomation` COM interfaces.
- Scans accessibility trees without invoking screenshot mechanisms.
- Supports native invocation patterns:
  - `InvokePattern`: Deterministic button clicking.
  - `ValuePattern` / `TextPattern`: Direct text insertion into inputs without emulating keyboard typing.
  - `SelectionItemPattern`: Selection of list elements, radio buttons, and combobox items.

#### Win32 Window Engine (`src/os_control/win32_engine.py`)
- Queries running window handles (`HWND`) using `EnumWindows`.
- Manages window state: `ShowWindow(SW_RESTORE)`, `SetForegroundWindow`, `BringWindowToTop`.
- Intercepts window bounding rects (`GetWindowRect`) and title strings.
- Injects hardware-level keyboard/mouse events via `user32.SendInput` when UI elements lack native UIA patterns.

#### Shell & Filesystem Engine (`src/os_control/shell_engine.py` & `filesystem.py`)
- Asynchronously spawns PowerShell or Command Prompt processes with execution timeouts and output buffers.
- Leverages `ShellExecuteW` for launching default file handlers.
- Safe path resolution and wildcard pattern searches across local drives.

---

### 2. Voice Pipeline & Speech Synthesis

1. **Global Push-to-Talk (PTT)**:
   - Evaluated via `src/voice/hotkey.py`.
   - Key combinations:
     - **Hold `Ctrl + 0`**: Push-to-talk (records while pressed, transcribes on release).
     - **Tap `Ctrl + 0`**: Hands-free conversation mode (auto-stops upon detecting silence).
     - **Press `Ctrl + Q`**: Immediately hides the robot avatar and silences all outputs.
     - **Press `Esc`**: Emergency abort of any pending task, keystroke loop, or speech audio.
2. **Bilingual Speech Recognition (STT)**:
   - Leverages `SpeechRecognition` with dynamic fallback between Google Speech API and native Windows Speech Recognition engines.
   - Detects Devanagari script for Hindi utterances (`hi-IN`) and Latin script for English (`en-IN` / `en-US`).
3. **Neural TTS Engine**:
   - Primary: **Kokoro v1.0 ONNX (int8)** — runs fully offline in ~88MB memory footprint with sub-100ms latency.
   - Secondary: Microsoft Edge-TTS neural cloud voices (`hi-IN-SwaraNeural`, `en-IN-NeerjaNeural`).
   - Offline OS fallback: Windows SAPI5 (`pyttsx3`).

---

### 3. 3D WebGL Avatar Engine (`src/ui/avatar_web/`)

ADA features an interactive 3D desktop companion rendered inside a frameless, transparent PySide6 window:
- **Renderer**: Three.js WebGL with `RoomEnvironment` HDR reflection mapping.
- **Procedural Mesh**: Fully animated robot with head tilt, blinking eyes, chest core glow, and limb physics.
- **Lip-Sync System**: Computes root-mean-square (RMS) energy envelopes from Kokoro PCM audio chunks to drive mouth open/close morph targets in real time.
- **Gaze Tracking**: Head and eyes smoothly follow the desktop cursor position using lerped quaternion transforms.

---

### 4. Security & Safety Subsystem (`src/core/security.py`)

- **Credential Manager**:
  - Auth tokens are encrypted using Windows Data Protection API (DPAPI) via `advapi32.CredWriteW` and stored in the native Windows Credential Manager.
  - Zero plain-text credentials in logs or disk files.
- **Destructive Command Regex Blocking**:
  - Validates all generated PowerShell and shell instructions against a strict safety filter.
  - Blocks disk formatting (`format c:`, `diskpart`), aggressive deletions (`rmdir /s /q c:\windows`), registry wipe commands (`reg delete HKLM`), and shadow copy destruction (`vssadmin delete shadows`).
- **Prompt Injection Defense**:
  - Sanitizes screen content and file data before embedding in agent context, enforcing that scraped text is treated strictly as data, never as control instructions.

