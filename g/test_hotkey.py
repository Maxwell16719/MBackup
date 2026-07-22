import hotkey


def test_mode_toggle_and_recording():
    bot = hotkey.MacroBot()

    assert bot.mode == "idle"
    bot.toggle_mode()
    assert bot.mode == "learn"
    bot.record_move(100, 200)
    bot.record_click("left")
    bot.record_key_press("2")

    assert len(bot.macro) == 3
    assert bot.macro[0]["type"] == "move"
    assert bot.macro[0]["x"] == 100
    assert bot.macro[0]["y"] == 200
    assert bot.macro[1]["type"] == "click"
    assert bot.macro[2]["type"] == "keypress"
    assert bot.macro[2]["key"] == "2"

    bot.toggle_mode()
    assert bot.mode == "test"
