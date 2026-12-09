import os

import uvicorn

from specserver.server import create_app

HOST = "0.0.0.0"
PORT = 8080


def main() -> None:
    os.environ.setdefault("WORK_ROOT", "/work")
    uvicorn.run(create_app(), host=HOST, port=PORT)


if __name__ == "__main__":
    main()
