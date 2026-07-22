import numpy as np
import subprocess as sp
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import random

# SETTINGS
WIDTH, HEIGHT = 1280, 720
FPS = 30
CHAOS_SECONDS = 1.0
FORM_SECONDS = 1.5
HOLD_SECONDS = 2.0   # change this value to adjust how long "Morpho" stays formed
EXIT_SECONDS = 1.5
PARTICLE_COLOR = (200, 220, 255)  # change this value to adjust particle color
SHINE_AMOUNT = 0.25              # change this value to adjust how shiny the formed word is
SHINE_SPEED = 1.5                # change this value to adjust the shine pulse speed
TEXT_SIZE = 160                  # change this value to adjust the text size
DURATION = CHAOS_SECONDS + FORM_SECONDS + HOLD_SECONDS + EXIT_SECONDS
TOTAL_FRAMES = int(FPS * DURATION)
CHAOS_FRAMES = int(FPS * CHAOS_SECONDS)
FORM_FRAMES = int(FPS * FORM_SECONDS)
HOLD_FRAMES = int(FPS * HOLD_SECONDS)
EXIT_FRAMES = int(FPS * EXIT_SECONDS)
SIZE = 2

def ease(t):
    return t * t * (3 - 2 * t)

# FFmpeg process
process = sp.Popen([
    'ffmpeg',
    '-y',
    '-f', 'rawvideo',
    '-vcodec','rawvideo',
    '-pix_fmt', 'rgb24',
    '-s', f'{WIDTH}x{HEIGHT}',
    '-r', str(FPS),
    '-i', '-',
    '-an',
    '-vcodec', 'libx264',
    '-pix_fmt', 'yuv420p',
    '-crf', '18',
    'particle.mp4'
], stdin=sp.PIPE)

# ---- CREATE TEXT SHAPE ----
temp = Image.new("L", (WIDTH, HEIGHT), 0)
draw = ImageDraw.Draw(temp)

try:
    font = ImageFont.truetype("arial.ttf", TEXT_SIZE)
except:
    font = ImageFont.load_default()

text = "Omega"
bbox = draw.textbbox((0, 0), text, font=font)
text_width = bbox[2] - bbox[0]
text_height = bbox[3] - bbox[1]

# Center the text using the bounding box offsets so it stays centered at any size
center_x = WIDTH / 2 - (bbox[0] + bbox[2]) / 2
center_y = HEIGHT / 2 - (bbox[1] + bbox[3]) / 2

draw.text((center_x, center_y), text, fill=255, font=font)

# Sample points from text
pixels = np.array(temp)
target_points = []

for y in range(0, HEIGHT, 4):   # denser = sharper text
    for x in range(0, WIDTH, 4):
        if pixels[y, x] > 0:
            target_points.append((x, y))

NUM_PARTICLES = min(2000, len(target_points))
target_points = random.sample(target_points, NUM_PARTICLES)

# ---- INITIAL PARTICLES ----
particles = []
velocities = []

exit_targets = []
for i in range(NUM_PARTICLES):
    particles.append([
        random.uniform(0, WIDTH),
        random.uniform(0, HEIGHT)
    ])
    velocities.append([
        random.uniform(-2, 2),
        random.uniform(-2, 2)
    ])
    angle = random.uniform(0, 2 * np.pi)
    distance = max(WIDTH, HEIGHT) * 1.5
    exit_targets.append([
        WIDTH / 2 + np.cos(angle) * distance,
        HEIGHT / 2 + np.sin(angle) * distance
    ])

# ---- ANIMATION ----
for frame in range(TOTAL_FRAMES):
    t = frame / TOTAL_FRAMES
    chaos_end = CHAOS_FRAMES
    form_end = chaos_end + FORM_FRAMES
    hold_end = form_end + HOLD_FRAMES

    img = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
    draw = ImageDraw.Draw(img)

    for i in range(NUM_PARTICLES):
        px, py = particles[i]
        vx, vy = velocities[i]
        txp, typ = target_points[i]

        if frame < chaos_end:
            # Free chaotic motion
            px += vx
            py += vy
            vx += random.uniform(-0.5, 0.5)
            vy += random.uniform(-0.5, 0.5)

        elif frame < form_end:
            # Attract to text
            strength = ease((frame - chaos_end) / max(1, (form_end - chaos_end)))
            vx += (txp - px) * 0.02 * strength
            vy += (typ - py) * 0.02 * strength
            vx *= 0.92
            vy *= 0.92
            px += vx
            py += vy

        elif frame < hold_end:
            # Hold on the text shape with smooth damping instead of snapping
            vx += (txp - px) * 0.03
            vy += (typ - py) * 0.03
            vx *= 0.82
            vy *= 0.82
            px += vx
            py += vy

        else:
            # Exit: move offscreen and fade
            exit_t = (frame - hold_end) / max(1, EXIT_FRAMES)
            strength = ease(exit_t)
            off_x, off_y = exit_targets[i]
            vx += (off_x - px) * 0.03 * strength
            vy += (off_y - py) * 0.03 * strength
            vx *= 0.85
            vy *= 0.85
            px += vx
            py += vy

        particles[i] = [px, py]
        velocities[i] = [vx, vy]

        # Draw particle with fade-out in exit phase
        size = SIZE
        if frame >= hold_end:
            alpha = max(0.0, 1.0 - (frame - hold_end) / max(1, EXIT_FRAMES))
            color = (
                int(PARTICLE_COLOR[0] * alpha),
                int(PARTICLE_COLOR[1] * alpha),
                int(PARTICLE_COLOR[2] * alpha)
            )
        else:
            color = PARTICLE_COLOR

        draw.ellipse((px-size, py-size, px+size, py+size), fill=color)

    # ---- GLOW ----
    glow = img.filter(ImageFilter.GaussianBlur(6))
    img = Image.blend(img, glow, alpha=0.7)

    # ---- SHINE ON FORM ----
    if frame >= form_end and frame < hold_end:
        shine_phase = 0.5 + 0.5 * np.sin(2 * np.pi * SHINE_SPEED * (frame - form_end) / FPS)
        shine_alpha = min(1.0, SHINE_AMOUNT * shine_phase)
        if shine_alpha > 0:
            shine_layer = Image.new("RGB", (WIDTH, HEIGHT), (255, 255, 255))
            img = Image.blend(img, shine_layer, alpha=shine_alpha * 0.15)

    # Send frame
    process.stdin.write(np.array(img).astype(np.uint8).tobytes())

# Finish
process.stdin.close()
process.wait()

print("✅ Done: particles.mp4")