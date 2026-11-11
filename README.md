<div align="center">

<img src="assets/ada.png" alt="ADA Desktop Agent Logo" width="130" />

# ⚡ ADA: Autonomous Windows AI Desktop Agent

### *The High-Speed, Zero-Vision Autonomous Desktop Companion for Windows 10 & 11*

[![CI](https://img.shields.io/github/actions/workflow/status/vikrant-project/ADA-Windows-AI-Agent/ci.yml?branch=main&style=for-the-badge&label=CI&logo=github-actions)](https://github.com/vikrant-project/ADA-Windows-AI-Agent/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/vikrant-project/ADA-Windows-AI-Agent?style=for-the-badge&logo=github)](https://github.com/vikrant-project/ADA-Windows-AI-Agent/releases)
[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011%20(x64)-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://microsoft.com)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![PySide6](https://img.shields.io/badge/GUI-PySide6%20%2F%20Qt6-41CD52?style=for-the-badge&logo=qt&logoColor=white)](https://www.qt.io)
[![Kokoro TTS](https://img.shields.io/badge/Voice-Kokoro%20v1.0%20ONNX-FF6F00?style=for-the-badge)](https://github.com/thewh1teagle/kokoro-onnx)
[![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](LICENSE)

<br/>

**ADA (Antigravity Desktop Agent)** is an enterprise-grade autonomous AI desktop assistant designed specifically for Windows. Unlike brittle, slow vision agents that capture periodic screenshots and run heavy OCR loops, ADA interacts directly with the **Windows UI Automation (UIA) COM tree, Win32 window APIs, and native system hooks** for **deterministic, sub-100ms desktop actions**.

[**Explore Features**](docs/FEATURES.md) • [**System Architecture**](docs/ARCHITECTURE.md) • [**Installation Guide**](docs/INSTALLATION.md) • [**Security Policy**](docs/SECURITY.md)

</div>

---

## 🌟 Key Capabilities

- ⚡ **Zero-Vision Native OS Control**: Interacts directly with Windows accessibility trees via `IUIAutomation` and `Win32` APIs. No screenshot lag, no OCR hallucinations, and no mouse jumping.
- 🤖 **Interactive 3D Robot Companion**: Beautiful, procedural 3D anime robot avatar floating in a transparent, frameless PySide6 overlay with customizable themes (*Iron Man* and *Spider-Man* styles).
- 🎙️ **Real-Time Lip-Sync & Gaze Tracking**: Synthesized speech streams chunk-by-chunk through RMS audio energy transforms to animate mouth movements while the avatar smoothly follows your cursor.
- 🗣️ **Bilingual Voice Assistant (English & Hindi)**: Instant voice conversations with automatic language detection (`hi-IN` & `en-US`), powered by an offline, sub-100ms **Kokoro v1.0 ONNX** neural speech engine.
- ⌨️ **System-Wide Push-to-Talk (`Ctrl+0`)**: Global low-level keyboard hook (`WH_KEYBOARD_LL`). Hold `Ctrl+0` anywhere on your PC to talk, or tap once for auto-stopping hands-free conversation.
- 🛑 **Instant Kill-Switch & Stealth (`Esc` / `Ctrl+Q`)**: Press `Esc` anytime to instantly freeze execution and mute audio; press `Ctrl+Q` to immediately hide the avatar from your screen.
- 🔌 **Embedded OpenAI-Compatible Server**: Hosts a local API on `http://127.0.0.1:8000/v1` compatible with standard OpenAI SDKs for integration into scripts, IDEs, and automations.
- 🔒 **Enterprise-Grade Security**: Stores cloud tokens in the **Windows Credential Manager** encrypted with machine-bound **Windows DPAPI**. Built-in regex guards actively block destructive shell commands.

---

## ⚡ Zero-Vision Architecture: Why ADA is Different

Traditional AI desktop agents take continuous screenshots, burn GPU cycles on vision-language models, and guess pixel coordinates. ADA is purpose-built for Windows internals:

| Metric / Dimension | Traditional Vision / Screenshot Agents | ADA (Antigravity Desktop Agent) |
|---|---|---|
| **Interaction Layer** | Periodic screenshots + OCR + Vision Models | Native Windows Accessibility Trees (`IUIAutomation`) & Win32 API |
| **Action Latency** | 2,000ms – 6,000ms per screen capture | **< 100ms** direct COM element invocation |
| **DPI & Multi-Monitor** | Breaks on resolution change, scaling, or occlusion | **Resolution independent**; binds to window handles (`HWND`) |
| **Resource Utilization** | Constant high GPU & VRAM video encoding overhead | **Extremely lightweight**; runs smoothly in background |
| **Reliability** | Hallucinates button clicks or misses small icons | **Deterministic** invocation (`InvokePattern`, `ValuePattern`) |
| **Voice Playback** | Heavy cloud TTS with noticeable voice delay | **Local Kokoro ONNX** running offline in < 100ms |

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph TriggerLayer["Trigger & Input Layer"]
        PTT["Push-to-Talk (Ctrl+0)"]
        HideKey["Quick Hide (Ctrl+Q)"]
        KillSwitch["Emergency Halt (Esc)"]
        OpenAIServer["Local OpenAI Server (:8000/v1)"]
    end

    subgraph CoreLoop["Agent Brain & ReAct Loop"]
        Agent["DesktopAgent (Worker Thread)"]
        SecPolicy["Security Policy (Regex Blocklist)"]
        TokenStore["Win32 Credential Manager (DPAPI)"]
        Memory["Persistent Task Memory (SQLite)"]
    end

    subgraph OSControl["Zero-Vision OS Control Engine"]
        UIA["UI Automation (IUIAutomation COM)"]
        Win32["Win32 Engine (User32 / SendInput)"]
        ShellEng["PowerShell 5.1/7 & CMD"]
        FSEng["Direct Filesystem & ShellExecuteW"]
        AppIdx["Start Menu & App Paths Indexer"]
    end

    subgraph VoiceSubsystem["Bilingual Voice & 3D Companion"]
        STT["Bilingual SpeechRecognition"]
        Kokoro["Kokoro v1.0 ONNX Neural Engine"]
        Avatar["Three.js 3D WebGL Robot"]
        LipSync["Real-Time PCM Lip-Sync"]
    end

    PTT --> STT --> Agent
    OpenAIServer --> Agent
    KillSwitch -.->|Immediate Interrupt| Agent
    HideKey -.->|Hide Window & Mute| Avatar

    Agent --> SecPolicy
    SecPolicy --> OSControl
    Agent --> Memory
    TokenStore <--> Agent

    Agent --> Kokoro --> LipSync --> Avatar
```

---

## 🎮 Global Hotkey Controls

ADA runs silently in the background and can be summoned instantly from any application or game:

| Hotkey | Action | Description |
|---|---|---|
| **Hold `Ctrl + 0`** | **Push-to-Talk** | Speak your command while holding; release to transcribe and execute. |
| **Tap `Ctrl + 0`** | **Hands-Free Talk** | Listens continuously and automatically executes upon detecting silence. Also brings ADA back to screen if hidden. |
| **Press `Ctrl + Q`** | **Instant Hide** | Immediately hides the 3D avatar and silences active audio speech. |
| **Press `Esc`** | **Emergency Halt** | Immediately aborts active operations, stops typing simulation, and halts TTS audio. |

---

## 🚀 Quick Start Guide

### Prerequisites
- Windows 10 (Build 19041+) or Windows 11 (64-bit)
- Python 3.12+ ([python.org](https://www.python.org/downloads/))

### 1. Clone & Set Up Environment
```powershell
# Clone the repository
git clone https://github.com/vikrant-project/ADA-Windows-AI-Agent.git
cd ADA-Windows-AI-Agent

# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install Dependencies
```powershell
cd windows_agent
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Launch ADA
```powershell
# Run using the startup script
.\run.bat

# Or run directly with Python
python main.py
```

> [!TIP]
> **Administrator Privileges**: If you plan to automate elevated applications (e.g., Task Manager, Registry Editor, or Administrator Command Prompt), right-click your terminal or `run.bat` and select **"Run as administrator"**.

---

## 💬 Natural Language Examples

You can issue commands via voice (`Ctrl+0`) or text input in English or Hindi:

#### Windows Navigation & App Control
- *"Open Notepad and write down my meeting agenda for 3 PM."*
- *"Bring Google Chrome to the front and search for the latest space exploration news."*
- *"Open Windows Settings, navigate to Sound, and set volume to 50%."*

#### Messaging & Productivity
- *"Send a message to John on WhatsApp saying I'm on my way."*
- *"Play lofi chill beats on YouTube."*
- *"Check my battery percentage and free disk space on drive C."*

#### Bilingual (Hindi)
- *"नमस्ते, कैलकुलेटर खोलो और 4500 को 12 से गुणा करो।"*
- *"नोटपैड में आज का टू-डू लिस्ट बनाओ।"*

---

## 🔌 Local OpenAI-Compatible REST Server

ADA exposes a built-in local REST API on `http://127.0.0.1:8000/v1` allowing external tools, scripts, and IDE extensions to trigger OS automations:

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:8000/v1",
    api_key="not-needed"
)

response = client.chat.completions.create(
    model="gemini-3.8-flash-low",
    messages=[
        {"role": "user", "content": "Open calculator and calculate 25 * 14"}
    ]
)
print(response.choices[0].message.content)
```

---

## 📂 Repository Layout

```text
ADA-Windows-AI-Agent/
├── .github/
│   ├── workflows/             # Automated CI/CD (pytest & release workflows)
│   └── ISSUE_TEMPLATE/        # Issue & feature request templates
├── assets/                    # Project branding, icons, and graphic assets
├── docs/                      # Technical documentation suite
│   ├── ARCHITECTURE.md        # Subsystem deep dive & threading models
│   ├── FEATURES.md            # Complete feature matrix & capabilities
│   ├── INSTALLATION.md        # Detailed installation & troubleshooting guide
│   └── SECURITY.md            # Security architecture & command sandboxing
├── backend/                   # FastAPI backend for downloads & telemetry
│   ├── server.py              # Multi-part chunked installer server
│   └── tests/                 # Backend API integration tests
├── frontend/                  # React 18 + Tailwind landing & demo portal
│   ├── src/                   # Modern React components & 3D robot stage
│   └── public/                # Web assets & Three.js robot bundle
├── windows_agent/             # Core Windows Desktop Agent Application
│   ├── main.py                # Main application entry point
│   ├── run.bat                # Quick launch script
│   ├── requirements.txt       # Python dependencies
│   ├── build/                 # NSIS installer & launcher C compiler scripts
│   ├── src/
│   │   ├── ai/                # LLM client & Windows Credential Manager
│   │   ├── core/              # ReAct agent loop, planner, memory, & security
│   │   ├── os_control/        # UIA engine, Win32 engine, shell, & skills
│   │   ├── ui/                # PySide6 overlay, tray, & Three.js 3D avatar
│   │   └── voice/             # STT, Kokoro ONNX neural TTS, & hotkey hooks
│   └── tests/                 # Automated test suite (pytest)
├── CHANGELOG.md               # Versioning history & release notes
├── CONTRIBUTING.md            # Contribution guidelines & PR process
├── LICENSE                    # MIT License
└── README.md                  # Project overview & documentation
```

---

## 🧪 Automated Testing

ADA includes an extensive test suite verifying security policies, token management, memory persistence, and hotkey listeners:

```powershell
cd windows_agent
python -m pytest
```

---

## 🛡️ Security & Responsible Autonomous Execution

Because ADA operates with direct OS control, strict safety boundaries are enforced:
- **Zero Plain-Text Secrets**: Tokens are encrypted via Windows Data Protection API (DPAPI).
- **Destructive Command Filtering**: Regex filters prevent irreversible operations (e.g., `format`, `diskpart`, `rmdir /s /q C:\Windows`).
- **Data Isolation**: Content scraped from screens or documents is strictly treated as untrusted data, preventing indirect prompt injections.
- For complete details, see [docs/SECURITY.md](docs/SECURITY.md).

---

## 🤝 Contributing

Contributions, bug reports, and suggestions are warmly welcomed! Please read our [Contribution Guidelines](CONTRIBUTING.md) to get started.

---

## 📄 License

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.

---

<div align="center">
<sub>Built with ❤️ for Windows automation • #AI #Windows #AIAgent #DesktopAutomation #VoiceAssistant #PySide6 #ThreeJS</sub>
</div>
