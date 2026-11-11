# ⚡ Antigravity AI Desktop Agent (ADA)

[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://microsoft.com)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![PySide6](https://img.shields.io/badge/PySide6-Qt%206-41CD52?style=for-the-badge&logo=qt&logoColor=white)](https://www.qt.io)
[![OpenAI Compatible](https://img.shields.io/badge/OpenAI-API%20Compatible-412991?style=for-the-badge&logo=openai&logoColor=white)](https://platform.openai.com)
[![Voice](https://img.shields.io/badge/Voice-Hindi%20%7C%20English-F97316?style=for-the-badge)](https://github.com)

A **production-ready Windows 10/11 AI Desktop Agent (.exe)** that autonomously operates your laptop through **native Windows OS APIs, accessibility trees, and UI Automation** — **never using screenshots, OCR, or vision-based clicking**.

---

## 🌟 Key Highlights

- **🧠 Frontier AI Intelligence**: Direct cloud inference with Google Antigravity backend powering **Gemini 3.8 Flash (High, Medium, Low)**, **Claude Sonnet 4.6 (Thinking)**, **Claude Opus 4.6 (Thinking)**, and **GPT-OSS 120B**.
- **🚫 Zero Vision / No Screenshots**: Interacts directly with Windows accessibility trees via UI Automation (UIA COM), Win32 API messages, and structured OS metadata.
- **🎙️ Bilingual Voice Assistant**: Ultra-low-latency bilingual Hindi & English conversations with automatic script detection (`hi-IN-SwaraNeural`, `en-IN-NeerjaNeural`, and offline Windows SAPI5 fallback).
- **⌨️ Push-to-Talk (Ctrl+0)**: Globally hooked **Ctrl+0** across the entire OS. Start speaking on keydown, release on keyup to execute and hear voice answers.
- **🛑 Instant Emergency Stop (Esc)**: Global hotkey (**Esc**) and prominent UI button to immediately abort running actions, stop keystrokes, and silence audio.
- **🛡️ Enterprise Security**: Windows Credential Manager integration (DPAPI encrypted), prompt-injection defenses, and explicit confirmation dialogs for destructive/sensitive operations.
- **🔌 Embedded OpenAI Server**: Hosts a local OpenAI-compatible API (`http://127.0.0.1:8000/v1`) for external developer tools.
- **🎨 Glassmorphic Dark UI**: Floating translucent PySide6 overlay, dynamic waveform visualizer, live execution logs, and Windows system tray integration.

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph Input["Input Channels"]
        PTT["Push-to-Talk (Ctrl+0)"]
        UI_In["Floating Chat Input"]
        API_In["OpenAI /v1 API Client"]
    end

    subgraph Core["Agent Core (PySide6 / Asyncio)"]
        Agent["DesktopAgent (ReAct Loop)"]
        Planner["TaskPlanner"]
        Memory["Persistent Memory (SQLite)"]
        Security["Security Policy Engine"]
    end

    subgraph AI["AI Cloud Inference"]
        Client["AntigravityClient (HTTP/2 SSE)"]
        Auth["TokenManager (Win32 CredMan + OAuth)"]
        Models["Gemini 3.8 Flash / Claude / GPT-OSS"]
    end

    subgraph OS["Native Windows OS Control"]
        UIA["UI Automation (IUIAutomation COM)"]
        Win32["Win32 Engine (SendInput / EnumWindows)"]
        Shell["PowerShell / CMD Engine"]
        FS["Filesystem Engine"]
        Launcher["App Launcher (Start Menu & AppPaths)"]
    end

    subgraph Voice["Voice Engine"]
        STT["Bilingual STT (SpeechRecognition)"]
        TTS["Neural TTS (Edge-TTS + SAPI5)"]
    end

    PTT --> STT --> Agent
    UI_In --> Agent
    API_In --> Agent
    Agent --> Security
    Security --> OS
    Agent --> AI
    AI --> Models
    Agent --> TTS
    Agent --> Memory
```

---

## 🛠️ Native OS Automation Capabilities

| Capability | Interface | Behavior |
|---|---|---|
| **Window Discovery & Focusing** | Win32 API (`EnumWindows`, `SetForegroundWindow`, `BringWindowToTop`) | Discovers HWNDs, titles, processes; focuses and restores minimized windows. |
| **Accessibility Tree Inspection** | Windows UI Automation (`IUIAutomation`) | Inspects buttons, edit controls, menus, tabs, and lists with zero vision overhead. |
| **Element Invocation & Typing** | UIA Patterns (`Invoke`, `Value`, `Selection`) & Win32 `SendInput` | Native button clicks, toggle switches, and full Unicode text typing (Hindi & English). |
| **Terminal Operations** | PowerShell 5.1/7 & CMD | Safe asynchronous command execution, service queries, and scripting with timeout handling. |
| **Filesystem Management** | Windows Filesystem & `ShellExecuteW` | Reading, writing, searching wildcard patterns, and launching files in default handlers. |
| **App Discovery & Launching** | Start Menu Shortcuts & Registry `App Paths` | Fast cached application discovery (`notepad`, `calc`, `chrome`, `edge`, `settings`). |

---

## 🚀 Quick Start

### 1. Run from Source

```powershell
# Clone and enter directory
cd "C:\work\windows agent app"

# Install dependencies
python -m pip install -r requirements.txt

# Run Desktop Application
python main.py
```

### 2. Standalone Windows `.exe`

Run the compiled executable located at:
```
dist\AntigravityDesktopAgent\AntigravityDesktopAgent.exe
```
Or distribute `dist\AntigravityDesktopAgent-v1.0.0-win64.zip`.

---

## 🎙️ Voice & Push-to-Talk Usage

- **Start Speaking**: Hold down **Ctrl + 0** anywhere on your desktop.
- **Release**: Let go of **0** or **Ctrl** when you are finished talking.
- The status bar will transition from `LISTENING` -> `THINKING` -> `EXECUTING` -> `SPEAKING`.
- **Hindi Example**: *"नमस्ते, नोटपैड खोलें और आज की मीटिंग के नोट्स बनाएं"*
- **English Example**: *"Open Edge, search for latest tech news, and summarize the top headline."*

---

## ⚠️ Unavoidable Windows API Limitations & Solutions

1. **Session 0 Isolation**:
   - *Limitation*: Windows prevents background services running in Session 0 from interacting with the interactive GUI.
   - *ADA Solution*: ADA includes `src/os_control/desktop_helper.py` which dynamically checks the active desktop station (`WinSta0\default`) and attaches worker threads to the user's interactive desktop before initializing COM or UI Automation.
2. **User Interface Privilege Isolation (UIPI)**:
   - *Limitation*: Standard-integrity user applications cannot send simulated keystrokes (`SendInput`) or UIA invoke messages to elevated administrator windows (e.g. Administrator CMD, Task Manager).
   - *ADA Solution*: Launch ADA with *"Run as administrator"* if you require autonomous operation of elevated system utilities.
3. **Hardware-Accelerated / Custom Renderers**:
   - *Limitation*: Certain custom canvas apps (e.g. video games, raw OpenGL surfaces) do not expose accessibility trees.
   - *ADA Rule*: Per project guidelines, ADA reports when an interface is not accessible via native UIA rather than silently attempting inaccurate vision workarounds.

---

## 🧪 Automated Testing

Run the full automated test suite:
```powershell
python -m pytest
```

---

## 📄 License
MIT License. Built for autonomous Windows OS operation.

