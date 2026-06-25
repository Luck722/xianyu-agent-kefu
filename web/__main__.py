"""Web 控制台启动入口"""
from web.app import run

if __name__ == "__main__":
    run(host="0.0.0.0", port=8080)
