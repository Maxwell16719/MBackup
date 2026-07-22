import pygame
import sys

pygame.init()

# Window setup
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Bouncing Square")

clock = pygame.time.Clock()

# Square properties
square_size = 50
x, y = 100, 100
vx, vy = 5, 5  # velocity

while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

    # Move square
    x += vx
    y += vy

    # Bounce on edges
    if x <= 0 or x + square_size >= WIDTH:
        vx = -vx
    if y <= 0 or y + square_size >= HEIGHT:
        vy = -vy

    # Draw
    screen.fill((0, 0, 0))  # black background
    pygame.draw.rect(screen, (0, 255, 255), (x, y, square_size, square_size))  # neon cyan square
    pygame.display.flip()

    clock.tick(60)  # 60 FPS
