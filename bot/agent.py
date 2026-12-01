import socket
import re
import time

class RoboCupPlayer:
    def __init__(self, team_name="UninassauFC", host="127.0.0.1", port=6000):
        self.team_name = team_name
        self.host = host
        self.server_port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(2.0)

        self.side = None          # 'l' (esquerda) ou 'r' (direita)
        self.unum = None          # Número da camisa
        self.play_mode = "before_kick_off"
        self.running = True

    def send(self, command: str):
        """Envia comando S-expression formatado para o rcssserver."""
        msg = f"{command}\0".encode("ascii")
        self.sock.sendto(msg, (self.host, self.server_port))

    def connect(self):
        """Realiza o handshake inicial com o servidor."""
        self.send(f"(init {self.team_name} (version 15))")
        data, addr = self.sock.recvfrom(4096)
        # Atualiza a porta para a porta dedicada que o servidor alocou para este jogador
        self.server_port = addr[1]
        msg = data.decode("ascii", errors="ignore")

        match = re.search(r"\(init ([lr]) (\d+) (\w+)\)", msg)
        if match:
            self.side = match.group(1)
            self.unum = int(match.group(2))
            self.play_mode = match.group(3)
            print(f"[CONECTADO] Time: {self.team_name} | Lado: {self.side} | Camisa: {self.unum}")
            # Posiciona o jogador no meio-campo ofensivo
            self.send("(move -10 0)")
        else:
            raise RuntimeError(f"Falha ao conectar no servidor: {msg}")

    def parse_see(self, msg: str):
        """Extrai posição relativa (distância, ângulo) da bola e do gol adversário."""
        ball = None
        goal = None

        # Regex para a bola: ((b) dist dir ...)
        ball_match = re.search(r"\(\(b\)\s+([-\d.]+)\s+([-\d.]+)", msg)
        if ball_match:
            ball = (float(ball_match.group(1)), float(ball_match.group(2)))

        # Gol adversário depende do lado em que o time começou
        target_goal = "r" if self.side == "l" else "l"
        goal_match = re.search(rf"\(\(g {target_goal}\)\s+([-\d.]+)\s+([-\d.]+)", msg)
        if goal_match:
            goal = (float(goal_match.group(1)), float(goal_match.group(2)))

        return ball, goal

    def decide_and_act(self, ball, goal):
        """Lógica principal de decisão do atacante."""
        # Antes do jogo começar ou após gol, reposiciona
        if self.play_mode in ("before_kick_off", "goal_l", "goal_r"):
            self.send("(move -10 0)")
            return

        # 1. Não está vendo a bola -> gira para procurar
        if ball is None:
            self.send("(turn 60)")
            return

        ball_dist, ball_dir = ball

        # 2. Bola está no alcance do chute (< 0.7 metros)
        if ball_dist < 0.7:
            if goal is not None:
                _, goal_dir = goal
                # Chuta forte na direção do gol adversário
                self.send(f"(kick 100 {goal_dir})")
            else:
                # Se não vê o gol ainda, dá um toque leve para frente/lado para girar com a bola
                self.send("(kick 25 45)")
            return

        # 3. Bola longe, mas desalinhada com o corpo -> alinha primeiro
        if abs(ball_dir) > 10:
            self.send(f"(turn {ball_dir})")
            return

        # 4. Alinhado com a bola -> corre até ela
        # Ajusta potência conforme distância para não passar direto pela bola
        power = 100 if ball_dist > 2.5 else 60
        self.send(f"(dash {power})")

    def run(self):
        """Loop principal de escuta e resposta."""
        self.connect()
        while self.running:
            try:
                data, _ = self.sock.recvfrom(4096)
                msg = data.decode("ascii", errors="ignore")

                if msg.startswith("(see"):
                    ball, goal = self.parse_see(msg)
                    self.decide_and_act(ball, goal)

                elif msg.startswith("(hear"):
                    # Atualiza estado da partida enviado pelo árbitro (referee)
                    ref_match = re.search(r"\(hear \d+ referee (\w+)\)", msg)
                    if ref_match:
                        self.play_mode = ref_match.group(1)

            except socket.timeout:
                continue
            except KeyboardInterrupt:
                print("\n[ENCERRANDO] Desconectando jogador...")
                self.send("(bye)")
                self.running = False