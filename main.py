#!/usr/bin/env python3
import socket
import threading
import random
import string
import json
from pathlib import Path

PORT = 1337
NUM_SIMULATIONS = 100
LEADERBOARD_FILE = Path("leaderboard.json")
leaderboard_lock = threading.Lock()

MIN_STRING_LENGTH = 5
MAX_STRING_LENGTH = 20
MIN_LEADING_GOOD = 5


def load_leaderboard():
    if LEADERBOARD_FILE.exists():
        return json.loads(LEADERBOARD_FILE.read_text())
    return {}


def save_leaderboard(lb):
    LEADERBOARD_FILE.write_text(json.dumps(lb))


def get_top_50():
    lb = load_leaderboard()
    return sorted(lb.items(), key=lambda x: -x[1])[:50]


def update_score(username, score):
    with leaderboard_lock:
        lb = load_leaderboard()
        if username not in lb or score > lb[username]:
            lb[username] = score
            save_leaderboard(lb)
            return True
        return False


def send(conn, msg):
    conn.sendall((msg + "\n").encode())


def recv_line(conn):
    data = b""
    while not data.endswith(b"\n"):
        chunk = conn.recv(1)
        if not chunk:
            return None
        data += chunk
    return data.decode().strip()


def run_simulation(conn):
    all_chars = string.ascii_letters + string.digits
    bad_char = random.choice(all_chars)
    good_chars = [c for c in all_chars if c != bad_char]

    weights = {c: random.random() for c in all_chars}
    total = sum(weights.values())
    weights = {c: w / total for c, w in weights.items()}

    chars = list(weights.keys())
    probs = [weights[c] for c in chars]

    i = 0
    while True:
        length = random.randint(MIN_STRING_LENGTH, MAX_STRING_LENGTH)
        s = "".join(random.choices(chars, weights=probs, k=length))
        is_bad = bad_char in s

        if is_bad and i <= MIN_LEADING_GOOD:
            continue

        send(conn, f"String: {s}")
        send(conn, "Good or Bad? (G/B): ")
        response = recv_line(conn)
        if response is None:
            return None

        guess = response.upper()
        if guess == "B":
            correct = is_bad
            send(conn, "Correct!" if correct else "Wrong!")
            return correct
        elif guess == "G":
            if is_bad:
                send(conn, "Wrong! It was bad.")
                return False
            else:
                send(conn, "Correct!")
        else:
            send(conn, "Invalid input. Please enter G or B.")
            return None

        i += 1



    return True


def handle_client(conn, addr):
    try:
        top = get_top_50()
        send(conn, "=== LEADERBOARD (Top 50) ===")
        if not top:
            send(conn, "No scores yet!")
        for i, (name, score) in enumerate(top, 1):
            send(conn, f"{i:2}. {name}: {score}/{NUM_SIMULATIONS}")
        send(conn, "=" * 28)
        send(conn, "")

        send(conn, "Enter username: ")
        username = recv_line(conn)
        if not username:
            return

        send(conn, f"Welcome {username}! Starting {NUM_SIMULATIONS} simulations...")
        send(conn, "Identify the string containing the 'bad' character.")
        send(conn, "")

        correct = 0
        for sim in range(NUM_SIMULATIONS):
            send(conn, f"--- Simulation {sim + 1}/{NUM_SIMULATIONS} ---")
            result = run_simulation(conn)
            if result is None:
                return
            if result:
                correct += 1
            send(conn, "")

        send(conn, f"Final Score: {correct}/{NUM_SIMULATIONS}")
        if update_score(username, correct):
            send(conn, "New personal best! Leaderboard updated.")
        else:
            send(conn, "Not a new personal best.")
    except Exception as e:
        print(f"Error handling {addr}: {e}")
    finally:
        conn.close()


def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", PORT))
    server.listen(5)
    print(f"Server listening on port {PORT}...")

    while True:
        conn, addr = server.accept()
        print(f"Connection from {addr}")
        threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()


if __name__ == "__main__":
    main()
