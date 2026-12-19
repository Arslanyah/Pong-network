import json
import random
import socket
import sys

import pygame


WIDTH, HEIGHT = 960, 540
PADDLE_W, PADDLE_H = 18, 110
BALL_SIZE = 18
PORT = 5000
FPS = 60


def clamp(value, low, high):
    return max(low, min(high, value))


def send_json(sock, data):
    sock.sendall((json.dumps(data, separators=(",", ":")) + "\n").encode("utf-8"))


def recv_json(sock, buffer):
    chunks = []
    buffer += sock.recv(4096)
    while b"\n" in buffer:
        packet, buffer = buffer.split(b"\n", 1)
        if packet:
            try:
                chunks.append(json.loads(packet.decode("utf-8")))
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
    return chunks, buffer


def draw_text(screen, text, size, color, center):
    font = pygame.font.SysFont("Arial", size)
    surface = font.render(text, True, color)
    rect = surface.get_rect(center=center)
    screen.blit(surface, rect)


def draw_field(screen, left_y, right_y, ball_x, ball_y, left_score, right_score):
    screen.fill((12, 18, 28))
    for y in range(20, HEIGHT, 38):
        pygame.draw.rect(screen, (70, 82, 105), (WIDTH // 2 - 2, y, 4, 20))
    pygame.draw.rect(screen, (230, 240, 255), (35, int(left_y), PADDLE_W, PADDLE_H))
    pygame.draw.rect(screen, (230, 240, 255), (WIDTH - 35 - PADDLE_W, int(right_y), PADDLE_W, PADDLE_H))
    pygame.draw.rect(screen, (255, 210, 80), (int(ball_x), int(ball_y), BALL_SIZE, BALL_SIZE))
    draw_text(screen, str(left_score), 52, (230, 240, 255), (WIDTH // 4, 55))
    draw_text(screen, str(right_score), 52, (230, 240, 255), (3 * WIDTH // 4, 55))


def reset_ball(direction=None):
    direction = direction or random.choice((-1, 1))
    angle = random.uniform(-0.55, 0.55)
    speed = 430
    return WIDTH // 2 - BALL_SIZE // 2, HEIGHT // 2 - BALL_SIZE // 2, direction * speed * 0.82, speed * angle


def host_game(screen, clock, port):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", port))
    server.listen(1)
    server.settimeout(0.05)

    left_y = (HEIGHT - PADDLE_H) // 2
    right_y = (HEIGHT - PADDLE_H) // 2
    ball_x, ball_y, ball_vx, ball_vy = reset_ball()
    left_score = right_score = 0
    connection = None
    receive_buffer = b""

    running = True
    while running:
        dt = clock.tick(FPS) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        if connection is None:
            try:
                connection, _ = server.accept()
                connection.setblocking(False)
            except socket.timeout:
                pass
            screen.fill((12, 18, 28))
            draw_text(screen, "Pong host is running", 46, (230, 240, 255), (WIDTH // 2, HEIGHT // 2 - 70))
            draw_text(screen, f"Port: {port}", 30, (255, 210, 80), (WIDTH // 2, HEIGHT // 2))
            draw_text(screen, "Waiting for player 2...", 28, (180, 195, 215), (WIDTH // 2, HEIGHT // 2 + 55))
            pygame.display.flip()
            continue

        try:
            packets, receive_buffer = recv_json(connection, receive_buffer)
            for packet in packets:
                if "right_y" in packet:
                    right_y = clamp(float(packet["right_y"]), 0, HEIGHT - PADDLE_H)
        except (BlockingIOError, ConnectionResetError, BrokenPipeError, OSError):
            packets = []

        keys = pygame.key.get_pressed()
        paddle_speed = 520
        if keys[pygame.K_w]:
            left_y -= paddle_speed * dt
        if keys[pygame.K_s]:
            left_y += paddle_speed * dt
        left_y = clamp(left_y, 0, HEIGHT - PADDLE_H)

        ball_x += ball_vx * dt
        ball_y += ball_vy * dt
        if ball_y <= 0:
            ball_y = 0
            ball_vy = abs(ball_vy)
        elif ball_y >= HEIGHT - BALL_SIZE:
            ball_y = HEIGHT - BALL_SIZE
            ball_vy = -abs(ball_vy)

        left_rect = pygame.Rect(35, int(left_y), PADDLE_W, PADDLE_H)
        right_rect = pygame.Rect(WIDTH - 35 - PADDLE_W, int(right_y), PADDLE_W, PADDLE_H)
        ball_rect = pygame.Rect(int(ball_x), int(ball_y), BALL_SIZE, BALL_SIZE)
        if ball_rect.colliderect(left_rect) and ball_vx < 0:
            ball_x = left_rect.right
            ball_vx = abs(ball_vx) * 1.035
            ball_vy += (ball_rect.centery - left_rect.centery) * 2.8
        if ball_rect.colliderect(right_rect) and ball_vx > 0:
            ball_x = right_rect.left - BALL_SIZE
            ball_vx = -abs(ball_vx) * 1.035
            ball_vy += (ball_rect.centery - right_rect.centery) * 2.8

        if ball_x < -BALL_SIZE:
            right_score += 1
            ball_x, ball_y, ball_vx, ball_vy = reset_ball(1)
        elif ball_x > WIDTH:
            left_score += 1
            ball_x, ball_y, ball_vx, ball_vy = reset_ball(-1)

        state = {
            "left_y": left_y,
            "right_y": right_y,
            "ball_x": ball_x,
            "ball_y": ball_y,
            "left_score": left_score,
            "right_score": right_score,
        }
        try:
            send_json(connection, state)
        except (BrokenPipeError, ConnectionResetError, OSError):
            connection.close()
            connection = None

        draw_field(screen, left_y, right_y, ball_x, ball_y, left_score, right_score)
        pygame.display.flip()

    server.close()
    if connection:
        connection.close()


def join_game(screen, clock, ip, port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(5)
    try:
        sock.connect((ip, port))
        sock.setblocking(False)
    except OSError as exc:
        draw_text(screen, f"Connection failed: {exc}", 28, (255, 120, 120), (WIDTH // 2, HEIGHT // 2))
        pygame.display.flip()
        pygame.time.wait(2500)
        return

    right_y = (HEIGHT - PADDLE_H) // 2
    receive_buffer = b""
    state = None
    running = True
    while running:
        clock.tick(FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        keys = pygame.key.get_pressed()
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            right_y -= 9
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            right_y += 9
        right_y = clamp(right_y, 0, HEIGHT - PADDLE_H)

        try:
            send_json(sock, {"right_y": right_y})
        except (BrokenPipeError, ConnectionResetError, OSError):
            running = False
            continue

        try:
            packets, receive_buffer = recv_json(sock, receive_buffer)
            if packets:
                state = packets[-1]
        except (BlockingIOError, ConnectionResetError, OSError):
            pass

        if state:
            draw_field(
                screen,
                state["left_y"],
                state["right_y"],
                state["ball_x"],
                state["ball_y"],
                state["left_score"],
                state["right_score"],
            )
        else:
            screen.fill((12, 18, 28))
            draw_text(screen, "Connecting...", 36, (230, 240, 255), (WIDTH // 2, HEIGHT // 2))
        pygame.display.flip()
    sock.close()


def menu(screen, clock):
    font = pygame.font.SysFont("Arial", 30)
    ip = ""
    active_ip = False
    host_button = pygame.Rect(WIDTH // 2 - 210, 235, 420, 65)
    join_button = pygame.Rect(WIDTH // 2 - 210, 325, 420, 65)

    running = True
    while running:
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

        screen.fill((12, 18, 28))
        draw_text(screen, "NETWORK PONG", 64, (255, 210, 80), (WIDTH // 2, 120))
        pygame.draw.rect(screen, (55, 140, 90), host_button, border_radius=12)
        pygame.draw.rect(screen, (65, 105, 170), join_button, border_radius=12)
        draw_text(screen, "CREATE GAME", 32, (255, 255, 255), host_button.center)
        draw_text(screen, "JOIN GAME", 32, (255, 255, 255), join_button.center)
        if active_ip:
            draw_text(screen, "Enter host IP and press Enter:", 24, (230, 240, 255), (WIDTH // 2, 420))
            pygame.draw.rect(screen, (235, 235, 235), (WIDTH // 2 - 210, 445, 420, 48), 2)
            surface = font.render(ip or "192.168.1.x", True, (255, 255, 255))
            screen.blit(surface, (WIDTH // 2 - 195, 454))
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
