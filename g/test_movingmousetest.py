import numpy as np
import movingmousetest as mm


def test_color_matches_nearby_color_but_not_dark_or_light_shades():
    target = np.array([120, 90, 140], dtype=np.uint8)
    near = np.array([122, 88, 142], dtype=np.uint8)
    dark = np.array([121, 88, 70], dtype=np.uint8)
    light = np.array([121, 88, 200], dtype=np.uint8)

    assert mm.color_matches(target, near)
    assert not mm.color_matches(target, dark)
    assert not mm.color_matches(target, light)
