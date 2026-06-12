import asyncio
import edge_tts
import pygame
import os
import threading
import uuid
import io
import queue
import time  
from typing import Union
import pythoncom
import datetime

# --- AUDIO DUCKING IMPORT ---
try:
    from Automation.audio_ducking import dip_volume, restore_volume
    AUDIO_DUCKING_ENABLED = True
except ImportError:
    AUDIO_DUCKING_ENABLED = False
    def dip_volume(reduction_factor=0.6): pass
    def restore_volume(): pass

# --- INITIALIZE PYGAME ---
try:
    pygame.mixer.init()
except Exception as e:
    print(f"CRITICAL: Pygame mixer failed: {e}")

DEFAULT_VOICE = "en-US-ChristopherNeural"

# ==========================
#  FAST BACKGROUND TTS LOOP
# ==========================

_tts_loop = None
_tts_loop_thread = None
_tts_lock = threading.Lock() 

def _start_tts_loop():
    global _tts_loop, _tts_loop_thread
    if _tts_loop is not None: return
    _tts_loop = asyncio.new_event_loop()
    def _runner(loop):
        asyncio.set_event_loop(loop)
        loop.run_forever()
    _tts_loop_thread = threading.Thread(target=_runner, args=(_tts_loop,), daemon=True)
    _tts_loop_thread.start()

def _run_in_tts_loop(coro):
    _start_tts_loop()
    future = asyncio.run_coroutine_threadsafe(coro, _tts_loop)
    return future.result()

async def _generate_audio_bytes_async(message: str, voice: str) -> io.BytesIO:
    try:
        is_ssml = message.lstrip().startswith("<speak")
        with _tts_lock:
            if is_ssml:
                communicate = edge_tts.Communicate(ssml=message, voice=voice)
            else:
                communicate = edge_tts.Communicate(text=message, voice=voice)

            audio_data = b""
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_data += chunk["data"]
            
            audio_stream = io.BytesIO(audio_data)
            audio_stream.seek(0)
            return audio_stream
    except Exception as e:
        print(f"TTS Server Error: {e}")
        return None

# =========================================
#  VOICE BARGE-IN & SMART BUFFER QUEUE
# =========================================

_interrupt_speech = False
# FIX: Limit queue to 2 to prevent spamming Microsoft's servers and getting a 503 ban
_audio_queue = queue.Queue(maxsize=2) 

def stop_audio():
    """Instantly stops the TTS playback and destroys the queue cleanly."""
    global _interrupt_speech, _audio_queue
    if _interrupt_speech: return 
    _interrupt_speech = True
    
    # Safely empty the buffer
    while not _audio_queue.empty():
        try: _audio_queue.get_nowait()
        except queue.Empty: break
            
    try:
        if pygame.mixer.get_init() and pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
    except: pass
        
    print("\n[Optimus] 🛑 Voice Barge-in Activated. Speech stopped.")
    time.sleep(0.3) # Let the consumer thread exit cleanly
    
    # Graceful acknowledgment
    threading.Thread(target=speak, args=("As you wish, Sir.", DEFAULT_VOICE, True), daemon=True).start()

# ==========================
#  MAIN SPEAK FUNCTIONS
# ==========================

def speak(message: str, voice: str = DEFAULT_VOICE, block: bool = True):
    try:
        if not message: return
        current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[Optimus Answer @ {current_time}] ➜ {message}")

        audio_stream = _run_in_tts_loop(_generate_audio_bytes_async(message, voice))
        if not audio_stream: return

        if AUDIO_DUCKING_ENABLED:
            try: pythoncom.CoInitialize(); dip_volume(reduction_factor=0.2)
            except: pass

        try:
            pygame.mixer.music.load(audio_stream, "mp3")
            pygame.mixer.music.play()

            if block:
                while pygame.mixer.music.get_busy():
                    pygame.time.Clock().tick(30)
                    time.sleep(1.5)
                if AUDIO_DUCKING_ENABLED: restore_volume()
            else:
                def monitor_playback():
                    pythoncom.CoInitialize()
                    try:
                        while pygame.mixer.music.get_busy(): pygame.time.Clock().tick(30)
                    finally:
                        if AUDIO_DUCKING_ENABLED: restore_volume()
                threading.Thread(target=monitor_playback, daemon=True).start()
        except Exception as e:
            print(f"Playback Error: {e}")
            if AUDIO_DUCKING_ENABLED: restore_volume()
    except Exception as e:
        if AUDIO_DUCKING_ENABLED: restore_volume()

def speak_stream(sentences: list, voice: str = DEFAULT_VOICE):
    global _interrupt_speech, _audio_queue
    if not sentences: return
    _interrupt_speech = False  

    while not _audio_queue.empty():
        try: _audio_queue.get_nowait()
        except queue.Empty: break

    current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    full_text = " ".join(sentences)
    print(f"[Optimus Answer @ {current_time}] ➜ {full_text}")

    def producer():
        for sentence in sentences:
            if _interrupt_speech: break 
            if sentence.strip():
                stream = _run_in_tts_loop(_generate_audio_bytes_async(sentence.strip(), voice))
                if stream and not _interrupt_speech:
                    # SMART BUFFER: Waits if the queue is full (max 2) instead of crashing
                    while not _interrupt_speech:
                        try:
                            _audio_queue.put(stream, timeout=0.2)
                            break
                        except queue.Full:
                            continue # Queue is full, wait for player to finish a sentence

        # Signal end of speech
        while not _interrupt_speech:
            try:
                _audio_queue.put(None, timeout=0.2)
                break
            except queue.Full:
                continue

    threading.Thread(target=producer, daemon=True).start()

    if AUDIO_DUCKING_ENABLED:
        try: pythoncom.CoInitialize(); dip_volume(reduction_factor=0.2)
        except: pass

    try:
        while True:
            if _interrupt_speech: break 

            try: audio_stream = _audio_queue.get(timeout=0.2)
            except queue.Empty:
                if _interrupt_speech: break
                continue

            if audio_stream is None: break 

            pygame.mixer.music.load(audio_stream, "mp3")
            pygame.mixer.music.play()

            while pygame.mixer.music.get_busy():
                if _interrupt_speech:
                    pygame.mixer.music.stop()
                    break
                pygame.time.Clock().tick(60) 
    except Exception as e:
        pass
    finally:
        if AUDIO_DUCKING_ENABLED: restore_volume()