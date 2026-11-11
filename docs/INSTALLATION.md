# 📦 Installation & Setup Guide

This guide walks you through setting up and running **ADA (Antigravity AI Desktop Agent)** on Windows 10 or 11.

---

## 🖥️ System Requirements

- **Operating System**: Windows 10 (Build 19041+) or Windows 11 (64-bit).
- **Python**: Version 3.12.x (recommended).
- **Node.js**: Version 18.x or 20.x LTS (required only if building/running the web demo).
- **Audio Hardware**: Working microphone and speakers/headphones for voice interaction.
- **Privileges**: Standard user privileges for general automation; Administrator privileges if operating elevated system utilities.

---

## ⚡ Method 1: Run from Source (Recommended for Developers)

### Step 1: Clone the Repository
```powershell
git clone https://github.com/vikrant-project/ADA-Windows-AI-Agent.git
cd ADA-Windows-AI-Agent
```

### Step 2: Set Up Python Environment
Create and activate an isolated Python virtual environment:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Step 3: Install Dependencies
Install the required Windows desktop dependencies:
```powershell
cd windows_agent
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Step 4: Download Voice Models (Kokoro ONNX)
ADA uses the lightweight **Kokoro v1.0 ONNX (int8)** model for offline, sub-100ms voice generation. The application will automatically attempt to fetch them on first launch, or you can download them manually into `windows_agent/assets/kokoro/`:
- **Model**: `kokoro-v1.0.int8.onnx` (~88 MB)
- **Voices**: `voices-v1.0.bin` (~27 MB)

*Download source*: [Kokoro-ONNX Releases on Hugging Face / GitHub](https://github.com/thewh1teagle/kokoro-onnx/releases)

### Step 5: Launch the Agent
```powershell
# Run using the provided launch script:
.\run.bat

# Or directly through Python:
python main.py
```

---

## 🌐 Method 2: Running the Web Showcase & Backend

If you wish to run the React download portal and FastAPI backend locally:

### 1. Launching the Backend Server
```powershell
cd backend
python -m pip install -r requirements.txt
copy .env.example .env
# Edit .env with your MongoDB configuration
python -m uvicorn server:app --reload --port 8000
```

### 2. Launching the Frontend Portal
```powershell
cd frontend
copy .env.example .env
yarn install
yarn start
```
The web portal will open at `http://localhost:3000`.

---

## 🔨 Method 3: Compiling Standalone Windows Installer (`.exe`)

To compile the self-contained installer (`ADA-Setup.exe`) that bundles embedded Python, native libraries, and offline models:

### Build Prerequisites:
1. **NSIS (Nullsoft Scriptable Install System)**: Install via winget:
   ```powershell
   winget install NSIS.NSIS
   ```
2. **MinGW GCC Compiler** (to compile the C launcher `launcher.c`):
   ```powershell
   winget install MSYS2.MSYS2
   ```

### Execute Build Script:
```powershell
cd windows_agent
python build/build_windows_dist.py
```
The script will produce a standalone installer in `windows_agent/dist/`.

---

## 🔧 Troubleshooting & Known Windows Nuances

### 1. User Interface Privilege Isolation (UIPI)
- **Issue**: ADA cannot type into or click on elevated apps like Task Manager or Administrator Command Prompt.
- **Cause**: Windows blocks non-elevated processes from sending inputs to elevated windows.
- **Solution**: Right-click `run.bat` or `main.py` and choose **"Run as administrator"**.

### 2. Microphone Access Denied
- **Issue**: Voice STT reports audio capture errors.
- **Solution**: Open Windows Settings -> **Privacy & Security** -> **Microphone**. Ensure:
  - "Microphone access" is **On**.
  - "Let desktop apps access your microphone" is **On**.

### 3. COM Initialization Errors in Worker Threads
- **Issue**: `CoInitialize has not been called` error when interacting with UI Automation or SAPI.
- **Solution**: Ensure any custom thread that interacts with UI Automation initializes COM via:
  ```python
  import pythoncom
  pythoncom.CoInitialize()
  ```
  ADA's worker threads handle this automatically via `_com_init()`.

### 4. pywin32 Post-Install Registration
- If you encounter errors regarding missing DLLs from pywin32, execute:
  ```powershell
  python .venv\Scripts\pywin32_postinstall.py -install
  ```

