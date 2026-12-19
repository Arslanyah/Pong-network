# Network Pong

A two-player Pong game over a local network, made with Python and Pygame.

## v2

- First player to 8 wins.
- Every 3 seconds paddles become smaller and the ball becomes faster.
- Redesigned neon field and win screen.
- Improved non-blocking TCP connection handling.

## Requirements

Python 3.12 and Pygame:

```bat
D:\Python312\python.exe -m pip install -r requirements.txt
```

## Run

Start the host on one computer:

```bat
D:\Python312\python.exe pong.py host
```

Find the host computer's IPv4 address (for example `ipconfig`) and run on the second computer:

```bat
python pong.py join 192.168.1.10
```

Or run `pong.py` without arguments to use the graphical menu.

- Host player: `W` / `S`
- Joining player: `W` / `S` or arrow keys
- TCP port: `5000`

Both computers must be on the same network and Windows Firewall must allow the host program on port `5000`.
