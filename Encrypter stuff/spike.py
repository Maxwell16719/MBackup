# LEGO slot:4 autostart

# LEGO slot:3 autostart

from spike import Motor, MotorPair, PrimeHub
from sound import Sound
from control import wait_for_seconds

hub = PrimeHub()

motorA = Motor('A')
motorB = Motor('B')
motorC = Motor('C')
motorD = Motor('D')
motorE = Motor('E')
motorF = Motor('F')

drive = MotorPair('C', 'D')

stop_flag = False

# --- When program starts ---
motorA.set_default_speed(100)
drive.set_default_speed(100)

motorA.run_to_position(25, 'shortest path')
Sound.beep(60, 0.2)

speed_value = motorA.get_default_speed() + motorB.get_default_speed() + \
              motorC.get_default_speed() + motorD.get_default_speed() + \
              motorE.get_default_speed() + motorF.get_default_speed()

print("Calculated speed:", speed_value)

# --- Event loops ---
while True:
    # Right button → stop other stacks
    if hub.right_button.is_pressed():
        stop_flag = True

    # Left button → forever run motors C & D
    if hub.left_button.is_pressed():
        stop_flag = True
        while stop_flag:
            motorC.run_for_rotations(0.35)
            motorD.run_for_rotations(0.35)
