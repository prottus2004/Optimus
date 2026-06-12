# Optimus2/Automation/audio_ducking.py
import os
import psutil
import comtypes
from pycaw.pycaw import AudioUtilities, ISimpleAudioVolume

# Global dictionary to store original volumes
original_volumes = {}
my_pid = os.getpid()

def dip_volume(reduction_factor=0.6):
    """
    Reduces the volume of all audio sessions EXCEPT the current script's process.
    reduction_factor: The percentage to reduce *to* (e.g., 0.6 for 60% volume).
    """
    global original_volumes
    original_volumes = {} # Clear any previous state
    
    try:
        sessions = AudioUtilities.GetAllSessions()
        for session in sessions:
            if session.Process:
                try:
                    # --- FIX: Use .pid ---
                    session_pid = session.Process.pid 
                    
                    if session_pid != my_pid:
                        volume_control = session.SimpleAudioVolume
                        current_volume = volume_control.GetMasterVolume()
                        
                        # --- FIX: Use .pid as the key ---
                        original_volumes[session.Process.pid] = current_volume
                        
                        # Calculate and set the new (dipped) volume
                        new_volume = current_volume * reduction_factor
                        volume_control.SetMasterVolume(new_volume, None)
                        # print(f"[AudioDucking] Dipped PID {session_pid} from {current_volume:.2f} to {new_volume:.2f}") # Debug
                except (psutil.NoSuchProcess, psutil.AccessDenied, comtypes.COMError):
                    # Process might have ended, or it's a system process we can't access
                    continue
    except Exception as e:
        print(f"[AudioDucking] Error during volume dip: {e}")

def restore_volume():
    """Restores all audio sessions to their original volumes."""
    global original_volumes
    if not original_volumes:
        return # Nothing to restore
    
    try:
        sessions = AudioUtilities.GetAllSessions()
        for session in sessions:
            # --- FIX: Check for .pid in the dictionary ---
            if session.Process and session.Process.pid in original_volumes:
                try:
                    # --- FIX: Pop using .pid ---
                    original_volume = original_volumes.pop(session.Process.pid) # Get and remove
                    volume_control = session.SimpleAudioVolume
                    volume_control.SetMasterVolume(original_volume, None)
                    # print(f"[AudioDucking] Restored PID {session.Process.pid} to {original_volume:.2f}") # Debug
                except (psutil.NoSuchProcess, psutil.AccessDenied, comtypes.COMError):
                    # Process might have ended
                    continue
    except Exception as e:
        print(f"[AudioDucking] Error during volume restore: {e}")
    
    original_volumes = {} # Ensure it's clear