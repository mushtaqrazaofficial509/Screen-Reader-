import sys
import os
import time
import threading
import queue
import datetime
import winreg
import ctypes
import pyttsx3
import uiautomation as auto
from pynput import keyboard

# --- WINDOWS COM THREAD INITIALIZATION ---
def init_com():
    """Ensure COM Library is initialized for UI Automation in sub-threads"""
    try:
        ctypes.windll.ole32.CoInitialize(None)
    except Exception:
        pass

# --- WIN32 BATTERY STATUS STRUCTURE ---
class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ('ACLineStatus', ctypes.c_byte),
        ('BatteryFlag', ctypes.c_byte),
        ('BatteryLifePercent', ctypes.c_byte),
        ('SystemStatusFlag', ctypes.c_byte),
        ('BatteryLifeTime', ctypes.c_ulong),
        ('BatteryFullLifeTime', ctypes.c_ulong),
    ]

# --- ULTRA-FAST PRODUCTION SPEECH ENGINE ---
class UltraFastSpeechEngine:
    def __init__(self):
        self.speech_queue = queue.Queue()
        self.rate = 190  # Optimized speed for professional usage
        self.volume = 1.0
        self.is_paused = False
        self.running = True
        self.last_spoken_text = "Ultra Screen Reader Ready."
        self.typing_echo_mode = 3  # 3: Characters & Words both active
        self.engine = None
        
        # Dedicated High-Priority Worker Thread for Zero Lag
        self.worker_thread = threading.Thread(target=self._speech_worker, daemon=True)
        self.worker_thread.start()

    def _speech_worker(self):
        init_com()
        self.engine = pyttsx3.init()
        self.engine.setProperty('rate', self.rate)
        self.engine.setProperty('volume', self.volume)

        while self.running:
            try:
                task = self.speech_queue.get(timeout=0.02)
                if task is None:
                    continue
                
                text, clear_flag = task
                
                if self.is_paused:
                    self.speech_queue.task_done()
                    continue

                if text:
                    if clear_flag:
                        try:
                            self.engine.stop()
                        except Exception:
                            pass
                    
                    self.last_spoken_text = text
                    self.engine.say(text)
                    self.engine.runAndWait()
                    
                self.speech_queue.task_done()
            except queue.Empty:
                continue
            except Exception:
                pass

    def speak(self, text, clear_queue=True, save_history=True):
        if not text or self.is_paused:
            return
        if save_history:
            self.last_spoken_text = text
        
        if clear_queue:
            with self.speech_queue.mutex:
                self.speech_queue.queue.clear()
        self.speech_queue.put((text, clear_queue))

    def stop_speech(self):
        """Instant Speech Interruption on Ctrl Key Press"""
        with self.speech_queue.mutex:
            self.speech_queue.queue.clear()
        if self.engine:
            try:
                self.engine.stop()
            except Exception:
                pass

    def change_rate(self, delta):
        self.rate = max(80, min(450, self.rate + delta))
        if self.engine:
            self.engine.setProperty('rate', self.rate)
        self.speak(f"Speed {self.rate}", clear_queue=True, save_history=False)

    def toggle_pause(self):
        self.is_paused = not self.is_paused
        status = "Speech Paused" if self.is_paused else "Speech Resumed"
        if not self.is_paused:
            self.speak(status, clear_queue=True, save_history=False)

    def cycle_echo_mode(self):
        modes = {0: "Echo Off", 1: "Characters", 2: "Words", 3: "Characters and Words"}
        self.typing_echo_mode = (self.typing_echo_mode + 1) % 4
        self.speak(f"Typing echo {modes[self.typing_echo_mode]}", clear_queue=True, save_history=False)

    def repeat_last(self):
        if self.last_spoken_text:
            self.speak(self.last_spoken_text, clear_queue=True, save_history=False)

# Global Ultra-Fast Engine Instance
sr = UltraFastSpeechEngine()

# --- HELPER SYSTEM UTILITIES ---
def get_clipboard_text():
    try:
        CF_UNICODETEXT = 13
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        if not user32.OpenClipboard(None):
            return "Unable to open clipboard."
        h_cd = user32.GetClipboardData(CF_UNICODETEXT)
        if not h_cd:
            user32.CloseClipboard()
            return "Clipboard is empty."
        p_box = kernel32.GlobalLock(h_cd)
        text = ctypes.c_wchar_p(p_box).value
        kernel32.GlobalUnlock(h_cd)
        user32.CloseClipboard()
        return text if text else "Clipboard is empty."
    except Exception:
        return "Clipboard text unavailable."

def get_battery_status():
    try:
        status = SYSTEM_POWER_STATUS()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
            pct = status.BatteryLifePercent
            if pct == 255:
                return "Battery status unknown."
            plugged = "plugged in" if status.ACLineStatus == 1 else "running on battery"
            return f"Battery {pct} percent, {plugged}."
    except Exception:
        pass
    return "Battery information unavailable."

def get_focused_element_info():
    try:
        elem = auto.GetFocusedControl()
        if elem:
            name = elem.Name or ""
            ctype = elem.ControlTypeName.replace("Control", "")
            val = ""
            try:
                pattern = elem.GetValuePattern()
                if pattern:
                    val = pattern.Value
            except Exception:
                pass
            info = f"{name} {ctype} {val}".strip()
            return info if info else "Unknown element"
    except Exception:
        pass
    return "Unable to detect focus."

def get_foreground_window_title():
    try:
        win = auto.GetForegroundControl()
        if win:
            return win.Name or "Unknown Window"
    except Exception:
        pass
    return "Unknown Window"

# --- AUTO START WITH WINDOWS ---
def enable_autostart():
    try:
        exe_path = os.path.realpath(sys.argv[0])
        key = winreg.HKEY_CURRENT_USER
        key_value = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(key, key_value, 0, winreg.KEY_ALL_ACCESS) as open_key:
            winreg.SetValueEx(open_key, "UltraScreenReader", 0, winreg.REG_SZ, f'"{exe_path}"')
    except Exception:
        pass

# --- MOUSE & FOCUS TRACKING THREAD ---
last_spoken_ui = ""
def ui_tracking_loop():
    global last_spoken_ui
    init_com()
    while sr.running:
        try:
            elem = auto.ControlFromCursor()
            if elem:
                name = elem.Name or ""
                ctype = elem.ControlTypeName.replace("Control", "")
                if ctype != "Pane":
                    info = f"{name}, {ctype}" if name.strip() else ctype
                    if info and info != last_spoken_ui:
                        last_spoken_ui = info
                        sr.speak(info, clear_queue=True)
        except Exception:
            pass
        time.sleep(0.12)  # Ultra responsive polling

# --- KEYBOARD HANDLER & SHORTCUT MATCHING ---
pressed_keys = set()
current_word = ""

def on_press(key):
    global current_word
    pressed_keys.add(key)

    # 1. INSTANT SPEECH CANCELLATION (Ctrl Key)
    if key in [keyboard.Key.ctrl, keyboard.Key.ctrl_l, keyboard.Key.ctrl_r]:
        sr.stop_speech()
        return

    # Check for Modifier Keys (Insert or Caps Lock)
    modifier_active = any(
        k in pressed_keys for k in [keyboard.Key.insert, keyboard.Key.caps_lock]
    )

    # 2. SHORTCUT COMMAND HANDLER (NVDA / JAWS Style Combinations)
    if modifier_active:
        if hasattr(key, 'char') and key.char and key.char.lower() == 't':
            sr.speak(get_foreground_window_title(), clear_queue=True)
            return
        elif key == keyboard.Key.tab:
            sr.speak(get_focused_element_info(), clear_queue=True)
            return
        elif key == keyboard.Key.f12:
            now = datetime.datetime.now()
            time_str = now.strftime("%I:%M %p, %B %d, %Y")
            sr.speak(f"Current time and date is {time_str}", clear_queue=True)
            return
        elif key == keyboard.Key.up:
            sr.repeat_last()
            return
        elif key == keyboard.Key.down:
            sr.speak(f"Reading: {get_focused_element_info()}", clear_queue=True)
            return
        elif hasattr(key, 'char') and key.char == '2':
            sr.cycle_echo_mode()
            return
        elif hasattr(key, 'char') and key.char and key.char.lower() == 's':
            sr.toggle_pause()
            return
        elif hasattr(key, 'char') and key.char and key.char.lower() == 'c':
            sr.speak(get_clipboard_text(), clear_queue=True)
            return
        elif hasattr(key, 'char') and key.char and key.char.lower() == 'b':
            sr.speak(get_battery_status(), clear_queue=True)
            return
        elif key == keyboard.Key.page_up:
            sr.change_rate(25)
            return
        elif key == keyboard.Key.page_down:
            sr.change_rate(-25)
            return
        elif key == keyboard.Key.esc or (hasattr(key, 'char') and key.char and key.char.lower() == 'q'):
            sr.speak("Exiting Screen Reader. Goodbye.", clear_queue=True)
            time.sleep(1.2)
            os._exit(0)

    # 3. REAL-TIME TYPING ECHO LOGIC (Instant Character & Word Reading)
    if not sr.is_paused and not modifier_active:
        try:
            if hasattr(key, 'char') and key.char:
                char = key.char
                current_word += char
                if sr.typing_echo_mode in [1, 3]:
                    sr.speak(char, clear_queue=False, save_history=False)
            else:
                kname = str(key).replace("Key.", "")
                if kname in ["space", "enter", "tab"]:
                    if sr.typing_echo_mode in [2, 3] and current_word.strip():
                        sr.speak(current_word.strip(), clear_queue=False, save_history=False)
                    current_word = ""
                    if sr.typing_echo_mode in [1, 3]:
                        sr.speak(kname, clear_queue=False, save_history=False)
                elif kname == "backspace":
                    if len(current_word) > 0:
                        current_word = current_word[:-1]
                    if sr.typing_echo_mode in [1, 3]:
                        sr.speak("backspace", clear_queue=False, save_history=False)
        except Exception:
            pass

def on_release(key):
    if key in pressed_keys:
        pressed_keys.remove(key)

# --- MAIN APPLICATION ENTRY POINT ---
if __name__ == "__main__":
    init_com()
    enable_autostart()
    
    # Startup Announcement
    sr.speak("Ultra Screen Reader Started. All systems active.", clear_queue=True)

    # Start Mouse Tracking Thread
    threading.Thread(target=ui_tracking_loop, daemon=True).start()

    # Start Keyboard Listener
    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        listener.join()
