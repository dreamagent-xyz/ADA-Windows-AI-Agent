Build a **production-ready Windows 10/11 AI Desktop Agent (.exe)** that can autonomously operate my laptop through **native Windows OS APIs, not screenshots or vision-based automation**.

**Requirements:**
1. **Native OS Control:** Use Windows UI Automation (UIA), Win32 APIs, COM, PowerShell, filesystem APIs, and application accessibility trees to control apps, browsers, files, settings, terminals, and workflows.
2. **AI Integration:** Analyze and integrate https://github.com/vikrant-project/antigravity-api.git using its OpenAI-compatible API. Support model selection, streaming, tool calling, and intelligent task planning.
3. **Voice Assistant:** Implement fast, natural, bilingual Hindi-English conversations using the best compatible low-latency STT and neural TTS models.
4. **Push-to-Talk:** Globally register **Ctrl+0**. Start recording on keydown, continue listening while held, stop on keyup, transcribe, execute, and respond by voice.
5. **Autonomous Execution:** Support multi-step tasks, context awareness, persistent task memory, error recovery, retries, and intelligent tool selection.
6. **Performance:** Async execution, minimal latency, lightweight architecture, cached app discovery, and fast model routing.
7. **Interface:** Modern floating assistant overlay, system tray, live execution logs, voice status, task history, and emergency stop.
8. **Security:** Secure credential storage, least-privilege execution, prompt-injection protection, and explicit confirmation before destructive, sensitive, or privileged actions.

**Architecture:** Python + PySide6 + Windows UIA/pywinauto + native Win32 integrations. Prefer structured OS-level interaction; never use screenshots, OCR, or image-based clicking. Report tasks that cannot be completed through supported interfaces rather than silently switching methods.

**Deliverables:** Complete source code, dependencies, automated tests, installer, and working Windows `.exe`.

**Execution:** Inspect the repository, design the architecture, implement all components, run end-to-end tests for voice, hotkeys, OS control, and API integration, fix failures, and build the final executable. No mock implementations, placeholders, or unfinished features. Clearly document unavoidable Windows API limitations.