import json
import random
import socket
import sys

import pygame


WIDTH, HEIGHT = 960, 540
PADDLE_W = 18
PADDLE_H = 110
MIN_PADDLE_H = 46
BALL_SIZE = 18
PORT = 5000
FPS = 60
WIN_SCORE = 8
DANGER_COLOR = (255, 92, 92)


def clamp(value, low, high):
    return max(low, min(high, value))


def send_json(sock, data):
    payload = (json.dumps(data, separators=(",", ":")) + "\n").encode("utf-8")
    sock.sendall(payload)


def recv_json(sock, buffer):
    chunks = []
    try:
        packet = sock.recv(4096)
        if not packet:
            raise ConnectionResetError
        buffer += packet
    except BlockingIOError:
        return chunks, buffer

    while b"\n" in buffer:
        raw, buffer = buffer.split(b"\n", 1)
        if raw:
            try:
                chunks.append(json.loads(raw.decode("utf-8")))
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
    return chunks, buffer


def draw_text(screen, text, size, color, center, bold=False):
    font = pygame.font.SysFont("Arial", size, bold=bold)
    surface = font.render(text, True, color)
    screen.blit(surface, surface.get_rect(center=center))


def reset_ball(direction=None, level=0):
    direction = direction or random.choice((-1, 1))
    angle = random.uniform(-0.55, 0.55)
    speed = 430 * (1.12 ** level)
    return (
        WIDTH // 2 - BALL_SIZE // 2,
        HEIGHT // 2 - BALL_SIZE // 2,
        direction * speed * 0.82,
        speed * angle,
    )


def draw_field(screen, left_y, right_y, ball_x, ball_y, left_score,
               right_score, paddle_h, elapsed, winner=None):
    screen.fill((8, 12, 24))
    pygame.draw.rect(screen, (13, 24, 48), (0, 0, WIDTH, HEIGHT))
    pygame.draw.rect(screen, (18, 38, 70), (WIDTH // 2 - 220, 0, 440, HEIGHT))
    pygame.draw.circle(screen, (24, 52, 92), (WIDTH // 2, HEIGHT // 2), 72, 3)
    pygame.draw.line(screen, (83, 105, 145), (WIDTH // 2, 0), (WIDTH // 2, HEIGHT), 3)
    for y in range(18, HEIGHT, 38):
        pygame.draw.rect(screen, (108, 126, 160), (WIDTH // 2 - 2, y, 4, 20))

    pygame.draw.rect(screen, (91, 225, 255), (35, int(left_y), PADDLE_W, int(paddle_h)), border_radius=8)
    pygame.draw.rect(screen, (255, 111, 145), (WIDTH - 35 - PADDLE_W, int(right_y), PADDLE_W, int(paddle_h)), border_radius=8)
    pygame.draw.rect(screen, (255, 220, 92), (int(ball_x), int(ball_y), BALL_SIZE, BALL_SIZE), border_radius=5)

    draw_text(screen, str(left_score), 52, (91, 225, 255), (WIDTH // 4, 58), True)
    draw_text(screen, str(right_score), 52, (255, 111, 145), (3 * WIDTH // 4, 58), True)
    level = int(elapsed // 3)
    next_tick = 3 - (elapsed % 3)
    draw_text(screen, f"LEVEL {level + 1}  |  NEXT {next_tick:.1f}s", 18, (185, 202, 230),
              (WIDTH // 2, HEIGHT - 24), True)

    if winner:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((4, 8, 18, 220))
        screen.blit(overlay, (0, 0))
        draw_text(screen, f"PLAYER {winner} WINS", 62, (255, 220, 92), (WIDTH // 2, HEIGHT // 2 - 40), True)
        draw_text(screen, "Press R to play again", 25, (225, 235, 245), (WIDTH // 2, HEIGHT // 2 + 35), True)


def host_game(screen, clock, port):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", port))
    server.listen(1)
    server.settimeout(0.05)

    def reset_match():
        h = PADDLE_H
        y = (HEIGHT - h) // 2
        bx, by, bvx, bvy = reset_ball()
        return y, y, bx, by, bvx, bvy, 0, 0, h, 0.0, 0, None

    left_y, right_y, ball_x, ball_y, ball_vx, ball_vy, left_score, right_score, paddle_h, elapsed, level, winner = reset_match()
    connection = None
    receive_buffer = b""
    running = True

    while running:
        dt = clock.tick(FPS) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r and winner:
                left_y, right_y, ball_x, ball_y, ball_vx, ball_vy, left_score, right_score, paddle_h, elapsed, level, winner = reset_match()

        if connection is None:
            try:
                connection, _ = server.accept()
                connection.setblocking(False)
                connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except (socket.timeout, BlockingIOError):
                connection = None
            screen.fill((8, 12, 24))
            draw_text(screen, "NETWORK PONG", 58, (255, 220, 92), (WIDTH // 2, 130), True)
            draw_text(screen, f"HOST  |  PORT {port}", 28, (91, 225, 255), (WIDTH // 2, HEIGHT // 2), True)
            draw_text(screen, "Waiting for player 2...", 24, (185, 202, 230), (WIDTH // 2, HEIGHT // 2 + 55))
            pygame.display.flip()
            continue

        try:
            packets, receive_buffer = recv_json(connection, receive_buffer)
            for packet in packets:
                if "right_y" in packet:
                    right_y = clamp(float(packet["right_y"]), 0, HEIGHT - paddle_h)
        except (ConnectionResetError, BrokenPipeError, OSError):
            connection.close()
            connection = None
            receive_buffer = b""
            continue

        if not winner:
            elapsed += dt
            new_level = int(elapsed // 3)
            if new_level > level:
                level = new_level
                paddle_h = max(MIN_PADDLE_H, PADDLE_H - level * 14)
                left_y = clamp(left_y, 0, HEIGHT - paddle_h)
                right_y = clamp(right_y, 0, HEIGHT - paddle_h)
                ball_vx *= 1.12
                ball_vy *= 1.12

            keys = pygame.key.get_pressed()
            paddle_speed = 520
            left_y += paddle_speed * dt * ((keys[pygame.K_s] == True) - (keys[pygame.K_w] == True))
            left_y = clamp(left_y, 0, HEIGHT - paddle_h)

            ball_x += ball_vx * dt
            ball_y += ball_vy * dt
            if ball_y <= 0:
                ball_y = 0
                ball_vy = abs(ball_vy)
            elif ball_y >= HEIGHT - BALL_SIZE:
                ball_y = HEIGHT - BALL_SIZE
                ball_vy = -abs(ball_vy)

            left_rect = pygame.Rect(35, int(left_y), PADDLE_W, int(paddle_h))
            right_rect = pygame.Rect(WIDTH - 35 - PADDLE_W, int(right_y), PADDLE_W, int(paddle_h))
            ball_rect = pygame.Rect(int(ball_x), int(ball_y), BALL_SIZE, BALL_SIZE)
            if ball_rect.colliderect(left_rect) and ball_vx < 0:
                ball_x = left_rect.right
                ball_vx = abs(ball_vx) * 1.035
                ball_vy += (ball_rect.centery - left_rect.centery) * 3.1
            if ball_rect.colliderect(right_rect) and ball_vx > 0:
                ball_x = right_rect.left - BALL_SIZE
                ball_vx = -abs(ball_vx) * 1.035
                ball_vy += (ball_rect.centery - right_rect.centery) * 3.1

            if ball_x < -BALL_SIZE:
                right_score += 1
                ball_x, ball_y, ball_vx, ball_vy = reset_ball(1, level)
            elif ball_x > WIDTH:
                left_score += 1
                ball_x, ball_y, ball_vx, ball_vy = reset_ball(-1, level)

            if left_score >= WIN_SCORE:
                winner = 1
            elif right_score >= WIN_SCORE:
                winner = 2

        state = {
            "left_y": left_y,
            "right_y": right_y,
            "ball_x": ball_x,
            "ball_y": ball_y,
            "left_score": left_score,
            "right_score": right_score,
            "paddle_h": paddle_h,
            "elapsed": elapsed,
            "winner": winner,
        }
        try:
            send_json(connection, state)
        except (BrokenPipeError, ConnectionResetError, OSError):
            connection.close()
            connection = None
            receive_buffer = b""

        draw_field(screen, left_y, right_y, ball_x, ball_y, left_score, right_score,
                   paddle_h, elapsed, winner)
        pygame.display.flip()

    server.close()
    if connection:
        connection.close()


def join_game(screen, clock, ip, port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(5)
    try:
        sock.connect((ip, port))
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.setblocking(False)
    except (OSError, TimeoutError) as exc:
        screen.fill((8, 12, 24))
        draw_text(screen, "Connection failed", 38, DANGER_COLOR, (WIDTH // 2, HEIGHT // 2 - 25), True)
        draw_text(screen, str(exc), 18, (205, 215, 230), (WIDTH // 2, HEIGHT // 2 + 30))
        pygame.display.flip()
        pygame.time.wait(2500)
        return

    right_y = (HEIGHT - PADDLE_H) // 2
    paddle_h = PADDLE_H
    receive_buffer = b""
    state = None
    running = True
    while running:
        clock.tick(FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        keys = pygame.key.get_pressed()
        right_y -= 9 * ((keys[pygame.K_w] or keys[pygame.K_UP]) == True)
        right_y += 9 * ((keys[pygame.K_s] or keys[pygame.K_DOWN]) == True)
        right_y = clamp(right_y, 0, HEIGHT - paddle_h)

        try:
            send_json(sock, {"right_y": right_y})
            packets, receive_buffer = recv_json(sock, receive_buffer)
            if packets:
                state = packets[-1]
        except (BlockingIOError, ConnectionResetError, BrokenPipeError, OSError):
            state = None

        if state:
            paddle_h = float(state.get("paddle_h", PADDLE_H))
            draw_field(screen, state["left_y"], state["right_y"], state["ball_x"], state["ball_y"],
                       state["left_score"], state["right_score"], paddle_h,
                       state.get("elapsed", 0), state.get("winner"))
        else:
            screen.fill((8, 12, 24))
            draw_text(screen, "Connecting...", 36, (225, 235, 245), (WIDTH // 2, HEIGHT // 2), True)
        pygame.display.flip()
    sock.close()


def menu(screen, clock):
    font = pygame.font.SysFont("Arial", 30)
    ip = ""
    active_ip = False
    host_button = pygame.Rect(WIDTH // 2 - 210, 245, 420, 65)
    join_button = pygame.Rect(WIDTH // 2 - 210, 330, 420, 65)

    while True:
        clock.tick(FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit
            if event.type == pygame.MOUSEBUTTONDOWN:
                if host_button.collidepoint(event.pos):
                    return "host", ""
                if join_button.collidepoint(event.pos):
                    active_ip = True
            if event.type == pygame.KEYDOWN and active_ip:
                if event.key == pygame.K_ESCAPE:
                    active_ip = False
                elif event.key == pygame.K_BACKSPACE:
                    ip = ip[:-1]
                elif event.key == pygame.K_RETURN and ip:
                    return "join", ip
                elif event.unicode and len(ip) < 45:
                    ip += event.unicode

        screen.fill((8, 12, 24))
        pygame.draw.rect(screen, (13, 24, 48), (0, 0, WIDTH, HEIGHT))
        draw_text(screen, "NETWORK PONG", 68, (255, 220, 92), (WIDTH // 2, 125), True)
        draw_text(screen, "FIRST TO 8  |  SHIFT EVERY 3 SEC", 20, (185, 202, 230), (WIDTH // 2, 185), True)
        pygame.draw.rect(screen, (45, 150, 105), host_button, border_radius=14)
        pygame.draw.rect(screen, (55, 100, 175), join_button, border_radius=14)
        draw_text(screen, "CREATE GAME", 30, (255, 255, 255), host_button.center, True)
        draw_text(screen, "JOIN GAME", 30, (255, 255, 255), join_button.center, True)
        if active_ip:
            draw_text(screen, "Host IP, then Enter:", 23, (225, 235, 245), (WIDTH // 2, 425), True)
            pygame.draw.rect(screen, (235, 235, 235), (WIDTH // 2 - 210, 450, 420, 48), 2, border_radius=8)
            surface = font.render(ip or "192.168.1.x", True, (255, 255, 255))
            screen.blit(surface, (WIDTH // 2 - 195, 459))
        pygame.display.flip()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Network Pong")
    clock = pygame.time.Clock()

    if len(sys.argv) >= 2:
        mode = sys.argv[1].lower()
        if mode == "host":
            host_game(screen, clock, PORT)
        elif mode == "join" and len(sys.argv) >= 3:
            join_game(screen, clock, sys.argv[2], PORT)
    else:
        mode, ip = menu(screen, clock)
        if mode == "host":
            host_game(screen, clock, PORT)
        else:
            join_game(screen, clock, ip, PORT)
    pygame.quit()


if __name__ == "__main__":
    main()
