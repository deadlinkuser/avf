# [NOTE] Container entrypoint launching AVF FastAPI server on port 8489.

import os
import uvicorn


def main() -> None:
    port = int(os.environ.get("AVF_PORT", "8489"))
    uvicorn.run("avf.web:app", host="0.0.0.0", port=port, log_level="info")


if __name__ == "__main__":
    main()
