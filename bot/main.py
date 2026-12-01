import sys
from agent import RoboCupPlayer

if __name__ == "__main__":
    # Permite passar IP e Nome do Time via terminal:
    # Exemplo: python main.py 127.0.0.1 MeuTime
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    team = sys.argv[2] if len(sys.argv) > 2 else "ResendeBot"

    player = RoboCupPlayer(team_name=team, host=host, port=6000)
    player.run()