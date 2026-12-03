"""Local development entry point for the HerCycle AI Flask server."""

import sys

from app import create_app


def main() -> None:
    try:
        app = create_app()
    except RuntimeError as exc:
        print(f"Startup error: {exc}", file=sys.stderr)
        sys.exit(1)

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=bool(app.config.get("DEBUG", False)),
    )


if __name__ == "__main__":
    main()
