import pygame
pygame.init()

# Window
WIDTH, HEIGHT = 900, 600
TILE = 40
screen = pygame.display.set_mode((WIDTH, HEIGHT))
clock = pygame.time.Clock()

# Vibrant colors
BLUE = (0, 220, 255)
ORANGE = (255, 170, 0)
PROJECTILE_BLUE = (0, 255, 255)
PROJECTILE_ORANGE = (255, 220, 0)
PLAYER_COLOR = (255, 255, 255)
WALL_COLOR = (160, 90, 255)      # bright purple platforms
BG_COLOR = (30, 30, 90)          # deep blue background

# Player
player = pygame.Rect(100, 100, 30, 40)
vel = pygame.Vector2(0, 0)
speed = 4
jump_power = -11
gravity = 0.5
on_ground = False

# Portals
portal_a = None
portal_b = None
portal_radius = 30

# Teleport cooldown
teleport_cooldown = 0
COOLDOWN_TIME = 20  # frames

# Portal projectiles
projectiles = []  # each projectile = {pos, vel, color, type, size}

# Level layout (1 = wall)
level = [
    "00000000000000000000",
    "00000000000000000000",
    "00000111100000000000",
    "00000000000011110000",
    "00000000000000000000",
    "00000011111000000000",
    "00000000000000000000",
    "00000000000000000000",
    "11111111111111111111",
]

# Build wall rectangles
walls = []
for y, row in enumerate(level):
    for x, tile in enumerate(row):
        if tile == "1":
            walls.append(pygame.Rect(x*TILE, y*TILE, TILE, TILE))


# ---------------------------------------------------------
# SHOOT PROJECTILE
# ---------------------------------------------------------

def shoot_projectile(mouse_pos, portal_type):
    """Create a projectile that travels toward the mouse."""
    start = pygame.Vector2(player.center)
    direction = pygame.Vector2(mouse_pos) - start
    if direction.length() == 0:
        return

    direction = direction.normalize() * 12  # projectile speed

    color = PROJECTILE_BLUE if portal_type == "A" else PROJECTILE_ORANGE

    projectiles.append({
        "pos": start,
        "vel": direction,
        "color": color,
        "type": portal_type,
        "size": 6  # for expansion animation
    })


# ---------------------------------------------------------
# UPDATE PROJECTILES
# ---------------------------------------------------------

def update_projectiles():
    global portal_a, portal_b

    for p in projectiles[:]:
        p["pos"] += p["vel"]

        # Expand projectile slightly
        p["size"] = min(p["size"] + 0.4, 14)

        # Check collision with walls
        for wall in walls:
            if wall.collidepoint(p["pos"].x, p["pos"].y):

                # Create portal at hit point
                if p["type"] == "A":
                    portal_a = pygame.Vector2(p["pos"])
                else:
                    portal_b = pygame.Vector2(p["pos"])

                projectiles.remove(p)
                break

        # Remove projectile if off-screen
        if not (0 <= p["pos"].x <= WIDTH and 0 <= p["pos"].y <= HEIGHT):
            projectiles.remove(p)


# ---------------------------------------------------------
# TELEPORTING (with cooldown)
# ---------------------------------------------------------

def teleport_if_needed():
    global player, teleport_cooldown

    if teleport_cooldown > 0:
        teleport_cooldown -= 1
        return

    if portal_a is None or portal_b is None:
        return

    center = pygame.Vector2(player.center)

    if center.distance_to(portal_a) < portal_radius:
        player.center = (portal_b.x, portal_b.y - player.height)
        teleport_cooldown = COOLDOWN_TIME

    elif center.distance_to(portal_b) < portal_radius:
        player.center = (portal_a.x, portal_a.y - player.height)
        teleport_cooldown = COOLDOWN_TIME


# ---------------------------------------------------------
# PHYSICS + COLLISION
# ---------------------------------------------------------

def move_and_collide():
    global on_ground

    # Horizontal
    player.x += vel.x
    for wall in walls:
        if player.colliderect(wall):
            if vel.x > 0:
                player.right = wall.left
            elif vel.x < 0:
                player.left = wall.right

    # Vertical
    player.y += vel.y
    on_ground = False
    for wall in walls:
        if player.colliderect(wall):
            if vel.y > 0:
                player.bottom = wall.top
                vel.y = 0
                on_ground = True
            elif vel.y < 0:
                player.top = wall.bottom
                vel.y = 0


# ---------------------------------------------------------
# MAIN LOOP
# ---------------------------------------------------------

running = True
while running:
    screen.fill(BG_COLOR)
    mouse_pos = pygame.mouse.get_pos()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        # Shoot blue portal projectile
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            shoot_projectile(mouse_pos, "A")

        # Shoot orange portal projectile
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            shoot_projectile(mouse_pos, "B")

    # Movement input
    keys = pygame.key.get_pressed()
    vel.x = 0
    if keys[pygame.K_a]: vel.x = -speed
    if keys[pygame.K_d]: vel.x = speed
    if keys[pygame.K_w] and on_ground:  # W to jump
        vel.y = jump_power

    # Gravity
    vel.y += gravity
    if vel.y > 12:
        vel.y = 12

    # Physics
    move_and_collide()

    # Update projectiles
    update_projectiles()

    # Teleport
    teleport_if_needed()

    # Draw walls
    for wall in walls:
        pygame.draw.rect(screen, WALL_COLOR, wall)

    # Draw projectiles
    for p in projectiles:
        pygame.draw.circle(screen, p["color"], (int(p["pos"].x), int(p["pos"].y)), int(p["size"]))

    # Draw portals
    if portal_a:
        pygame.draw.circle(screen, BLUE, (int(portal_a.x), int(portal_a.y)), portal_radius, 4)
    if portal_b:
        pygame.draw.circle(screen, ORANGE, (int(portal_b.x), int(portal_b.y)), portal_radius, 4)

    # Draw player
    pygame.draw.rect(screen, PLAYER_COLOR, player)

    pygame.display.flip()
    clock.tick(60)

pygame.quit() 