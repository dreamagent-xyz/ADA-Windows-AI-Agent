# 🤝 Contributing to ADA (Antigravity AI Desktop Agent)

Thank you for your interest in contributing to ADA! We welcome contributions ranging from bug fixes and documentation improvements to new automation skills and AI integrations.

---

## 🛠️ Code of Conduct

We are committed to providing a welcoming, inclusive, and harassment-free environment for all contributors. Please treat everyone with respect and courtesy.

---

## 🚀 Getting Started

1. **Fork the Repository**: Click "Fork" on GitHub to create your own copy.
2. **Clone your fork**:
   ```powershell
   git clone https://github.com/YOUR_USERNAME/ADA-Windows-AI-Agent.git
   cd ADA-Windows-AI-Agent
   ```
3. **Create a Feature Branch**:
   ```powershell
   git checkout -b feature/amazing-new-skill
   ```

---

## 📦 Development Setup

1. **Set Up Python Environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r windows_agent/requirements.txt
   pip install pytest pytest-asyncio
   ```
2. **Run Tests**:
   Ensure all unit tests pass before making changes:
   ```powershell
   cd windows_agent
   python -m pytest
   ```

---

## 💡 Adding a New OS Automation Skill

To add a new desktop automation skill (e.g. controlling a new application):

1. **Define the Skill**: Open `windows_agent/src/os_control/skills.py`.
2. **Implement Skill Logic**: Utilize `UIAutomation`, `Win32Engine`, or `ShellEngine`. Avoid screenshots or vision models.
3. **Register Tool**: Expose the tool schema in `windows_agent/src/os_control/tools.py`.
4. **Add Unit Tests**: Write corresponding test cases in `windows_agent/tests/test_os_control.py`.

---

## 🧪 Testing Guidelines

- Maintain high test coverage for core components (`core`, `os_control`, `security`).
- Windows-specific tests that require interactive sessions should check for headless/CI environments or use mock/stub frameworks (such as `windows_agent/tests/winstubs.py`).
- Never push hardcoded API tokens or personal credentials.

---

## 📝 Pull Request Checklist

Before opening your PR, please verify:
- [ ] Code follows standard PEP 8 formatting.
- [ ] All automated tests pass: `python -m pytest`.
- [ ] Security scans pass (no API keys, tokens, or personal paths).
- [ ] Documentation has been updated to reflect new capabilities or changes.
- [ ] PR title is descriptive and references any related issue (e.g., `feat: add Spotify media playback skill (#42)`).

Thank you for helping make ADA the premier native Windows AI Desktop Agent!

