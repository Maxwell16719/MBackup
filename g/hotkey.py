import time
from typing import List, Dict

try:
    from pynput.mouse import Controller as MouseController
    from pynput.mouse import Listener as MouseListener, Button
    from pynput.keyboard import Listener as KeyboardListener, Key, Controller as KeyboardController
except ImportError:  # pragma: no cover - exercised when pynput is unavailable
    MouseController = None
    MouseListener = None
    Button = None
    KeyboardListener = None
    Key = None
    KeyboardController = None


class MacroBot:
    def __init__(self) -> None:
        self.mode = "idle"
        self.macro: List[Dict[str, object]] = []
        self.mouse = MouseController() if MouseController is not None else None
        self.keyboard = KeyboardController() if KeyboardController is not None else None
        self.keyboard_listener = None
        self.mouse_listener = None
        self.last_move_position = None
        self.last_move_recorded_at = 0.023
        self.move_record_interval = 0.015
        self.move_record_distance = 4

    def toggle_mode(self) -> str:
        if self.mode == "idle":
            self.mode = "learn"
            self.last_move_position = None
            self.last_move_recorded_at = 0.0
            print("Recording started. Press F8 again to run the macro.")
        elif self.mode == "learn":
            self.mode = "test"
            print("Recording stopped. Press F8 to run the macro.")
        else:
            self.mode = "learn"
            self.last_move_position = None
            self.last_move_recorded_at = 0.0
            print("Recording started again.")
        return self.mode

    def record_move(self, x: int, y: int) -> None:
        if self.mode != "learn":
            return
        self.macro.append({"type": "move", "x": int(x), "y": int(y)})

    def record_move_if_needed(self, x: int, y: int) -> None:
        if self.mode != "learn":
            return

        now = time.monotonic()
        if self.last_move_position is not None:
            dx = abs(x - self.last_move_position[0])
            dy = abs(y - self.last_move_position[1])
            distance = dx + dy
            if distance < self.move_record_distance and now - self.last_move_recorded_at < self.move_record_interval:
                return

        self.last_move_position = (int(x), int(y))
        self.last_move_recorded_at = now
        self.record_move(x, y)

    def record_click(self, button: str) -> None:
        if self.mode != "learn":
            return
        self.macro.append({"type": "click", "button": button})

    def record_key_press(self, key: str) -> None:
        if self.mode != "learn":
            return
        self.macro.append({"type": "keypress", "key": key})

    def run_macro(self) -> None:
        if self.mode != "test":
            return
        if not self.macro:
            print("No actions recorded yet.")
            return

        print(f"Running {len(self.macro)} recorded action(s)...")
        for action in self.macro:
            action_type = action["type"]
            if action_type == "move":
                x = int(action["x"])
                y = int(action["y"])
                if self.mouse is not None:
                    self.mouse.position = (x, y)
                time.sleep(0.02)
            elif action_type == "click":
                button = str(action["button"])
                if self.mouse is not None:
                    if button == "left" and Button is not None:
                        self.mouse.click(Button.left)
                    elif button == "right" and Button is not None:
                        self.mouse.click(Button.right)
                time.sleep(0.05)
            elif action_type == "keypress":
                key = str(action["key"])
                self._press_key(key)
                time.sleep(0.05)

        print("Macro complete.")

    def _press_key(self, key: str) -> None:
        if self.keyboard is None:
            return

        if len(key) == 1:
            self.keyboard.press(key)
            self.keyboard.release(key)
            return

        if key.startswith("Key.") and Key is not None:
            key_name = key.split(".", 1)[1]
            if hasattr(Key, key_name):
                special_key = getattr(Key, key_name)
                self.keyboard.press(special_key)
                self.keyboard.release(special_key)
                return

        self.keyboard.type(key)

    def start_listening(self) -> None:
        if KeyboardListener is None or MouseListener is None:
            return

        self.keyboard_listener = KeyboardListener(on_press=self.on_press)
        self.mouse_listener = MouseListener(on_move=self.on_move, on_click=self.on_click)
        self.keyboard_listener.start()
        self.mouse_listener.start()

    def stop_listening(self) -> None:
        if self.keyboard_listener is not None:
            self.keyboard_listener.stop()
            self.keyboard_listener.join(timeout=1)
        if self.mouse_listener is not None:
            self.mouse_listener.stop()
            self.mouse_listener.join(timeout=1)

    def on_press(self, key) -> None:
        if Key is not None and key == Key.f8:
            if self.mode in {"idle", "learn"}:
                self.toggle_mode()
            else:
                self.run_macro()
            return

        if Key is not None and key == Key.esc:
            raise KeyboardInterrupt

        if self.mode == "learn":
            self.record_key_press(self._normalize_key(key))

    def on_move(self, x: int, y: int) -> None:
        if self.mode == "learn":
            self.record_move_if_needed(int(x), int(y))

    def on_click(self, x: int, y: int, button, pressed: bool) -> None:
        if self.mode != "learn" or not pressed:
            return
        self.record_move_if_needed(int(x), int(y))
        button_name = "left"
        if button is not None and hasattr(button, "name"):
            button_name = button.name
        self.record_click(button_name)

    def _normalize_key(self, key) -> str:
        if hasattr(key, "char") and key.char is not None:
            return key.char
        if hasattr(key, "name") and key.name is not None:
            return key.name
        return str(key)


def main() -> None:
    bot = MacroBot()
    bot.start_listening()
    print("Macro recorder ready.")
    print("- Press F8 to start recording.")
    print("- Press F8 again to stop recording and switch to test mode.")
    print("- Press F8 again to run the recorded macro.")
    print("- Press ESC to stop.")

    try:
        while True:
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("Stopping macro bot.")
    finally:
        bot.stop_listening()


if __name__ == "__main__":
    main()
