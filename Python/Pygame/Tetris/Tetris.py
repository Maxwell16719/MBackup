import pygame
import random
import sys

# --- Config ---
WINDOW_WIDTH = 300
WINDOW_HEIGHT = 600
BLOCK_SIZE = 30
COLS = WINDOW_WIDTH // BLOCK_SIZE
ROWS = WINDOW_HEIGHT // BLOCK_SIZE
FPS = 60

# Colors
BLACK = (0, 0, 0)
GRAY = (40, 40, 40)
WHITE = (200, 200, 200)

COLORS = [
    (0, 255, 255),   # I
    (0, 0, 255),     # J
    (255, 165, 0),   # L
    (255, 255, 0),   # O
    (0, 255, 0),     # S
    (128, 0, 128),   # T
    (255, 0, 0)      # Z
]

# Tetromino shapes (rotation states as matrices)
SHAPES = [
    [[1, 1, 1, 1]],  # I
    [[1, 0, 0],
     [1, 1, 1]],     # J
    [[0, 0, 1],
     [1, 1, 1]],     # L
    [[1, 1],
     [1, 1]],        # O
    [[0, 1, 1],
     [1, 1, 0]],     # S
    [[0, 1, 0],
     [1, 1, 1]],     # T
    [[1, 1, 0],
     [0, 1, 1]]      # Z
]


class Piece:
    def __init__(self, x, y, shape, color):
        self.x = x  # column
        self.y = y  # row
        self.shape = shape
        self.color = color
        self.rotation = 0

    @property
    def matrix(self):
        return self.shape[self.rotation % len(self.shape)]


def rotate_shape(shape):
    # rotate 90 degrees clockwise
    return [list(row) for row in zip(*shape[::-1])]


def build_rotations(base):
    rotations = []
    current = base
    for _ in range(4):
        if current not in rotations:
            rotations.append(current)
        current = rotate_shape(current)
    return rotations


# Precompute rotations for all shapes
SHAPES = [build_rotations(s) for s in SHAPES]


def create_grid(locked_positions):
    grid = [[BLACK for _ in range(COLS)] for _ in range(ROWS)]
    for (x, y), color in locked_positions.items():
        if 0 <= y < ROWS and 0 <= x < COLS:
            grid[y][x] = color
    return grid


def valid_space(piece, grid):
    accepted_positions = [
        (x, y)
        for y in range(ROWS)
        for x in range(COLS)
        if grid[y][x] == BLACK
    ]
    formatted = convert_shape_format(piece)
    for x, y in formatted:
        if (x, y) not in accepted_positions and y > -1:
            return False
    return True


def convert_shape_format(piece):
    positions = []
    matrix = piece.matrix
    for i, row in enumerate(matrix):
        for j, val in enumerate(row):
            if val:
                positions.append((piece.x + j, piece.y + i))
    return positions


def check_lost(locked_positions):
    for (_, y) in locked_positions.keys():
        if y < 1:
            return True
    return False


def get_new_piece():
    idx = random.randrange(len(SHAPES))
    shape = SHAPES[idx]
    color = COLORS[idx]
    # spawn near top center
    x = COLS // 2 - len(shape[0][0]) // 2
    y = 0
    return Piece(x, y, shape, color)


def clear_rows(grid, locked):
    cleared = 0
    for y in range(ROWS - 1, -1, -1):
        if BLACK not in grid[y]:
            cleared += 1
            # remove all blocks in this row
            for x in range(COLS):
                try:
                    del locked[(x, y)]
                except KeyError:
                    pass
    if cleared > 0:
        # shift rows down
        new_locked = {}
        for (x, y), color in locked.items():
            new_y = y + cleared if y < ROWS else y
            new_locked[(x, new_y)] = color
        locked.clear()
        locked.update(new_locked)
    return cleared


def draw_grid_lines(surface):
    for x in range(COLS):
        pygame.draw.line(
            surface, GRAY,
            (x * BLOCK_SIZE, 0),
            (x * BLOCK_SIZE, WINDOW_HEIGHT)
        )
    for y in range(ROWS):
        pygame.draw.line(
            surface, GRAY,
            (0, y * BLOCK_SIZE),
            (WINDOW_WIDTH, y * BLOCK_SIZE)
        )


def draw_window(surface, grid, score):
    surface.fill((0, 0, 0))
    # draw blocks
    for y in range(ROWS):
        for x in range(COLS):
            color = grid[y][x]
            if color != BLACK:
                pygame.draw.rect(
                    surface,
                    color,
                    (x * BLOCK_SIZE, y * BLOCK_SIZE, BLOCK_SIZE, BLOCK_SIZE)
                )
    draw_grid_lines(surface)

    font = pygame.font.SysFont("consolas", 20)
    label = font.render(f"Score: {score}", True, WHITE)
    surface.blit(label, (10, 10))

    pygame.display.update()


def main():
    pygame.init()
    win = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("Tetris")

    clock = pygame.time.Clock()
    locked_positions = {}
    grid = create_grid(locked_positions)

    change_piece = False
    run = True
    current_piece = get_new_piece()
    next_piece = get_new_piece()
    fall_time = 0
    fall_speed = 0.5  # seconds
    score = 0

    while run:
        grid = create_grid(locked_positions)
        fall_time += clock.get_rawtime()
        clock.tick(FPS)

        # piece falling
        if fall_time / 1000 >= fall_speed:
            fall_time = 0
            current_piece.y += 1
            if not valid_space(current_piece, grid):
                current_piece.y -= 1
                change_piece = True

        # events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                run = False
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_LEFT:
                    current_piece.x -= 1
                    if not valid_space(current_piece, grid):
                        current_piece.x += 1
                elif event.key == pygame.K_RIGHT:
                    current_piece.x += 1
                    if not valid_space(current_piece, grid):
                        current_piece.x -= 1
                elif event.key == pygame.K_DOWN:
                    current_piece.y += 1
                    if not valid_space(current_piece, grid):
                        current_piece.y -= 1
                elif event.key == pygame.K_UP:
                    current_piece.rotation = (current_piece.rotation + 1) % len(current_piece.shape)
                    if not valid_space(current_piece, grid):
                        current_piece.rotation = (current_piece.rotation - 1) % len(current_piece.shape)
                elif event.key == pygame.K_SPACE:
                    # hard drop
                    while valid_space(current_piece, grid):
                        current_piece.y += 1
                    current_piece.y -= 1
                    change_piece = True

        # add current piece to grid
        for x, y in convert_shape_format(current_piece):
            if 0 <= y < ROWS and 0 <= x < COLS:
                grid[y][x] = current_piece.color

        if change_piece:
            for pos in convert_shape_format(current_piece):
                locked_positions[pos] = current_piece.color
            current_piece = next_piece
            next_piece = get_new_piece()
            change_piece = False
            cleared = clear_rows(grid, locked_positions)
            if cleared:
                score += cleared * 100

        draw_window(win, grid, score)

        if check_lost(locked_positions):
            run = False

    # simple game over screen
    font = pygame.font.SysFont("consolas", 40)
    text = font.render("GAME OVER", True, WHITE)
    win.blit(text, (WINDOW_WIDTH // 2 - text.get_width() // 2,
                    WINDOW_HEIGHT // 2 - text.get_height() // 2))
    pygame.display.update()
    pygame.time.delay(2000)
    pygame.quit()


if __name__ == "__main__":
    main()