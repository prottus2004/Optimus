# Optimus — AI Desktop Assistant

Optimus is a neural-agentic AI desktop and voice assistant tailored for Windows. It features a fallback LLM provider chain, local memory/brain storage, context-aware responses, and multiple automation capabilities.

## Key Features

- **Robust LLM Provider Chain**: Seamlessly fallbacks across NVIDIA NIM, Groq, Google Gemini, and local Ollama.
- **Neural & Legacy Speech Synthesis**: Employs advanced TTS neural response generators with robust local fallback logic.
- **Local SQLite Database Memory**: Retains history, preferences, and neural logs locally in `brain/memory.db`.
- **System Automation**: Integration modules for browser actions, music automation, coordinates detection, and speech-to-text.
- **Dynamic Network Diagnostics**: Auto-detects online/offline states and self-heals connections dynamically.

---

## Installation & Setup

### 1. Prerequisites
- Python 3.9+
- Windows OS (required for COM components, toast notifications, and desktop interaction)

### 2. Clone the Repository
```bash
git clone https://github.com/prottus2004/Optimus.git
cd Optimus
```

### 3. Set Up Environment Variables
Copy `.env.example` to `.env` and fill in your API credentials:
```bash
cp .env.example .env
```
Open `.env` and configure:
- LLM Provider Chain preferences
- API Keys (NVIDIA NIM, Groq, Google Gemini, Spotify, etc.)

### 4. Install Dependencies
```bash
pip install -r requirements.txt
```

### 5. Run the Assistant
```bash
python Optimus.py
```

---

## Repository Structure

- `Optimus.py`: Main entry point and orchestration loop.
- `co_brain.py`: Brain orchestrator and main execution path.
- `brain/`: Core neural architecture, response generation, configuration, and SQLite databases.
- `TextToSpeech/` & `SpeechRecognition/`: Speech interfaces and fallback TTS/STT options.
- `Automation/`: Modules for system tasks, music playback (Spotify), and web control.
- `Alert.py`: Interface for desktop alerts and system notifications.
