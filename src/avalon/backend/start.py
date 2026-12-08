"""Start the backend using the configured network address."""

import uvicorn

from avalon.backend.user_config import load_user_config


def main() -> None:
    hosting = load_user_config().hosting
    uvicorn.run(
        "avalon.backend.main:app",
        host=hosting.host,
        port=hosting.port,
        reload=True,
    )


if __name__ == "__main__":
    main()
