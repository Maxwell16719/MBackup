import pygame
import sys

pygame.init()

# Window setup
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Move the Box")

clock = pygame.time.Clock()

# Box properties
box_size = 50
x, y = WIDTH // 2, HEIGHT // 2
speed = 5

while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

    keys = pygame.key.get_pressed()

    # Movement
    if keys[pygame.K_LEFT]:
        x -= speed
    if keys[pygame.K_RIGHT]:
        x += speed
    if keys[pygame.K_UP]:
        y -= speed
    if keys[pygame.K_DOWN]:
        y += speed

    # Keep box inside screen
    x = max(0, min(WIDTH - box_size, x))
    y = max(0, min(HEIGHT - box_size, y))

    # Draw
    screen.fill((0, 0, 0))
    pygame.draw.rect(screen, (0, 255, 255), (x, y, box_size, box_size))
    pygame.display.flip()

    clock.tick(60)
